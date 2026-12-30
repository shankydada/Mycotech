"""Read a recorded CSV and give five-minute means: slot, time, (T, RH, CO2), light."""
import csv
import gzip
from datetime import datetime, timezone

NAMES = {"temperature": ("temperature", "temp", "t"), "humidity": ("humidity", "rh", "h"),
         "co2": ("co2", "eco2"), "light": ("light", "lux"), "time": ("time", "date", "timestamp", "datetime")}


def slot(t):
    return int(t.replace(tzinfo=timezone.utc).timestamp()//300)


def read(*paths):
    bins = {}
    for p in paths:
        with (gzip.open if str(p).endswith(".gz") else open)(p, "rt", newline="", encoding="utf-8-sig") as f:
            rows = csv.reader(f)
            head = [h.strip().lower() for h in next(rows)]
            for r in rows:
                r = r[len(r)-len(head):]                  # some logs carry an unnamed row number
                d = dict(zip(head, r))
                get = lambda k: next((d[n] for n in NAMES[k] if n in d), None)
                try:
                    t = datetime.fromisoformat(get("time").strip())
                    v = [float(get(k)) for k in ("temperature", "humidity", "co2")]+[float(get("light") or 0)]
                except (TypeError, ValueError, AttributeError):
                    continue
                bins.setdefault(slot(t), []).append(v)
    for s in sorted(bins):
        v = bins[s]
        m = [sum(c)/len(v) for c in zip(*v)]
        yield s, datetime.fromtimestamp(s*300, timezone.utc).replace(tzinfo=None), tuple(m[:3]), m[3]
