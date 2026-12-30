"""Does live learning help? Three versions of the same controller in the same rooms:

  frozen   the trained network, no live learning
  planner  network + planning with the FACTORY room model (never updated)
  live     network + planning with a model that keeps learning in the room

'usual' rooms are drawn from the training range. 'strange' rooms are outside it:
bigger, leakier, with weak fans, weak cooling and heavier crops. In the 'ageing' test the
cooler loses 45% and the fans 35% of their strength on day 8."""
import json
import sys
from multiprocessing import Pool
import numpy as np

from .evaluate import ci
from .features import Memory
from .learner import SC, Learner, clock_of
from .net import Brain, HERE, load
from .recipes import RECIPES, SEASON, STRICT
from .score import violation
from .shield import shield
from .twin import KEYS, Twin
from .weather import EXAM, RealTwin

DAYS = 14
STRANGE = {"vol": (175, 230), "ua": (225, 320), "fan": (3, 4.8), "mist": (4, 6.5),
           "cool": (2800, 3900), "gas": (.17, .26), "evap": (.4, .6)}


def run(job):
    kind, months, mode, per, seed = job
    rooms = per*len(months)
    real = kind == "real"               # measured 2023-2025 weather, networks trained on 2015-2021
    tw, i = RealTwin(rooms, seed, EXAM, DAYS+1) if real else Twin(rooms, seed), np.arange(rooms)
    tw.month[:] = np.repeat(np.array(months), per)
    if real:
        tw.begin(i, tw.month.copy())
    book = STRICT if real else RECIPES
    # Every stage that can be grown in this month, spread evenly over the rooms.
    st = {m: [s[2:] for c in RECIPES if m in SEASON[c] for s in book[c]] for m in months}
    tw.set_stage(i, np.array([st[m][j % len(st[m])] for j, m in enumerate(tw.month)]).T)
    if kind == "strange":
        for k, (lo, hi) in STRANGE.items():
            tw.p[KEYS.index(k)] = tw.rng.uniform(lo, hi, rooms)
    tw.place(i)
    mem, brain = Memory(rooms), Brain(load("controller_real")["layers"] if real else None)
    y = tw.sense()
    mem.reset(i, y)
    lrn = Learner(rooms, load_prior(), learn=mode == "live", gate=mode == "live") if mode != "frozen" else None
    ok, stress, kwh = np.zeros((DAYS, rooms)), np.zeros((DAYS, rooms)), np.zeros(rooms)
    err = np.zeros((2, DAYS))
    for k in range(DAYS*288):
        d = k//288
        if kind == "ageing" and k == 7*288:
            tw.p[KEYS.index("cool")] *= .55
            tw.p[KEYS.index("fan")] *= .65
        act = brain(mem.observe(y, tw.band, tw.hour(), tw.light()))
        clock = clock_of(tw)
        if lrn:
            if lrn.last is not None:
                x, y0 = lrn.last
                real = (y-y0)/SC
                err[0, d] += np.abs(real-np.einsum("nkj,jn->kn", lrn.w, x)).mean()/288
                err[1, d] += np.abs(real-lrn.w0@x).mean()/288
            lrn.update(y)
            act = lrn.improve(y, tw.band, act, clock)
        act, _ = shield(act, y, tw.band)
        if lrn:
            lrn.commit(y, act, clock)
        e, _ = tw.step(act)
        mem.record(act)
        v = violation(tw.true(), tw.band)
        ok[d] += (v == 0).all(0)/2.88
        stress[d] += np.minimum(v, 5).sum(0)/288
        kwh += e/DAYS
        y = tw.sense()
    split = lambda a: a.reshape(DAYS, len(months), per).transpose(1, 0, 2)      # month, day, room
    return kind, mode, split(ok), split(stress), kwh, err


def load_prior():
    return json.loads((HERE/"weights/room_model.json").read_text())


def main(rooms=36, months=range(12), kinds=("usual", "strange", "ageing"), seed=1_400_000):
    modes = ("frozen", "planner", "live")
    months = list(months)
    jobs = [(k, months, mode, rooms, seed) for k in kinds for mode in modes]
    with Pool(4) as p:
        rows = p.map(run, jobs, chunksize=1)
    r, res = np.random.default_rng(1), {}
    for k in kinds:
        g = {m: next(x for x in rows if x[:2] == (k, m)) for m in modes}
        ok = {m: g[m][2] for m in modes}
        window = slice(7, None) if k == "ageing" else slice(1, None)
        s = {m: ok[m][:, window].mean(1) for m in modes}
        res[k] = {"rooms": rooms*len(months), "days": DAYS,
                  "in_band": {m: round(float(v.mean()), 2) for m, v in s.items()},
                  "stress": {m: round(float(g[m][3][:, window].mean()), 3) for m in modes},
                  "kwh_day": {m: round(float(g[m][4].mean()), 2) for m in modes},
                  "live_minus_frozen": round(float((s["live"]-s["frozen"]).mean()), 2),
                  "ci": ci(s["live"]-s["frozen"], r),
                  "live_minus_planner": round(float((s["live"]-s["planner"]).mean()), 2),
                  "ci_planner": ci(s["live"]-s["planner"], r),
                  "by_day": {m: np.round(ok[m].mean((0, 2)), 1).tolist() for m in modes},
                  "error_live": np.round(g["live"][5][0], 4).tolist(),
                  "error_factory": np.round(g["live"][5][1], 4).tolist()}
    return res


if __name__ == "__main__":
    res = main(*map(int, sys.argv[1:2]))
    for k, x in res.items():
        print("\n"+k, {a: b for a, b in x.items() if a not in ("by_day",)})
        for m, v in x["by_day"].items():
            print("  ", m, v)
    (HERE/"results").mkdir(exist_ok=True)
    (HERE/"results/selflearn.json").write_text(json.dumps(res, indent=1))
