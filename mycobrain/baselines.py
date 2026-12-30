"""Conventional controllers that the network has to beat.

All read the same noisy sensors and the same stage recipe as the network, and
their settings are tuned by random search on training rooms (tune.py)."""
import json
from pathlib import Path
import numpy as np

TUNED = Path(__file__).with_name("baselines.json")


class Timer:
    """Fixed fan and mist duty by the clock, plus an ordinary thermostat on the cooler."""
    space = dict(fan=(0, .6), mist=(0, .6), cool=(.4, 1), off=(0, 1))

    def __init__(self, n, k):
        self.k, self.on = k, np.zeros(n, bool)

    def __call__(self, y, band):
        k, t = self.k, y[0]
        self.on = (t > band[1]) | (self.on & (t > band[1]-k["off"]*(band[1]-band[0])))
        one = np.ones_like(t)
        return np.stack([k["fan"]*one, k["mist"]*one, k["cool"]*self.on])


class Rules:
    """Sensor thresholds with hysteresis: the approach used by GrowOS today."""
    space = dict(fan=(.15, 1), mist=(.15, 1), cool=(.3, 1), t_on=(-.3, .3), t_off=(.1, .8),
                 h_on=(-.2, .5), h_off=(.1, .7), c_on=(-250, 50), c_off=(50, 400), lock=(0, 1))

    def __init__(self, n, k):
        self.k = k
        self.s = np.zeros((3, n), bool)

    def __call__(self, y, band):
        k, (t, h, c) = self.k, y
        tw, hw = band[1]-band[0], band[3]-band[2]
        on, off = band[4]+k["c_on"], band[4]+k["c_on"]-k["c_off"]
        fan = (c > on) | (self.s[0] & (c > off))
        lo = band[2]+k["h_on"]*hw
        mist = (h < lo) | (self.s[1] & (h < lo+k["h_off"]*hw))
        hi = band[1]-k["t_on"]*tw
        cool = (t > hi) | (self.s[2] & (t > hi-k["t_off"]*tw))
        self.s = np.stack([fan, mist, cool])
        if k["lock"] > .5:           # GrowOS gives the fan and cooler priority over mist
            mist = mist & ~fan & ~cool
        return np.stack([k["fan"]*fan, k["mist"]*mist, k["cool"]*cool])


class PI:
    """Three independent proportional-integral loops with anti-windup."""
    space = dict(kt=(.1, 3), it=(0, .1), kh=(.1, 3), ih=(0, .1), kc=(.1, 3), ic=(0, .1),
                 t_set=(.3, .95), h_set=(.1, .7), c_set=(50, 350))

    def __init__(self, n, k):
        self.k, self.i = k, np.zeros((3, n))

    def __call__(self, y, band):
        k, (t, h, c) = self.k, y
        tw, hw = band[1]-band[0], band[3]-band[2]
        e = np.stack([(c-(band[4]-k["c_set"]))/300,
                      (band[2]+k["h_set"]*hw-h)/hw*2,
                      (t-(band[0]+k["t_set"]*tw))/tw*2])
        kp = np.array([[k["kc"]], [k["kh"]], [k["kt"]]])
        ki = np.array([[k["ic"]], [k["ih"]], [k["it"]]])
        self.i = np.clip(self.i+ki*e, 0, 1)
        return np.clip(kp*e+self.i, 0, 1)


CLASSES = {"timer": Timer, "rules": Rules, "pi": PI}


def tuned(name, n, real=False):
    """real: settings found on measured 2015-2021 Patna weather."""
    path = TUNED.with_name("baselines_real.json") if real else TUNED
    return CLASSES[name](n, json.loads(path.read_text())[name])
