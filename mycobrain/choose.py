"""Pick one of the trained seeds on VALIDATION rooms. The exam rooms are not touched here."""
import json
import sys
from multiprocessing import Pool
import numpy as np

from .baselines import CLASSES, tuned
from .env import Core
from .weather import CHOOSE
from .score import violation

YEARS = CHOOSE if "real" in sys.argv else None     # rooms in the 2022 weather, never used for training


def validate(job, n=512, steps=432):
    core = Core(n, 555, YEARS)
    if job in CLASSES:
        ctl, layers = tuned(job, n, bool(YEARS)), None
    else:
        from .export import layers as read
        from .net import Brain
        layers = Brain(read(job))
    r = ok = 0
    for _ in range(steps):
        if layers:
            t = core.t
            a = layers(core.mem.observe(t.sense(), t.band, t.hour(), t.light()))
        else:
            a = ctl(core.t.sense(), core.t.band)
        r += core.step(2*a.T-1).mean()/steps
        ok += (violation(core.t.true(), core.t.band) == 0).all(0).mean()/steps
    return job, round(float(r), 4), round(100*float(ok), 1)


if __name__ == "__main__":
    FILES = [a for a in sys.argv[1:] if a != "real"]
    with Pool(4) as p:
        out = p.map(validate, [*FILES, "pi", "rules", "timer"])
    for row in out:
        print(*row)
    best = max((o for o in out if o[0] not in CLASSES), key=lambda o: o[1])[0]
    from .export import main
    print("selected", best)
    main(best, "controller_real" if YEARS else "controller")
