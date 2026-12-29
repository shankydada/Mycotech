"""What the network sees. Only quantities that the existing Pi sensors provide:
air temperature, RH, CO2, the clock, the active recipe and its own past commands.
No outdoor sensor is assumed."""
import numpy as np

N_OBS = 25
FAST, SLOW, ACT = 0.3, 0.03, 0.1


class Memory:
    def __init__(self, n):
        self.fast, self.slow = np.zeros((3, n)), np.zeros((3, n))
        self.act, self.prev = np.zeros((3, n)), np.zeros((3, n))

    def reset(self, i, y):
        self.fast[:, i] = self.slow[:, i] = y[:, i]
        self.act[:, i] = self.prev[:, i] = 0

    def observe(self, y, band, hour, light):
        """Build the observation, then fold the reading into memory."""
        t, h, c = y
        tm, th = (band[0]+band[1])/2, (band[1]-band[0])/2
        hm, hh = (band[2]+band[3])/2, (band[3]-band[2])/2
        f, s = y-self.fast, y-self.slow
        x = np.stack([
            (t-tm)/th, (h-hm)/hh, (c-band[4])/500, c/1000-1,
            f[0]/.5, f[1]/3, f[2]/100, s[0]/3, s[1]/10, s[2]/400,
            (tm-22)/8, (hm-80)/15, th/3-1, hh/5-1, band[4]/1000-1,
            (t-22)/10, np.sin(np.pi*hour/12), np.cos(np.pi*hour/12), light,
            *self.prev, *self.act])
        self.fast += FAST*f
        self.slow += SLOW*s
        return np.clip(x, -4, 4)

    def record(self, act):
        self.prev = act.copy()
        self.act = self.act+ACT*(act-self.act)
