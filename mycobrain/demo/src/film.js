// Deterministic film: frame(i) draws exactly frame i, so it can be rendered in pieces.
// Every curve and every neuron comes from results/trace.json and weights/controller.json.
import {createRoom, THREE} from "./scene.js";
import {createFX} from "./fx.js";
const V = (...a) => new THREE.Vector3(...a), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = x => { x = clamp(x); return x*x*x*(x*(x*6-15)+10); }, soft = x => { x = clamp(x); return x*x*(3-2*x); }, mix = (a, b, u) => a+(b-a)*u, ramp = (t, a, b) => ease((t-a)/(b-a));
const INK = "#f7fbf6", MUTE = "#b4cfc6", GREEN = "#5df0c0", CYAN = "#5fcfff", ORANGE = "#ffad5c", RED = "#ff6a4d";
const W = 1920, H = 1080; let R, F, C, g, D, B0, b0;
export const LENGTH = 92;

// [start, end, [camera points], [look points], fov]
const SHOT = [
  [0, 8, [[15.5, 9, 6], [14, 6.6, 12], [10, 4.9, 11.2]], [[-2.6, .8, 2.6], [-2.6, 1, 2.6], [-1.6, 1.1, 1.6]], 36],
  [8, 15, [[10, 4.9, 11.2], [6, 4.2, 10.6], [1.4, 3.6, 9.6]], [[-1.6, 1.1, 1.6], [-.8, 1.25, .5], [-.1, 1.35, 0]], 36],
  [15, 25, [[4.6, 2.5, 2.4], [4.4, 1.95, .1], [2.9, 1.78, -.02]], [[.6, 1.45, -.4], [.4, 1.5, -.42], [-.4, 1.52, -.42]], 42],
  [25, 28.4, [[-1.2, 1.95, 2.9], [-2.6, 1.7, 1.75], [-3.95, 1.54, 1.36]], [[-4.4, 1.42, 1.0], [-4.4, 1.5, 1.3], [-4.4, 1.525, 1.35]], 38],
  [28.4, 37, [[-8.6, 40.6, 4.2], [-4.4, 42.1, 9.4], [2.6, 41.6, 11.2]], [[-3.2, 39.9, 0], [-.4, 39.75, 0], [.35, 39.7, 0]], 44],
  [37, 47, [[5.9, 3.1, 4.9], [4.2, 2.6, 5.4], [1.6, 2.35, 5.3]], [[-.3, 1.6, -.6], [.1, 1.65, -.7], [.5, 1.65, -.8]], 42],
  [47, 61, [[-.95, 1.62, 1.9], [-.1, 1.5, 1.72], [.72, 1.52, 1.95]], [[-.3, 1.29, .72], [-.26, 1.29, .72], [-.26, 1.27, .72]], 40],
  [61, 69, [[5.0, 2.9, 2.1], [4.3, 2.75, 1.3], [3.8, 2.7, .9]], [[2.2, 2.05, -2.4], [2.3, 2.15, -2.4], [2.4, 2.2, -2.4]], 42],
  [69, 78, [[7.4, 3.6, 6.4], [6.4, 3.3, 7.4], [5.2, 3.1, 8.0]], [[2.6, 1.7, 0], [2.8, 1.7, 0], [3.0, 1.7, 0]], 40],
  [78, 80.7, [[1.5, 1.95, 2.9], [1.25, 1.82, 2.5], [1.0, 1.75, 2.15]], [[.35, 1.25, .6], [.35, 1.25, .6], [.35, 1.25, .6]], 40],
  [80.7, 83.4, [[-.6, 2.0, 2.75], [-.3, 1.86, 2.45], [0, 1.8, 2.2]], [[.35, 1.2, .6], [.35, 1.22, .6], [.35, 1.22, .6]], 40],
  [83.4, 86.2, [[1.6, 1.8, 2.3], [1.2, 1.66, 2.0], [.85, 1.56, 1.75]], [[.3, 1.24, .6], [.3, 1.25, .6], [.3, 1.26, .6]], 40],
  [86.2, 92, [[7, 3.4, 9], [17, 15, 27], [22, 27, 45]], [[0, 1, 0], [0, 0, -4], [0, -2, -8]], 46],
];
const CHAPTERS = [["Room", 0], ["Sense", 15], ["Decide", 25], ["Act", 37], ["Grow", 47], ["Protect", 61], ["Proof", 69], ["Expand", 78]];
const CROPS = [["microgreens", "Microgreens", "Next: a fast crop for city kitchens"], ["lettuce", "Lettuce", "Then: leafy greens grown near the city"], ["saffron", "Saffron", "Later: a high-value flower for cool rooms"]];

