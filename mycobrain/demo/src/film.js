// Deterministic film: frame(i) draws exactly frame i, so it can be rendered in pieces.
import {createRoom, THREE} from "./scene.js";
const V = (...a) => new THREE.Vector3(...a), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = x => { x = clamp(x); return x*x*x*(x*(x*6-15)+10); }, mix = (a, b, u) => a+(b-a)*u;
const INK = "#f6f1e4", MUTE = "#b9c8bd", GREEN = "#55dca6", ORANGE = "#ff9a4a", PANEL = "rgba(10,22,16,.80)";
let R, C, g, W = 1920, H = 1080, D;

// [start, end, camera from, look from, camera to, look to]
const SHOT = [
  [0, 6, [14, 6.6, 12.5], [-2.7, 1, 2.9], [10.4, 5.2, 10], [-2.1, 1.1, 2.1]],
  [6, 14, [10.4, 5.2, 10], [-2.1, 1.1, 2.1], [3.4, 3.5, 8.6], [-.4, 1.1, 0]],
  [14, 23, [4.5, 1.8, .15], [.5, 1.52, -.42], [3.7, 1.72, .1], [.2, 1.55, -.45]],
  [23, 34, [-1.6, 1.75, 2.2], [-4.4, 1.42, .72], [-2.35, 1.62, 1.6], [-4.4, 1.42, .82]],
  [34, 44, [5.6, 2.9, 4.6], [-.6, 1.75, -.6], [2.8, 2.65, 5.2], [-.2, 1.75, -.7]],
  [44, 58, [-.75, 1.62, 2.5], [-.1, 1.3, .72], [.6, 1.52, 2.12], [-.02, 1.28, .72]],
  [58, 66, [4.7, 2.7, 1.5], [3.1, 2.25, -2.4], [3.9, 2.6, .7], [3.2, 2.4, -2.4]],
  [66, 75, [6.8, 4.1, 7.7], [.6, 1.3, 0], [5.2, 3.3, 8], [.9, 1.25, 0]],
  [75, 87, [2.6, 2.2, 3.7], [.3, 1.2, .5], [.5, 1.95, 3.0], [-.3, 1.2, .5]],
  [87, 92, [5.5, 3.4, 8.2], [0, 1.1, 0], [8.4, 4.6, 9], [0, 1.1, 0]],
];
export const LENGTH = 92;

