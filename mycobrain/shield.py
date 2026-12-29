"""Fixed safety rules between the network and the relays.

The network proposes, this layer disposes. Nothing here is learned, so every
line can be read and checked by the grower's electrician."""
import numpy as np

CO2_HARD, RH_HARD, T_SPAN = 2500, 97.0, 6.0


def shield(act, y, band, water_ok=True):
    """act: fan, mist, cool rows. Returns the allowed command and a mask of overrides."""
    t, h, c = y
    fan, mist, cool = np.clip(np.nan_to_num(act, nan=0.0), 0, 1)
    before = np.stack([fan, mist, cool])
    # Dangerous CO2 always gets fresh air, unless this stage is meant to run high.
    limit = np.maximum(CO2_HARD, band[4]+500)
    fan = np.where(c > limit, np.maximum(fan, .6), fan)
    # Never mist into saturated air or with an empty tank.
    mist = np.where((h >= np.minimum(RH_HARD, band[3]+3)) | ~np.asarray(water_ok, bool), 0, mist)
    # Never cool a room that is already below its band.
    cool = np.where(t < band[0]-.5, 0, cool)
    # Pump and compressor ignore commands too small to be real.
    mist = np.where(mist < .02, 0, mist)
    cool = np.where(cool < .05, 0, cool)
    after = np.stack([fan, mist, cool])
    return after, np.abs(after-before) > .05


class SensorCheck:
    """Flags readings that cannot be trusted: missing, impossible or frozen."""

    def __init__(self, limit=6):
        self.last, self.same, self.limit = None, 0, limit

    def ok(self, y):
        good = all(np.isfinite(y)) and 0 <= y[0] <= 45 and 5 <= y[1] <= 100 and 350 <= y[2] <= 5000
        self.same = self.same+1 if self.last == tuple(y) else 0
        self.last = tuple(y)
        return bool(good and self.same < self.limit)
