"""Simulation lab: the Raspberry Pi controller in a closed loop with a simulated room.

    python -m mycobrain.lab --crop oyster --month 4 --days 3 --break "fan@30" --out lab.csv

    room physics -> virtual sensor bytes -> driver -> AI -> safety shield -> machines -> room

The AI here is edge.Controller, the same class that reads the real GrowOS log. Only the
room, the weather and the sensors are simulated. Every logged event says who acted:

    RULE    deterministic: the same input always gives the same answer
    AI      probabilistic: a learned estimate, reported with its probability or error

Faults: fan, mist, cooler, tank, or "probe A:frozen", "co2:unplugged", "probe B:drift"
followed by @hour. Repeat --break for more than one."""
import argparse
import csv
from collections import deque
import numpy as np

from .edge import Controller
from .faults import LABELS
from .recipes import RECIPES, SEASON, UNSEEN
from .score import violation
from .sensorbus import Bus, Driver, FAULTS, fallback
from .twin import Twin

MACHINES = ("fan", "mist", "cooler")


class Band:
    """Prediction interval from the AI's own recent mistakes (adaptive conformal prediction).

    The half width is a high percentile of the last 200 absolute errors. After every miss
    it reaches for a higher percentile and after every hit a slightly lower one, so that
    in the long run it is right `level` of the time. `hit/n` counts how often it was."""

    def __init__(self, level=.9, keep=200, gain=.02):
        self.err, self.level, self.gain, self.hit, self.n = deque(maxlen=keep), level, gain, 0, 0
        self.q = level

    def width(self):
        e = sorted(self.err)
        if len(e) < 24:
            return None
        return e[min(len(e)-1, int(np.ceil((len(e)+1)*self.q))-1)]*max(1, 1+5*(self.q-1))

    def score(self, error, width):
        if width is not None:
            ok = error <= width
            self.n += 1
            self.hit += ok
            self.q = min(1.2, max(.5, self.q+self.gain*(self.level-ok)))
        self.err.append(error)


class Lab:
    def __init__(self, crop="oyster", stage=-1, month=None, seed=7):
        self.stage = {**RECIPES, **UNSEEN}[crop][stage]
        self.room = Twin(1, seed)
        self.room.month[:] = SEASON[crop][len(SEASON[crop])//2] if month is None else month
        self.room.set_stage(np.arange(1), self.stage[2:])
        self.room.place(np.arange(1))
        self.bus, self.driver, self.ai = Bus(np.random.default_rng(seed+1)), Driver(), Controller(self.stage)
        self.k, self.water, self.events, self.state = 0, True, [], {}
        self.bands, self.pending = [Band() for _ in range(3)], deque()
        self.ok, self.alarm, self.cool = 0, LABELS[0], False

    def log(self, who, text):
        self.events.append((round(self.k/12, 2), who, text))

    def damage(self, what):
        if what == "tank":
            self.water = False
        elif what in MACHINES:
            self.room.work[MACHINES.index(what)] = 0
        else:
            name, kind = what.split(":")
            assert name in self.bus.fault and kind in FAULTS, what
            self.bus.fault[name] = kind
        self.log("LAB", f"we broke: {what}")

    def step(self):
        tw, band = self.room, self.ai.band[:, 0]
        hour, light = float(tw.hour()[0]), float(tw.light()[0])
        y = tw.sense()[:, 0]
        frames = self.bus.frames(*y, 450*light)
        climate, co2, state = self.driver.read(frames)
        for name, s in state.items():
            if s != self.state.get(name, "ok"):
                self.log("RULE", f"{name}: {s}")
        self.state = state
        seen, r = None, {}
        if climate and co2 is not None:
            seen = (*climate, co2)
            r = self.ai.decide(seen, hour, self.water)
        act = r.get("command")
        if act is None:
            act = fallback(climate, band, self.cool)
            if not self.water:
                act[1] = 0.
            if not self.events or self.events[-1][2] != "safe settings are in charge":
                if getattr(self, "mode", "AI") == "AI":
                    self.log("RULE", "safe settings are in charge")
            self.mode = "RULE"
        else:
            if getattr(self, "mode", "AI") == "RULE":
                self.log("RULE", "readings are good again, AI back in charge")
            self.mode = "AI"
            if r["note"]:
                self.last_note = self.k
        self.cool = act[2] > 0
        # Score the forecasts that were made for this moment.
        while self.pending and self.pending[0][0] <= self.k:
            _, guess, width = self.pending.popleft()
            if seen:
                for i in range(3):
                    self.bands[i].score(abs(seen[i]-guess[i]), width[i])
        width = [b.width() for b in self.bands]
        if r.get("in_30_min"):
            self.pending.append((self.k+6, r["in_30_min"], width))
        if r.get("alarm", self.alarm) != self.alarm:      # no reading: the last alarm stays up
            self.alarm = r["alarm"]
            self.log("AI", f"{self.alarm} ({100*r['fault_probability'][self.alarm]:.0f}% sure)")
        kwh, _ = tw.step(np.array(act, float)[:, None])
        inside = bool((violation(tw.true(), tw.band) == 0).all())
        self.ok += inside
        self.k += 1
        return dict(hour=round(self.k/12, 2), clock=round(hour, 2), true=[round(float(v), 2) for v in tw.true()[:, 0]],
                    bytes={k: v.hex() if v else None for k, v in frames.items()}, sensors=state, seen=seen,
                    in_charge=self.mode, network=r.get("network"), learned=r.get("learned"), command=act,
                    in_30_min=r.get("in_30_min"), plus_minus=width, fault_probability=r.get("fault_probability"),
                    alarm=self.alarm, in_band=inside, kwh=float(kwh[0]))


def run(lab, days, plan=()):
    rows, plan = [], sorted((float(h), w) for w, h in (p.rsplit("@", 1) for p in plan))
    for k in range(int(days*288)):
        while plan and plan[0][0]*12 <= k:
            lab.damage(plan.pop(0)[1])
        rows.append(lab.step())
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--crop", default="oyster", choices=[*RECIPES, *UNSEEN])
    p.add_argument("--month", type=int, choices=range(1, 13))
    p.add_argument("--days", type=float, default=3)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--break", dest="plan", action="append", default=[], metavar="WHAT@HOUR")
    p.add_argument("--out")
    a = p.parse_args()
    lab = Lab(a.crop, month=a.month and a.month-1, seed=a.seed)
    rows = run(lab, a.days, a.plan)
    if a.out:
        with open(a.out, "w", newline="") as f:
            w = csv.DictWriter(f, rows[0].keys())
            w.writeheader()
            w.writerows(rows)
    print(f"{a.crop}, {lab.stage[0].lower()}, {a.days:g} simulated days, {lab.k} decisions")
    for h, who, text in lab.events:
        print(f"  {h:7.2f} h  {who:4s}  {text}")
    print(f"All three in band {100*lab.ok/lab.k:.1f}% of the time. Electricity {sum(r['kwh'] for r in rows)/a.days:.1f} kWh a day.")
    for name, b in zip(("temperature", "humidity", "CO2"), lab.bands):
        if b.n:
            print(f"30 minute {name} forecast: 90% band was right {100*b.hit/b.n:.0f}% of {b.n} times")


if __name__ == "__main__":
    main()