const font = (w, s) => g.font = `${w} ${s}px Inter, sans-serif`;
function text(s, x, y, size = 34, w = 500, c = INK, align = "left") { font(w, size); g.fillStyle = c; g.textAlign = align; g.fillText(s, x, y); g.textAlign = "left"; }
function wrap(s, x, y, width, size, w = 400, c = MUTE, lh = 1.38) { font(w, size); let l = "", yy = y; for (const t of s.split(" ")) { if (g.measureText(l+t).width > width && l) { text(l.trim(), x, yy, size, w, c); l = ""; yy += size*lh; } l += t+" "; } text(l.trim(), x, yy, size, w, c); return yy; }
function panel(x, y, w, h) { g.fillStyle = PANEL; g.beginPath(); g.roundRect(x, y, w, h, 14); g.fill(); }
const fade = (t, a, b, f = .6) => clamp(Math.min((t-a)/f, (b-t)/f));
function label(p, title, sub, dx, dy, a) {
  if (a <= 0) return; const [u, v, ok] = R.project(p); if (!ok) return; const x = u*W, y = v*H, k = ease(a); g.globalAlpha = clamp(a);
  const X = x+dx, Y = y+dy; font(600, 30); let w = g.measureText(title).width; font(400, 24); w = Math.max(w, sub ? g.measureText(sub).width : 0)+44; const h = sub ? 92 : 58, right = dx >= 0, bx = clamp(right ? X : X-w, 28, W-w-28);
  g.strokeStyle = GREEN; g.lineWidth = 2.5; g.beginPath(); g.moveTo(x, y); g.lineTo(mix(x, X, k), mix(y, Y, k)); g.stroke(); g.fillStyle = GREEN; g.beginPath(); g.arc(x, y, 8, 0, 7); g.fill(); g.strokeStyle = "#0b1812"; g.lineWidth = 3; g.stroke();
  panel(bx, Y-h/2, w, h); text(title, bx+22, Y-h/2+39, 30, 600); if (sub) text(sub, bx+22, Y-h/2+73, 24, 400, MUTE); g.globalAlpha = 1;
}
function heading(t, a, b, title, body) {
  const f = fade(t, a+.2, b, .7); if (f <= 0) return; g.globalAlpha = f; const gr = g.createLinearGradient(0, H-330, 0, H); gr.addColorStop(0, "rgba(7,16,11,0)"); gr.addColorStop(.62, "rgba(7,16,11,.84)"); g.fillStyle = gr; g.fillRect(0, H-330, W, 330);
  text(title, 96, H-118, 60, 700); if (body) text(body, 96, H-62, 31, 400, "#d5dfd7"); g.globalAlpha = 1;
}
function network(t, x, y, w, h) {                    // schematic of the real layer sizes, 1 in 5 neurons drawn
  const L = [13, 13, 13, 3], P = L.map((n, i) => Array.from({length: n}, (_, j) => [x+w*i/3, y+h*(n === 3 ? .2+.3*j : (j+.5)/n)]));
  for (let i = 0; i < 3; i++) P[i].forEach((a, j) => P[i+1].forEach((b, k) => { const s = Math.sin(j*12.9+k*78.2+i*37.7)*43758.5, r = s-Math.floor(s); if (r < .45 && i < 2) return; const wave = Math.max(0, Math.sin(t*2.4-i*1.25+r*2.2)); g.strokeStyle = `rgba(85,220,166,${.06+.42*wave*r})`; g.lineWidth = 1.4; g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke(); }));
  P.forEach((c, i) => c.forEach((p, j) => { const v = .35+.65*Math.max(0, Math.sin(t*2.4-i*1.25+j*1.7)); g.fillStyle = i === 3 ? ORANGE : GREEN; g.globalAlpha = v; g.beginPath(); g.arc(...p, i === 3 ? 15 : 8.5, 0, 7); g.fill(); g.globalAlpha = 1; }));
  ["Fans","Mist","Cooler"].forEach((s, j) => text(s, P[3][j][0]+30, P[3][j][1]+10, 28, 600));
  ["25 inputs","64 neurons","64 neurons","3 outputs"].forEach((s, i) => text(s, x+w*i/3, y+h+42, 23, 400, MUTE, "center"));
}
function bars(x, y, rows, t, w = 520) { rows.forEach(([n, v, hot], i) => { const k = ease((t-i*.18)/1.2), yy = y+i*62; text(n, x, yy, 27, hot ? 600 : 400, hot ? INK : MUTE); g.fillStyle = "rgba(255,255,255,.1)"; g.fillRect(x+260, yy-22, w, 26); g.fillStyle = hot ? GREEN : "#8b9a90"; g.beginPath(); g.roundRect(x+260, yy-22, w*v/100*k, 26, [0, 6, 6, 0]); g.fill(); text((v*k).toFixed(0)+"%", x+260+w+18, yy, 29, 700); }); }

