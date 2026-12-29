// The MycoTech grow room in 3D. One model drives both the website and the film.
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

export { THREE };
const rnd = (s => () => { s = s+0x6D2B79F5|0; let t = Math.imul(s^s>>>15, 1|s); t = t+Math.imul(t^t>>>7, 61|t)^t; return ((t^t>>>14)>>>0)/4294967296; })(11);
const V = (x, y, z) => new THREE.Vector3(x, y, z);

function noiseTexture(base, spots, n, size = 256, r = [1, 4]) {
  const c = document.createElement("canvas"); c.width = c.height = size;
  const g = c.getContext("2d"); g.fillStyle = base; g.fillRect(0, 0, size, size);
  for (let i = 0; i < n; i++) { g.fillStyle = spots[i%spots.length]; g.globalAlpha = .25+rnd()*.6; g.beginPath(); g.ellipse(rnd()*size, rnd()*size, r[0]+rnd()*r[1], r[0]+rnd()*r[1]*.5, rnd()*3, 0, 7); g.fill(); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t;
}
const std = (color, o = {}) => new THREE.MeshStandardMaterial({color, roughness: .7, ...o});

// Mushroom cap and stem as lathe profiles, one merged look per species.
function capGeometry(kind) {
  const p = kind === "oyster" ? [[0,.3],[.35,.36],[.75,.34],[1,.2],[1.04,.1],[.98,.04],[.6,.0],[.18,-.12],[0,-.14]]
    : [[0,.72],[.35,.68],[.7,.5],[.93,.24],[1,.04],[.95,-.06],[.8,-.05],[.3,.02],[0,.02]];
  return new THREE.LatheGeometry(p.map(([x, y]) => new THREE.Vector2(x, y)).reverse(), 26);
}
function tint(g, centre, edge, gill) {
  const p = g.attributes.position, c = new Float32Array(p.count*3), a = new THREE.Color(centre), b = new THREE.Color(edge), u = new THREE.Color(gill), o = new THREE.Color(), n = g.attributes.normal;
  for (let i = 0; i < p.count; i++) { const r = Math.min(1, Math.hypot(p.getX(i), p.getZ(i))); o.copy(a).lerp(b, r**1.6); if (n.getY(i) < -.15) o.copy(u); o.toArray(c, i*3); }
  g.setAttribute("color", new THREE.BufferAttribute(c, 3)); return g;
}
const TINT = {oyster: ["#a08a6f","#e9dcc4","#f6efe0"], milky: ["#f3eddc","#fffdf7","#efe6d2"], button: ["#d9b98d","#f3e5cd","#a77f63"]};
const stemGeometry = () => new THREE.LatheGeometry([[0,-1],[.34,-1],[.3,-.6],[.24,-.2],[.26,0],[0,0]].map(([x, y]) => new THREE.Vector2(x, y)), 12);

export function createRoom(canvas, opt = {}) {
  const renderer = new THREE.WebGLRenderer({canvas, antialias: true, preserveDrawingBuffer: !!opt.record, powerPreference: "high-performance"});
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = .92;
  const scene = new THREE.Scene(); scene.background = new THREE.Color("#0f1c16");
  scene.fog = new THREE.Fog("#0f1c16", 16, 34);
  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .3;
  const camera = new THREE.PerspectiveCamera(38, 16/9, .05, 80);
  const G = new THREE.Group(); scene.add(G);
  const parts = {};                      // named anchors for labels
  const add = (m, parent = G, cast = true) => { m.castShadow = cast; m.receiveShadow = true; parent.add(m); return m; };
  const box = (w, h, d, mat, x, y, z, parent, r = 0) => { const m = new THREE.Mesh(r ? new RoundedBoxGeometry(w, h, d, 3, r) : new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); return add(m, parent); };
  const tube = (pts, r, mat, seg = 40) => add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, false, "catmullrom", .05), seg, r, 10), mat));

  // Shell: 9 x 5.2 x 3 m, front and right side open like an architect's section model.
  const wall = std("#8fa396", {roughness: .9}), panel = std("#6f8577", {roughness: .85}), core = std("#d9a35c", {roughness: 1});
  const concrete = std("#6b766d", {roughness: .55, map: noiseTexture("#c4c9c2", ["#b2b9b1","#d3d7d0","#a7afa6"], 900, 512, [1, 7])}); concrete.map.repeat.set(4, 2.5);
  box(9.3, .2, 5.5, concrete, 0, -.1, 0);
  box(9.3, 3, .06, wall, 0, 1.5, -2.62); box(9.3, 3, .1, core, 0, 1.5, -2.7); box(9.3, 3, .05, panel, 0, 1.5, -2.78);
  box(.06, 3, 5.3, wall, -4.52, 1.5, 0); box(.1, 3, 5.3, core, -4.6, 1.5, 0); box(.05, 3, 5.3, panel, -4.68, 1.5, 0);
  for (let i = 0; i < 9; i++) box(.02, 2.96, .02, panel, -4+i, 1.5, -2.58, G);
  box(9.3, .1, .12, std("#33473b"), 0, 3.03, -2.66); box(.12, .1, 5.4, std("#33473b"), -4.62, 3.03, 0);
  box(8.4, .012, .1, std("#39463f", {metalness: .6, roughness: .4}), 0, .006, 1.75);      // floor drain
  const ground = new THREE.Mesh(new THREE.CircleGeometry(30, 48), std("#14251c", {roughness: 1})); ground.rotation.x = -Math.PI/2; ground.position.y = -.21; ground.receiveShadow = true; scene.add(ground);

  // Racks: two rows of five, as budgeted in the pitch deck.
  const steel = std("#aeb8b0", {metalness: .75, roughness: .35}), wire = std("#8d9a90", {metalness: .6, roughness: .45});
  const levels = [.42, 1.06, 1.7], racks = [];
  for (const z of [-1.55, .75]) for (let i = 0; i < 5; i++) racks.push([-3.3+i*1.62, z]);
  for (const [x, z] of racks) {
    for (const dx of [-.66, .66]) for (const dz of [-.3, .3]) box(.035, 2.2, .035, steel, x+dx, 1.1, z+dz);
    for (const y of levels) { for (const dz of [-.3, .3]) box(1.34, .03, .02, steel, x, y, z+dz); for (let k = 0; k < 9; k++) box(.012, .012, .6, wire, x-.6+k*.15, y+.012, z); }
  }
  // Substrate bags
  const straw = noiseTexture("#b08d55", ["#d9bd84","#8a6a3a","#e8d3a2","#74572e"], 1900, 256, [1, 5]); straw.repeat.set(2, 2);
  const mycel = noiseTexture("#d9caa4", ["#fbf5e6","#b8995f","#f3ead2","#a5834b","#fffaf0"], 1700, 256, [2, 8]); mycel.repeat.set(2, 2);
  const bagG = new THREE.LatheGeometry([[0,0],[.13,0],[.165,.05],[.172,.2],[.16,.33],[.09,.4],[.05,.42],[.065,.47],[0,.46]].map(([x, y]) => new THREE.Vector2(x, y)), 20);
  const strawM = new THREE.MeshPhysicalMaterial({map: straw, roughness: .55, clearcoat: .7, clearcoatRoughness: .25});
  const mycM = new THREE.MeshPhysicalMaterial({map: mycel, roughness: .6, clearcoat: .6, clearcoatRoughness: .3, transparent: true, opacity: 0, polygonOffset: true, polygonOffsetFactor: -1});
  const spots = []; for (const [x, z] of racks) for (const y of levels) for (const dx of [-.42, 0, .42]) spots.push([x+dx, y+.03, z]);
  const bags = new THREE.InstancedMesh(bagG, strawM, spots.length), myc = new THREE.InstancedMesh(bagG, mycM, spots.length);
  const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler();
  spots.forEach(([x, y, z], i) => { M.compose(V(x, y, z), Q.setFromEuler(E.set(0, rnd()*6, 0)), V(1, .92+rnd()*.14, 1)); bags.setMatrixAt(i, M); M.scale(V(1.008, 1.004, 1.008)); myc.setMatrixAt(i, M); });
  add(bags); add(myc, G, false);
  // Milky and button grow upward from an open bag under a layer of casing soil.
  const openG = new THREE.LatheGeometry([[0,0],[.14,0],[.17,.04],[.172,.2],[.178,.255],[.186,.27],[.176,.268],[.168,.225]].map(([x, y]) => new THREE.Vector2(x, y)), 20);
  const bags2 = new THREE.InstancedMesh(openG, new THREE.MeshPhysicalMaterial({map: mycel, roughness: .55, clearcoat: .6, side: THREE.DoubleSide}), spots.length);
  const casing = new THREE.InstancedMesh(new THREE.CylinderGeometry(.168, .168, .02, 20), std("#ffffff", {roughness: 1, map: noiseTexture("#54402f", ["#3c2c20","#6d553f","#7d6750"], 900)}), spots.length);
  spots.forEach(([x, y, z], i) => { M.makeTranslation(x, y, z); bags2.setMatrixAt(i, M); M.makeTranslation(x, y+.225, z); casing.setMatrixAt(i, M); });
  add(bags2); add(casing);

  // Fruit bodies: clusters breaking out of each bag.
  const KINDS = {oyster: {cap: "#ffffff", stem: "#f1e8d6", size: .058}, milky: {cap: "#fffdf8", stem: "#fbf8ee", size: .056}, button: {cap: "#f4e9d8", stem: "#fbf6ea", size: .045}};
  const per = 14, sets = {}, cap = spots.length*per;
  for (const k in KINDS) {
    const c = new THREE.InstancedMesh(tint(capGeometry(k), ...TINT[k]), std("#ffffff", {roughness: .42, vertexColors: true, side: THREE.DoubleSide}), cap), s = new THREE.InstancedMesh(stemGeometry(), std(KINDS[k].stem, {roughness: .6}), cap);
    c.frustumCulled = s.frustumCulled = false; add(c); add(s); sets[k] = {c, s};
  }
  const buds = [];
  spots.forEach(([x, y, z], b) => {
    const a0 = (rnd()-.5)*1.1, hs = [.13+rnd()*.05, .27+rnd()*.04], as = [a0-.55-rnd()*.25, a0+.45+rnd()*.3];
    for (let j = 0; j < per; j++) { const k = j%2, q = Math.floor(j/2);
      buds.push({b, x, y: y+hs[k]+(q-3)*.021+(rnd()-.5)*.014, z, a: as[k]+(rnd()-.5)*.62, s: .55+rnd()*.7, d: rnd()*.35, tilt: .75+rnd()*.7, top: j > 8, ox: (rnd()-.5)*.17, oz: (rnd()-.5)*.14, out: .02+rnd()*.05}); }
  });
  // Future crops
  const leafG = new THREE.SphereGeometry(1, 10, 8), leafM = std("#5da24a", {roughness: .55}), leaf2 = std("#8cc05c", {roughness: .55});
  const petalG = new THREE.ConeGeometry(.5, 1.6, 7), petalM = std("#8e63c7", {roughness: .5}), stig = std("#d9471a"), stalkM = std("#6f9b5a");
  const trayM = std("#f1f0ea", {roughness: .35}), soilM = std("#4a3527", {roughness: 1});
  const trays = new THREE.InstancedMesh(new RoundedBoxGeometry(.38, .09, .5, 2, .02), trayM, spots.length), soil = new THREE.InstancedMesh(new THREE.BoxGeometry(.34, .02, .46), soilM, spots.length);
  spots.forEach(([x, y, z], i) => { M.makeTranslation(x, y+.045, z); trays.setMatrixAt(i, M); M.makeTranslation(x, y+.085, z); soil.setMatrixAt(i, M); });
  const pl = 14, leaves = new THREE.InstancedMesh(leafG, leafM, spots.length*pl), leaves2 = new THREE.InstancedMesh(leafG, leaf2, spots.length*pl), petals = new THREE.InstancedMesh(petalG, petalM, spots.length*pl), stigs = new THREE.InstancedMesh(new THREE.CylinderGeometry(.03, .03, 1, 5), stig, spots.length*pl);
  for (const m of [trays, soil, leaves, leaves2, petals, stigs]) { m.frustumCulled = false; add(m); }
  const leafAt = spots.flatMap(([x, y, z], b) => Array.from({length: pl}, (_, j) => ({x: x+((j%4)-1.5)*.085+(rnd()-.5)*.03, y: y+.1, z: z+(Math.floor(j/4)-1.3)*.12+(rnd()-.5)*.03, r: rnd()*6, s: .7+rnd()*.5, j})));

  // Climate equipment
  const white = std("#f4f5f0", {roughness: .3}), dark = std("#1f2b25", {roughness: .5}), pipe = std("#3f86a8", {roughness: .35, metalness: .2}), copper = std("#b4703a", {metalness: .8, roughness: .35});
  const ac = new THREE.Group(); ac.position.set(-4.33, 2.4, -.4); ac.rotation.y = Math.PI/2; G.add(ac);
  box(1.25, .38, .28, white, 0, 0, 0, ac, .06); box(1.1, .05, .04, dark, 0, -.15, .13, ac); const flap = box(1.08, .012, .12, white, 0, -.19, .17, ac);
  box(.08, .03, .01, new THREE.MeshStandardMaterial({color: "#2ad17f", emissive: "#2ad17f", emissiveIntensity: 2}), .48, .05, .145, ac);
  tube([V(-4.48, 2.35, -1.02), V(-4.48, 2.3, -1.6), V(-4.48, 1.7, -2.4), V(-4.48, .5, -2.5)], .025, copper);
  parts.cooler = V(-4.2, 2.45, -.4);
  // Fans in the back wall
  const fans = [];
  for (const x of [2.7, 3.75]) {
    const f = new THREE.Group(); f.position.set(x, 2.45, -2.53); G.add(f);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(.36, .045, 12, 40), dark); add(ring, f); const back = new THREE.Mesh(new THREE.CircleGeometry(.36, 32), std("#0b120e")); back.position.z = -.02; add(back, f);
    const spin = new THREE.Group(); f.add(spin); const bl = new THREE.Shape(); bl.moveTo(.03, .03); bl.quadraticCurveTo(.2, .16, .33, .05); bl.quadraticCurveTo(.3, -.09, .03, -.03);
    for (let i = 0; i < 5; i++) { const m = new THREE.Mesh(new THREE.ExtrudeGeometry(bl, {depth: .008, bevelEnabled: false}), std("#cfd8d0", {metalness: .4, roughness: .4})); m.rotation.z = i*Math.PI*2/5; const h = new THREE.Group(); h.add(m); m.rotation.x = .22; add(m, h); spin.add(h); }
    const hub = new THREE.Mesh(new THREE.SphereGeometry(.06, 16, 12), dark); add(hub, spin);
    for (let i = 1; i < 4; i++) { const w = new THREE.Mesh(new THREE.TorusGeometry(i*.09, .004, 6, 32), steel); w.position.z = .07; add(w, f, false); }
    fans.push(spin);
  }
  parts.fans = V(3.22, 2.45, -2.45);
  // Mist line, tank and pump
  tube([V(-3.6, .75, 2.3), V(-3.6, 2.7, 2.3), V(-3.6, 2.78, -.4), V(-3.4, 2.78, -.4), V(3.9, 2.78, -.4)], .022, pipe, 160);
  const noz = []; for (let i = 0; i < 8; i++) { const x = -3.1+i*.95; noz.push(V(x, 2.7, -.4)); const n = new THREE.Mesh(new THREE.CylinderGeometry(.03, .015, .09, 10), copper); n.position.set(x, 2.73, -.4); add(n); }
  const tank = new THREE.Mesh(new THREE.CylinderGeometry(.42, .42, .95, 32), new THREE.MeshPhysicalMaterial({color: "#cfe6ee", transparent: true, opacity: .42, roughness: .1})); tank.position.set(-3.9, .5, 2.05); add(tank, G, false);
  const water = new THREE.Mesh(new THREE.CylinderGeometry(.4, .4, .7, 32), std("#4aa3c9", {roughness: .1, transparent: true, opacity: .8})); water.position.set(-3.9, .38, 2.05); add(water, G, false);
  box(.3, .2, .2, std("#c2560f", {roughness: .4}), -3.35, .12, 2.3, G, .03);
  parts.mist = V(.7, 2.78, -.4); parts.tank = V(-3.9, 1, 2.05);
  // LED battens
  const ledM = new THREE.MeshStandardMaterial({color: "#ffffff", emissive: "#fff3d6", emissiveIntensity: 0}), lamps = [];
  for (const x of [-2.5, 0, 2.5]) { box(1.3, .04, .1, white, x, 2.93, .75); const l = box(1.24, .015, .07, ledM, x, 2.905, .75); const p = new THREE.PointLight("#fff0d2", 0, 5, 1.6); p.position.set(x, 2.7, .8); scene.add(p); lamps.push(p); parts.light = V(0, 2.93, .75); }
  // Sensors, camera, controller
  const probe = (x, y, z, c) => { const g = new THREE.Group(); g.position.set(x, y, z); G.add(g); box(.12, .17, .07, white, 0, 0, 0, g, .02); for (let i = 0; i < 4; i++) box(.08, .008, .005, dark, 0, -.04+i*.025, .037, g); const led = box(.012, .012, .01, new THREE.MeshStandardMaterial({color: c, emissive: c, emissiveIntensity: 3}), .04, .065, .036, g); tube([V(x, y+.08, z), V(x, 2.6, z), V(x, 2.86, z-.1)], .006, dark, 20); return led; };
  probe(-.85, 1.55, -.35, "#2ad17f"); probe(2.45, 1.55, -.35, "#2ad17f"); probe(.8, 1.35, -.35, "#ffb02e");
  parts.climate = V(-.85, 1.6, -.3); parts.co2 = V(.8, 1.42, -.3); parts.climate2 = V(2.45, 1.6, -.3);
  const ctl = new THREE.Group(); ctl.position.set(-4.4, 1.35, 1.35); ctl.rotation.y = Math.PI/2; G.add(ctl);
  box(.62, .82, .16, std("#e9ebe4", {roughness: .35}), 0, 0, 0, ctl, .03);
  const scr = document.createElement("canvas"); scr.width = 512; scr.height = 320; const scrT = new THREE.CanvasTexture(scr); scrT.colorSpace = THREE.SRGBColorSpace;
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(.48, .3), new THREE.MeshBasicMaterial({map: scrT, toneMapped: false})); screen.position.set(0, .17, .083); ctl.add(screen);
  const btn = new THREE.Mesh(new THREE.CylinderGeometry(.045, .05, .05, 20), std("#d3301c", {roughness: .35})); btn.rotation.x = Math.PI/2; btn.position.set(.16, -.2, .1); add(btn, ctl);
  for (let i = 0; i < 4; i++) box(.035, .035, .02, new THREE.MeshStandardMaterial({color: "#2ad17f", emissive: "#2ad17f", emissiveIntensity: 1.6}), -.2+i*.07, -.2, .085, ctl);
  tube([V(-4.45, 1.76, 1.35), V(-4.46, 2.86, 1.35), V(-4.3, 2.88, -.45), V(3.6, 2.88, -.45), V(3.6, 2.8, -2.4)], .012, dark, 140);
  parts.brain = V(-4.25, 1.55, 1.35);
  function drawScreen(d = {}) {
    const g = scr.getContext("2d"); g.fillStyle = "#0b1812"; g.fillRect(0, 0, 512, 320); g.fillStyle = "#8fd6b4"; g.font = "600 30px Inter,sans-serif"; g.fillText("MycoBrain", 24, 46);
    g.fillStyle = "#fff"; g.font = "700 60px Inter,sans-serif"; g.fillText((d.t ?? 23.4).toFixed(1)+"°", 24, 126); g.fillText((d.h ?? 89).toFixed(0)+"%", 210, 126); g.font = "700 46px Inter,sans-serif"; g.fillText((d.c ?? 820).toFixed(0), 370, 123);
    ["Fans","Mist","Cooler"].forEach((n, i) => { g.fillStyle = "#9db4a6"; g.font = "24px Inter,sans-serif"; g.fillText(n, 24, 186+i*44); g.fillStyle = "#1f3a2c"; g.fillRect(140, 166+i*44, 340, 24); g.fillStyle = "#2fb583"; g.fillRect(140, 166+i*44, 340*((d.act ?? [.3,.4,.2])[i]), 24); }); scrT.needsUpdate = true;
  }

  // Particles: mist, cool air, stale air leaving
  const dotT = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d"), q = g.createRadialGradient(32, 32, 0, 32, 32, 32); q.addColorStop(0, "rgba(255,255,255,1)"); q.addColorStop(.4, "rgba(255,255,255,.45)"); q.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = q; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();
  function cloud(n, color, size) { const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n*3), 3)); const m = new THREE.PointsMaterial({map: dotT, color, size, transparent: true, opacity: 0, depthWrite: false, sizeAttenuation: true}); const p = new THREE.Points(g, m); p.frustumCulled = false; scene.add(p); p.seed = Array.from({length: n}, () => [rnd(), rnd(), rnd(), rnd()]); return p; }
  const mist = cloud(2600, "#ffffff", .2), cold = cloud(420, "#7fd0ff", .1), stale = cloud(420, "#ffb27a", .1);
  function fly(p, time, speed, path) { const a = p.geometry.attributes.position, o = V(0, 0, 0); p.seed.forEach((s, i) => { path((time*speed+s[0])%1, s, i, o); a.setXYZ(i, o.x, o.y, o.z); }); a.needsUpdate = true; }

  // Signal pulses from sensors to controller to machines
  const pulses = []; const pulse = (pts, color) => { const c = new THREE.CatmullRomCurve3(pts, false, "catmullrom", .05), m = new THREE.MeshBasicMaterial({color, transparent: true, toneMapped: false}); const b = Array.from({length: 7}, () => { const s = new THREE.Mesh(new THREE.SphereGeometry(.035, 10, 8), m); scene.add(s); return s; }); const g = new THREE.Mesh(new THREE.TubeGeometry(c, 90, .009, 6), new THREE.MeshBasicMaterial({color, transparent: true, opacity: .4, toneMapped: false})); scene.add(g); pulses.push({c, b, g, m}); };
  const hub = V(-4.32, 1.8, 1.35), trunk = V(-4.3, 2.86, .4);
  for (const p of [parts.climate, parts.co2, parts.climate2]) pulse([p, V(p.x, 2.84, -.36), V(-4.2, 2.84, -.36), trunk, hub], "#48e0a4");
  for (const p of [parts.fans, V(.7, 2.76, -.4), parts.cooler]) pulse([hub, trunk, V(Math.min(p.x, -4+.2), 2.8, -.5), V(p.x, 2.8, -.5), p], "#ff9d4d");

  // Lights
  const sun = new THREE.DirectionalLight("#ffe9c8", 2.5); sun.position.set(6, 9, 8); sun.castShadow = true; sun.shadow.mapSize.set(opt.record ? 3072 : 2048, opt.record ? 3072 : 2048); sun.shadow.bias = -.0004; sun.shadow.normalBias = .02; sun.shadow.radius = 4;
  Object.assign(sun.shadow.camera, {left: -7, right: 7, top: 6, bottom: -5, near: 1, far: 26}); scene.add(sun); renderer.shadowMap.autoUpdate = false; renderer.shadowMap.needsUpdate = true;
  const fill = new THREE.DirectionalLight("#9cc6ff", .55); fill.position.set(-7, 5, 6); scene.add(fill); scene.add(new THREE.HemisphereLight("#eaf3ea", "#1d2b23", .3));

  const state = {crop: "oyster", spawn: 1, grow: 1, act: [.3, .3, .3], light: 1, signal: 0, time: 0, fanAngle: 0, water: 1};
  let key = "";
  function crops() {
    const {crop, grow, spawn} = state, k = [crop, grow.toFixed(3), spawn.toFixed(3)].join(); if (k === key) return; key = k; renderer.shadowMap.needsUpdate = true;
    const mush = crop in KINDS; bags.visible = myc.visible = crop === "oyster"; bags2.visible = casing.visible = mush && crop !== "oyster"; trays.visible = soil.visible = !mush; mycM.opacity = Math.min(.86, spawn*.86);
    for (const n in sets) sets[n].c.visible = sets[n].s.visible = n === crop && grow > .01;
    leaves.visible = leaves2.visible = !mush; petals.visible = stigs.visible = crop === "saffron";
    if (mush) {
      const {c, s} = sets[crop], K = KINDS[crop];
      buds.forEach((u, i) => {
        const g = Math.max(0, Math.min(1, (grow-u.d)/(1-u.d))), e = g*g*(3-2*g); let z = Math.max(1e-4, K.size*u.s*(.12+.88*e)*(g > 0 ? 1 : 0)); const L = crop === "oyster" ? .06*e+.01 : (crop === "milky" ? .12 : .035)*e+.008;
        let pos, dir;
        if (crop === "oyster") { const r = .155; pos = V(u.x+Math.sin(u.a)*r, u.y, u.z+Math.cos(u.a)*r); dir = V(Math.sin(u.a), u.tilt, Math.cos(u.a)).normalize(); }
        else { pos = V(u.x+u.ox*1.25, spots[u.b][1]+.232, u.z+u.oz); dir = V(u.ox*1.6, 1, u.oz*1.6+.15).normalize(); }
        Q.setFromUnitVectors(V(0, 1, 0), dir); const tip = pos.clone().addScaledVector(dir, L); if (crop === "oyster") { tip.x += Math.sin(u.a)*u.out*e; tip.z += Math.cos(u.a)*u.out*e; } else if (!u.top && i%2) z = 1e-5;
        M.compose(tip, Q, crop === "oyster" ? V(z*1.22, z*.85, z*1.02) : V(z, z, z)); c.setMatrixAt(i, M); M.compose(tip, Q, V(z*.75+.002*e, L*1.25, z*.75+.002*e)); s.setMatrixAt(i, M);
      });
      c.instanceMatrix.needsUpdate = s.instanceMatrix.needsUpdate = true;
    } else leafAt.forEach((u, i) => {
      const g = Math.max(.001, grow)*u.s, off = V(0, 0, 0);
      const spec = crop === "lettuce" ? [.075, .05, .03] : crop === "saffron" ? [.006, .075, .012] : [.04, .016, .028], h = crop === "microgreens" ? .055+.03*u.s : crop === "saffron" ? .06 : .045;
      E.set(crop === "lettuce" ? .7*Math.sin(u.r) : .12*Math.sin(u.r), u.r, crop === "lettuce" ? .7*Math.cos(u.r) : .15*Math.cos(u.r)); Q.setFromEuler(E);
      const vis = crop === "saffron" ? .8 : 1; M.compose(V(u.x, u.y+h*g, u.z).add(off), Q, V(spec[0]*g*vis, spec[1]*g, spec[2]*g)); (leaves).setMatrixAt(i, M); M.compose(V(u.x+.02, u.y+h*g*.8, u.z+.02), Q, V(spec[0]*g*.8, spec[1]*g*.9, spec[2]*g)); leaves2.setMatrixAt(i, M);
      const f = crop === "saffron" && u.j%3 === 0 ? g*.045 : 1e-5; Q.setFromEuler(E.set(Math.PI, u.r, 0)); M.compose(V(u.x, u.y+.15*g, u.z), Q, V(f, f*.95, f)); petals.setMatrixAt(i, M); M.compose(V(u.x, u.y+.195*g, u.z), Q.identity(), V(f, f*1.1, f)); stigs.setMatrixAt(i, M);
      for (const m of [leaves, leaves2, petals, stigs]) m.instanceMatrix.needsUpdate = true;
    });
  }
  function render(dt) {
    const s = state, [f, m, q] = s.act; s.time += dt; s.fanAngle -= dt*(f > .01 ? 2+f*16 : 0); fans.forEach(x => x.rotation.z = s.fanAngle);
    crops(); ledM.emissiveIntensity = s.light*2.2; lamps.forEach(l => l.intensity = s.light*3.2); water.scale.y = Math.max(.03, s.water); water.position.y = .03+.35*s.water;
    mist.material.opacity = m > .01 ? .2+m*.6 : 0; fly(mist, s.time, .32, (u, r, i, o) => { const n = noz[i%8], a = r[1]*6.28, d = (.1+r[2]*.75)*u; o.set(n.x+Math.cos(a)*d, n.y-u*1.25-u*u*.5*r[3], n.z+Math.sin(a)*d*1.5+(i%2 ? .5 : -.35)*u); });
    cold.material.opacity = q > .03 ? .15+q*.55 : 0; fly(cold, s.time, .22, (u, r, i, o) => o.set(-4.1+u*3.4, 2.25-u*1.3-u*u*.4*r[3], -.4+(r[1]-.5)*(1+u*2.4)));
    stale.material.opacity = f > .02 ? .12+f*.6 : 0; fly(stale, s.time, .2+f*.2, (u, r, i, o) => { const e = u*u; o.set((1-e)*(r[1]*6-2)+e*(i%2 ? 2.7 : 3.75), .4+r[2]*1.4*(1-e)+e*2.05, (1-e)*(r[3]*3-1.2)-e*2.45); });
    pulses.forEach((p, j) => { const on = s.signal*(j < 3 ? 1 : Math.max(.12, s.act[j-3])); p.g.visible = on > .02; p.m.opacity = Math.min(1, on*1.4); p.g.material.opacity = .4*on; p.b.forEach((b, i) => { b.visible = on > .02; b.position.copy(p.c.getPointAt((s.time*.22+i/7)%1)); }); });
    renderer.render(scene, camera);
  }
  drawScreen();
  const size = (w, h, r = 1) => { renderer.setPixelRatio(r); renderer.setSize(w, h, false); camera.aspect = w/h; camera.updateProjectionMatrix(); };
  const project = p => { const v = p.clone().project(camera); return [(v.x+1)/2, (1-v.y)/2, v.z < 1]; };
  return {renderer, scene, camera, state, parts, render, size, project, drawScreen};
}
