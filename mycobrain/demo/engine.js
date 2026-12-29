// JavaScript port of the twin, network, learner, fault detector and shield.
// tests/test_parity.py checks it against the Python originals, number by number.
const Myco = (() => {
  const RHO = 1.2, CP = 1005, LV = 2.45e6, DT = 60;
  const TMIN = [9.4,12.3,16.8,22.3,25.2,26.8,26.4,26.3,25.5,21.8,15.4,10.7];
  const TMAX = [22.5,26.5,32.6,37,38,36.7,33,32.9,32.5,31.9,28.9,24.6];
  const RHAVG = [75,62,47,42,53,66,80,81,80,73,70,75];
  const clip = (x, a, b) => Math.min(b, Math.max(a, x));
  const wsat = t => { const p = 611.2*Math.exp(17.62*t/(243.12+t)); return .622*p/(101325-p); };

  function physics([ta,tm,w,c,film], [vol,ua,leak,mass,couple,fmax,mmax,qmax,gmax,ev], [fan,mist,cool], [to,wo,sun], gas, light) {
    const air = RHO*vol, ach = leak+fmax*fan, flow = air*ach/3600, rh = w/wsat(ta);
    const spray = mmax*mist/3600, direct = spray*clip(ev*3*(1.05-rh), 0, .9);
    const surf = Math.min(Math.max(0, ev*.27*RHO*Math.min(1, film/4)*(wsat(tm)-w)), film/DT);
    const bags = Math.max(0, .03*RHO*(wsat(tm)-w));
    const q = qmax*cool*clip(1-.012*(to-35), .7, 1.2);
    const lat = Math.min(.4*q, .25*RHO*LV*Math.max(0, w-wsat(ta-12))*cool);
    const gain = ua*(to+6*sun-ta)+flow*CP*(to-ta)+couple*(tm-ta)+Math.max(gas, 0)*gmax*5440+160*light+100*fan-(q-lat)-LV*(direct+surf);
    const ta2 = ta+DT*gain/(3*air*CP), tm2 = tm+DT*(couple*(ta-tm)-LV*bags)/mass;
    let w2 = w+DT*(flow*(wo-w)+direct+surf+bags-lat/LV)/air;
    let film2 = clip(film+DT*(spray-direct-surf), 0, 12);
    const cap = wsat(ta2), over = Math.max(0, w2-cap);
    w2 = Math.min(w2, cap); film2 = Math.min(12, film2+over*air);
    const src = (gas >= 0 ? gas : light > 0 ? gas : -.3*gas)*gmax;
    const c2 = Math.max(150, c+DT*(src/vol*1e6-ach*(c-420))/3600);
    return {st: [ta2,tm2,w2,c2,film2], power: q/3.2+150*fan+200*mist+160*light, water: spray*DT};
  }
  function outdoor(m, h, dt, drh) {
    const mid = (TMIN[m]+TMAX[m])/2, amp = (TMAX[m]-TMIN[m])/2;
    const t = mid+amp*Math.sin(2*Math.PI*(h-9)/24)+dt;
    const w = Math.min(clip((RHAVG[m]+drh)/100, .1, .98)*wsat(mid+dt), .98*wsat(t));
    return [t, w, Math.max(0, Math.sin(Math.PI*(h-6)/12))];
  }
  function forward(layers, x) {
    layers.forEach(([W,b], i) => {
      x = W.map((r, j) => { let s = b[j]; for (let k = 0; k < x.length; k++) s += r[k]*x[k]; return i < layers.length-1 ? Math.tanh(s) : s; });
    });
    return x;
  }
  class Memory {
    constructor(y) { this.fast = [...y]; this.slow = [...y]; this.act = [0,0,0]; this.prev = [0,0,0]; }
    observe(y, b, hour, light) {
      const [t,h,c] = y, tm = (b[0]+b[1])/2, th = (b[1]-b[0])/2, hm = (b[2]+b[3])/2, hh = (b[3]-b[2])/2;
      const f = y.map((v, i) => v-this.fast[i]), s = y.map((v, i) => v-this.slow[i]);
      const x = [(t-tm)/th,(h-hm)/hh,(c-b[4])/500,c/1000-1,f[0]/.5,f[1]/3,f[2]/100,s[0]/3,s[1]/10,s[2]/400,
        (tm-22)/8,(hm-80)/15,th/3-1,hh/5-1,b[4]/1000-1,(t-22)/10,Math.sin(Math.PI*hour/12),Math.cos(Math.PI*hour/12),light,...this.prev,...this.act];
      this.fast = this.fast.map((v, i) => v+.3*f[i]); this.slow = this.slow.map((v, i) => v+.03*s[i]);
      return x.map(v => clip(v, -4, 4));
    }
    record(a) { this.prev = [...a]; this.act = this.act.map((v, i) => v+.1*(a[i]-v)); }
  }
  const brain = (layers, x) => forward(layers, x).map(v => clip((v+1)/2, 0, 1));

  function shield(a, y, b, water = true) {
    let [fan,mist,cool] = a.map(v => clip(Number.isFinite(v) ? v : 0, 0, 1));
    const before = [fan,mist,cool];
    if (y[2] > Math.max(2500, b[4]+500)) fan = Math.max(fan, .6);
    if (y[1] >= Math.min(97, b[3]+3) || !water) mist = 0;
    if (y[0] < b[0]-.5) cool = 0;
    if (mist < .02) mist = 0;
    if (cool < .05) cool = 0;
    const act = [fan,mist,cool];
    return {act, over: act.map((v, i) => Math.abs(v-before[i]) > .05)};
  }

  class Rules {
    constructor(k) { this.k = k; this.s = [false,false,false]; }
    act(y, b) {
      const k = this.k, tw = b[1]-b[0], hw = b[3]-b[2], [t,h,c] = y;
      const on = b[4]+k.c_on, off = on-k.c_off, lo = b[2]+k.h_on*hw, hi = b[1]-k.t_on*tw;
      const fan = c > on || (this.s[0] && c > off), mist = h < lo || (this.s[1] && h < lo+k.h_off*hw), cool = t > hi || (this.s[2] && t > hi-k.t_off*tw);
      this.s = [fan,mist,cool];
      return [k.fan*fan, k.mist*(mist && !(k.lock > .5 && (fan || cool))), k.cool*cool];
    }
  }
  class Timer {
    constructor(k) { this.k = k; this.on = false; }
    act(y, b) { const k = this.k; this.on = y[0] > b[1] || (this.on && y[0] > b[1]-k.off*(b[1]-b[0])); return [k.fan, k.mist, k.cool*this.on]; }
  }

  // Live self-learning. See learner.py for the explanation.
  const SC = [1,4,150], FORGET = .998, H = 3, STEP = .15;
  const phi = (y, a, a2, clock) => {
    const t = (y[0]-22)/10, h = (y[1]-80)/20, c = (y[2]-900)/1000, [f,m,q] = a;
    return [1,t,h,c,f,m,q,f*t,f*h,f*c,m*h,a2[1],a2[2],clock[0],clock[1],clock[2]];
  };
  const dot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i]*b[i]; return s; };
  class Learner {
    constructor(prior, warm = 72) {
      this.w0 = prior.w; this.w = prior.w.map(r => [...r]); this.P0 = prior.p; this.P = prior.p.map(r => [...r]);
      this.err = [1,1,1]; this.refs = [[1,1,1],[1,1,1]]; this.a2 = [0,0,0]; this.last = null; this.seen = 0; this.warm = warm;
      this.trust = false;
    }
    update(y) {
      if (!this.last) return;
      const {x, y0} = this.last, d = y.map((v, i) => (v-y0[i])/SC[i]), e = d.map((v, i) => v-dot(this.w[i], x));
      for (let i = 0; i < 3; i++) {
        this.err[i] += .02*(Math.abs(e[i])-this.err[i]);
        this.refs[0][i] += .02*(Math.abs(d[i]-dot(this.w0[i], x))-this.refs[0][i]);
        this.refs[1][i] += .02*(Math.abs(d[i])-this.refs[1][i]);
      }
      this.seen++;
      const Px = this.P.map(r => dot(r, x)), den = 1+dot(Px, x), k = Px.map(v => v/den);
      this.w = this.w.map((r, i) => r.map((v, j) => v+clip(e[i], -2, 2)*k[j]));
      const Q = this.P.map((r, i) => r.map((v, j) => { const q = v-k[i]*Px[j]; return q+(1-FORGET)*(this.P0[i][j]-q); }));
      this.P = Q.map((r, i) => r.map((v, j) => (v+Q[j][i])/2));
    }
    path(y, a, clock, n = H, w = this.w) {
      let z = y, a2 = this.a2; const out = [];
      for (let i = 0; i < n; i++) {
        const x = phi(z, a, a2, clock);
        z = [clip(z[0]+dot(w[0], x)*SC[0], 0, 45), clip(z[1]+dot(w[1], x)*SC[1], 5, 100), clip(z[2]+dot(w[2], x)*SC[2], 350, 6000)];
        a2 = a; out.push(z);
      }
      return out;
    }
    improve(y, b, act, clock) {
      let best = act, low = Infinity;
      const th = (b[1]-b[0])/2, hh = (b[3]-b[2])/2, tm = (b[0]+b[1])/2, hm = (b[2]+b[3])/2;
      for (const i of [-1,0,1]) for (const j of [-1,0,1]) for (const k of [-1,0,1]) {
        const a = [clip(act[0]+STEP*i, 0, 1), clip(act[1]+STEP*j, 0, 1), clip(act[2]+STEP*k, 0, 1)];
        let cost = 0;
        for (const [t,h,c] of this.path(y, a, clock))
          cost += Math.max(0, Math.abs(t-tm)/th-.7)**2+Math.max(0, Math.abs(h-hm)/hh-.7)**2+Math.max(0, (c-b[4]+100)/300)**2;
        cost = cost/H+.01*(Math.abs(a[0]-act[0])+Math.abs(a[1]-act[1])+Math.abs(a[2]-act[2]))+.02*a[2]+.005*(a[0]+a[1]);
        if (cost < low) { low = cost; best = a; }
      }
      this.trust = this.err.every((v, i) => v < Math.min(this.refs[0][i], this.refs[1][i]));
      return this.trust && this.seen >= this.warm ? best : act;
    }
    commit(y, act, clock) { this.last = {x: phi(y, act, this.a2, clock), y0: [...y]}; this.a2 = [...act]; }
  }
  const clockOf = (hour, light) => [Math.sin(Math.PI*hour/12), Math.cos(Math.PI*hour/12), light];

  class Detector {
    constructor(net) { this.net = net; this.buf = Array.from({length: 24}, () => Array(9).fill(0)); this.run = [0,0]; this.p = [1,0,0,0]; }
    push(y, b, a, hour) {
      this.buf.push([(y[0]-22)/10,(y[1]-80)/20,(y[2]-900)/1000,...a,Math.sin(Math.PI*hour/12),Math.cos(Math.PI*hour/12),(y[0]-(b[0]+b[1])/2)/3]);
      this.buf.shift();
    }
    features() {
      const B = this.buf, col = i => B.map(r => r[i]), mean = v => v.reduce((a, b) => a+b, 0)/v.length, Y = [0,1,2].map(col), A = [3,4,5].map(col);
      const d = Y.map(v => v.slice(1).map((z, i) => z-v[i])), am = A.map(v => v.slice(0, 23)), n = [0,1,2];
      const prod = (i, j, m) => { let s = 0; for (let k = 0; k < 23; k++) s += d[i][k]*(am[j][k]-m); return s; };
      return [...Y.map(v => v[23]),...Y.map(mean),...Y.map(v => v[23]-v[0]),...A.map(mean),...A.map(v => mean(v.slice(18))),
        ...n.flatMap(i => n.map(j => prod(i, j, mean(am[j]))/23*50)),
        ...n.flatMap(i => n.map(j => prod(i, j, 0)/(am[j].reduce((a, b) => a+b, 0)+.2)*10)),
        ...B[23].slice(6)].map(v => clip(v, -5, 5));
    }
    // Called every 15 minutes; four confident answers in a row raise an alarm.
    check() {
      const z = forward(this.net.layers, this.features()), m = Math.max(...z), e = z.map(v => Math.exp(v-m)), s = e.reduce((a, b) => a+b, 0);
      this.p = e.map(v => v/s);
      const top = this.p.indexOf(Math.max(...this.p)), c = this.p[top] > .9 ? top : 0;
      this.run = this.run[0] === c ? [c, this.run[1]+1] : [c, 1];
      return this.run[1] >= 4 ? c : 0;
    }
  }
  return {physics, outdoor, wsat, forward, Memory, brain, shield, Rules, Timer, Learner, Detector, clockOf, clip, phi};
})();
if (typeof module !== "undefined") module.exports = Myco;
