"""How does a room run by hand compare, and where does the electricity go?

    python -m mycobrain.manual          (add "real" for measured 2023-2025 Patna weather)

Uses the same rooms, weather and sensor noise as evaluate.py. The hand routine is OUR
ASSUMPTION of a careful grower, not a measured one: six visits a day from 06:00 to
21:00. At each visit the grower mists for 20 minutes if the room reads dry and runs
the fans for 30 minutes. Nobody visits at night. "hand" has no cooler. "hand_ac" adds
an ordinary air conditioner on its own thermostat."""
import json
import sys
from multiprocessing import Pool
import numpy as np

from .baselines import tuned
from .evaluate import ROOMS, SEED
from .features import Memory
from .net import Brain, HERE, load
from .recipes import RECIPES, SEASON
from .score import violation
from .shield import shield
from .twin import Twin
from .weather import EXAM, RealTwin

VISITS = (6, 9, 12, 15, 18, 21)
NAMES = ["hand", "hand_ac", "rules", "pi", "brain"]


class Hand:
    def __init__(self, n, ac):
        self.ac, self.on = ac, np.zeros(n, bool)
        self.mist, self.fan = np.zeros(n), np.zeros(n)

    def __call__(self, y, band, hour):
        if min(abs(hour[0]-v) for v in VISITS) < 1e-6:
            self.mist = np.where(y[1] < (band[2]+band[3])/2, 4, 0)    # five minute steps
            self.fan[:] = 6
        act = np.stack([self.fan > 0, self.mist > 0, np.zeros_like(self.on)]).astype(float)
        self.mist, self.fan = np.maximum(0, self.mist-1), np.maximum(0, self.fan-1)
        if self.ac:
            self.on = (y[0] > band[1]) | (self.on & (y[0] > band[1]-1))
            act[2] = self.on
        return act


def cycle(job):
    crop, name, per, co2, real = job
    months = SEASON[crop]
    rooms = per*len(months)
    seed = SEED+sum(map(ord, crop))
    span = sum(s[1] for s in RECIPES[crop])
    tw = RealTwin(rooms, seed, EXAM, span+1) if real else Twin(rooms, seed)
    month = np.repeat(np.array(months), per)
    i, mem = np.arange(rooms), Memory(rooms)
    brain = Brain(load("controller_real")["layers"] if real else None) if name == "brain" else None
    ctl = Hand(rooms, name == "hand_ac") if name[:4] == "hand" else None if brain else tuned(name, rooms, real)
    ok, n, day, use = np.zeros((4, rooms)), 0, 0, np.zeros((4, rooms))
    tw.month[:] = month
    if real:
        tw.begin(i, month)
    for s, (_, days, *rest) in enumerate(RECIPES[crop]):
        rest[4] = min(rest[4], co2) if rest[4] <= 1000 else rest[4]
        tw.set_stage(i, np.repeat(np.array([rest], float).T, rooms, 1))
        if s == 0:
            tw.place(i)
            mem.reset(i, tw.sense())
        for k in range(days*288):
            if k % 288 == 0:
                tw.month[:] = (month+day//30) % 12
                day += 1
            y, light = tw.sense(), tw.light()
            if brain:
                act = brain(mem.observe(y, tw.band, tw.hour(), light))
            elif name[:4] == "hand":
                act = ctl(y, tw.band, tw.hour())
            else:
                act = ctl(y, tw.band)
            if name[:4] != "hand":
                act, _ = shield(act, y, tw.band)
            kwh, _ = tw.step(act)
            mem.record(act)
            part = np.stack([150*act[0], 200*act[1], 160*light])/12000
            use += np.vstack([part, kwh-part.sum(0)])
            if k >= (72 if s else 0):
                v = violation(tw.true(), tw.band)
                ok += np.vstack([(v == 0).all(0), v == 0])
                n += 1
    return crop, name, co2, dict(
        zip(("ok", "t", "h", "c"), np.round(100*ok.mean(1)/n, 1).tolist()),
        kwh_day={a: round(float(b), 2) for a, b in zip(("fans", "mist", "light", "cooler"), use.mean(1)/day)},
        kwh_total=round(float(use.sum(0).mean()/day), 2),
        by_month=np.round((100*ok[0]/n).reshape(len(months), per).mean(1), 1).tolist())


if __name__ == "__main__":
    REAL = "real" in sys.argv
    jobs = [(c, n, ROOMS, 1000, REAL) for c in RECIPES for n in NAMES]
    jobs += [("oyster", n, ROOMS, 800, REAL) for n in (NAMES if REAL else NAMES[2:])]
    with Pool(4) as pool:
        rows = pool.map(cycle, jobs, chunksize=1)
    res = {}
    for c, n, co2, r in rows:
        res.setdefault(c+("" if co2 == 1000 else f"_co2_{co2}"), {})[n] = r
        print(c, co2, n, r["ok"], r["t"], r["h"], r["c"], r["kwh_total"], r["kwh_day"])
    (HERE/f"results/manual{'_real' if REAL else ''}.json").write_text(json.dumps(res, indent=1))
