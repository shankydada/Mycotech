"""Live learning from real readings, with the River online machine learning library.

Every five minutes, for temperature, humidity and CO2:
  1. four models say what the reading will be in 30 minutes: "no change", "routine" (what
     usually happens here at this time of day, over the last seven days), a Bayesian linear
     model and an adaptive random forest, which both also see the routine;
  2. the one that has been most accurate lately gives the forecast;
  3. when the real reading arrives, every model is scored on it, THEN learns from it.
So each error counted here was made on data the model had not seen.

ADWIN, a change detector, notes when the errors shift, for example after a door is left open.
Nothing here can switch a machine. It forecasts; the shield and the controller decide."""
import math
import os
import pickle
from collections import deque
from river import drift, forest, linear_model, preprocessing

from ..lab import Band

TARGETS = ("temperature", "humidity", "co2")
SCALE = (1.0, 4.0, 150.0)
AHEAD = 6                                    # five-minute steps
MODELS = ("no change", "routine", "linear", "forest")
DAY = 288


def linear():
    return preprocessing.StandardScaler() | linear_model.BayesianLinearRegression(alpha=1, beta=1, smoothing=.999)


def trees():
    return forest.ARFRegressor(n_models=10, seed=1, leaf_prediction="adaptive")


class Target:
    def __init__(self):
        self.models = {"linear": linear(), "forest": trees()}
        self.recent = dict.fromkeys(MODELS, None)       # smoothed error of each model
        self.total = dict.fromkeys((*MODELS, "used"), 0.0)
        self.n, self.band, self.drift, self.shifts = 0, Band(), drift.ADWIN(delta=.001), 0

    def predict(self, x, routine):
        d = {"no change": 0.0, "routine": routine}
        for name, m in self.models.items():
            d[name] = max(-5.0, min(5.0, float(m.predict_one(x) or 0)))
        seen = self.n >= 48                              # four hours before a learned model may lead
        best = min(MODELS, key=lambda m: self.recent[m]) if seen else "no change"
        return d, best

    def learn(self, x, d, best, truth, width):
        """truth: the change that really happened, in units of SCALE."""
        for name, p in d.items():
            e = abs(p-truth)
            self.recent[name] = e if self.recent[name] is None else self.recent[name]+.01*(e-self.recent[name])
            self.total[name] += e
        e = abs(d[best]-truth)
        self.total["used"] += e
        self.n += 1
        self.band.score(e, width)
        self.drift.update(e)
        shifted = self.drift.drift_detected
        self.shifts += shifted
        for m in self.models.values():
            m.learn_one(x, truth)
        return e, shifted


class Forecaster:
    def __init__(self):
        self.t = {k: Target() for k in TARGETS}
        self.past, self.wait = deque(maxlen=AHEAD+1), deque()
        self.habit = {k: {} for k in TARGETS}   # clock slot -> the last seven changes seen then
        self.step, self.curve = 0, []        # curve: [step, target, error used, error of "no change"]

    def routine(self, k, step):
        """Usual 30-minute change from this time of day. 0 until three days are known."""
        h = self.habit[k].get(step % DAY, ())
        return sum(h)/len(h) if len(h) >= 3 else 0.0

    def features(self, step, y, hour, weekend, light, duty):
        a, b, c = y, self.past[-2][1], self.past[0][1]
        x = {"sin": math.sin(math.pi*hour/12), "cos": math.cos(math.pi*hour/12), "weekend": float(weekend), "light": light}
        for i, k in enumerate(TARGETS):
            x[k], x[k+"_5"], x[k+"_30"] = a[i], a[i]-b[i], a[i]-c[i]
            x[k+"_routine"] = self.routine(k, step)
        for k, v in zip(("fan", "mist", "cooler"), duty):
            x[k] = v
        return x

    def update(self, step, y, hour, weekend=False, light=0.0, duty=(0, 0, 0)):
        """step: number of the five-minute slot, so that a gap in the data is a gap here too.
        Returns the forecast for each target and a list of notes."""
        notes = []
        while self.wait and self.wait[0][0] <= step:
            due, x, y0, made = self.wait.popleft()
            if due < step:
                continue                                 # that reading never came
            for i, k in enumerate(TARGETS):
                d, best, width = made[k]
                truth = (y[i]-y0[i])/SCALE[i]
                e, shifted = self.t[k].learn(x, d, best, truth, width)
                self.habit[k].setdefault((due-AHEAD) % DAY, deque(maxlen=7)).append(truth)
                self.curve.append((step, i, round(e*SCALE[i], 4), round(abs(y[i]-y0[i]), 4)))
                if shifted:
                    notes.append(f"{('Temperature', 'Humidity', 'CO₂')[i]} started to behave differently. Learning the change")
        if self.past and self.past[-1][0] != step-1:
            self.past.clear()
        self.past.append((step, tuple(y)))
        self.step = step
        if len(self.past) < AHEAD+1:
            return None, notes
        x = self.features(step, y, hour, weekend, light, duty)
        made, out = {}, {}
        for i, k in enumerate(TARGETS):
            d, best = self.t[k].predict(x, x[k+"_routine"])
            width = self.t[k].band.width()
            made[k] = (d, best, width)
            out[k] = {"value": round(y[i]+d[best]*SCALE[i], 2), "model": best,
                      "range": None if width is None else round(width*SCALE[i], 2)}
        self.wait.append((step+AHEAD, x, tuple(y), made))
        return out, notes

    def report(self):
        r = {}
        for i, k in enumerate(TARGETS):
            t = self.t[k]
            if t.n:
                r[k] = {"checked": t.n, "changes_noticed": t.shifts,
                        "error": {m: round(v/t.n*SCALE[i], 3) for m, v in t.total.items()},
                        "better_than_no_change_pct": round(100*(1-t.total["used"]/max(t.total["no change"], 1e-9)), 1),
                        "range_was_right_pct": round(100*t.band.hit/t.band.n, 1) if t.band.n else None}
        return r

    def save(self, path):
        tmp = f"{path}.tmp"
        with open(tmp, "wb") as f:
            pickle.dump(self, f)
        os.replace(tmp, path)                            # never leaves a half-written file

    @staticmethod
    def load(path):
        """Only open a file this program wrote itself: pickle can run code."""
        with open(path, "rb") as f:
            return pickle.load(f)
