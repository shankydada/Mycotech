// Replays recorded sensor bytes through demo/lab.js for test_parity.py.
const L = require("../demo/lab.js"), jobs = JSON.parse(require("fs").readFileSync(0));
console.log(JSON.stringify(jobs.map(run => { const d = new L.Driver(); return run.map((f, k) => {
  const r = d.read(f); return [r.climate, r.co2, ["A", "B", "co2", "light"].map(n => r.state[n]), L.fallback(r.climate, [18, 24, 85, 95, 1000], k % 2 === 0)]; }); })));
