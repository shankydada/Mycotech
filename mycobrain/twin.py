"""Digital twin of one grow room: heat, moisture and CO2 balances.

Batched NumPy, so thousands of different rooms can be simulated together.
`physics` is deterministic and has a line-by-line JavaScript port in the demo;
tests/test_parity.py checks that the two agree.
"""
import numpy as np

DT = 60.0            # physics step, seconds
CONTROL = 5          # physics steps per control decision (five minutes)
RHO, CP, LV = 1.2, 1005.0, 2.45e6

# Approximate monthly climate for the Patna / Samastipur plain.
TMIN = np.array([9.4, 12.3, 16.8, 22.3, 25.2, 26.8, 26.4, 26.3, 25.5, 21.8, 15.4, 10.7])
TMAX = np.array([22.5, 26.5, 32.6, 37.0, 38.0, 36.7, 33.0, 32.9, 32.5, 31.9, 28.9, 24.6])
RHAVG = np.array([75, 62, 47, 42, 53, 66, 80, 81, 80, 73, 70, 75.0])

# name: (nominal, low, high). Every simulated room draws its own values.
PARAMS = {
    "vol": (139, 115, 170),        # m3, a 500 sq ft room
    "ua": (127, 75, 220),          # W/K through walls and roof
    "leak": (0.35, 0.15, 0.8),     # air changes per hour with fans off
    "mass": (10e6, 6e6, 16e6),     # J/K stored in bags, racks, walls
    "couple": (400, 250, 600),     # W/K between air and that mass
    "fan": (8, 5, 11),             # air changes per hour, both fans at full duty
    "mist": (10, 7, 14),           # litres per hour at full duty
    "cool": (5200, 4000, 6500),    # W, about a 1.5 ton unit
    "gas": (0.12, 0.07, 0.19),     # m3 CO2 per hour from the bags
    "evap": (1.0, 0.6, 1.5),       # how readily mist and wet floors evaporate
}
KEYS = list(PARAMS)


def wsat(t):
    """Humidity ratio of saturated air, kg/kg (Magnus formula)."""
    p = 611.2*np.exp(17.62*t/(243.12+t))
    return 0.622*p/(101325-p)


def physics(st, p, act, out, gas, light, warm=0):
    """Advance one minute. st rows: air T, mass T, humidity ratio, CO2, water film.

    act rows: fan, mist, cool in 0..1 (what the equipment really does).
    out rows: outdoor T, outdoor humidity ratio, sun 0..1.
    Returns new state, electrical power (W) and water used (kg).
    """
    ta, tm, w, c, film = st
    fan, mist, cool = act
    to, wo, sun = out
    vol, ua, leak, mass, couple, fmax, mmax, qmax, gmax, ev = p
    air = RHO*vol
    ach = leak+fmax*fan
    flow = air*ach/3600
    ws = wsat(ta)
    rh = w/ws
    # Mist: part evaporates in flight, the rest wets the floor and walls.
    spray = mmax*mist/3600
    direct = spray*np.clip(ev*3*(1.05-rh), 0, 0.9)
    wet = np.minimum(1, film/4)
    surf = np.maximum(0, ev*0.27*RHO*wet*(wsat(tm)-w))
    surf = np.minimum(surf, film/DT)
    bags = np.maximum(0, 0.03*RHO*(wsat(tm)-w))
    # Cooling removes heat, and moisture once the coil is below the dew point.
    q = qmax*cool*np.clip(1-0.012*(to-35), 0.7, 1.2)
    lat = np.minimum(0.4*q, 0.25*RHO*LV*np.maximum(0, w-wsat(ta-12))*cool)
    heat = np.maximum(gas, 0)*gmax*5440+warm
    gain = (ua*(to+6*sun-ta)+flow*CP*(to-ta)+couple*(tm-ta)+heat+160*light+100*fan
            - (q-lat)-LV*(direct+surf))
    ta2 = ta+DT*gain/(3*air*CP)
    tm2 = tm+DT*(couple*(ta-tm)-LV*bags)/mass
    w2 = w+DT*(flow*(wo-w)+direct+surf+bags-lat/LV)/air
    film2 = np.clip(film+DT*(spray-direct-surf), 0, 12)
    cap = wsat(ta2)
    over = np.maximum(0, w2-cap)
    w2 = np.minimum(w2, cap)
    film2 = np.minimum(12, film2+over*air)
    src = np.where(gas >= 0, gas, np.where(light > 0, gas, -0.3*gas))*gmax
    c2 = np.maximum(150, c+DT*(src/vol*1e6-ach*(c-420))/3600)
    power = warm+q/3.2+150*fan+200*mist+160*light
    return np.stack([ta2, tm2, w2, c2, film2]), power, spray*DT