// Drawing kit --------------------------------------------------------
const font = (w, s) => g.font = `${w} ${s}px Inter, sans-serif`;
function text(s, x, y, size = 30, w = 500, c = INK, align = "left") { font(w, size); g.fillStyle = c; g.textAlign = align; g.fillText(s, x, y); const m = g.measureText(s).width; g.textAlign = "left"; return m; }
const grad = (x0, y0, x1, y1, ...s) => { const q = g.createLinearGradient(x0, y0, x1, y1); s.forEach((c, i) => q.addColorStop(i/(s.length-1), c)); return q; };
const title = (s, x, y, size, w = 760) => { font(w, size); const m = g.measureText(s).width; return text(s, x, y, size, w, grad(x, y-size, x+m, y, "#ffffff", "#c9ffee", GREEN)); };
const fade = (t, a, b, f = .5) => soft(Math.min((t-a)/f, (b-t)/f));
const rr = (x, y, w, h, r = 22) => { g.beginPath(); g.roundRect(x, y, w, h, r); };
function glass(x, y, w, h, hot) {                 // frosted glass over the live picture
  g.save(); rr(x, y, w, h); g.shadowColor = "rgba(0,8,6,.55)"; g.shadowBlur = 44; g.shadowOffsetY = 14; g.fillStyle = "#06130f"; g.fill(); g.shadowColor = "transparent"; g.clip(); g.drawImage(B0, 0, 0, W, H);
  g.fillStyle = grad(x, y, x+w, y+h, "rgba(18,62,54,.70)", "rgba(5,20,17,.84)"); g.fillRect(x, y, w, h); g.fillStyle = grad(x, y, x+w*.7, y+h*.9, "rgba(140,255,220,.13)", "rgba(140,255,220,0)"); g.fillRect(x, y, w, h); g.restore();
  g.lineWidth = 1.6; g.strokeStyle = hot ? grad(x, y, x+w, y+h, RED, "rgba(255,120,80,.12)", ORANGE) : grad(x, y, x+w, y+h, "rgba(130,255,220,.75)", "rgba(130,255,220,.08)", "rgba(255,180,100,.55)"); rr(x, y, w, h); g.stroke();
}
function label(p, a, name, sub, dx, dy, c = GREEN) {
  if (a <= 0) return; const [u, v, ok] = R.project(p); if (!ok) return; const x = u*W, y = v*H, k = ease(a); g.save(); g.globalAlpha *= clamp(a*1.4); font(650, 27); let w = g.measureText(name).width; font(420, 21); w = Math.max(w, sub ? g.measureText(sub).width : 0)+44;
  const h = sub ? 84 : 54, X = x+dx, Y = y+dy, bx = clamp(dx >= 0 ? X : X-w, 30, W-w-30), by = Y-h/2, ex = dx >= 0 ? bx : bx+w;
  g.strokeStyle = c; g.lineWidth = 2; g.beginPath(); g.moveTo(x, y); g.lineTo(mix(x, x+(ex-x)*.55, clamp(k*2)), mix(y, Y, clamp(k*2))); if (k > .5) g.lineTo(mix(x+(ex-x)*.55, ex, k*2-1), Y); g.stroke();
  for (const [r, o] of [[22, .16], [13, .35], [6, 1]]) { g.fillStyle = c; g.globalAlpha = clamp(a*1.4)*o; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }
  g.globalAlpha = clamp((a-.45)*2.4); if (g.globalAlpha > 0) { glass(bx, by, w, h); text(name, bx+22, by+36, 27, 650); if (sub) text(sub, bx+22, by+66, 21, 420, MUTE); } g.restore();
}
function heading(t, a, b, name, body) {
  const f = fade(t, a+.15, b, .55); if (f <= 0) return; g.save(); g.globalAlpha = f; g.fillStyle = grad(0, H-380, 0, H, "rgba(2,12,10,0)", "rgba(2,12,10,.62)", "rgba(2,12,10,.93)"); g.fillRect(0, H-380, W, 380);
  const o = (1-ease((t-a-.1)/.9))*26; title(name, 92, H-148+o, 74); text(body, 95, H-94+o*.6, 30, 430, "#dcebe5"); g.restore();
}
function chapters(t) {
  const a = fade(t, 8, 86.4, .6); if (a <= 0) return; g.save(); g.globalAlpha = a; const x0 = 95, x1 = W-95, y = H-34, n = CHAPTERS.length, w = (x1-x0)/n;
  CHAPTERS.forEach(([s, b], i) => { const e = CHAPTERS[i+1]?.[1] ?? 86.2, k = clamp((t-b)/(e-b)), X = x0+i*w, L = w-14, on = t >= b && t < e; g.fillStyle = "rgba(190,255,235,.2)"; rr(X, y, L, 5, 3); g.fill(); if (k > 0) { g.fillStyle = grad(x0, 0, x1, 0, GREEN, CYAN, ORANGE); rr(X, y, Math.max(5, L*k), 5, 3); g.fill(); } text(s, X, y-12, 19, on ? 700 : 450, on ? INK : "rgba(200,225,216,.62)"); }); g.restore();
}
// Line chart with a shaded target band. rows: arrays of numbers, k: 0..1 how much is drawn.
function chart(x, y, w, h, lo, hi, band, rows, k, o = {}) {
  const X = i => x+w*i/(rows[0].v.length-1), Y = v => y+h-h*clamp((v-lo)/(hi-lo)); g.save();
  if (band) { const [a, b] = [Y(Math.min(hi, band[1])), Y(Math.max(lo, band[0]))]; g.fillStyle = grad(x, 0, x+w, 0, "rgba(93,240,192,.20)", "rgba(95,207,255,.13)"); g.fillRect(x, a, w, b-a); g.strokeStyle = "rgba(120,255,215,.5)"; g.setLineDash([5, 6]); g.lineWidth = 1.2; g.beginPath(); for (const q of [a, b]) if (q > y+1 && q < y+h-1) { g.moveTo(x, q); g.lineTo(x+w, q); } g.stroke(); g.setLineDash([]); }
  g.strokeStyle = "rgba(200,255,238,.13)"; g.lineWidth = 1; g.beginPath(); g.moveTo(x, y+h); g.lineTo(x+w, y+h); g.stroke();
  for (const r of rows) { const n = Math.max(2, Math.floor(1+(r.v.length-1)*k)), p = new Path2D(); for (let i = 0; i < n; i++) i ? p.lineTo(X(i), Y(r.v[i])) : p.moveTo(X(0), Y(r.v[0])); const e = [X(n-1), Y(r.v[n-1])];
    if (r.fill) { const q = new Path2D(p); q.lineTo(e[0], y+h); q.lineTo(x, y+h); q.closePath(); g.fillStyle = grad(0, y, 0, y+h, r.fill, "rgba(20,90,80,0)"); g.fill(q); }
    g.lineJoin = "round"; g.strokeStyle = r.c; g.globalAlpha = .28; g.lineWidth = (r.lw ?? 3)+6; if (!r.thin) g.stroke(p); g.globalAlpha = r.a ?? 1; g.lineWidth = r.lw ?? 3; g.stroke(p); g.globalAlpha = 1; if (!r.thin && k < 1) { g.fillStyle = "#fff"; g.beginPath(); g.arc(...e, 5.5, 0, 7); g.fill(); } }
  g.restore(); return {X, Y};
}
function bar(x, y, w, h, v, a, b, track = "rgba(190,255,235,.12)") { g.fillStyle = track; rr(x, y, w, h, h/2); g.fill(); if (v > .004) { g.fillStyle = grad(x, 0, x+w, 0, a, b); rr(x, y, Math.max(h, w*v), h, h/2); g.fill(); } }
function gauge(x, y, r, v, band, s, unit, name, c0, c1) { const A = q => Math.PI*(.8+1.4*clamp(q)); g.lineCap = "round"; g.lineWidth = 13; g.strokeStyle = "rgba(190,255,235,.13)"; g.beginPath(); g.arc(x, y, r, A(0), A(1)); g.stroke(); g.lineCap = "butt"; g.lineWidth = 5; g.strokeStyle = "rgba(255,255,255,.75)"; g.beginPath(); g.arc(x, y, r+15, A(band[0]), A(band[1])); g.stroke(); g.lineCap = "round"; g.lineWidth = 13; g.strokeStyle = grad(x-r, y+r, x+r, y-r, c0, c1); g.beginPath(); g.arc(x, y, r, A(0), A(v)); g.stroke(); text(s, x, y+12, 44, 740, INK, "center"); text(unit, x, y+44, 21, 450, MUTE, "center"); text(name, x, y+r+34, 23, 600, INK, "center"); }
const hhmm = h => `${String(Math.floor(h)%24).padStart(2, "0")}:${String(Math.floor(h%1*60/5)*5).padStart(2, "0")}`;
const fmt = n => Math.round(n).toLocaleString("en-IN");

