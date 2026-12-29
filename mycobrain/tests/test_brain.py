import csv
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np

from mycobrain.edge import Controller
from mycobrain.learner import Learner
from mycobrain.net import load
from mycobrain.recipes import RECIPES, UNSEEN
from mycobrain.shield import SensorCheck, shield
from mycobrain.twin import Twin, wsat

BAND = np.array([20, 26, 85, 93, 1000.])[:, None]
ROOT = Path(__file__).resolve().parents[2]


def col(*v):
    return np.array(v, float)[:, None]


class Physics(unittest.TestCase):
    def room(self, act, month=3, hours=6):
        tw = Twin(1, 0, spread=0)
        tw.set_stage(np.arange(1), RECIPES["oyster"][2][2:])
        tw.month[:], tw.minute[:] = month, 600
        tw.st[:, 0] = [24, 24, .88*wsat(24), 900, 1]
        for _ in range(hours*12):
            tw.step(col(*act))
        return tw.true()[:, 0]

    def test_known_directions(self):
        off, fan, mist, cool = (self.room(a) for a in ([0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]))
        self.assertLess(fan[2], 600)               # fans flush CO2
        self.assertGreater(off[2], 1500)           # a closed room fills with it
        self.assertLess(fan[1], off[1])            # dry April air lowers humidity
        self.assertGreater(mist[1], off[1])
        self.assertLess(mist[0], off[0])           # evaporation cools
        self.assertLess(cool[0], off[0]-5)

    def test_saturation_reference(self):
        self.assertAlmostEqual(float(wsat(25.0)), .0201, delta=.0002)      # psychrometric table

    def test_same_seed_same_room(self):
        a, b = Twin(5, 3), Twin(5, 3)
        np.testing.assert_array_equal(a.p, b.p)


class Safety(unittest.TestCase):
    def test_shield_beats_any_network_output(self):
        r = np.random.default_rng(0)
        for _ in range(3000):
            y = col(r.uniform(0, 45), r.uniform(5, 100), r.uniform(350, 5000))
            a = r.uniform(-5, 5, (3, 1))
            if r.random() < .1:
                a[r.integers(3)] = np.nan
            tank = bool(r.random() < .5)
            out, _ = shield(a, y, BAND, tank)
            self.assertTrue(np.isfinite(out).all() and (out >= 0).all() and (out <= 1).all())
            if not tank or y[1, 0] >= 96:
                self.assertEqual(out[1, 0], 0)
            if y[2, 0] > 2500:
                self.assertGreaterEqual(out[0, 0], .6)
            if y[0, 0] < 19.5:
                self.assertEqual(out[2, 0], 0)

    def test_bad_sensors_hand_back_control(self):
        c = Controller(RECIPES["oyster"][2])
        for bad in [(np.nan, 88, 800), (22, 130, 800), (22, 88, 0)]:
            self.assertIsNone(c.decide(bad, 12)["command"])
        check = SensorCheck()
        self.assertFalse(all(check.ok((22, 88, 800)) for _ in range(10)))   # frozen probe


class Learning(unittest.TestCase):
    def test_corrects_a_wrong_model(self):
        """A room whose cooler is twice as strong as expected is learned within a day."""
        prior = load("room_model")
        lrn, r = Learner(1, prior), np.random.default_rng(1)
        true = np.array(prior["w"])
        true[0, 6] *= 2
        for k in range(288):
            # A fresh room state each time, so no reading is ever stuck at a limit.
            y, a = col(r.uniform(16, 30), r.uniform(65, 95), r.uniform(500, 2000)), r.uniform(0, 1, (3, 1))
            lrn.commit(y, a, (np.sin(k/46), np.cos(k/46), 1.))
            lrn.update(y+(true@lrn.last[0])*col(1, 4, 150)+r.normal(0, [[.03], [.2], [5]]))
        self.assertLess(abs(lrn.w[0, 0, 6]-true[0, 6]), .3*abs(true[0, 6]/2))


class Data(unittest.TestCase):
    def test_transfer_crops_not_in_training(self):
        import inspect
        from mycobrain import env
        self.assertFalse(set(RECIPES) & set(UNSEEN))
        self.assertNotIn("UNSEEN", inspect.getsource(env))

    def test_edge_reads_growos_log(self):
        with tempfile.TemporaryDirectory() as d:
            db = sqlite3.connect(Path(d)/"g.db")
            db.execute("CREATE TABLE samples (ts REAL PRIMARY KEY, temp REAL, rh REAL, co2 REAL, lux REAL,"
                       " water_ok INTEGER, mist INTEGER, fan INTEGER, light INTEGER, cool INTEGER, details TEXT)")
            r = np.random.default_rng(0)
            for i in range(20*60):
                db.execute("INSERT INTO samples VALUES (?,?,?,?,150,1,0,0,0,0,'{}')",
                           (1767205800+15*i, 23+r.normal(0, .1), 86+r.normal(), 800+r.normal(0, 9)))
            db.commit()
            db.close()
            subprocess.run([sys.executable, "-m", "mycobrain.edge", f"{d}/g.db", "--out", f"{d}/a.csv"],
                           cwd=ROOT, check=True, capture_output=True)
            rows = list(csv.DictReader(open(f"{d}/a.csv")))
            self.assertEqual(len(rows), 60)
            self.assertTrue(all(0 <= float(x["ai_fan"]) <= 1 for x in rows))


if __name__ == "__main__":
    unittest.main()
