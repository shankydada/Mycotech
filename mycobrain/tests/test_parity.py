"""The browser demo must be the same AI as the Python one, not a look-alike."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path
import numpy as np

from mycobrain.faults import WINDOW, signals, summary
from mycobrain.features import Memory
from mycobrain.learner import Learner, clock_of
from mycobrain.net import Brain, forward, load
from mycobrain.recipes import RECIPES
from mycobrain.sensorbus import FAULTS, Bus, Driver, fallback
from mycobrain.shield import shield
from mycobrain.twin import DT, Twin, outdoor, physics


NAME = {"probe A": "A", "probe B": "B", "co2": "co2", "light": "light"}


@unittest.skipUnless(shutil.which("node"), "Node.js not installed")
class Parity(unittest.TestCase):
    def test_same_numbers(self):
        tw, i = Twin(1, 77), np.arange(1)
        stage = RECIPES["oyster"][2][2:]
        tw.set_stage(i, stage)
        tw.month[:] = 3
        tw.place(i)
        mem, brain, lrn = Memory(1), Brain(), Learner(1, load("room_model"))
        net, buf = load("faults")["layers"], np.zeros((9, 1, WINDOW))
        y = tw.sense()
        mem.reset(i, y)
        steps, mine = [], []
        for k in range(300):
            hour = tw.hour()
            clock = clock_of(tw)
            lrn.update(y)
            first = brain(mem.observe(y, tw.band, hour, tw.light()))
            act, _ = shield(lrn.improve(y, tw.band, first, clock), y, tw.band)
            lrn.commit(y, act, clock)
            buf = np.concatenate([buf[:, :, 1:], signals(y, tw.band, act, hour)[:, :, None]], 2)
            rec = dict(y=y[:, 0].tolist(), hour=float(hour[0]), st=tw.st[:, 0].tolist(), out=[], light=[])
            for _ in range(5):
                o = outdoor(tw.month, tw.hour(), tw.dt, tw.drh)
                rec["out"].append(o[:, 0].tolist())
                rec["light"].append(float(tw.light()[0]))
                tw.st, _, _ = physics(tw.st, tw.p, act, o, tw.gas, tw.light())
                tw.minute += DT/60
            mem.record(act)
            steps.append(rec)
            f = summary(buf)
            z = forward(net, f.T)[0]
            pr = np.exp(z-z.max())
            mine.append((first[:, 0], act[:, 0], tw.st[:, 0], f[:, 0], pr/pr.sum(), lrn.w[0, 1].copy()))
            y = tw.sense()
        job = dict(steps=steps, p=tw.p[:, 0].tolist(), band=tw.band[:, 0].tolist(), hours=stage[5], gas=stage[6])
        r = subprocess.run(["node", str(Path(__file__).with_name("parity.cjs"))], input=json.dumps(job),
                           capture_output=True, text=True, check=True)
        for k, (js, py) in enumerate(zip(json.loads(r.stdout), mine)):
            for name, v in zip(("first", "act", "st", "feat", "p", "w"), py):
                if js[name] is not None:
                    np.testing.assert_allclose(js[name], v, rtol=1e-6, atol=1e-6, err_msg=f"{name} at {k}")

    def test_sensor_driver(self):
        """The same sensor bytes must give the same verdict in the browser and on the Pi."""
        rng, jobs, want = np.random.default_rng(4), [], []
        for kind in FAULTS:
            for name in Bus.ADDRESS:
                bus, drv, run, ans = Bus(rng), Driver(), [], []
                for k in range(40):
                    if k == 5:
                        bus.fault[name] = kind
                    fr = bus.frames(22+rng.normal(0, .3), 88+rng.normal(0, 2), 900+rng.normal(0, 40), 450)
                    climate, co2, state = drv.read(fr)
                    safe = fallback(climate, [18, 24, 85, 95, 1000], k % 2 == 0)
                    run.append({NAME[n]: list(f) if f else None for n, f in fr.items()})
                    ans.append([list(climate) if climate else None, co2, [state[n] for n in NAME], safe])
                jobs.append(run)
                want.append(ans)
        r = subprocess.run(["node", str(Path(__file__).with_name("parity_bus.cjs"))], input=json.dumps(jobs),
                           capture_output=True, text=True, check=True)
        for got, ans in zip(json.loads(r.stdout), want):
            for g, w in zip(got, ans):
                self.assertEqual(g[2], w[2])
                for i in (0, 1, 3):
                    self.assertEqual(g[i] is None, w[i] is None)
                    if w[i] is not None:
                        np.testing.assert_allclose(g[i], w[i], atol=1e-9)


if __name__ == "__main__":
    unittest.main()