export async function init(data, scale = 1) {
  D = data; const c3 = document.createElement("canvas"); C = document.createElement("canvas"); C.width = W; C.height = H; document.body.append(C); g = C.getContext("2d"); g.imageSmoothingQuality = "high"; B0 = document.createElement("canvas"); B0.width = 96; B0.height = 54; b0 = B0.getContext("2d");
  R = createRoom(c3, {record: true}); const w = Math.round(W*scale), h = Math.round(H*scale); R.size(w, h); F = createFX(R, D.net, w, h); await document.fonts.ready;
}
const path = (p, u) => new THREE.QuadraticBezierCurve3(V(...p[0]), V(...p[1]).multiplyScalar(2).sub(V(...p[0]).add(V(...p[2])).multiplyScalar(.5)), V(...p[2])).getPoint(u);

export function frame(i, fps = 24, clean = false) {
  const t = i/fps, s = R.state, sh = SHOT.find(q => t < q[1]) || SHOT.at(-1), P = R.parts, u = mix((t-sh[0])/(sh[1]-sh[0]), ease((t-sh[0])/(sh[1]-sh[0])), .55), band = D.trace.band;
  R.camera.position.copy(path(sh[2], u)).add(V(Math.sin(t*.7)*.012, Math.sin(t*.93)*.01, 0)); R.camera.lookAt(path(sh[3], u)); R.camera.fov = sh[4]; R.camera.updateProjectionMatrix();
  Object.assign(s, {crop: "oyster", spawn: 1, grow: 1, act: [.25, 0, .2], light: 1, signal: 0, water: .9});
  const day = D.trace.day.brain, at = q => day[clamp(Math.floor(q), 0, day.length-1)];
  let cold = 0, warm = 0, field = 0, ping = 0, alarm = 0, net = null, bloom = .5, thr = 1.55, myc = 0, farm = 0, build = 99, leak = .1;
  if (t < 8) { build = mix(-4.9, 5, ramp(t, 1.6, 7.6)); s.act = [.2, 0, 0]; bloom = .55; thr = mix(.6, 1.55, ramp(t, 4, 7.6)); leak = .16; }
  if (t >= 15 && t < 25) { s.signal = 1; field = fade(t, 16, 24.4, 1.2); ping = fade(t, 15.4, 24.8); s.light = .55; }
  if (t >= 25 && t < 28.4) { s.signal = 1; s.act = [.35, .3, .45]; }
  const nh = clamp((t-28.4)/8.6), ns = at(nh*287); if (t >= 28.4 && t < 37) { net = ns; bloom = .6; thr = .42; }
  const q = t-37; if (t >= 37 && t < 47) { s.signal = .6; const c = fade(q, .3, 4, .6), f = fade(q, 3.2, 7.2, .6), v = fade(q, 6.4, 9.9, .6); s.act = [.08+.92*v, c, .1+.9*f]; cold = f; warm = v; bloom = .5; }
  let dd = 0, st = 0; if (t >= 47 && t < 61) { dd = clamp((t-47.8)/12)*26; st = dd < 16 ? 0 : dd < 20 ? 1 : 2; s.spawn = clamp(dd/15); s.grow = dd < 16 ? 0 : dd < 20 ? (dd-16)/4*.34 : .34+(dd-20)/6*.66; s.light = dd < 16 ? .1 : mix(.1, .42, clamp((dd-16)/1.2)); s.act = [st ? .4 : .05, st === 1 ? .35 : st ? .15 : 0, .1]; myc = clamp(dd/15); }
  if (t >= 61 && t < 69) { alarm = t < 63 ? 0 : fade(t, 63, 68.6, .5)*(.72+.28*Math.sin(t*6)); s.act = [t < 63 ? .8 : 0, 0, .2]; warm = t < 63 ? .8 : .8*(1-ramp(t, 63, 63.9)); s.light = t < 63 ? 1 : .45; }
  if (t >= 69 && t < 78) { s.act = [.4, .25, .3]; warm = .28; cold = .2; }
  let ci = -1; if (t >= 78 && t < 86.2) { ci = t < 80.7 ? 0 : t < 83.4 ? 1 : 2; s.crop = CROPS[ci][0]; s.grow = .12+.88*ease((t-[78, 80.7, 83.4][ci])/2); s.act = [.2, 0, .25]; s.light = .55; }
  if (t >= 86.2) { farm = ramp(t, 86.5, 88.6); bloom = .6; thr = mix(1.55, .5, farm); warm = .2; s.signal = .5; }
  const spin = t < 63 ? -t*12 : t < 69 ? -63*12-6*(1-Math.exp(-(t-63)*2)) : -t*12; s.time = t; s.fanAngle = spin;
  F.build(build); F.flow(t, cold, warm); F.field(t, field); F.ping(t, ping); F.alarm(alarm); F.network(t, net); F.stage(!!net); F.mycelium(myc, t >= 47 && t < 61 ? .8 : 0); F.farm(t, farm); F.dust(t); F.bloom.strength = bloom; F.bloom.threshold = thr; const off = t < 8 ? 215*(1-ramp(t, 6.4, 8)) : 0; if (off > 1) R.camera.setViewOffset(W, H, -off, 0, W, H); else R.camera.clearViewOffset(); F.grade.leak.value = net ? .22 : leak;
  if (t >= 86.2) R.ground.visible = false; R.sky.position.copy(R.camera.position).add(V(0, -2, 0)); if (i%12 === 0 || !frame.on) { frame.on = 1; const z = at((t*9)%288); R.drawScreen({t: z.y[0], h: z.y[1], c: z.y[2], act: z.act}); }
  R.render(0); g.globalAlpha = 1; g.drawImage(R.renderer.domElement, 0, 0, W, H); if (clean) return C; b0.filter = "blur(1.4px)"; b0.drawImage(R.renderer.domElement, 0, 0, 96, 54);

  // Title and room -----------------------------------------------------
  if (t < 7.6) { const f = fade(t, .5, 7.4, .9); g.save(); g.globalAlpha = f; g.fillStyle = grad(0, 0, 1300, 0, "rgba(2,12,10,.86)", "rgba(2,12,10,.45)", "rgba(2,12,10,0)"); g.fillRect(0, 0, 1300, H); title("MycoTech", 92, 500, 158, 800); text("The grow room that looks after itself", 100, 574, 44, 520, "#e6f6ef"); const k = ramp(t, 1.2, 3); g.fillStyle = grad(100, 0, 700, 0, GREEN, CYAN, ORANGE); rr(100, 612, 600*k+1, 5, 3); g.fill(); text("3D concept animation. Charts and results come from our simulator.", 100, 664, 26, 420, MUTE); g.restore(); }
  heading(t, 8, 15, "One room, fully instrumented", "500 sq ft, ten racks of substrate bags, with ordinary fans, misters and a cooler");
  { const a = k => Math.min(clamp((t-8.8-k*.32)/.7), clamp((14.6-t)/.4)); label(P.brain, a(0), "MycoBrain controller", "Decides every five minutes", -10, -210); label(P.cooler, a(1), "Cooler", "Removes heat and moisture", 60, -170); label(P.climate, a(2), "Climate probe", "Temperature and humidity", 110, -165); label(P.co2, a(3), "CO₂ sensor", "Reads crop breathing", 330, 170, CYAN); label(P.fans, a(4), "Two exhaust fans", "Fresh air in, CO₂ out", 50, -130, ORANGE); label(P.tank, a(5), "Water tank and pump", "Level switch, no dry running", 60, 110, CYAN); }
  // Sense --------------------------------------------------------------
  heading(t, 15, 25, "Sense", "Three probes at crop height read the air. The colour map is an illustration of how air varies in a room");
  if (t > 15.6 && t < 25) { const a = fade(t, 16, 24.7), z = at(120+(t-16)*14); g.save(); g.globalAlpha = a; glass(1080, 70, 770, 312); text("Live reading, simulated April day", 1118, 122, 25, 620); text(hhmm(z.hour), 1812, 122, 27, 700, GREEN, "right"); gauge(1210, 244, 72, (z.y[0]-14)/18, [(band[0]-14)/18, (band[1]-14)/18], z.y[0].toFixed(1), "°C", "Temperature", CYAN, ORANGE); gauge(1465, 244, 72, (z.y[1]-60)/40, [(band[2]-60)/40, (band[3]-60)/40], z.y[1].toFixed(0), "% RH", "Humidity", "#2c8cff", GREEN); gauge(1720, 244, 72, (z.y[2]-400)/1200, [0, (band[4]-400)/1200], fmt(z.y[2]), "ppm", "CO₂", GREEN, ORANGE); g.restore();
    const l = k => Math.min(clamp((t-15.8-k*.5)/.7), clamp((24.4-t)/.4)); label(P.climate, l(0), "SHT4x probe", "Temperature and humidity", -110, 150); label(P.co2, l(1), "SCD41 sensor", "Measures CO₂ directly", -60, 230, CYAN); }
  // Decide --------------------------------------------------------------
  heading(t, 25, 37, "Decide", t < 28.6 ? "The AI runs on a small computer in the room, with no internet needed" : `The real network: ${fmt(D.params)} learned weights, shown with its real activity over one simulated day`);
  if (net) { const a = fade(t, 29, 36.7); g.save(); g.globalAlpha = a; glass(70, 70, 430, 330); text("What it sees", 104, 122, 26, 650); text(hhmm(ns.hour), 466, 122, 27, 700, GREEN, "right"); [["Temperature", ns.y[0].toFixed(1)+" °C", (ns.y[0]-14)/18, CYAN, ORANGE], ["Humidity", ns.y[1].toFixed(0)+"%", (ns.y[1]-60)/40, "#2c8cff", GREEN], ["CO₂", fmt(ns.y[2])+" ppm", (ns.y[2]-400)/1200, GREEN, ORANGE]].forEach(([n, v, k, c, d], j) => { const y = 178+j*72; text(n, 104, y, 23, 450, MUTE); text(v, 466, y, 25, 680, INK, "right"); bar(104, y+15, 362, 10, clamp(k), c, d); });
    glass(1420, 70, 430, 330); text("What it commands", 1454, 122, 26, 650); [["Fans", ns.act[0], "#3f8dff", CYAN], ["Mist", ns.act[1], "#14b88a", GREEN], ["Cooler", ns.act[2], "#ff7a3c", "#ffd08a"]].forEach(([n, v, c, d], j) => { const y = 178+j*72; text(n, 1454, y, 23, 450, MUTE); text(Math.round(v*100)+"%", 1816, y, 25, 680, INK, "right"); bar(1454, y+15, 362, 10, v, c, d); }); g.restore();
    const n = (j, i, s1, s2, dx, dy, c, d) => label(F.netPos(j, i), Math.min(clamp((t-30-d)/.6), clamp((36.4-t)/.4)), s1, s2, dx, dy, c); if (t > 30) { n(0, 22, "25 inputs", "Air, trends, recipe, clock", -70, 66, CYAN, 0); n(1, 60, "64 neurons", "Find patterns", 40, 66, GREEN, .5); n(2, 60, "64 neurons", "Weigh trade-offs", 60, 60, GREEN, 1); n(3, 2, "3 commands", "Fans, mist, cooler", 60, 120, ORANGE, 1.5); } }
  // Act --------------------------------------------------------------
  heading(t, 37, 47, "Act", "Each machine disturbs the other two readings, so the AI must plan all three together");
  if (t > 37 && t < 47) { const l = (a, b) => Math.min(clamp((q-a)/.6), clamp((b-q)/.4)); label(P.mist, l(.6, 3.8), "Mist", "Humidity up, slightly cooler", -80, -130, CYAN); label(P.cooler, l(3.6, 7), "Cooler", "Temperature down, but dries the air", 130, -60); label(P.fans, l(6.8, 9.7), "Fans", "CO₂ out, but moisture leaves too", -190, -120, ORANGE);
    const a = fade(t, 37.6, 46.7); g.save(); g.globalAlpha = a; glass(1300, 560, 550, 250); text("Effect on the room", 1334, 608, 25, 650); const E = [["Mist", [-.3, 1, 0]], ["Cooler", [-1, -.6, 0]], ["Fans", [-.2, -.6, -1]]]; ["Temp", "Humidity", "CO₂"].forEach((n, j) => text(n, 1520+j*120, 648, 20, 450, MUTE, "center")); E.forEach(([n, v], r) => { const on = clamp(s.act[[1, 2, 0][r]]), y = 692+r*46; g.globalAlpha = a*(.4+.6*on); text(n, 1334, y, 24, 650); v.forEach((e, j) => { const x = 1520+j*120; if (!e) { text("–", x, y, 24, 500, MUTE, "center"); return; } g.fillStyle = e > 0 ? GREEN : CYAN; const h = 9+13*Math.abs(e), d = e > 0 ? -1 : 1; g.beginPath(); g.moveTo(x, y-8+d*h); g.lineTo(x-13, y-8-d*3); g.lineTo(x-5, y-8-d*3); g.lineTo(x-5, y-8-d*h*.7); g.lineTo(x+5, y-8-d*h*.7); g.lineTo(x+5, y-8-d*3); g.lineTo(x+13, y-8-d*3); g.fill(); }); }); g.restore(); }
  // Grow --------------------------------------------------------------
  heading(t, 47, 61, ["Spawn run", "Pinning", "Fruiting"][st], ["Mycelium threads spread through the straw in the dark", "Light on, humidity up, CO₂ down: tiny pins appear", "Caps open and the first flush is ready to pick"][st]);
  if (t > 47.4 && t < 61) { const a = fade(t, 47.6, 60.7), S = D.stages, X = 1296, wd = 520; g.save(); g.globalAlpha = a; glass(1260, 70, 590, 500); title("Day "+Math.floor(dd), X, 148, 66); text("Oyster recipe", 1816, 142, 24, 500, MUTE, "right"); const x = d => X+wd*d/26;
    [["Temperature, °C", 2, 14, 32, "#38b6ff", "#ff9a55"], ["Humidity, %", 4, 60, 100, "#2c8cff", GREEN], ["CO₂ limit, ppm", 6, 0, 5000, GREEN, ORANGE]].forEach(([n, k, lo, hi, c, d], j) => { const y = 190+j*118, h = 72; const nw = text(n, X, y+4, 20, 500, MUTE); const B = S[st]; text(j < 2 ? `${B[k]} to ${B[k+1]}` : B[6] >= 5000 ? "relaxed" : "below "+fmt(B[6]), X+nw+16, y+4, 23, 680, INK); let d0 = 0; S.forEach((b, r) => { const a1 = j < 2 ? b[k] : 0, a2 = j < 2 ? b[k+1] : b[6], y1 = y+18+h*(1-(a2-lo)/(hi-lo)), y2 = y+18+h*(1-(a1-lo)/(hi-lo)); g.globalAlpha = a*(r === st ? .95 : .34); g.fillStyle = grad(X, 0, X+wd, 0, c, d); rr(x(d0)+2, y1, wd*b[1]/26-4, Math.max(4, y2-y1), 6); g.fill(); d0 += b[1]; }); g.globalAlpha = a; });
    g.strokeStyle = "#fff"; g.lineWidth = 2.5; g.beginPath(); for (const y of [206, 324, 442]) { g.moveTo(x(dd), y); g.lineTo(x(dd), y+78); } g.stroke(); g.fillStyle = "#fff"; g.beginPath(); g.arc(x(dd), 522, 6, 0, 7); g.fill(); text("Recipe bands by day", X, 552, 18, 450, MUTE); g.restore(); }
  // Protect --------------------------------------------------------------
  heading(t, 61, 69, t < 63 ? "Night shift" : t < 65.4 ? "A fan fails at 22:00" : "The AI raises the alarm", t < 63 ? "The grower is asleep and the AI is running the room" : t < 65.4 ? "The fan is told to run, but the air stops changing" : `It names the machine. It caught ${D.fan[0]}% of failed fans when the fan was needed, typically within ${D.fan[1]} hours`);
  if (t > 61.6 && t < 69) { const Z = D.trace, all = Z.fault.filter(o => o.k >= Z.fail-24 && o.k <= Z.fail+36), a = fade(t, 61.8, 68.7), k = clamp((t-62)/4.8), h = all[Math.floor(k*(all.length-1))], n0 = 24/60, n1 = (Z.alarm[0]-Z.fail+24)/60, hot = k > n1; g.save(); g.globalAlpha = a; glass(70, 70, 850, 520, hot); text("One simulated night", 106, 122, 26, 650); text(hhmm(h.hour), 884, 122, 30, 740, hot ? ORANGE : GREEN, "right"); const top = Math.max(1600, ...all.map(o => o.y[2]))*1.04;
    text("CO₂, ppm", 106, 168, 21, 500, MUTE); text(fmt(h.y[2]), 884, 168, 25, 700, INK, "right"); const c = chart(106, 184, 778, 190, 400, top, [400, band[4]], [{v: all.map(o => o.y[2]), c: hot ? ORANGE : GREEN, fill: hot ? "rgba(255,130,70,.38)" : "rgba(93,240,192,.3)"}], k); text("Fan command", 106, 414, 21, 500, MUTE); text(Math.round(h.act[0]*100)+"%", 884, 414, 25, 700, INK, "right"); chart(106, 430, 778, 74, 0, 1, null, [{v: all.map(o => o.act[0]), c: CYAN, fill: "rgba(95,207,255,.4)"}], k);
    const mark = (n, s1, col) => { if (k < n) return; const X = 106+778*n; g.strokeStyle = col; g.lineWidth = 2; g.setLineDash([6, 6]); g.beginPath(); g.moveTo(X, 184); g.lineTo(X, 504); g.stroke(); g.setLineDash([]); return X; }; const x0 = mark(n0, "", RED), x1 = mark(n1, "", ORANGE); if (x0) text("Fan fails", x0-10, 545, 21, 650, RED, "right"); if (x1) text("Alarm: fan not moving air", x1-10, 545, 21, 650, ORANGE); g.restore(); if (hot) label(P.fans, Math.min(clamp((k-n1)*8), clamp((68.5-t)/.4)), "Fan not moving air", "Check power and belt", -200, 190, ORANGE); }
  // Prove --------------------------------------------------------------
  heading(t, 69, 78, "Proof", "Tested in simulated rooms and weather that the AI never trained on");
  if (t > 69.4 && t < 78) { const a = fade(t, 69.6, 77.7), k = ramp(t, 70, 74.4), U = D.trace.day; g.save(); g.globalAlpha = a; glass(70, 60, 960, 690); text("The same April day, two controllers", 106, 112, 28, 680); const key = (x, c, s1) => { g.fillStyle = c; rr(x, 134, 34, 7, 4); g.fill(); text(s1, x+46, 146, 22, 500, MUTE); }; key(106, GREEN, "MycoBrain AI"); key(330, ORANGE, "Sensor rules"); g.fillStyle = "rgba(93,240,192,.3)"; rr(554, 128, 34, 20, 4); g.fill(); text("Target band", 600, 146, 22, 500, MUTE);
    [["Temperature, °C", 0, 16, 32, [band[0], band[1]]], ["Humidity, %", 1, 50, 100, [band[2], band[3]]], ["CO₂, ppm", 2, 400, 1500, [400, band[4]]]].forEach(([n, r, lo, hi, b], j) => { const y = 176+j*188; text(n, 106, y+16, 21, 550, INK); chart(106, y+28, 888, 128, lo, hi, b, [{v: U.rules.map(o => o.y[r]), c: ORANGE, lw: 2.4, thin: 1, a: .9}, {v: U.brain.map(o => o.y[r]), c: GREEN, lw: 3.4}], k); }); [0, 6, 12, 18, 24].forEach(h => text(`${String(h).padStart(2, "0")}:00`, 106+888*h/24, 734, 18, 450, MUTE, h ? h === 24 ? "right" : "center" : "left"));
    glass(1070, 60, 780, 470); text("Full oyster crops: time with all three right", 1106, 112, 26, 680); D.bars.forEach(([n, v, on], j) => { const e = ramp(t, 70.6+j*.25, 72.6+j*.25), y = 176+j*88; text(n, 1106, y, 25, on ? 700 : 480, on ? INK : MUTE); text(Math.round(v*e)+"%", 1814, y+4, on ? 42 : 32, 760, on ? GREEN : INK, "right"); bar(1106, y+18, 708, on ? 22 : 16, v/100*e, on ? "#14b88a" : "#4a6f69", on ? GREEN : "#8fb3aa"); }); g.restore(); }
  // Expand --------------------------------------------------------------
  if (ci >= 0) { const a0 = [78, 80.7, 83.4][ci], a1 = [80.7, 83.4, 86.2][ci]; heading(t, a0, a1, CROPS[ci][1], CROPS[ci][2]); const B = D.future[CROPS[ci][0]], a = fade(t, a0+.25, a1-.05, .35); g.save(); g.globalAlpha = a; glass(1330, 70, 520, 366); text("Same brain, new recipe", 1366, 126, 30, 700); [["Temperature", `${B[2]} to ${B[3]} °C`], ["Humidity", `${B[4]} to ${B[5]}%`], ["Light", `${B[7]} hours a day`]].forEach(([k, v], j) => { text(k, 1366, 180+j*46, 24, 450, MUTE); text(v, 1814, 180+j*46, 26, 660, INK, "right"); }); const v = D.unseen[CROPS[ci][0]], e = ramp(t, a0+.3, a0+1.3); text("Time in band, no training on it", 1366, 332, 21, 450, MUTE); [["AI", v[0], "#14b88a", GREEN], ["Rules", v[1], "#9a5b22", ORANGE]].forEach(([n, x, c, d], j) => { const y = 368+j*36; text(n, 1366, y, 21, 600); bar(1440, y-14, 290, 14, x/100*e, c, d); text(x+"%", 1814, y, 23, 700, INK, "right"); }); g.restore(); }
  if (t > 87) { const f = fade(t, 87.6, 93, 1); g.save(); g.globalAlpha = f; g.fillStyle = grad(0, 0, 0, H, "rgba(2,12,10,.1)", "rgba(2,12,10,.6)", "rgba(2,12,10,.1)"); g.fillRect(0, 0, W, H); font(800, 150); const m = g.measureText("MycoTech").width; title("MycoTech", W/2-m/2, 530, 150, 800); text("One brain for every grow room", W/2, 606, 46, 520, "#e6f6ef", "center"); text("Next step: a supervised pilot in a real room", W/2, 668, 30, 430, MUTE, "center"); g.restore(); }
  chapters(t);
  // Light sweep between shots
  const cut = SHOT.slice(2).map(z => z[0]).reduce((m, c) => Math.max(m, 1-Math.abs(t-c)/.26), 0); if (cut > 0) { const k = soft(cut); g.fillStyle = `rgba(3,18,15,${k*.92})`; g.fillRect(0, 0, W, H); g.globalAlpha = k*.5; g.fillStyle = grad(0, 0, W, H, "rgba(20,184,138,.5)", "rgba(20,120,160,.12)", "rgba(255,150,70,.4)"); g.fillRect(0, 0, W, H); g.globalAlpha = 1; }
  if (t < .7) { g.fillStyle = `rgba(2,10,8,${1-t/.7})`; g.fillRect(0, 0, W, H); }
  return C;
}
