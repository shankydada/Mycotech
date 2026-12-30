// Browser version of sensorbus.py and lab.py. tests/test_parity.py checks the driver against Python.
const Lab = (() => {
  const M = typeof require !== "undefined" ? require("./engine.js") : Myco;
  // ---- sensor bytes, as in the data sheets
  const crc8 = b => { let c = 255; for (const v of b) { c ^= v; for (let i = 0; i < 8; i++) c = c & 128 ? ((c << 1)^0x31) & 255 : (c << 1) & 255; } return c; };
  const raw = x => Math.floor(M.clip(x, 0, 65535)+.5);
  const words = (...v) => v.flatMap(x => { const w = [x >> 8, x & 255]; return [...w, crc8(w)]; });
  const unwords = f => { const o = []; for (let i = 0; i < f.length; i += 3) { if (crc8(f.slice(i, i+2)) !== f[i+2]) return null; o.push(f[i]*256+f[i+1]); } return o; };
  const sht = (t, h) => words(raw((t+45)/175*65535), raw((h+6)/125*65535));
  const scd = (c, t, h) => words(raw(c), raw((t+45)/175*65535), raw(h/100*65535));
  const lux = v => { const r = raw(v*1.2); return [r >> 8, r & 255]; };
  const DECODE = {
    A: f => { const w = unwords(f); return w && [-45+175*w[0]/65535, M.clip(-6+125*w[1]/65535, 0, 100)]; },
    co2: f => { const w = unwords(f); return w && w[0]; },
    light: f => (f[0]*256+f[1])/1.2,
  };
  DECODE.B = DECODE.A;
  const DEVICES = {A: ["Climate probe A", "SHT45", 0x44], B: ["Climate probe B", "SHT45", 0x45], co2: ["CO₂ sensor", "SCD41", 0x62], light: ["Light sensor", "BH1750", 0x23]};
  const FROZEN = 6, TG = 2, HG = 8;

  class Bus {
    constructor() { this.fault = {A: "ok", B: "ok", co2: "ok", light: "ok"}; this.age = {A: 0, B: 0, co2: 0, light: 0}; this.held = {}; }
    frames([t, h, c], lx, g) {
      const out = {};
      for (const n in DEVICES) {
        const f = this.fault[n]; let a = t, b = h, d = c; this.age[n] = f === "ok" ? 0 : this.age[n]+1;
        if (f === "drift") { a += Math.min(6, .1*this.age[n]); d += Math.min(900, 15*this.age[n]); }
        if (f === "noisy") { a += 2.5*g(); b += 9*g(); d += 350*g(); }
        if (n === "B") { a += .05*g(); b += .5*g(); }
        let fr = n === "co2" ? scd(d, a, b) : n === "light" ? lux(lx) : sht(a, b);
        if (f === "unplugged") fr = null;
        else if (f === "frozen") fr = this.held[n] ?? fr;
        else if (f === "corrupt") fr = [fr[0]^16, ...fr.slice(1)];
        if (f !== "frozen") this.held[n] = fr;
        out[n] = fr;
      }
      return out;
    }
  }

  // DETERMINISTIC. The same bytes always give the same verdict.
  class Driver {
    constructor() { this.last = {}; this.same = {}; this.prev = {}; }
    read(frames) {
      const val = {}, state = {};
      for (const n in frames) {
        const f = frames[n]; if (!f) { state[n] = "no answer"; continue; }
        const k = f.join(); this.same[n] = this.last[n] === k ? (this.same[n] || 0)+1 : 0; this.last[n] = k;
        const v = DECODE[n](f);
        if (v === null) { state[n] = "bad checksum"; continue; }
        if (n !== "light" && this.same[n] >= FROZEN) { state[n] = "frozen"; continue; }
        if (n === "co2" ? v < 350 || v > 5000 : n !== "light" && (v[0] < 0 || v[0] > 45 || v[1] < 5 || v[1] > 100)) { state[n] = "out of range"; continue; }
        val[n] = v; state[n] = "ok";
      }
      const a = val.A, b = val.B; let climate = a || b || null;
      if (a && b) {
        const gap = (p, q) => Math.abs(p[0]-q[0]) > TG || Math.abs(p[1]-q[1]) > HG;
        if (gap(a, b)) {
          const ja = !!this.prev.A && gap(a, this.prev.A), jb = !!this.prev.B && gap(b, this.prev.B);
          if (ja !== jb) { climate = ja ? b : a; state[ja ? "A" : "B"] = "jumped"; }
          else { climate = [(a[0]+b[0])/2, (a[1]+b[1])/2]; state.A = state.B = "probes disagree"; }
        }
      }
      for (const n of ["A", "B"]) if (val[n]) this.prev[n] = val[n];
      return {climate, co2: val.co2 ?? null, state, val};
    }
  }
  // DETERMINISTIC. Safe settings while there is no trustworthy reading.
  const fallback = (cl, b, on) => [.35, cl && cl[1] < b[2] ? .1 : 0, +(!!cl && (cl[0] > b[1] || (on && cl[0] > b[1]-1)))];

  // The forecast range comes from the AI's own last 200 mistakes. Each miss makes it reach
  // wider and each hit a little narrower (adaptive conformal prediction). Same as lab.py.
  class Band {
    constructor() { this.err = []; this.hit = 0; this.n = 0; this.q = .9; }
    width() { const e = [...this.err].sort((a, b) => a-b), n = e.length; return n < 24 ? null : e[Math.min(n-1, Math.ceil((n+1)*this.q)-1)]*Math.max(1, 1+5*(this.q-1)); }
    score(e, w) { if (w !== null) { const ok = e <= w; this.n++; this.hit += ok; this.q = M.clip(this.q+.02*(.9-ok), .5, 1.2); } this.err.push(e); if (this.err.length > 200) this.err.shift(); }
  }

  const SHARED = new Set(["D", "net", "w0", "P0"]);
  const copy = o => { if (o === null || typeof o !== "object") return o; if (Array.isArray(o)) return o.map(copy);
    const n = Object.create(Object.getPrototypeOf(o)); for (const k in o) n[k] = SHARED.has(k) ? o[k] : copy(o[k]); return n; };
  const truth = s => [s[0], 100*s[2]/M.wsat(s[0]), s[3]];

  class Room {
    constructor(D, stage, month, params, rnd) {
      this.D = D; this.b = stage.slice(2, 7); this.hours = stage[7]; this.gas = stage[8]; this.month = month; this.p = params; this.rnd = rnd;
      const b = this.b, t = (b[0]+b[1])/2; this.bias = [this.g()*.3, this.g()*1.5, this.g()*30];
      this.st = [t, t, (b[2]+b[3])/200*M.wsat(t), Math.min(900, b[4]), 1]; this.min = 360; this.dt = 0; this.drh = 0;
      this.bus = new Bus(); this.driver = new Driver(); this.l = new M.Learner(D.prior); this.det = new M.Detector(D.faults);
      this.mem = null; this.broken = {}; this.mode = "AI"; this.cool = false; this.alarm = 0; this.state = {}; this.events = [];
      this.bands = [new Band(), new Band(), new Band()]; this.pending = []; this.k = 0; this.ok = 0; this.shieldActs = 0; this.shielding = false;
    }
    g() { return Math.sqrt(-2*Math.log(1-this.rnd()))*Math.cos(2*Math.PI*this.rnd()); }
    fork(rnd) { const e = this.events; this.events = []; const c = copy(this); this.events = e; c.rnd = rnd; return c; }
    log(who, text) { this.events.push({min: this.min, who, text}); if (this.events.length > 200) this.events.shift(); }
    step() {
      const b = this.b, h = this.min/60%24, light = +(h >= 7 && h < 7+this.hours), clock = M.clockOf(h, light), a = Math.exp(-5/1440), s = Math.sqrt(1-a*a);
      this.dt = a*this.dt+this.g()*2*s; this.drh = a*this.drh+this.g()*7*s;
      const y0 = truth(this.st).map((v, i) => M.clip(v+this.bias[i]+this.g()*[.05, .5, 10][i], [0, 5, 350][i], [45, 99, 5000][i]));
      // 1. RULE: read and check the sensors
      const frames = this.bus.frames(y0, this.broken.lamp ? 0 : 450*light, () => this.g()), rd = this.driver.read(frames);
      for (const n in rd.state) if (rd.state[n] !== (this.state[n] ?? "ok")) this.log("rule", `${DEVICES[n][0]}: ${rd.state[n] === "ok" ? "working again" : rd.state[n]}`);
      this.state = rd.state;
      const y = rd.climate && rd.co2 !== null ? [...rd.climate, rd.co2] : null, water = !this.broken.tank;
      const r = {min: this.min, frames, state: rd.state, val: rd.val, y, light, net: null, plan: null, path: null, width: null, over: [false, false, false]};
      let act;
      if (y) {
        // 2. AI: network proposes, live room model adjusts
        if (!this.mem) this.mem = new M.Memory(y);
        this.l.update(y); r.x = this.mem.observe(y, b, h, light); r.net = M.brain(this.D.net, r.x); r.plan = this.l.improve(y, b, r.net, clock);
        // 3. RULE: the shield has the last word
        const sh = M.shield(r.plan, y, b, water); act = sh.act; r.over = sh.over;
        r.path = this.l.path(y, act, clock, 6); this.l.commit(y, act, clock); this.mem.record(act); this.det.push(y, b, act, h);
        if (this.min/5%3 === 0 && this.l.seen >= 24) {
          const al = this.det.check(); if (al !== this.alarm) { this.alarm = al; this.log("ai", al ? `${this.D.faults.labels[al]}: ${(100*this.det.p[al]).toFixed(0)}% sure` : "Equipment looks healthy again"); }
        }
        if (this.mode === "RULE") this.log("rule", "Readings are good again. AI back in charge");
        this.mode = "AI";
      } else {
        act = fallback(rd.climate, b, this.cool); if (!water) act[1] = 0;
        if (this.mode === "AI") this.log("rule", "No trustworthy reading. Safe settings take over");
        this.mode = "RULE"; this.l.last = null;
      }
      this.cool = act[2] > 0; const sh = r.over.some(Boolean); this.shieldActs += sh;
      if (sh && !this.shielding) this.log("rule", `Safety shield changed the ${["fan", "mist", "cooler"][r.over.indexOf(true)]} command`);
      this.shielding = sh;
      // Score each forecast when its time comes
      while (this.pending.length && this.pending[0].k <= this.k) { const q = this.pending.shift(); if (y) for (const i of [0, 1, 2]) this.bands[i].score(Math.abs(y[i]-q.v[i]), q.w[i]); }
      r.width = this.bands.map(z => z.width());
      if (r.path) this.pending.push({k: this.k+6, v: r.path[5], w: r.width});
      // The room answers
      const real = act.map((v, i) => this.broken[["fan", "mist", "cool"][i]] || (i === 1 && !water) ? 0 : v), p = [...this.p]; if (this.broken.door) p[2] += 5;
      for (let k = 0; k < 5; k++) { const hh = (this.min+k)/60%24, o = M.outdoor(this.month, hh, this.dt+(this.broken.heat ? 7 : 0), this.drh);
        const z = M.physics(this.st, p, real, o, this.gas, +(hh >= 7 && hh < 7+this.hours && !this.broken.lamp)); this.st = z.st; r.kwh = (r.kwh || 0)+z.power/60000; r.out = o; }
      r.t = truth(this.st); r.act = act; r.real = real; r.mode = this.mode;
      r.in = r.t[0] >= b[0] && r.t[0] <= b[1] && r.t[1] >= b[2] && r.t[1] <= b[3] && r.t[2] <= b[4];
      this.ok += r.in; this.k++; this.min += 5; this.now = r; return r;
    }
  }
  // Every layer of the control network for one input, for drawing
  const trace = (layers, x) => { const out = [x]; layers.forEach(([W, b], i) => { x = W.map((r, j) => { let s = b[j]; for (let k = 0; k < x.length; k++) s += r[k]*x[k]; return i < layers.length-1 ? Math.tanh(s) : s; }); out.push(x); }); return out; };
  const prng = a => () => { a = a+0x6D2B79F5|0; let t = Math.imul(a^a>>>15, 1|a); t = t+Math.imul(t^t>>>7, 61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
  return {Room, Driver, Bus, Band, DEVICES, fallback, trace, prng, crc8, sht, scd, lux};
})();
if (typeof module !== "undefined") module.exports = Lab;
