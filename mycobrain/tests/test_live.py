"""The live lab: honest scoring, refusal of bad messages, memory after a restart, real MQTT."""
import asyncio
import json
import math
import random
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np

try:
    from fastapi.testclient import TestClient
    from mycobrain.live import server
    from mycobrain.live.forecast import Forecaster
except ImportError:
    raise unittest.SkipTest("pip install -r mycobrain/requirements-live.txt")
from mycobrain.weather import CHOOSE, EXAM, RealTwin, TRAIN, load

GOOD = {"temperature": 23.0, "humidity": 88, "co2": 760}


def lab(folder, kind="live"):
    return server.LiveLab(folder, "oyster", "Fruiting", kind, "")


class Weather(unittest.TestCase):
    def test_years_do_not_overlap(self):
        self.assertFalse(set(TRAIN) & set(CHOOSE) | set(TRAIN) & set(EXAM) | set(CHOOSE) & set(EXAM))
        year = load()[2]
        for years in (TRAIN, CHOOSE, EXAM):
            tw = RealTwin(1, 0, years, days=6)
            for s in np.concatenate(tw.starts):
                self.assertTrue(year[s] in years and year[s+24*6] in years)

    def test_room_feels_the_measured_air(self):
        tw = RealTwin(3, 0, EXAM, days=6)
        tw.begin(np.arange(3), np.array([0, 5, 9]))
        tw.local[:] = 0
        tw.minute[:] = 120
        np.testing.assert_allclose(tw.outside()[0], load()[0][tw.day0+2])


class Learning(unittest.TestCase):
    def test_learns_a_pattern_and_scores_before_learning(self):
        f, r = Forecaster(), random.Random(1)
        for k in range(1200):
            h = k/12 % 24
            f.update(k, (24+3*math.sin(math.pi*h/12)+r.gauss(0, .03), 85+4*math.cos(math.pi*h/12)+r.gauss(0, .2), 800+r.gauss(0, 10)), h)
        rep = f.report()
        self.assertGreater(rep["temperature"]["better_than_no_change_pct"], 40)
        # With this much sensor noise a perfect forecast would gain about 50 percent.
        self.assertGreater(rep["humidity"]["better_than_no_change_pct"], 25)
        self.assertAlmostEqual(rep["temperature"]["range_was_right_pct"], 90, delta=4)

    def test_pure_noise_is_not_reported_as_skill_on_the_future(self):
        # A random walk cannot be forecast: the honest answer is close to "no change".
        f, r, y = Forecaster(), random.Random(2), [24., 85., 800.]
        for k in range(1500):
            y = [y[0]+r.gauss(0, .05), y[1]+r.gauss(0, .2), y[2]+r.gauss(0, 5)]
            f.update(k, y, k/12 % 24)
        for t in f.report().values():
            self.assertLess(t["better_than_no_change_pct"], 5)

    def test_a_gap_is_not_scored(self):
        f = Forecaster()
        for k in [*range(20), *range(500, 520)]:
            f.update(k, (23, 88, 760+k % 3), 1)
        self.assertEqual(f.t["co2"].n, 2*(20-12))


class Install(unittest.TestCase):
    def test_runs_without_training_packages(self):
        code = ("import sys\nclass No:\n    def find_spec(self, name, *_):\n"
                "        if name.split('.')[0] in ('torch', 'gymnasium', 'stable_baselines3'): raise ModuleNotFoundError(name)\n"
                "sys.meta_path.insert(0, No())\nimport mycobrain.edge, mycobrain.lab, mycobrain.live.server")
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=Path(__file__).parents[2])
        self.assertEqual(out.returncode, 0, out.stderr[-500:])


class Server(unittest.TestCase):
    def test_messages(self):
        with tempfile.TemporaryDirectory() as d:
            L = lab(d)
            c = TestClient(server.build(L, "secret"))
            ok = {"Authorization": "Bearer secret"}
            self.assertEqual(c.post("/api/reading", json=GOOD).status_code, 401)
            self.assertEqual(c.post("/api/reading", json=GOOD, headers=ok).status_code, 200)
            for bad in ({"temperature": 23}, {**GOOD, "co2": "760"}, {**GOOD, "humidity": 140}, {**GOOD, "co2": True}, [1]):
                self.assertEqual(c.post("/api/reading", json=bad, headers=ok).status_code, 422, bad)
            self.assertEqual(c.post("/api/reading", content='{"temperature":NaN,"humidity":80,"co2":700}', headers=ok).status_code, 422)
            self.assertEqual(L.refused, 6)
            self.assertIn("MycoTech live lab", c.get("/").text)
            L.db.close()

    def test_frozen_sensor_and_restart(self):
        with tempfile.TemporaryDirectory() as d:
            L, t, r = lab(d), datetime(2026, 1, 1), random.Random(3)
            for k in range(120):
                L.sample(server.clean({**GOOD, "co2": 700+r.gauss(0, 20)}), t+timedelta(minutes=5*k))
            n = L.fc.t["co2"].n
            self.assertGreater(n, 80)
            self.assertIsNotNone(L.state()["command"])
            for k in range(120, 132):
                L.sample(server.clean(GOOD), t+timedelta(minutes=5*k))
            s = L.state()
            self.assertFalse(s["good"])
            self.assertIsNone(s["command"])                       # no advice on a frozen sensor
            L.save()
            L.db.close()
            M = lab(d)
            self.assertGreaterEqual(M.fc.t["co2"].n, n)
            self.assertEqual(M.state()["stored"], 131)
            M.db.close()

    def test_real_mqtt_network(self):
        try:
            from amqtt.broker import Broker
        except ImportError:
            self.skipTest("pip install amqtt")
        port, up, loop = 18831, threading.Event(), asyncio.new_event_loop()

        async def run():
            self.broker = Broker({"listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{port}"}},
                                  "plugins": {"amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True}}})
            await self.broker.start()
            up.set()
        threading.Thread(target=lambda: (loop.create_task(run()), loop.run_forever()), daemon=True).start()
        self.assertTrue(up.wait(10))
        with tempfile.TemporaryDirectory() as d:
            L, stop = lab(d), threading.Event()
            t = threading.Thread(target=server.feed_mqtt, args=(L, f"mqtt://127.0.0.1:{port}/mycotech/room1", stop))
            t.start()
            end = time.time()+10
            while not L.events and time.time() < end:
                time.sleep(.05)
            out = subprocess.run([sys.executable, "-m", "mycobrain.live.sensor_node", "--broker", "127.0.0.1", "--port", str(port),
                                  "--fake", "--count", "5", "--every", ".05"], capture_output=True, text=True, timeout=30,
                                 cwd=Path(__file__).parents[2])
            self.assertIn("sent 5", out.stdout, out.stderr)
            time.sleep(.5)
            got = len(L.bin.get("rows", []))+5*L.state()["stored"]
            stop.set()
            t.join(5)
            L.db.close()
            self.assertGreaterEqual(got, 5)
        asyncio.run_coroutine_threadsafe(self.broker.shutdown(), loop).result(10)
        loop.call_soon_threadsafe(loop.stop)


if __name__ == "__main__":
    unittest.main()
