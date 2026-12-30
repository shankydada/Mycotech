"""Run the AI beside the real grow room, in SHADOW mode.

    python -m mycobrain.edge path/to/growos.db --crop oyster --stage Fruiting

Opens the GrowOS SQLite log read-only, reads the real sensor values, and writes what
the AI would do to advice.csv. It has no GPIO code at all, so it cannot switch
anything on. Compare advice.csv with what the grower did before giving it control."""
import argparse
import csv
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np

from .faults import LABELS, WINDOW, alarms, signals, summary
from .features import Memory
from .learner import Learner
from .net import Brain, forward, load
from .recipes import RECIPES, UNSEEN
from .shield import SensorCheck, shield


class Controller:
    """Everything for one room: network, live learner, fault alarm, shield."""

    def __init__(self, stage, real=False):
        """real: the networks trained on measured Patna weather. The live lab uses these."""
        self.stage = stage
        self.band = np.array(stage[2:7], float)[:, None]
        self.brain, self.learner = Brain(load("controller_real" if real else "controller")["layers"]), Learner(1, load("room_model"))
        fault = load("faults_real" if real else "faults")
        self.net, self.level, self.check = fault["layers"], fault.get("level", .9), SensorCheck()
        self.mem, self.buf, self.rows, self.count = None, np.zeros((9, 1, WINDOW)), [], 0
        self.alarm = 0                    # stays up between checks, every 15 minutes
        self.prob = [1., 0., 0., 0.]      # healthy, fan, mist, cooler

    def decide(self, y, hour, water_ok=True, ran=None):
        """y: (T, RH, CO2) every five minutes. ran: duty that actually ran since last call."""
        if not self.check.ok(y):
            return {"command": None, "note": "Sensor reading rejected. Keep the GrowOS rules in charge."}
        y = np.array(y, float)[:, None]
        light = float(7 <= hour < 7+self.stage[7])
        clock = (np.sin(np.pi*hour/12), np.cos(np.pi*hour/12), light)
        if self.mem is None:
            self.mem = Memory(1)
            self.mem.reset(np.arange(1), y)
        if ran is not None and self.learner.last is not None:
            # Learn from what the equipment did, not from what was suggested.
            ran = np.array(ran, float)[:, None]
            self.learner.last[0][4:7] = ran
            f, m = ran[0], ran[1]
            x = self.learner.last[0]
            x[7], x[8], x[9], x[10] = f*x[1], f*x[2], f*x[3], m*x[2]
            self.learner.act2 = ran
            self.mem.prev = ran
        self.learner.update(y)
        x = self.mem.observe(y, self.band, np.array([hour]), np.array([light]))
        first = self.brain(x)
        plan = self.learner.improve(y, self.band, first, clock)
        act, over = shield(plan, y, self.band, water_ok)
        self.learner.commit(y, act, clock)
        self.mem.record(act)
        if ran is not None:                # what really ran belongs beside the PREVIOUS reading
            self.buf[3:6, :, -1] = ran
        self.buf = np.concatenate([self.buf[:, :, 1:], signals(y, self.band, act, np.array([hour]))[:, :, None]], 2)
        self.count += 1
        if self.count % 3 == 0 and self.count >= WINDOW:
            self.rows = (self.rows+[summary(self.buf).T])[-4:]
            if len(self.rows) == 4:
                self.alarm = int(alarms(np.stack(self.rows), self.net, self.level)[-1, 0])
            z = forward(self.net, self.rows[-1])[0]
            p = np.exp(z-z.max())
            self.prob = (p/p.sum()).round(4).tolist()
        ahead = self.learner.imagine(y, act[:, :, None], clock, 6)[-1, :, 0, 0]
        return {"command": [round(float(v), 3) for v in act[:, 0]], "in_30_min": [round(float(v), 1) for v in ahead],
                "network": first[:, 0].round(3).tolist(), "learned": plan[:, 0].round(3).tolist(),
                "fault_probability": dict(zip(LABELS, self.prob)), "alarm": LABELS[self.alarm], "note": "Shield changed the command" if over.any() else ""}


def readings(db, since):
    """Five-minute means of GrowOS samples, with the duty that actually ran."""
    q = """SELECT CAST(ts/300 AS INT)*300, AVG(temp), AVG(rh), AVG(co2), AVG(fan), SUM(mist)/300.0,
                  AVG(cool), MIN(water_ok), COUNT(*) FROM samples WHERE ts>=? GROUP BY 1 ORDER BY 1"""
    return [r for r in db.execute(q, (since,)) if r[-1] >= 10]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("db")
    p.add_argument("--crop", default="oyster", choices=[*RECIPES, *UNSEEN])
    p.add_argument("--stage", default="Fruiting")
    p.add_argument("--zone", default="Asia/Kolkata")
    p.add_argument("--out", default="advice.csv")
    p.add_argument("--follow", action="store_true", help="keep running and add new readings")
    a = p.parse_args()
    if not Path(a.db).is_file():
        p.error("database not found")
    stage = next((s for s in {**RECIPES, **UNSEEN}[a.crop] if s[0].lower() == a.stage.lower()), None)
    if stage is None:
        p.error("unknown stage for this crop")
    ctl, since = Controller(stage), 0
    with open(a.out, "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["time", "temp", "rh", "co2", "ai_fan", "ai_mist", "ai_cool", "ran_fan", "ran_mist",
                      "ran_cool", "temp_30min", "rh_30min", "co2_30min", "alarm", "note"])
        while True:
            db = sqlite3.connect(f"file:{Path(a.db).resolve()}?mode=ro", uri=True)
            rows = readings(db, since)
            db.close()
            if a.follow and rows:      # the newest block may still be filling
                rows = [r for r in rows if r[0]+300 <= time.time()]
            for i, (ts, t, h, c, fan, mist, cool, water, _) in enumerate(rows):
                when = datetime.fromtimestamp(ts, ZoneInfo(a.zone))
                # The duty stored with a block follows its readings, so pass the previous block's.
                prev = getattr(ctl, "ran", None)
                r = ctl.decide((t, h, c), when.hour+when.minute/60, bool(water), prev)
                ctl.ran = (fan, mist, cool)
                cmd, ahead = r["command"] or ["", "", ""], r.get("in_30_min", ["", "", ""])
                out.writerow([when.isoformat(timespec="minutes"), round(t, 2), round(h, 1), round(c), *cmd,
                              *(round(v, 3) for v in (fan, mist, cool)), *ahead, r.get("alarm", ""), r["note"]])
                since = ts+300
            f.flush()
            if not a.follow:
                break
            time.sleep(60)
    print("Shadow advice written to", a.out)


if __name__ == "__main__":
    main()
