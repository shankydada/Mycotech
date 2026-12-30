"""Real hourly weather at Patna airport (NOAA Integrated Surface Database, station 42492).

    python make_weather.py FOLDER_WITH_patna_YEAR.csv OUT.csv      (needs pandas)

Source files: https://noaa-global-hourly-pds.s3.amazonaws.com/YEAR/42492099999.csv"""
import glob, sys
import numpy as np, pandas as pd
src, out = sys.argv[1:3]
OK = list("01459ACIMPRU")          # NOAA quality codes that are not suspect or erroneous
def field(s):
    a = s.str.split(",", expand=True); v = pd.to_numeric(a[0], errors="coerce")/10
    return v.where((v < 90) & a[1].isin(OK))
d = pd.concat([pd.read_csv(f, usecols=["DATE","TMP","DEW"], low_memory=False) for f in sorted(glob.glob(src+"/patna_*.csv"))])
d = pd.DataFrame({"time": pd.to_datetime(d.DATE), "t": field(d.TMP), "dew": field(d.DEW)}).dropna()
d = d[(d.dew <= d.t+.5) & d.t.between(0, 50)]
d["time"] += pd.Timedelta(minutes=330)                 # UTC to Indian Standard Time
h = d.set_index("time").resample("1h").mean()
h = h.reindex(pd.date_range("2015-01-01", h.index[-1].floor("D")-pd.Timedelta(hours=1), freq="1h"))
seen = h.t.notna()
h = h.interpolate(limit=6, limit_area="inside")       # fill short gaps only; longer ones stay missing
h["measured"] = seen.astype(int)
h.index.name = "time_ist"; h.round(2).to_csv(out)
print(len(h), "hours", h.index[0], h.index[-1])
g = h.groupby(h.index.year); print(pd.DataFrame({"measured%": 100*g.measured.mean(), "usable%": 100*g.t.apply(lambda s: s.notna().mean())}).round(1))
m = h.groupby(h.index.month); day = h.t.resample("1D").agg(["min","max"]); dm = day.groupby(day.index.month).mean()
es = lambda t: np.exp(17.62*t/(243.12+t)); h["rh"] = 100*es(h.dew)/es(h.t); dm["rh"] = h.groupby(h.index.month).rh.mean(); print(dm.round(1).T)
