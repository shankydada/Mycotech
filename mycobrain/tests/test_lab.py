"""The simulation lab: sensor bytes, sensor faults, and the Pi controller in the loop."""
import unittest
import numpy as np

from mycobrain import sensorbus as s
from mycobrain.lab import Lab, run


class LabTest(unittest.TestCase):
    def test_bytes_survive_the_wire(self):
        self.assertEqual(s.crc8(bytes([0xBE, 0xEF])), 0x92)            # data sheet example
        t, h = s.read_sht4x(s.sht4x(23.4, 88.2))
        self.assertAlmostEqual(t, 23.4, 2)
        self.assertAlmostEqual(h, 88.2, 2)
        self.assertEqual(s.read_scd41(s.scd41(812, 23, 88)), 812)
        bad = bytearray(s.sht4x(23.4, 88.2))
        bad[0] ^= 1
        self.assertRaises(ValueError, s.read_sht4x, bytes(bad))

    def test_every_sensor_fault_is_noticed(self):
        want = {"unplugged": "no answer", "frozen": "frozen", "corrupt": "bad checksum", "drift": "probes disagree"}
        for kind, state in want.items():
            lab = Lab(month=3)
            run(lab, .5, [f"probe A:{kind}@2"])
            self.assertIn(("RULE", f"probe A: {state}"), [e[1:] for e in lab.events], kind)
            self.assertEqual(lab.mode, "AI", "the second probe should keep the AI running")

    def test_a_frozen_probe_never_gets_the_healthy_one_blamed(self):
        for seed in range(6):
            lab = Lab(month=3, seed=seed)
            run(lab, .6, ["fan@4", "probe A:frozen@8"])
            self.assertFalse([e for e in lab.events if e[2] in ("probe B: jumped", "probe B: frozen")])

    def test_no_co2_reading_means_no_ai(self):
        lab = Lab(month=3)
        rows = run(lab, .25, ["co2:unplugged@2"])
        self.assertEqual(rows[-1]["in_charge"], "RULE")
        self.assertIsNone(rows[-1]["network"])
        self.assertGreaterEqual(rows[-1]["command"][0], .3)            # fresh air keeps running

    def test_ai_names_a_dead_fan_and_empty_tank_stops_mist(self):
        lab = Lab(month=3)
        run(lab, 1.5, ["fan@12"])
        said = [e[2] for e in lab.events if e[1] == "AI"]
        self.assertIn("Fan not moving air", said[0])
        self.assertLess(len(said), 6, "the alarm must not flicker")
        dry = Lab(month=3)
        self.assertTrue(all(r["command"][1] == 0 for r in run(dry, .5, ["tank@0"])))

    def test_forecast_band_is_calibrated(self):
        lab = Lab(month=3)
        run(lab, 6)
        for b in lab.bands:
            self.assertTrue(.87 <= b.hit/b.n <= .93, b.hit/b.n)

    def test_rules_repeat_exactly(self):
        a, b = (run(Lab(month=3), .5, ["fan@3"]) for _ in range(2))
        self.assertEqual([r["command"] for r in a], [r["command"] for r in b])
        self.assertTrue(np.isfinite(a[-1]["command"]).all())


if __name__ == "__main__":
    unittest.main()
