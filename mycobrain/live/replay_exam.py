"""Live learning on a recording of a real room, scored only on readings not yet seen.

    python -m mycobrain.live.replay_exam NAME file.csv [more.csv]"""
import json
import sys
from pathlib import Path

from .forecast import Forecaster, TARGETS
from .recordings import read


def main(name, *files):
    f, first = Forecaster(), None
    for s, t, y, light in read(*files):
        first = first or t
        f.update(s, y, t.hour+t.minute/60, t.weekday() > 4, light)
    r = {"recording": name, "from": str(first), "to": str(t), "targets": f.report()}
    for i, k in enumerate(TARGETS):                      # is it getting better with experience?
        c = [x for x in f.curve if x[1] == i]
        q = len(c)//4
        r["targets"][k]["gain_by_quarter_pct"] = [round(100*(1-sum(x[2] for x in p)/max(sum(x[3] for x in p), 1e-9)), 1)
                                                 for p in (c[j*q:(j+1)*q] for j in range(4))]
    out = Path(__file__).parents[1]/f"results/live_{name}.json"
    out.write_text(json.dumps(r, indent=1))
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
