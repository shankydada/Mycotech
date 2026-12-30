"""The real lab: live readings in, learning and advice out, on a page in the browser.

    python -m mycobrain.live.server --source http                           # sensors post JSON
    python -m mycobrain.live.server --source mqtt://192.168.1.10/mycotech/room1
    python -m mycobrain.live.server --source replay:log.csv --speed 600     # a recorded real room
    python -m mycobrain.live.server --source twin --month 5 --speed 600     # simulated room, real weather

One reading: {"temperature": 24.1, "humidity": 88, "co2": 760}
Optional:    "light", "fan", "mist", "cooler" (duty that really ran, 0..1), "water_ok"

Every reading is stored in SQLite and the learned models are saved, so the lab carries on
where it stopped after a restart. It gives ADVICE only: there is no relay code in here."""
import argparse
import json
import math
import os
import pickle
import secrets
import sqlite3
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
import numpy as np
import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

from ..edge import Controller
from ..recipes import STRICT, UNSEEN
from ..shield import SensorCheck
from .forecast import Forecaster, TARGETS
from .recordings import read, slot

BOOK = {**STRICT, **UNSEEN}
MACHINES = ("fan", "mist", "cooler")
LIMITS = dict(temperature=(-20, 70), humidity=(0, 100), co2=(0, 40000), light=(0, 200000), fan=(0, 1), mist=(0, 1), cooler=(0, 1))


def clean(d):
    """Accept only numbers in a physical range. Anything else is refused, not repaired."""
    if not isinstance(d, dict):
        raise ValueError("send one JSON object")
    out = {}
    for k, (lo, hi) in LIMITS.items():
        v = d.get(k, None if k in TARGETS else 0)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
            raise ValueError(f"{k} must be a number from {lo} to {hi}")
        out[k] = float(v)
    out["water_ok"] = d.get("water_ok", True) is not False
    return out


