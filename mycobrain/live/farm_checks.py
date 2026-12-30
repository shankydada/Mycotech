"""Two harder questions about the real oyster house, and what its climate was like.

    python -m mycobrain.live.farm_checks

1. Does live learning beat "what usually happens at this time of day here"? That rival
   uses the mean 30-minute change at the same clock time over the last seven days.
2. Does it matter that learning never stops? A copy of the random forest stops learning
   after seven days and is scored on the same later readings.
3. How often was the house inside our oyster fruiting band? No simulation is involved."""
import copy
import csv
import gzip
import json
from collections import defaultdict, deque
from pathlib import Path

from .forecast import AHEAD, SCALE, TARGETS, Forecaster
from .recordings import read
from ..recipes import RECIPES

FILE = Path(__file__).parents[1]/"data/oyster_house_recording.csv.gz"
WEEK = 7*288


def main():
    live, frozen, start = Forecaster(), None, None
    clock = [defaultdict(lambda: deque(maxlen=7)) for _ in TARGETS]
    seen, wait, err = {}, {}, {k: defaultdict(float) for k in TARGETS}
    n = 0
    for s, t, y, light in read(FILE):
        start = start or s
        hour, weekend = t.hour+t.minute/60, t.weekday() > 4
        out, _ = live.update(s, y, hour, weekend, light)
        old = seen.get(s-AHEAD)
        if s in wait:                                     # score, only on readings all four could see
            y0, a, b, usual = wait.pop(s)
            for i, k in enumerate(TARGETS):
                for name, p in (("no change", y0[i]), ("usual at this time", usual[i]), ("stopped after a week", b[i]), ("live", a[i])):
                    err[k][name] += abs(p-y[i])
            n += 1
        if old:
            for i in range(3):
                clock[i][(s-AHEAD) % 288].append(y[i]-old[i])
        seen[s] = y
        if s-start < WEEK:
            continue
        frozen = frozen or copy.deepcopy(live)
        if out:
            x = live.features(s, y, hour, weekend, light, (0, 0, 0))
            b = []
            for i, k in enumerate(TARGETS):
                b.append(y[i]+frozen.t[k].predict(x, 0)[0]["forest"]*SCALE[i])
            past = [clock[i][s % 288] for i in range(3)]
            wait[s+AHEAD] = (y, [out[k]["value"] for k in TARGETS], b,
                             [y[i]+(sum(q)/len(q) if q else 0) for i, q in enumerate(past)])
    r = {"scored_after_day": 7, "checked": n, "mean_error": {k: {m: round(v/n, 3) for m, v in e.items()} for k, e in err.items()},
         "live_better_than_pct": {k: {m: round(100*(1-e["live"]/v), 1) for m, v in e.items() if m != "live"} for k, e in err.items()}}
    band = next(b[2:] for b in RECIPES["oyster"] if "ruit" in b[0])
    with gzip.open(FILE, "rt") as f:
        rows = [(float(q["temperature"]), float(q["humidity"]), float(q["co2"])) for q in csv.DictReader(f)]
    share = lambda f: round(100*sum(map(f, rows))/len(rows), 1)
    r["climate"] = {"readings": len(rows), "band": list(band[:4]),
                    "temperature_right_pct": share(lambda v: band[0] <= v[0] <= band[1]),
                    "humidity_right_pct": share(lambda v: band[2] <= v[1] <= band[3]),
                    "both_right_pct": share(lambda v: band[0] <= v[0] <= band[1] and band[2] <= v[1] <= band[3]),
                    "both_right_wide_band_20_30_80_95_pct": share(lambda v: 20 <= v[0] <= 30 and 80 <= v[1] <= 95),
                    "co2_note": "The maker states about 200 ppm of error for this CO2 sensor, so no share is given"}
    (Path(__file__).parents[1]/"results/oyster_house_checks.json").write_text(json.dumps(r, indent=1))
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
