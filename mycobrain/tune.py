"""Random search for the conventional controllers, on training rooms only."""
import json
import sys
from multiprocessing import Pool
import numpy as np

from .baselines import CLASSES, TUNED
from .env import Core
from .weather import TRAIN

SEED = 11
YEARS = TRAIN if "real" in sys.argv else None       # python -m mycobrain.tune real
if YEARS:
    TUNED = TUNED.with_name("baselines_real.json")


def trial(job):
    name, k = job
    core = Core(384, SEED, YEARS)
    ctl, total = CLASSES[name](core.n, k), 0
    # Same reward, same rooms, one simulated day each.
    for _ in range(288):
        y = core.t.sense()
        total += core.step(2*ctl(y, core.t.band).T-1).mean()
    return total/288, name, k


def main(n=240):
    r = np.random.default_rng(5)
    jobs = [(name, {a: float(r.uniform(*b)) for a, b in c.space.items()})
            for name, c in CLASSES.items() for _ in range(n)]
    with Pool(4) as pool:
        out = pool.map(trial, jobs, chunksize=4)
        for name in CLASSES:       # refine around the five best
            top = sorted([o for o in out if o[1] == name], key=lambda o: -o[0])[:5]
            sp = CLASSES[name].space
            near = [(name, {a: float(np.clip(v+r.normal(0, .1)*(sp[a][1]-sp[a][0]), *sp[a]))
                            for a, v in o[2].items()}) for o in top for _ in range(24)]
            out += pool.map(trial, near, chunksize=4)
    best = {name: max((o for o in out if o[1] == name), key=lambda o: o[0]) for name in CLASSES}
    for name, (score, _, k) in best.items():
        print(name, round(score, 3), {a: round(v, 3) for a, v in k.items()})
    TUNED.write_text(json.dumps({n: b[2] for n, b in best.items()}, indent=1))


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:] if a.isdigit()))
