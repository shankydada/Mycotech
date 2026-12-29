"""Virtual I2C sensors that speak the same bytes as the real parts.

The simulated room is encoded into sensor words, checksummed, optionally damaged by a
fault, then decoded and checked exactly as a Raspberry Pi driver would do it. Word
formats and checksum follow the Sensirion SHT4x and SCD4x and ROHM BH1750 data sheets."""

FAULTS = ("ok", "unplugged", "frozen", "drift", "noisy", "corrupt")
FROZEN_AFTER = 6          # identical frames in a row, 30 minutes
T_GAP, H_GAP = 2.0, 8.0   # two healthy probes should agree within this


def crc8(data):
    """Sensirion checksum: polynomial 0x31, start 0xFF. crc8(0xBEEF) is 0x92."""
    c = 0xFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = ((c << 1) ^ 0x31) & 0xFF if c & 0x80 else (c << 1) & 0xFF
    return c


def words(*values):
    out = bytearray()
    for v in values:
        w = bytes([v >> 8, v & 255])
        out += w+bytes([crc8(w)])
    return bytes(out)


def unwords(frame):
    vals = []
    for i in range(0, len(frame), 3):
        if crc8(frame[i:i+2]) != frame[i+2]:
            raise ValueError("checksum")
        vals.append(frame[i]*256+frame[i+1])
    return vals


def raw(x):
    return int(min(65535, max(0, x))+.5)


def sht4x(t, rh):
    return words(raw((t+45)/175*65535), raw((rh+6)/125*65535))


def read_sht4x(frame):
    a, b = unwords(frame)
    return -45+175*a/65535, min(100., max(0., -6+125*b/65535))


def scd41(co2, t, rh):
    return words(raw(co2), raw((t+45)/175*65535), raw(rh/100*65535))


def read_scd41(frame):
    return float(unwords(frame)[0])


def bh1750(lux):
    v = raw(lux*1.2)
    return bytes([v >> 8, v & 255])


def read_bh1750(frame):
    return (frame[0]*256+frame[1])/1.2


class Bus:
    """Two climate probes, one CO2 sensor, one light sensor. Any of them can fail."""
    ADDRESS = {"probe A": 0x44, "probe B": 0x45, "co2": 0x62, "light": 0x23}

    def __init__(self, rng):
        self.rng = rng
        self.fault = dict.fromkeys(self.ADDRESS, "ok")
        self.held, self.age = {}, dict.fromkeys(self.ADDRESS, 0)

    def frames(self, t, rh, co2, lux):
        """What each device answers right now. None means no answer on the bus."""
        r, out = self.rng, {}
        for name in self.ADDRESS:
            f, a, b, c, d = self.fault[name], t, rh, co2, lux
            self.age[name] = self.age[name]+1 if f != "ok" else 0
            if f == "drift":
                a, b, c = a+min(6, .1*self.age[name]), b, c+min(900, 15*self.age[name])
            if f == "noisy":
                a, b, c = a+r.normal(0, 2.5), b+r.normal(0, 9), c+r.normal(0, 350)
            if name == "probe B":
                a, b = a+r.normal(0, .05), b+r.normal(0, .5)
            frame = sht4x(a, b) if name[0] == "p" else scd41(c, a, b) if name == "co2" else bh1750(d)
            if f == "unplugged":
                frame = None
            elif f == "frozen":
                frame = self.held.get(name, frame)
            elif f == "corrupt":
                frame = bytes([frame[0] ^ 0x10])+frame[1:]
            if f != "frozen":
                self.held[name] = frame
            out[name] = frame
        return out


class Driver:
    """DETERMINISTIC. Decodes frames and decides which readings can be used."""
    DECODE = {"probe A": read_sht4x, "probe B": read_sht4x, "co2": read_scd41, "light": read_bh1750}

    def __init__(self):
        self.last, self.same, self.prev = {}, {}, {}

    def read(self, frames):
        val, state = {}, {}
        for name, frame in frames.items():
            if frame is None:
                state[name] = "no answer"
                continue
            self.same[name] = self.same.get(name, 0)+1 if self.last.get(name) == frame else 0
            self.last[name] = frame
            try:
                v = self.DECODE[name](frame)
            except ValueError:
                state[name] = "bad checksum"
                continue
            if name != "light" and self.same[name] >= FROZEN_AFTER:
                state[name] = "frozen"
                continue
            if name == "co2" and not 350 <= v <= 5000 or name[0] == "p" and not (0 <= v[0] <= 45 and 5 <= v[1] <= 100):
                state[name] = "out of range"
                continue
            val[name], state[name] = v, "ok"
        a, b = val.get("probe A"), val.get("probe B")
        climate = a or b
        if a and b:
            gap = lambda p, q: abs(p[0]-q[0]) > T_GAP or abs(p[1]-q[1]) > H_GAP
            if not gap(a, b):
                climate = a
            else:          # one probe is wrong, and two probes cannot vote
                jump = [n in self.prev and gap(val[n], self.prev[n]) for n in ("probe A", "probe B")]
                if jump[0] != jump[1]:
                    climate = b if jump[0] else a
                    state["probe A" if jump[0] else "probe B"] = "jumped"
                else:      # slow drift: use the middle and ask a person to check both
                    climate = ((a[0]+b[0])/2, (a[1]+b[1])/2)
                    state["probe A"] = state["probe B"] = "probes disagree"
        self.prev.update({n: v for n, v in val.items() if n[0] == "p"})
        return climate, val.get("co2"), state


def fallback(climate, band, on=False):
    """DETERMINISTIC. Safe settings while the AI has no trustworthy reading."""
    cool = climate is not None and (climate[0] > band[1] or (on and climate[0] > band[1]-1))
    return [.35, .10 if climate and climate[1] < band[2] else 0., float(cool)]
