// Cinematic layer for the film: glow, blueprint build-up, airflow, fields, a 3D view of the
// real network, mycelium growth and a farm of rooms. The website does not load this file.
import {THREE} from "./scene.js";
import {EffectComposer} from "three/addons/postprocessing/EffectComposer.js";
import {RenderPass} from "three/addons/postprocessing/RenderPass.js";
import {UnrealBloomPass} from "three/addons/postprocessing/UnrealBloomPass.js";
import {OutputPass} from "three/addons/postprocessing/OutputPass.js";
import {ShaderPass} from "three/addons/postprocessing/ShaderPass.js";

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const rng = s => () => { s = s+0x6D2B79F5|0; let t = Math.imul(s^s>>>15, 1|s); t = t+Math.imul(t^t>>>7, 61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
const glow = (color, o = {}) => new THREE.MeshBasicMaterial({color, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, fog: false, ...o});

export function createFX(R, net, w, h) {
  const {scene, camera, renderer, G, parts} = R, rnd = rng(5), fx = {};
  const comp = new EffectComposer(renderer, new THREE.WebGLRenderTarget(w, h, {type: THREE.HalfFloatType, samples: 4}));
  const bloom = new UnrealBloomPass(new THREE.Vector2(w/2, h/2), .42, .55, .86);
  comp.setSize(w, h); comp.addPass(new RenderPass(scene, camera)); comp.addPass(bloom); comp.addPass(new OutputPass());
  // Grade: teal shadows, warm highlights, soft vignette, a diagonal light leak.
  const grade = new ShaderPass({uniforms: {tDiffuse: {value: null}, alarm: {value: 0}, dim: {value: 0}, leak: {value: .1}}, vertexShader: "varying vec2 q;void main(){q=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: `uniform sampler2D tDiffuse;uniform float alarm,dim,leak;varying vec2 q;void main(){vec3 c=texture2D(tDiffuse,q).rgb;float l=dot(c,vec3(.299,.587,.114));
      c=mix(c,c*vec3(.86,1.05,1.06),(1.-l)*.55);c=mix(c,c*vec3(1.07,1.,.9),l*.6);c=mix(vec3(l),c,1.12);c=(c-.5)*1.07+.5;
      c+=leak*vec3(1.,.52,.18)*pow(max(0.,q.x*.75+q.y*.6-.62),2.)*1.5;c+=leak*vec3(.06,.75,.65)*pow(max(0.,1.-q.x*1.2-q.y*.4),2.)*.55;
      float v=distance(q,vec2(.5))*1.18;c*=1.-.62*v*v*v;c=mix(c,vec3(l*1.05,l*.22,l*.14)+vec3(.12,.0,.0),alarm*(.18+.5*smoothstep(.35,.85,v)));gl_FragColor=vec4(max(c,0.)*(1.-dim),1.);}`});
  comp.addPass(grade); R.draw = () => comp.render(); Object.assign(fx, {bloom, grade: grade.uniforms, comp});

  // Blueprint: a glowing wireframe on one side of a moving plane, the solid room on the other.
  renderer.localClippingEnabled = true;
  const solidCut = new THREE.Plane(V(-1, 0, 0), 99), wireCut = new THREE.Plane(V(1, 0, 0), -99), blue = new THREE.Group(); scene.add(blue);
  const lineM = new THREE.LineBasicMaterial({color: "#4df0c8", transparent: true, opacity: .5, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, clippingPlanes: [wireCut], fog: false});
  const pos = [], m4 = new THREE.Matrix4(), v = V(0, 0, 0); G.updateMatrixWorld(true);
  G.traverse(o => { if (!o.isMesh || o.geometry.type === "PlaneGeometry") return; const many = o.isInstancedMesh; if (many && o !== R.bags) return;
    const e = new THREE.EdgesGeometry(o.geometry, many ? 34 : 24).attributes.position; if (e.count > 6000) return;
    for (let k = 0; k < (many ? o.count : 1); k++) { if (many) { o.getMatrixAt(k, m4); m4.premultiply(o.matrixWorld); } else m4.copy(o.matrixWorld); for (let i = 0; i < e.count; i++) { v.fromBufferAttribute(e, i).applyMatrix4(m4); pos.push(v.x, v.y, v.z); } } });
  const bg = new THREE.BufferGeometry(); bg.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); blue.add(new THREE.LineSegments(bg, lineM));
  const scan = new THREE.Mesh(new THREE.PlaneGeometry(5.9, 3.5), new THREE.ShaderMaterial({transparent: true, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: {k: {value: 1}}, vertexShader: "varying vec2 q;void main(){q=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}", fragmentShader: "varying vec2 q;uniform float k;void main(){vec2 g=abs(fract(q*vec2(24.,14.))-.5);float l=smoothstep(.46,.5,max(g.x,g.y));float e=smoothstep(.985,1.,max(abs(q.x*2.-1.),abs(q.y*2.-1.)));gl_FragColor=vec4(vec3(.3,1.,.8),k*(.05+.16*l+.9*e));}"}));
  scan.rotation.y = Math.PI/2; scan.position.set(0, 1.5, 0); scene.add(scan);
  const clipped = new Set(); G.traverse(o => o.material && [o.material].flat().forEach(m => clipped.add(m)));
  fx.build = x => { const on = x < 4.9; blue.visible = scan.visible = on; for (const m of clipped) if (!!m.clippingPlanes?.length !== on) { m.clippingPlanes = on ? [solidCut] : []; m.needsUpdate = true; } solidCut.constant = x; wireCut.constant = -x; scan.position.x = x; };

  // Airflow: streamlines with light running along them.
  const flowM = (a, b) => new THREE.ShaderMaterial({transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: {t: {value: 0}, k: {value: 0}, a: {value: new THREE.Color(a)}, b: {value: new THREE.Color(b)}},
    vertexShader: "attribute float s;varying vec2 q;varying float o;void main(){q=uv;o=s;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: "varying vec2 q;varying float o;uniform float t,k;uniform vec3 a,b;void main(){float p=fract(q.x*1.6-t*.42+o);float d=smoothstep(.0,.75,p)*smoothstep(1.,.93,p);float e=smoothstep(0.,.08,q.x)*smoothstep(1.,.9,q.x);gl_FragColor=vec4(mix(a,b,q.x)*(1.+d),k*e*(.10+.85*d));}"});
  const streams = (paths, mat, r = .008) => { const g = new THREE.Group(); for (const p of paths) { const q = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(p), 70, r, 5); q.setAttribute("s", new THREE.BufferAttribute(new Float32Array(q.attributes.position.count).fill(rnd()), 1)); g.add(new THREE.Mesh(q, mat)); } scene.add(g); return g; };
  const coldM = flowM("#5fd8ff", "#39f0c0"), warmM = flowM("#ff7a3c", "#ffd08a"), J = (a, k) => a+(rnd()-.5)*k;
  const coldS = streams(Array.from({length: 30}, () => { const z = J(-.4, 3.4), y = J(1.5, 1.7); return [V(-4.1, 2.25, J(-.4, .9)), V(-3.3, 1.95, J(-.3, 1.4)), V(-1.9, y, z), V(-.2, y-.15+J(0, .3), z+J(0, .5)), V(1.5, y+J(0, .4), z+J(0, .5))]; }), coldM);
  const warmS = streams(Array.from({length: 34}, (_, i) => { const x = i%2 ? 2.7 : 3.75, z = J(-.1, 3.2), y = J(.95, 1.3); return [V(J(-2, 3), y, z), V(J(.2, 1.4), y+J(.2, .4), z*.8), V(J(1.9, .8), J(1.9, .5), z*.35-.6), V(J(x, .35), J(2.4, .25), -1.7), V(J(x, .3), J(2.45, .3), -2.5), V(J(x, .7), J(2.6, .5), -3.6), V(J(x, 1.6), J(3.1, .9), -5)]; }), warmM);
  fx.flow = (t, c, w) => { coldM.uniforms.t.value = warmM.uniforms.t.value = t; coldM.uniforms.k.value = c; warmM.uniforms.k.value = w; coldS.visible = c > .01; warmS.visible = w > .01; };

  // Measured-field look: three translucent sheets with moving contours. Illustrative only.
  const fieldM = new THREE.ShaderMaterial({transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: {t: {value: 0}, k: {value: 0}}, vertexShader: "varying vec3 p;void main(){p=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}",
    fragmentShader: `varying vec3 p;uniform float t,k;vec3 ramp(float x){return x<.33?mix(vec3(.02,.35,.75),vec3(.05,.85,.75),x*3.):x<.66?mix(vec3(.05,.85,.75),vec3(.95,.85,.3),(x-.33)*3.):mix(vec3(.95,.85,.3),vec3(1.,.36,.12),(x-.66)*3.);}
      void main(){float f=.5+.24*sin(p.x*.75+t*.35+sin(p.z*1.1+t*.2))+.15*sin(p.z*1.7-t*.4+p.x*.4)+.13*(p.y-1.3);float c=abs(fract(f*9.)-.5);float l=smoothstep(.45,.5,c);float e=smoothstep(4.45,3.6,abs(p.x))*smoothstep(2.6,2.,abs(p.z));gl_FragColor=vec4(ramp(clamp(f,0.,1.))*(1.+l*.9),k*e*(.17+.5*l));}`});
  const field = new THREE.Group(); for (const y of [.36, 1.0, 1.64]) { const m = new THREE.Mesh(new THREE.PlaneGeometry(9, 5.2), fieldM); m.rotation.x = -Math.PI/2; m.position.y = y; field.add(m); } scene.add(field);
  fx.field = (t, k) => { field.visible = k > .01; fieldM.uniforms.t.value = t; fieldM.uniforms.k.value = k; };
  // Sensor pings
  const rings = [parts.climate, parts.co2, parts.climate2].flatMap((p, j) => [0, 1, 2].map(i => { const m = new THREE.Mesh(new THREE.TorusGeometry(1, .012, 6, 64), glow(j === 1 ? "#ffb060" : "#55f0c4")); m.position.copy(p); m.rotation.x = Math.PI/2; m.o = i/3+j*.13; scene.add(m); return m; }));
  fx.ping = (t, k) => rings.forEach(m => { const u = (t*.38+m.o)%1; m.visible = k > .01; m.scale.setScalar(.08+u*.95); m.material.opacity = k*(1-u)**2*.9; });

  // The network itself: real layer sizes, strongest real weights, live activations from a simulated day.
  const N = new THREE.Group(), O = V(0, 40, 0); N.position.copy(O); N.scale.setScalar(.84); scene.add(N); N.visible = false;
  const grid = (n, c, x, s) => Array.from({length: n}, (_, i) => V(x, ((c-1)/2-Math.floor(i/c))*s, ((i%c)-(c-1)/2)*s));
  const L = [grid(25, 5, -4.2, .62), grid(64, 8, -1.4, .44), grid(64, 8, 1.4, .44), [V(4.2, 1.15, 0), V(4.2, 0, 0), V(4.2, -1.15, 0)]];
  const orbs = L.map((a, j) => { const m = new THREE.InstancedMesh(new THREE.SphereGeometry(j === 3 ? .27 : j ? .088 : .12, 20, 14), new THREE.MeshBasicMaterial({color: "#ffffff", toneMapped: false}), a.length); a.forEach((p, i) => { m.setMatrixAt(i, m4.makeTranslation(p.x, p.y, p.z)); m.setColorAt(i, new THREE.Color("#fff")); }); m.frustumCulled = false; N.add(m); return m; });
  const halo = L.map((a, j) => { const m = new THREE.InstancedMesh(new THREE.SphereGeometry(j === 3 ? .46 : j ? .15 : .2, 16, 12), glow("#ffffff", {opacity: .22}), a.length); a.forEach((p, i) => { m.setMatrixAt(i, m4.makeTranslation(p.x, p.y, p.z)); m.setColorAt(i, new THREE.Color("#fff")); }); m.frustumCulled = false; N.add(m); return m; });
  const edges = []; net.layers.forEach((q, j) => { const W = q[0], all = []; W.forEach((r, a) => r.forEach((w, b) => all.push([b, a, w]))); all.sort((a, b) => Math.abs(b[2])-Math.abs(a[2])); const max = Math.abs(all[0][2]); all.slice(0, [420, 620, 150][j]).forEach(([b, a, w]) => edges.push({j, b, a, w: w/max, o: rnd()})); });
  const SEG = 10, ep = new Float32Array(edges.length*SEG*6), ec = new Float32Array(edges.length*SEG*6);
  edges.forEach((e, i) => { const A = L[e.j][e.b], B = L[e.j+1][e.a], P = u => { const s = u*u*(3-2*u); return [A.x+(B.x-A.x)*u, A.y+(B.y-A.y)*s, A.z+(B.z-A.z)*s]; }; for (let k = 0; k < SEG; k++) { ep.set(P(k/SEG), (i*SEG+k)*6); ep.set(P((k+1)/SEG), (i*SEG+k)*6+3); } });
  const eg = new THREE.BufferGeometry(); eg.setAttribute("position", new THREE.BufferAttribute(ep, 3)); eg.setAttribute("color", new THREE.BufferAttribute(ec, 3)); const el = new THREE.LineSegments(eg, new THREE.LineBasicMaterial({vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, fog: false})); el.frustumCulled = false; N.add(el);
  const pos1 = [.12, 1, .68], neg1 = [1, .5, .16], col = new THREE.Color(), lo = new THREE.Color("#0e3a3a"), hiP = new THREE.Color("#6dffd2"), hiN = new THREE.Color("#ffa455"), out = ["#7cc7ff", "#6dffd2", "#ffb25e"].map(c => new THREE.Color(c));
  fx.netPos = (j, i) => L[j][i].clone().multiplyScalar(.84).add(O);
  fx.network = (t, s) => { N.visible = !!s; if (!s) return; const act = [s.x.map(v => v/2.5), s.h1, s.h2, s.act.map(v => v*1.0)];
    act.forEach((a, j) => { a.forEach((v, i) => { const k = Math.min(1, Math.abs(v)); if (j === 3) col.copy(lo).lerp(out[i], .25+.75*k); else col.copy(lo).lerp(v >= 0 ? hiP : hiN, k**.8); orbs[j].setColorAt(i, col); halo[j].setColorAt(i, col); }); orbs[j].instanceColor.needsUpdate = halo[j].instanceColor.needsUpdate = true; });
    edges.forEach((e, i) => { const src = act[e.j][e.b], str = Math.min(1, Math.abs(e.w*src)*1.6), c = e.w*src >= 0 ? pos1 : neg1; for (let k = 0; k < SEG; k++) for (let q = 0; q < 2; q++) { const u = (k+q)/SEG, d = ((e.j+u)/3-t*.32+e.o*.16)%1, p = Math.max(0, 1-Math.abs((d < 0 ? d+1 : d)-.5)*7), b = .035+str*(.16+1.05*p); ec.set([c[0]*b, c[1]*b, c[2]*b], (i*SEG+k)*6+q*3); } }); eg.attributes.color.needsUpdate = true; };

  // Mycelium: threads that branch and creep over the three bags in the close-up.
  const threads = [], focus = [[-.48], [-.06], [.36]].map(([x]) => V(x, 1.09, .75)), prof = y => y < .05 ? .13+y*.7 : y < .2 ? .166+(y-.05)*.05 : y < .33 ? .1735-(y-.2)*.09 : .162-(y-.33)*.95;
  focus.forEach((c, b) => { const tips = Array.from({length: 26}, (_, i) => ({a: rnd()*6.28, y: .03+rnd()*.34, d: rnd()*6.28, t: rnd()*.35, n: 0})); while (tips.length && threads.length < 5200*(b+1)) { const p = tips.shift(), a0 = p.a, y0 = p.y; p.d += (rnd()-.5)*.9; p.a += Math.cos(p.d)*.05; p.y += Math.sin(p.d)*.0085; p.t += .0085; if (p.y < .012 || p.y > .395 || p.t > 1) continue; const S = (a, y) => { const r = prof(y)+.0025; return [c.x+Math.sin(a)*r, c.y+y, c.z+Math.cos(a)*r]; }; threads.push([p.t, ...S(a0, y0), ...S(p.a, p.y)]); p.n++; tips.push(p); if (rnd() < .06 && tips.length < 210) tips.push({...p, d: p.d+(rnd() < .5 ? 1 : -1)*(.6+rnd()*.7)}); } });
  threads.sort((a, b) => a[0]-b[0]); const mg = new THREE.BufferGeometry(); mg.setAttribute("position", new THREE.Float32BufferAttribute(threads.flatMap(q => q.slice(1)), 3)); const mM = new THREE.LineBasicMaterial({color: "#fffdf2", transparent: true, opacity: .75}), ml = new THREE.LineSegments(mg, mM); ml.frustumCulled = false; scene.add(ml);
  fx.mycelium = (u, k) => { ml.visible = u > 0 && k > .01; mM.opacity = k; let n = 0; while (n < threads.length && threads[n][0] < u) n++; mg.setDrawRange(0, n*2); };

  // Farm: many rooms on one platform.
  const farm = new THREE.Group(); farm.visible = false; scene.add(farm); const cells = []; for (let i = -4; i <= 4; i++) for (let k = -4; k <= 2; k++) if (i || k) cells.push([i*13, k*10-.0]);
  const box = new THREE.BoxGeometry(9.3, 3, 5.4), eb = new THREE.EdgesGeometry(box).attributes.position, fp = []; cells.forEach(([x, z]) => { for (let i = 0; i < eb.count; i++) fp.push(eb.getX(i)+x, eb.getY(i)+1.5, eb.getZ(i)+z); for (let r = -1; r < 2; r += 1.7) for (let b = 0; b < 5; b++) { const X = x-3.3+b*1.62, Z = z+r; fp.push(X-.6, .1, Z, X-.6, 2.1, Z, X+.6, .1, Z, X+.6, 2.1, Z, X-.6, 1, Z, X+.6, 1, Z, X-.6, 1.7, Z, X+.6, 1.7, Z); } });
  const fg = new THREE.BufferGeometry(); fg.setAttribute("position", new THREE.Float32BufferAttribute(fp, 3)); farm.add(new THREE.LineSegments(fg, new THREE.LineBasicMaterial({color: "#5fffd6", transparent: true, opacity: .8, toneMapped: false, fog: false})));
  const fill = new THREE.InstancedMesh(box, new THREE.MeshBasicMaterial({color: "#1fae88", transparent: true, opacity: .13, depthWrite: false, toneMapped: false, fog: false}), cells.length); cells.forEach(([x, z], i) => fill.setMatrixAt(i, m4.makeTranslation(x, 1.5, z))); fill.frustumCulled = false; farm.add(fill);
  const arcM = flowM("#39f0c0", "#ffc070"); const arcs = streams(cells.map(([x, z]) => { const d = Math.hypot(x, z); return [V(x, 3.1, z), V(x*.72, 3.2+d*.09, z*.72), V(x*.28, 3.2+d*.09, z*.28), V(-1, 3.2, 0)]; }), arcM, .03);
  fx.farm = (t, k) => { farm.visible = arcs.visible = k > .01; arcM.uniforms.t.value = t*.8; arcM.uniforms.k.value = k*.9; };

  // Dust in the light, alarm lamp, and hidden defaults
  const dg = new THREE.BufferGeometry(), D = Array.from({length: 420}, () => [rnd(), rnd(), rnd(), rnd()]); dg.setAttribute("position", new THREE.BufferAttribute(new Float32Array(D.length*3), 3)); const dust = new THREE.Points(dg, new THREE.PointsMaterial({color: "#ffe2b8", size: .018, transparent: true, opacity: .5, depthWrite: false, blending: THREE.AdditiveBlending})); dust.frustumCulled = false; scene.add(dust);
  fx.dust = t => { const a = dg.attributes.position; D.forEach((d, i) => a.setXYZ(i, -4.4+((d[0]+t*.006*(d[3]+.3))%1)*9, .1+((d[1]+t*.008)%1)*2.8, -2.4+d[2]*5+Math.sin(t*.4+d[3]*9)*.1)); a.needsUpdate = true; };
  const red = new THREE.PointLight("#ff2a12", 0, 14, 1.3); red.position.set(3.1, 2.3, -1.6); scene.add(red);
  fx.alarm = k => { red.intensity = k*13; grade.uniforms.alarm.value = k*.55; };
  // The room is hidden while the camera is inside the network.
  fx.stage = net => { G.visible = !net; for (const m of [...R.clouds, dust, R.ground]) m.visible = !net; if (net) for (const p of R.pulses) { p.g.visible = false; p.b.forEach(b => b.visible = false); } };
  return fx;
}
