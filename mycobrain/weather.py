"""Rooms that live through REAL weather: hourly temperature and dew point measured at
Patna airport, 2015 to 2025 (NOAA Integrated Surface Database, station 42492).

The room itself is still simulated. The years are split so that no controller is ever
examined on weather it was trained, tuned or chosen on."""
import functools
import gzip
from pathlib import Path
import numpy as np

from .twin import Twin

TRAIN, CHOOSE, EXAM = range(2015, 2022), (2022,), (2023, 2024, 2025)


@functools.lru_cache
def load():
    """Hours since 2015-01-01 (IST): temperature, humidity ratio; month and year of each hour."""
    with gzip.open(Path(__file__).parent/"data/patna_weather_hourly.csv.gz", "rt") as f:
        rows = [line.rstrip("\n").split(",") for line in f][1:]
    t, dew = (np.array([float(r[k]) if r[k] else np.nan for r in rows]) for k in (1, 2))
    p = 611.2*np.exp(17.62*dew/(243.12+dew))
    year, month = (np.array([int(r[0][a:b]) for r in rows]) for a, b in ((0, 4), (5, 7)))
    return t, 0.622*p/(101325-p), year, month-1


class RealTwin(Twin):
    """Twin with measured weather. `years` limits which years a room may start in."""

    def __init__(self, n, seed, years, days=2, spread=1.0):
        self.wt, self.ww, year, month = load()
        good = np.concatenate([[0], np.cumsum(np.isnan(self.wt))])
        first = np.arange(0, len(self.wt)-24*days-2, 24)
        last = first+24*days+1
        ok = (good[last+1] == good[first]) & np.isin(year[first], years) & np.isin(year[last], years)
        self.starts = [first[ok & (month[first] == m)] for m in range(12)]
        self.day0 = np.zeros(n, int)
        super().__init__(n, seed, spread)

    def begin(self, i, month):
        """Start rooms i on random real days in the given months (0..11)."""
        self.month[i] = month
        self.day0[i] = [self.rng.choice(self.starts[m]) for m in np.broadcast_to(month, (len(i),))]
        self.minute[i] %= 1440
        self.local = getattr(self, "local", np.zeros(self.n))
        self.local[i] = self.rng.normal(0, .7, len(i))        # the site is not the airport

    def outside(self):
        x = self.day0+self.minute/60
        k = x.astype(int)
        f = x-k
        t = (1-f)*self.wt[k]+f*self.wt[k+1]+self.local
        w = (1-f)*self.ww[k]+f*self.ww[k+1]
        return np.stack([t, w, np.maximum(0, np.sin(np.pi*(self.hour()-6)/12))])
