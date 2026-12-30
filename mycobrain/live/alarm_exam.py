"""The complete controller, as the live lab runs it, on 2023-2025 weather: does it stay quiet
in healthy rooms and name a machine that breaks?      python -m mycobrain.live.alarm_exam"""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np

from ..edge import Controller
from ..recipes import SEASON, STRICT
from ..weather import EXAM, RealTwin

DAYS, BREAK, NAMES = 6, 3*288, ("healthy", "fan", "mist", "cooler")


def room(j):
    r, kind, one = np.random.default_rng(80_000+j), j % 4, np.arange(1)
    crop = ("oyster", "milky", "button")[j//4 % 3]
    stage = STRICT[crop][j//12 % 3]
    tw = RealTwin(1, 81_000+j, EXAM, DAYS+1)
    tw.begin(one, np.array([r.choice(SEASON[crop])]))
    tw.set_stage(one, stage[2:])
    tw.place(one)
    c, ran, last, false, found, asked = Controller(stage, real=True), None, 0, 0, None, []
    for k in range(288*DAYS):
        if kind and k == BREAK:
            tw.work[kind-1] = 0
        a = c.decide(tuple(tw.sense()[:, 0]), float(tw.hour()[0]), True, ran)["command"] or [.3, 0, 0]
        broken = kind and k > BREAK
        if broken:
            asked.append(a[kind-1])
        if c.alarm != last and c.alarm:
            if not broken:
                false += 1
            elif found is None:
                found = (c.alarm, (k-BREAK)/12)
        last = c.alarm
        tw.step(np.array(a)[:, None])
        ran = tuple(a)
    return kind, false, (BREAK if kind else 288*DAYS)/288, found, float(np.mean(asked)) if asked else 0


if __name__ == "__main__":
    with Pool(4) as p:
        rows = p.map(room, range(96), chunksize=4)
    days = sum(x[2] for x in rows)
    out = {"rooms": len(rows), "healthy_room_days": days, "false_alarms": sum(x[1] for x in rows), "machines": {}}
    for k in (1, 2, 3):
        need = [x for x in rows if x[0] == k and x[4] >= .05]
        hit = [x[3][1] for x in need if x[3] and x[3][0] == k]
        out["machines"][NAMES[k]] = {"broken_while_needed": len(need), "named": len(hit),
                                     "median_hours": round(float(np.median(hit)), 1) if hit else None}
    (Path(__file__).parents[1]/"results/live_alarm.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