const CROPS = [["microgreens","Microgreens"],["lettuce","Lettuce"],["saffron","Saffron"]];
export async function init(data, scale = 1) {
  D = data; const c3 = document.createElement("canvas"); C = document.createElement("canvas"); C.width = W; C.height = H; document.body.append(C); g = C.getContext("2d"); g.imageSmoothingQuality = "high";
  R = createRoom(c3, {record: true}); R.size(Math.round(W*scale), Math.round(H*scale)); await document.fonts.ready;
}
export function frame(i, fps = 24) {
  const t = i/fps, s = R.state, sh = SHOT.find(q => t < q[1]) || SHOT.at(-1), u = ease((t-sh[0])/(sh[1]-sh[0])*.9+.05), P = R.parts;
  R.camera.position.lerpVectors(V(...sh[2]), V(...sh[4]), u); R.camera.lookAt(V(...sh[3]).lerp(V(...sh[5]), u)); R.camera.fov = 38; R.camera.updateProjectionMatrix();
  Object.assign(s, {crop: "oyster", spawn: 1, grow: 1, act: [.25, 0, .2], light: 1, signal: 0, water: .9});
  if (t < 6) s.act = [.2, 0, 0];
  if (t >= 14 && t < 23) s.signal = 1;
  if (t >= 23 && t < 34) { s.signal = 1; s.act = [.35, .3, .45]; }
  if (t >= 34 && t < 44) { const q = t-34; s.signal = .6; s.act = [q > 5.6 ? .9 : .1, q < 4.2 ? .9 : .15, q > 2.6 && q < 7 ? 1 : .15]; }
  let day = 0, st = 0;
  if (t >= 44 && t < 58) { const q = clamp((t-44.6)/12); day = q*26; st = day < 16 ? 0 : day < 20 ? 1 : 2; s.spawn = clamp(day/15); s.grow = day < 16 ? 0 : day < 20 ? (day-16)/4*.34 : .34+(day-20)/6*.66; s.light = day < 16 ? .05 : 1; s.act = [st ? .4 : .05, st === 1 ? .5 : st ? .25 : 0, .1]; }
  if (t >= 58 && t < 66) s.act = [t < 60.4 ? .8 : 0, 0, .2];
  let ci = -1; if (t >= 75 && t < 87) { ci = Math.min(2, Math.floor((t-75)/4)); s.crop = CROPS[ci][0]; s.grow = .12+.88*ease(((t-75)%4)/2.6); s.act = [.2, 0, .25]; }
  s.time = t; s.fanAngle = t < 60.4 ? -t*12 : t < 66 ? -60.4*12-6*(1-Math.exp(-(t-60.4)*2)) : -t*12;
  const wob = Math.sin(t*.7); if (i%12 === 0 || !frame.on) { frame.on = 1; R.drawScreen({t: 23.4+wob*.3, h: 89+wob, c: 820+wob*40, act: s.act}); }
  R.render(0); g.globalAlpha = 1; g.drawImage(R.renderer.domElement, 0, 0, W, H);
  // overlays
  if (t < 6.2) { const f = fade(t, .4, 6, .9); g.globalAlpha = f; const gr = g.createLinearGradient(0, 0, 1250, 0); gr.addColorStop(0, "rgba(7,16,11,.9)"); gr.addColorStop(1, "rgba(7,16,11,0)"); g.fillStyle = gr; g.fillRect(0, 0, 1250, H); text("MycoTech", 96, 470, 128, 700); text("The grow room that looks after itself", 100, 545, 42, 500, "#dfe8e0"); text("3D concept animation. Test results shown are from simulation.", 100, 604, 27, 400, MUTE); g.globalAlpha = 1; }
  heading(t, 6, 14, "One 500 sq ft room", "Ten racks of mushroom bags, with ordinary fans, misters and a cooler, run by one control kit");
  { const a = (k) => Math.min(clamp((t-7-k*.45)/.7), clamp((13.6-t)/.5));
    label(P.tank, "Water tank and pump", "Level switch stops dry running", -40, -150, a(0)); label(P.cooler, "Cooler", "Heat and moisture removal", 90, -110, a(1)); label(P.light, "LED light", "By crop stage", 250, -75, a(2)); label(P.fans, "Two fans", "Fresh air in, CO₂ out", 30, -130, a(3)); }
  heading(t, 14, 23, "Sense", "Probes at crop height read the air. The AI gets a fresh reading every five minutes");
  { const a = k => Math.min(clamp((t-15-k*.6)/.7), clamp((22.6-t)/.5));
    label(P.climate, "Temperature and humidity", "SHT4x probe", -170, -150, a(0)); label(P.co2, "CO₂", "SCD41, true CO₂ sensor", -230, 150, a(1)); label(P.climate2, "Second climate probe", "Cross-check across the room", 90, -190, a(2)); }
  heading(t, 23, 34, "Decide", "A small neural network runs on the controller in the room. It does not need the internet");
  if (t > 24 && t < 34) { const f = fade(t, 24.2, 33.7, .8); g.globalAlpha = f; panel(1010, 90, 830, 640); text("MycoBrain controller", 1056, 158, 38, 700); text(`${D.params.toLocaleString("en-IN")} learned weights, trained on simulated rooms`, 1056, 200, 25, 400, MUTE); g.save(); g.globalAlpha = f; network(t, 1110, 245, 540, 380); g.restore(); g.globalAlpha = 1; }
  heading(t, 34, 44, "Act", "Three actions that affect each other: cooling dries the air, fans carry moisture away, mist cools");
  { const q = t-34, a = (x, y) => Math.min(clamp((q-x)/.6), clamp((y-q)/.5));
    label(P.mist, "Mist", "Raises humidity, cools a little", -60, -120, a(.5, 4.4)); label(P.cooler, "Cooler", "Lowers temperature, dries the air", 140, -40, a(2.8, 7.2)); label(P.fans, "Fans", "Flush out CO₂ made by the crop", -120, -140, a(5.8, 9.6)); }
  heading(t, 44, 58, ["Spawn run","Pinning","Fruiting"][st], ["White mycelium takes over the straw in the dark","Humidity up, CO₂ down: tiny pins appear","Clusters open and are ready for first harvest"][st]);
  if (t > 44.4 && t < 58) { const f = fade(t, 44.5, 57.8, .6), B = D.stages[st]; g.globalAlpha = f; panel(1380, 90, 450, 372); text("Day "+Math.floor(day), 1420, 176, 72, 700); text("Oyster mushroom recipe", 1420, 220, 25, 400, MUTE); [["Temperature", `${B[2]} to ${B[3]} °C`],["Humidity", `${B[4]} to ${B[5]}%`],["CO₂", B[6] >= 5000 ? "high is fine" : `below ${B[6].toLocaleString("en-IN")} ppm`]].forEach(([k, v], j) => { text(k, 1420, 292+j*56, 27, 400, MUTE); text(v, 1790, 292+j*56, 29, 600, INK, "right"); }); g.globalAlpha = 1; }
  heading(t, 58, 66, t < 60.4 ? "A machine can fail at night" : "The AI notices", t < 60.4 ? "Here the fans stop moving air" : "It compares commands with what the air really does, and names the machine");
  if (t > 60.6 && t < 66) { label(P.fans, "Fans have stopped", "", -240, -130, fade(t, 60.8, 65.6)); const f = fade(t, 62, 65.8); g.globalAlpha = f; panel(96, 110, 790, 190); g.fillStyle = ORANGE; g.beginPath(); g.arc(150, 180, 17, 0, 7); g.fill(); text("Alert: fan not moving air", 190, 192, 38, 700); text(`In simulation it named ${D.fan[0]}% of failed fans that were needed,`, 136, 242, 26, 400, "#d5dfd7"); text(`half of them within ${D.fan[1]} hours`, 136, 276, 26, 400, "#d5dfd7"); g.globalAlpha = 1; }
  heading(t, 66, 75, "What the grower gains", "Steadier climate, less guesswork, early warnings and a record of every hour");
  if (t > 66.4 && t < 75) { const f = fade(t, 66.6, 74.8, .7); g.globalAlpha = f; panel(96, 90, 980, 420); text("Oyster crop: time with all three conditions right", 140, 158, 33, 700); text("Simulated full crop cycles, rooms the AI never trained on", 140, 198, 25, 400, MUTE); bars(140, 270, D.bars, t-67, 480); g.globalAlpha = 1; }
  if (ci >= 0) { heading(t, 75+ci*4, 79+ci*4, CROPS[ci][1], ["Next: a fast crop for city kitchens","Then: leafy greens grown near the city","Later: a high-value flower that needs a cool, controlled room"][ci]); const B = D.future[CROPS[ci][0]], f = fade(t, 75.4+ci*4, 78.9+ci*4, .5); g.globalAlpha = f; panel(1330, 90, 500, 290); text("Same brain, new recipe", 1370, 152, 33, 700); [["Temperature", `${B[2]} to ${B[3]} °C`],["Humidity", `${B[4]} to ${B[5]}%`],["Light", `${B[7]} h a day`]].forEach(([k, v], j) => { text(k, 1370, 214+j*54, 27, 400, MUTE); text(v, 1790, 214+j*54, 29, 600, INK, "right"); }); g.globalAlpha = 1; }
  if (t > 87) { const f = fade(t, 87.3, 92.6, .9); g.globalAlpha = f*.72; g.fillStyle = "#07100b"; g.fillRect(0, 0, W, H); g.globalAlpha = f; text("MycoTech", W/2, 490, 112, 700, INK, "center"); text("AI and IoT climate control for mushrooms, and what comes after", W/2, 560, 38, 500, "#dfe8e0", "center"); text("Next step: a supervised pilot in a real room", W/2, 622, 30, 400, MUTE, "center"); g.globalAlpha = 1; }
  if (t < .6) { g.fillStyle = `rgba(7,16,11,${1-t/.6})`; g.fillRect(0, 0, W, H); }
  return C;
}
