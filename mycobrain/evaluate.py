"""Held-out exam: full crop cycles in rooms and weather never used for training.

Every controller gets the same rooms, the same weather and the same sensor noise
model. Scores use the TRUE climate of the simulated room, not the sensor reading."""
import json
import sys
from multiprocessing import Pool
import numpy as np

from .baselines import tuned
from .features import Memory
from .net import Brain, HERE, load
from .recipes import RECIPES, SEASON, STRICT, UNSEEN
from .score import violation
from .shield import shield
from .twin import Twin
from .weather import EXAM, RealTwin

ROOMS = 24                 # different simulated rooms per crop and start month
SEED = 900_000             # far away from training (1-3) and tuning (11) seeds
NAMES = ["timer", "rules", "pi", "brain"]


def cycle(job):
    """One crop and controller, all start months side by side. Returns months x rooms."""
    crop, months, name, layers, per, guard, heater, years = job
    stages = {**(STRICT if years else RECIPES), **UNSEEN}[crop]
    rooms = per*len(months)
    seed = SEED+sum(map(ord, crop))                 # same seed for every controller
    span = sum(s[1] for s in stages)
    tw = RealTwin(rooms, seed, years, span+1) if years else Twin(rooms, seed)
    month = np.repeat(np.array(months), per)
    tw.heater = heater
    i = np.arange(rooms)
    brain = Brain(layers) if name == "brain" else None
    ctl = None if brain else tuned(name, rooms, bool(years))
    mem = Memory(rooms)
    tot = dict(ok=0, t=0, h=0, c=0, stress=0, kwh=0, litres=0, moves=0)
    n, day, trace, last = 0, 0, [], np.zeros((3, rooms))
    tw.month[:] = month
    if years:
        tw.begin(i, month)
    for s, (_, days, *rest) in enumerate(stages):
        tw.set_stage(i, np.repeat(np.array([rest], float).T, rooms, 1))
        if s == 0:
            tw.place(i)
            mem.reset(i, tw.sense())
        settle = 72 if s else 0       # six hours to move between stages, same for all
        for k in range(days*288):
            if k % 288 == 0:
                tw.month[:] = (month+day//30) % 12
                day += 1
            y = tw.sense()
            if brain:
                act = brain(mem.observe(y, tw.band, tw.hour(), tw.light()))
            else:
                act = ctl(y, tw.band)
            if guard:
                act, _ = shield(act, y, tw.band)
            kwh, litres = tw.step(act)
            mem.record(act)
            tot["kwh"] += kwh
            tot["litres"] += litres
            tot["moves"] += np.abs(act-last).sum(0)
            last = act
            if k < settle:
                continue
            v = violation(tw.true(), tw.band)
            n += 1
            tot["ok"] += (v == 0).all(0)
            tot["stress"] += np.minimum(v, 5).sum(0)
            for key, row in zip("thc", v):
                tot[key] += row == 0
    out = {k: (100*v/n if k in ("ok", "t", "h", "c") else v/n if k == "stress" else v/day)
           for k, v in tot.items()}
    return crop, name, {k: np.round(v, 3).reshape(len(months), per) for k, v in out.items()}


def ci(d, r):
    """95% bootstrap interval of a mean paired difference, resampling start months,
    because rooms that share a month share a climate."""
    d = np.asarray(d)            # months x rooms
    m = [d[r.integers(0, len(d), len(d))].mean() for _ in range(4000)]
    return [round(float(q), 2) for q in np.percentile(m, [2.5, 97.5])]


def main(crops, rooms=ROOMS, layers=None, heater=0, season=SEASON, years=None):
    book = {**RECIPES, **UNSEEN}
    if years and layers is None:
        layers = load("controller_real")["layers"]
    jobs = [(c, season[c], name, layers, rooms, True, heater, years) for c in crops for name in NAMES]
    jobs.sort(key=lambda j: -sum(s[1] for s in book[j[0]]))
    with Pool(4) as pool:
        rows = pool.map(cycle, jobs, chunksize=1)
    r, res = np.random.default_rng(0), {}
    for c in crops:
        get = {n: next(x[2] for x in rows if x[:2] == (c, n)) for n in NAMES}
        res[c] = {
            "months": season[c], "rooms": rooms*len(season[c]),
            "mean": {n: {k: round(float(v.mean()), 2) for k, v in g.items()} for n, g in get.items()},
            "by_month": {n: np.round(g["ok"].mean(1), 1).tolist() for n, g in get.items()},
            "worst_room": {n: round(float(np.percentile(g["ok"], 5)), 1) for n, g in get.items()},
            "gain": {n: dict(points=round(float((get["brain"]["ok"]-get[n]["ok"]).mean()), 2),
                             ci=ci(get["brain"]["ok"]-get[n]["ok"], r),
                             rooms_won=round(100*float((get["brain"]["ok"] > get[n]["ok"]).mean()), 1))
                     for n in NAMES[:3]},
        }
    return res


def show(res):
    for c, x in res.items():
        print(f"\n{c}  ({x['rooms']} room-cycles)")
        for n, m in x["mean"].items():
            print(f"  {n:6s} in band {m['ok']:5.1f}%  T {m['t']:5.1f}  RH {m['h']:5.1f}  CO2 {m['c']:5.1f}"
                  f"  stress {m['stress']:.3f}  {m['kwh']:5.1f} kWh/d {m['litres']:6.1f} L/d  worst {x['worst_room'][n]}")
        print("  gain", x["gain"])


if __name__ == "__main__":
    # python -m mycobrain.evaluate PART   (parts can run separately)
    part = sys.argv[1]
    every = {c: list(range(12)) for c in RECIPES}
    res = {"trained": lambda: main(list(RECIPES)), "unseen": lambda: main(list(UNSEEN)),
           "real": lambda: main(list(RECIPES), years=EXAM), "real_unseen": lambda: main(list(UNSEEN), years=EXAM),
           "real_heater": lambda: main(list(RECIPES), heater=2000, season=every, years=EXAM),
           "heater": lambda: main(list(RECIPES), heater=2000, season=every),
           "noheater": lambda: main(list(RECIPES), season=every)}[part]()
    show(res)
    (HERE/"results").mkdir(exist_ok=True)
    (HERE/f"results/exam_{part}.json").write_text(json.dumps(res, indent=1))
