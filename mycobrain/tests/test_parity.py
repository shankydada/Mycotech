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
from mycobrain.shield import shield
from mycobrain.twin import DT, Twin, outdoor, physics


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


if __name__ == "__main__":
    unittest.main()
