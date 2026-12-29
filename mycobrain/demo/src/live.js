// Interactive version of the room for the website.
import {createRoom, THREE} from "./scene.js";
import {OrbitControls} from "three/addons/controls/OrbitControls.js";
const V = (...a) => new THREE.Vector3(...a);
const VIEWS = {
  room: [[8.6, 4.6, 9], [-.6, 1.0, .3]], crop: [[-.2, 1.65, 2.7], [-.3, 1.28, .7]],
  sensors: [[4.3, 1.8, .15], [.4, 1.5, -.42]], controller: [[-2.2, 1.7, 1.9], [-4.4, 1.5, 1.2]], fans: [[4.4, 2.6, 1.0], [3.1, 2.3, -2.4]],
};
export function mount(canvas) {
  const r = createRoom(canvas), c = new OrbitControls(r.camera, canvas); let goal = null, wide = 1;
  Object.assign(c, {enableDamping: true, enablePan: false, minDistance: 1.6, maxDistance: 17, maxPolarAngle: 1.52, minAzimuthAngle: -.35, maxAzimuthAngle: 1.75, enableZoom: false});
  const put = n => VIEWS[n].map((p, i) => { const v = V(...p); if (n === "room" && i === 0) v.sub(V(...VIEWS.room[1])).multiplyScalar(wide).add(V(...VIEWS.room[1])); return v; });
  const fit = () => { const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return; wide = Math.max(1, 1.5/(w/h)); c.maxDistance = 17*wide; r.size(w, h, Math.min(devicePixelRatio, 1.75)); };
  fit(); const [p, l] = put("room"); r.camera.position.copy(p); c.target.copy(l);
  c.addEventListener("start", () => goal = null);
  const ro = new ResizeObserver(fit); ro.observe(canvas);
  return {state: r.state, parts: r.parts, project: r.project, drawScreen: r.drawScreen,
    view(n) { goal = put(n); },
    frame(dt) { if (goal) { const k = 1-Math.exp(-dt*3.2); r.camera.position.lerp(goal[0], k); c.target.lerp(goal[1], k); if (r.camera.position.distanceTo(goal[0]) < .02) goal = null; } c.update(); r.render(dt); }};
}