def outdoor(month, hour, dt_c, drh):
    """Outdoor T, humidity ratio and sun for a month (0..11) and hour."""
    lo, hi = TMIN[month], TMAX[month]
    mid, amp = (lo+hi)/2, (hi-lo)/2
    t = mid+amp*np.sin(2*np.pi*(hour-9)/24)+dt_c
    w = np.clip((RHAVG[month]+drh)/100, 0.1, 0.98)*wsat(mid+dt_c)
    w = np.minimum(w, 0.98*wsat(t))
    return np.stack([t, w, np.maximum(0, np.sin(np.pi*(hour-6)/12))])


class Twin:
    """A batch of rooms with weather, noisy sensors and optional equipment faults."""

    def __init__(self, n, seed, spread=1.0):
        self.n, self.rng, self.spread = n, np.random.default_rng(seed), spread
        self.p = np.zeros((len(KEYS), n))
        self.st = np.zeros((5, n))
        self.band = np.zeros((5, n))       # T_lo T_hi RH_lo RH_hi CO2_max
        self.hours, self.gas = np.zeros(n), np.zeros(n)
        self.month, self.minute = np.zeros(n, int), np.zeros(n)
        self.dt, self.drh = np.zeros(n), np.zeros(n)
        self.bias = np.zeros((3, n))
        self.work = np.ones((3, n))        # 0 = fan / mist / cooler has failed
        self.heater = 0.0                  # W, optional plug-in heater on its own thermostat
        self.reset(np.arange(n))

    def reset(self, i):
        r, k = self.rng, len(i)
        for j, (nom, lo, hi) in enumerate(PARAMS.values()):
            self.p[j, i] = nom+self.spread*(r.uniform(lo, hi, k)-nom)
        self.bias[:, i] = self.spread*np.stack(
            [r.normal(0, .3, k), r.normal(0, 1.5, k), r.normal(0, 30, k)])
        self.dt[i], self.drh[i] = r.normal(0, 2, k), r.normal(0, 7, k)
        self.work[:, i] = 1

    def set_stage(self, i, stage):
        """stage: array (9-tuple tail) T_lo T_hi RH_lo RH_hi CO2 light gas."""
        s = np.asarray(stage, float)
        s = s.reshape(7, -1)
        self.band[:, i] = s[:5]
        self.hours[i], self.gas[i] = s[5], s[6]

    def place(self, i, near=True):
        """Start the air close to its band, as when a grower has prepared the room."""
        r, k, b = self.rng, len(i), self.band[:, i]
        t = r.uniform(b[0]-1, b[1]+1) if near else r.uniform(12, 34, k)
        rh = r.uniform(b[2]-6, np.minimum(b[3]+3, 97))/100
        self.st[:, i] = np.stack([t, t+r.normal(0, .5, k), rh*wsat(t),
                                  r.uniform(450, np.minimum(b[4], 1600)), r.uniform(0, 3, k)])

    def hour(self):
        return (self.minute/60) % 24

    def light(self):
        return ((self.hour() >= 7) & (self.hour() < 7+self.hours)).astype(float)

    def true(self):
        ta, _, w, c, _ = self.st
        return np.stack([ta, 100*w/wsat(ta), c])

    def sense(self):
        noise = self.rng.normal(size=(3, self.n))*np.array([[.05], [.5], [10]])
        y = self.true()+self.bias+noise
        return np.clip(y, [[0], [5], [350]], [[45], [99], [5000]])

    def outside(self):
        return outdoor(self.month, self.hour(), self.dt, self.drh)

    def step(self, act):
        """Hold a control decision for five minutes. Returns kWh and litres."""
        n = self.n
        act = np.clip(act, 0, 1)*self.work
        a = np.exp(-5/(60*24))
        self.dt = a*self.dt+self.rng.normal(0, 2*np.sqrt(1-a*a), n)
        self.drh = a*self.drh+self.rng.normal(0, 7*np.sqrt(1-a*a), n)
        kwh, litres = np.zeros(n), np.zeros(n)
        # Heater thermostat: on below the band, off once a quarter of the way into it.
        t, b = self.st[0]+self.bias[0], self.band
        self.hot = (t < b[0]+.4) | (getattr(self, 'hot', False) & (t < b[0]+.25*(b[1]-b[0])))
        warm = self.heater*self.hot
        for _ in range(CONTROL):
            out = self.outside()
            self.st, power, water = physics(self.st, self.p, act, out, self.gas, self.light(), warm)
            kwh += power*DT/3.6e6
            litres += water
            self.minute += 1
        return kwh, litres
