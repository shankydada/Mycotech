"""Real oyster mushroom house -> oyster_house_recording.csv.gz (five-minute steps).

    python mycobrain/data/make_oyster_house.py FOLDER      the dataset's 01_monitoring folder

Each step takes the latest reading at or before it, at most ten minutes old, so no later
reading leaks into an earlier step. Longer gaps stay gaps. Indoor values are the mean of
the two indoor sensors. "running" is 1 when the mains circuit draws over 100 W, which means
the timer has switched on the foggers (day) or the pad pump and fans (night)."""
import sys
from pathlib import Path
import pandas as pd

folder = Path(sys.argv[1])
d = pd.concat([pd.read_csv(f) for f in sorted(folder.glob("House17_S*_raw_*.csv"))])
d["t"] = pd.to_datetime(d.pop("timestamp_UTC+7"))
d = d.sort_values("t").set_index("t")
d["temperature"], d["humidity"] = d[["T_in_1_C", "T_in_2_C"]].mean(axis=1), d[["RH_in_1_pct", "RH_in_2_pct"]].mean(axis=1)
d = d.rename(columns={"CO2_ppm": "co2", "illuminance_lx": "light", "T_out_C": "outside_temperature", "RH_out_pct": "outside_humidity"})
d["running"] = (d.power_W > 100).where(d.power_W.notna()).astype(float)
grid = pd.DataFrame({"date": pd.date_range(d.index[0].ceil("5min"), d.index[-1], freq="5min")})
for c in ("temperature", "humidity", "co2", "light", "outside_temperature", "outside_humidity", "running"):
    one = d[c].dropna().rename_axis("date").reset_index()
    grid = pd.merge_asof(grid, one, on="date", tolerance=pd.Timedelta("10min"))
grid = grid.dropna(subset=["temperature", "humidity", "co2"]).round(2)
grid.to_csv(Path(__file__).with_name("oyster_house_recording.csv.gz"), index=False, compression={"method": "gzip", "mtime": 0})
print(len(grid), grid.date.iloc[0], grid.date.iloc[-1])
