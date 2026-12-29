"""Record one simulated room for the film and the slides -> results/trace.json

An April day and a night-time fan failure, both in the nominal oyster room. The numbers
are the controllers' real outputs; nothing here is drawn by hand."""
import json
import numpy as np

from .baselines import tuned
from .faults import LABELS, WINDOW, alarms, signals, summary
from .features import Memory
from .learner import Learner, clock_of
from .net import HERE, Brain, load
from .recipes import RECIPES
from .shield import shield
from .twin import Twin

SEED, STAGE = 77, RECIPES["oyster"][2][2:]


def run(name, days, keep, fail=None, month=3):
    """fail: (device, step). Returns the last `keep` five-minute steps."""
    tw, i = Twin(1, SEED, spread=0), np.arange(1)
    tw.set_stage(i, STAGE)
    tw.month[:], tw.minute[:] = month, 0
    tw.place(i)
    mem, net = Memory(1), load("faults")["layers"]
    brain, lrn = (Brain(), Learner(1, load("room_model"))) if name == "brain" else (None, None)
    ctl = None if brain else tuned(name, 1)
    y = tw.sense()
    mem.reset(i, y)
    buf, rows, out, first = np.zeros((9, 1, WINDOW)), [], [], None
    for k in range(days*288):
        if fail and k == fail[1]:
            tw.work[fail[0]] = 0
        if k:
            y = tw.sense()
        rec = {"k": k, "hour": float(tw.hour()[0])}
        if brain:
            lrn.update(y)
            x = mem.observe(y, tw.band, tw.hour(), tw.light())
            h1 = np.tanh(x.T@brain.layers[0][0].T+brain.layers[0][1])
            h2 = np.tanh(h1@brain.layers[1][0].T+brain.layers[1][1])
            act, _ = shield(lrn.improve(y, tw.band, brain(x), clock_of(tw)), y, tw.band)
            lrn.commit(y, act, clock_of(tw))
            rec |= {"x": x[:, 0], "h1": h1[0], "h2": h2[0]}
            buf = np.concatenate([buf[:, :, 1:], signals(y, tw.band, act, tw.hour())[:, :, None]], 2)
            if k >= WINDOW and k % 3 == 0:
                rows = (rows+[summary(buf).T])[-4:]
                if len(rows) == 4 and first is None:
                    a = int(alarms(np.stack(rows), net)[-1, 0])
                    if a and fail and k > fail[1]:
                        first = (k, LABELS[a])
        else:
            act, _ = shield(ctl(y, tw.band), y, tw.band)
        tw.step(act)
        mem.record(act)
        out.append(rec | {"y": tw.true()[:, 0], "act": act[:, 0]})
    r = lambda v: np.round(np.asarray(v, float), 3).tolist()
    return [{a: (r(b) if not isinstance(b, int) else b) for a, b in o.items()} for o in out[-keep:]], first


if __name__ == "__main__":
    day = {n: run(n, 4, 288)[0] for n in ("brain", "rules", "timer")}
    at = 3*288+22*12                                    # 22:00 on day four
    fault, alarm = run("brain", 5, 288+72, fail=(0, at))
    for n in day:
        t, h, c = np.array([o["y"] for o in day[n]]).T
        b = STAGE
        print(n, "in band %.1f%%" % (100*((t >= b[0])*(t <= b[1])*(h >= b[2])*(h <= b[3])*(c <= b[4])).mean()))
    print("fan fails at", at, "alarm", alarm)
    (HERE/"results/trace.json").write_text(json.dumps(
        {"band": list(STAGE[:5]), "day": day, "fault": fault, "fail": at, "alarm": alarm}, separators=(",", ":")))
