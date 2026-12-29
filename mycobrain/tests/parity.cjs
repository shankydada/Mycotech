// Replays recorded inputs through engine.js and prints its answers for test_parity.py.
const fs = require("fs"), path = require("path"), M = require("../demo/engine.js");
const W = n => JSON.parse(fs.readFileSync(path.join(__dirname, "../weights", n+".json")));
const {steps, p, band, hours, gas} = JSON.parse(fs.readFileSync(0));
const net = W("controller").layers, lrn = new M.Learner(W("room_model")), det = new M.Detector(W("faults"));
let mem = null, st = null, out = [];
steps.forEach((s, i) => {
  const light = s.hour >= 7 && s.hour < 7+hours ? 1 : 0, clock = M.clockOf(s.hour, light);
  if (!mem) { mem = new M.Memory(s.y); st = s.st; }
  lrn.update(s.y);
  const x = mem.observe(s.y, band, s.hour, light), first = M.brain(net, x);
  const {act} = M.shield(lrn.improve(s.y, band, first, clock), s.y, band);
  lrn.commit(s.y, act, clock); mem.record(act); det.push(s.y, band, act, s.hour);
  for (let k = 0; k < 5; k++) st = M.physics(st, p, act, s.out[k], gas, s.light[k]).st;
  out.push({first, act, st, feat: i >= 24 ? det.features() : null, p: i >= 24 ? (det.check(), det.p) : null, w: lrn.w[1]});
});
console.log(JSON.stringify(out));