class LiveLab:
    def __init__(self, folder, crop, stage, kind, note):
        self.lock, self.folder = threading.RLock(), Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.stage = next(s for s in BOOK[crop] if s[0].lower() == stage.lower())
        self.crop, self.kind, self.note = crop, kind, note
        self.db = sqlite3.connect(self.folder/"readings.db", check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS five_minutes(slot INTEGER PRIMARY KEY, temperature REAL, humidity REAL,
                           co2 REAL, light REAL, fan REAL, mist REAL, cooler REAL, samples INTEGER, kind TEXT)""")
        self.brain_file = self.folder/"learned_v2.pkl"
        self.ai, self.fc, self.ran = Controller(self.stage, real=True), Forecaster(), None
        self.events, self.history, self.bin, self.now = deque(maxlen=60), deque(maxlen=288), {}, None
        self.answer, self.forecast, self.refused, self.saved = {}, None, 0, 0
        self.alarm, self.good, self.check = "", True, SensorCheck()
        if self.brain_file.exists():
            with open(self.brain_file, "rb") as f:           # written by this program only
                old = pickle.load(f)
            self.fc = old["forecaster"]
            if old["stage"] == self.stage:
                self.ai = old["controller"]
            self.say("Rule", f"Loaded what was learned from {self.fc.t['co2'].n} earlier checks")

    def say(self, who, text):
        when = datetime.fromtimestamp(self.now*300).isoformat(timespec="minutes") if self.now and self.kind == "live" else self.clock()
        self.events.appendleft({"time": when, "who": who, "text": text})

    def clock(self):
        return "" if self.now is None else np.datetime64(self.now*300, "s").item().isoformat(timespec="minutes")

    def sample(self, d, when):
        """Add one checked reading. A five-minute slot is processed when the next one starts."""
        with self.lock:
            s = slot(when)
            if self.now is not None and s < self.now:
                return
            if self.now is not None and s > self.now and self.bin:
                self.process()
            self.now = s
            self.bin.setdefault("rows", []).append(d)

    def step(self, d, when, ran):
        """Closed loop with the simulated room: decide at once. ran: duty since the last reading."""
        with self.lock:
            self.now, self.bin, self.ran = slot(when), {"rows": [d]}, ran
            self.process()
            return self.answer.get("command")

    def process(self):
        rows, self.bin = self.bin["rows"], {}
        m = {k: sum(r[k] for r in rows)/len(rows) for k in LIMITS}
        y, duty = tuple(m[k] for k in TARGETS), tuple(m[k] for k in MACHINES)
        water = all(r["water_ok"] for r in rows)
        at = np.datetime64(self.now*300, "s").item()
        hour = at.hour+at.minute/60
        self.db.execute("INSERT OR REPLACE INTO five_minutes VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (self.now, *y, m["light"], *duty, len(rows), self.kind))
        self.db.commit()
        good = self.check.ok(y)
        if good != self.good:
            self.say("Rule", "Readings are good again" if good else "Reading refused: missing, impossible or frozen. Learning is paused")
        self.good, learned = good, None
        if good:
            learned, notes = self.fc.update(self.now, y, hour, at.weekday() > 4, m["light"], duty)
            for n in notes:
                self.say("AI", n)
        self.forecast = learned
        self.answer = self.ai.decide(y, hour, water, self.ran)
        self.ran = duty
        alarm = self.answer.get("alarm", "")
        if self.kind == "twin" and alarm != self.alarm and alarm:
            self.say("AI", f"Machine check: {alarm}")
        self.alarm = alarm
        self.history.append({"slot": self.now, "y": [round(v, 2) for v in y],
                             "f": [learned[k]["value"] for k in TARGETS] if learned else None,
                             "w": [learned[k]["range"] for k in TARGETS] if learned else None})
        if self.fc.step-self.saved >= 12 or not self.saved:
            self.save()

    def save(self):
        tmp = self.brain_file.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump({"forecaster": self.fc, "controller": self.ai, "stage": self.stage}, f)
        os.replace(tmp, self.brain_file)
        self.saved = self.fc.step

    def state(self):
        with self.lock:
            b = self.stage
            h = list(self.history)
            y = h[-1]["y"] if h else None
            ok = None if not y else [b[2] <= y[0] <= b[3], b[4] <= y[1] <= b[5], y[2] <= b[6]]
            curve = self.fc.curve[-3*2016:]
            learn = []
            for i in range(3):
                c = [x for x in curve if x[1] == i]
                n = max(1, len(c)//40)
                learn.append([[round(sum(x[j] for x in c[k:k+n])/len(c[k:k+n]), 3) for j in (2, 3)] for k in range(0, len(c), n)])
            return {"kind": self.kind, "note": self.note, "crop": self.crop, "stage": b[0], "band": b[2:7], "clock": self.clock(),
                    "ok": ok, "good": self.good, "history": h, "forecast": self.forecast, "report": self.fc.report(), "learning": learn,
                    "command": self.answer.get("command"), "before_shield": self.answer.get("learned"), "ran": self.ran,
                    "stored": self.db.execute("SELECT COUNT(*) FROM five_minutes").fetchone()[0],
                    "refused": self.refused, "events": list(self.events)}


def feed_replay(lab, files, speed, stop):
    for s, t, y, light in read(*files):
        if stop.is_set():
            return
        try:
            lab.sample(clean(dict(zip(TARGETS, y), light=light)), t)
        except ValueError:
            lab.refused += 1
        stop.wait(300/speed)
    lab.say("Rule", "The recording has ended")


def feed_twin(lab, month, speed, stop, seed=5):
    """Closed loop: here, and only here, the AI's advice is carried out, by the simulated room."""
    from ..weather import EXAM, RealTwin
    from datetime import timedelta
    tw, i = RealTwin(1, seed, EXAM, days=60), np.arange(1)
    tw.begin(i, np.array([month-1]))
    tw.set_stage(i, lab.stage[2:])
    tw.place(i)
    start, act, first = datetime(2015, 1, 1)+timedelta(hours=int(tw.day0[0])), np.zeros(3), True
    lab.note += f" Weather measured at Patna from {start:%d %B %Y}."
    while not stop.is_set() and tw.minute[0] < 1440*60:
        y = tw.sense()[:, 0]
        now = start+timedelta(minutes=float(tw.minute[0]))
        duty = tuple(map(float, act))
        d = clean(dict(zip(TARGETS, map(float, y)), light=450.*float(tw.light()[0]), **dict(zip(MACHINES, duty))))
        act, first = np.array(lab.step(d, now, None if first else duty) or [.3, 0, 0]), False
        tw.step(act[:, None])
        stop.wait(300/speed)


def feed_mqtt(lab, url, stop):
    import paho.mqtt.client as mqtt
    from urllib.parse import urlparse
    u = urlparse(url)

    def connected(c, *_):
        c.subscribe(u.path.strip("/") or "mycotech/room1", qos=1)
        lab.say("Rule", "Connected to the sensor network")

    def message(c, _, m):
        try:
            lab.sample(clean(json.loads(m.payload)), datetime.now())
        except (ValueError, UnicodeDecodeError):
            lab.refused += 1

    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.on_connect, c.on_message = connected, message
    if os.environ.get("MQTT_USER"):
        c.username_pw_set(os.environ["MQTT_USER"], os.environ.get("MQTT_PASSWORD"))
    c.connect_async(u.hostname, u.port or 1883)
    c.loop_start()
    stop.wait()
    c.loop_stop()


def build(lab, token=None):
    app, page = FastAPI(title="MycoTech live lab"), Path(__file__).with_name("lab.html")

    @app.get("/", response_class=HTMLResponse)
    def home():
        return page.read_text(encoding="utf-8")

    @app.get("/api/state")
    def state():
        return lab.state()

    @app.post("/api/reading")
    async def reading(request: Request, authorization: str = Header("")):
        if token and not secrets.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
            raise HTTPException(401, "wrong or missing token")
        if lab.kind != "live":
            raise HTTPException(409, "this lab is showing a recording or a simulation, not live sensors")
        body = await request.body()
        try:
            if len(body) > 2000:
                raise ValueError("too long")
            lab.sample(clean(json.loads(body)), datetime.now())
        except ValueError as e:
            lab.refused += 1
            raise HTTPException(422, str(e))
        return {"stored": True}
    return app


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", default="http")
    p.add_argument("--crop", default="oyster", choices=BOOK)
    p.add_argument("--stage", default="Fruiting")
    p.add_argument("--room", default="room1", help="each room keeps its own memory")
    p.add_argument("--data", default="lab-data")
    p.add_argument("--speed", type=float, default=600, help="replay and twin only: times faster than real time")
    p.add_argument("--month", type=int, default=5, choices=range(1, 13), help="twin only")
    p.add_argument("--note", default="")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()
    token, kind = os.environ.get("MYCOTECH_TOKEN"), "live"
    if a.host not in ("127.0.0.1", "localhost") and a.source == "http" and not token:
        p.error("set MYCOTECH_TOKEN before opening the lab to the network, so that strangers cannot send readings")
    if not any(s[0].lower() == a.stage.lower() for s in BOOK[a.crop]):
        p.error("stages for this crop: "+", ".join(s[0] for s in BOOK[a.crop]))
    if a.source.startswith("replay:"):
        kind = "recording"
    elif a.source == "twin":
        kind = "twin"
    notes = {"live": "Readings arrive from sensors.", "recording": "A recording of a real room, played back faster.",
             "twin": "The room is simulated."}
    lab = LiveLab(Path(a.data)/f"{a.room}-{kind}", a.crop, a.stage, kind, a.note or notes[kind])
    stop = threading.Event()
    feed = {"recording": lambda: feed_replay(lab, a.source[7:].split(","), a.speed, stop),
            "twin": lambda: feed_twin(lab, a.month, a.speed, stop),
            "live": (lambda: feed_mqtt(lab, a.source, stop)) if a.source.startswith("mqtt://") else None}[kind]
    if feed:
        threading.Thread(target=feed, daemon=True).start()
    print(f"Open http://localhost:{a.port} in your browser")
    try:
        uvicorn.run(build(lab, token), host=a.host, port=a.port, log_level="warning")
    finally:
        stop.set()
        with lab.lock:
            lab.save()


if __name__ == "__main__":
    main()
