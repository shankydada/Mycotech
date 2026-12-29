"""Exam for the closed loop lab: python -m mycobrain.lab_exam

Random rooms, all three trained crops, one sensor fault or none. Counts how often the fixed
rules notice the fault, whether any command ever breaks a safety rule, and how often the
AI's 90 percent forecast range holds."""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np

from .lab import Lab
from .recipes import RECIPES, SEASON

DAYS, START, WAIT = 2, 288, 36      # fault after one day, three hours to notice it
KINDS = ("none", "unplugged", "frozen", "corrupt", "drift", "noisy")


def one(job):
    seed, kind = job
    rng = np.random.default_rng(10_000+seed)
    crop = list(RECIPES)[seed % 3]
    lab = Lab(crop, month=int(rng.choice(SEASON[crop])), seed=20_000+seed)
    name = ("probe A", "probe B", "co2")[seed//3 % 3]
    broke = noticed = ai = after = 0
    for k in range(DAYS*288):
        if k == START and kind != "none":
            lab.damage(f"{name}:{kind}")
        r = lab.step()
        b, y, a = lab.ai.band[:, 0], r["seen"], r["command"]
        if y:
            broke += (y[2] > max(2500, b[4]+500) and a[0] < .6-1e-9) or (y[1] >= min(97, b[3]+3) and a[1] > 0) or (y[0] < b[0]-.5 and a[2] > 0)
        if START <= k < START+WAIT and r["sensors"][name] != "ok":
            noticed = 1
        if k >= START:
            after += 1
            ai += r["in_charge"] == "AI"
    return kind, name, broke, noticed, ai/after, [(b.hit, b.n) for b in lab.bands], lab.k


def main():
    jobs = [(s, k) for k in KINDS for s in range(18)]
    with Pool(4) as p:
        out = p.map(one, jobs, chunksize=3)
    res = {"rooms": len(out), "decisions": sum(o[-1] for o in out), "commands_that_broke_a_safety_rule": int(sum(o[2] for o in out)),
           "fault_noticed_within_3h_percent": {}, "ai_stayed_in_charge_percent": {}}
    for k in KINDS[1:]:
        for label, names in (("climate probe", ("probe A", "probe B")), ("co2", ("co2",))):
            sel = [o for o in out if o[0] == k and o[1] in names]
            res["fault_noticed_within_3h_percent"][f"{label} {k}"] = round(100*np.mean([o[3] for o in sel]))
            res["ai_stayed_in_charge_percent"][f"{label} {k}"] = round(100*np.mean([o[4] for o in sel]))
    well = [o for o in out if o[0] == "none"]
    res["false_sensor_alarms_in_healthy_rooms"] = int(sum(o[3] for o in well))
    res["forecasts_inside_90_percent_range"] = {n: round(100*sum(o[5][i][0] for o in well)/sum(o[5][i][1] for o in well), 1) for i, n in enumerate(("temperature", "humidity", "co2"))}
    print(json.dumps(res, indent=1))
    (Path(__file__).parent/"results/lab.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
