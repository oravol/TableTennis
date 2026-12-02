import random
import threading
import time
import unittest

from ballmachine.config import load_config
from ballmachine.core.machine import BallMachine
from ballmachine.core.modes import (DEFAULT_SETTINGS, Placement, create_mode,
                                    validate_settings)
from ballmachine.core.spin import wheel_speeds
from ballmachine.hal import sim
from ballmachine.protocol.client import MachineClient
from ballmachine.protocol.server import CommandServer


def fast_cfg(sensor=False):
    cfg = load_config()
    cfg["wheels"]["spinup_seconds"] = 0.01
    cfg["defaults"]["shot_interval"] = 0.5
    cfg["ball_sensor"]["enabled"] = sensor
    cfg["ball_sensor"]["sim_period"] = 0.05
    return cfg


def wait_until(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


class SpinTests(unittest.TestCase):
    def test_flat_equal_wheels(self):
        top, bottom = wheel_speeds(60, 0)
        self.assertAlmostEqual(top, 0.6)
        self.assertAlmostEqual(bottom, 0.6)

    def test_topspin_and_backspin(self):
        top, bottom = wheel_speeds(50, 50)
        self.assertGreater(top, bottom)
        top, bottom = wheel_speeds(50, -50)
        self.assertLess(top, bottom)

    def test_clamped(self):
        top, bottom = wheel_speeds(100, 100)
        self.assertEqual(top, 1.0)
        self.assertGreaterEqual(bottom, 0.0)


class ModeTests(unittest.TestCase):
    def settings(self, **kw):
        s = dict(DEFAULT_SETTINGS)
        s.update(kw)
        return s

    def test_single_kind_signs(self):
        s = self.settings(spin=40)
        self.assertEqual(create_mode("flat").next_shot(s).spin, 0)
        self.assertEqual(create_mode("topspin").next_shot(s).spin, 40)
        self.assertEqual(create_mode("backspin").next_shot(s).spin, -40)

    def test_mixed_uses_only_selected_kinds(self):
        mode = create_mode("mixed", random.Random(1))
        s = self.settings(mix=["topspin", "backspin"], speed_jitter=10)
        kinds = set()
        for _ in range(100):
            shot = mode.next_shot(s)
            kinds.add(shot.kind)
            self.assertTrue(40 <= shot.speed <= 60)
        self.assertEqual(kinds, {"topspin", "backspin"})

    def test_alternate_placement_per_axis(self):
        pan, tilt = Placement("pan"), Placement("tilt")
        s = self.settings(pan_placement="alternate", pan_center=5, pan_spread=10,
                          tilt_placement="fixed", tilt_center=8, tilt_spread=4)
        self.assertEqual([pan.next_angle(s) for _ in range(4)], [15, -5, 15, -5])
        self.assertEqual([tilt.next_angle(s) for _ in range(3)], [8, 8, 8])

    def test_validation(self):
        for bad in ({"speed": 150}, {"pan_placement": "x"}, {"mix": []},
                    {"bogus": 1}, {"shot_interval": 0}, {"feed_rate": 30}):
            with self.assertRaises(ValueError):
                validate_settings(bad)


class MachineTests(unittest.TestCase):
    def make(self, sensor=False):
        cfg = fast_cfg(sensor)
        hw = sim.create(cfg, realtime=False)
        return hw, BallMachine(hw, cfg, rng=random.Random(0))

    def test_time_based_without_sensor(self):
        hw, m = self.make()
        m.set_mode("topspin")
        m.update_settings({"pan_spread": 10, "pan_placement": "alternate",
                           "tilt_center": 12})
        m.start()
        self.assertTrue(wait_until(lambda: m.shots >= 2))
        self.assertGreater(hw.esc_top.throttle, hw.esc_bottom.throttle)
        self.assertAlmostEqual(m.angles["tilt"], 12, places=1)
        m.stop()
        self.assertEqual(m.state, "idle")
        self.assertEqual(hw.esc_top.throttle, 0.0)
        self.assertEqual(m.balls, 0)
        # Normal durdurmada eksenler tutmaya devam eder (tilt dusmesin).
        self.assertTrue(hw.tilt.enabled)

    def test_sensor_driven(self):
        hw, m = self.make(sensor=True)
        m.set_mode("mixed")
        m.start()
        self.assertTrue(wait_until(lambda: m.balls >= 5))
        m.stop()
        self.assertGreaterEqual(m.shots, m.balls)

    def test_axis_limits(self):
        hw, m = self.make()
        for st in hw.steppers():
            st.enable()
        m._move_axis("pan", 100)
        m._move_axis("tilt", -100)
        self.assertAlmostEqual(m.angles["pan"], m.cfg["pan"]["max_deg"], places=1)
        self.assertAlmostEqual(m.angles["tilt"], m.cfg["tilt"]["min_deg"], places=1)

    def test_min_interval_safety(self):
        _, m = self.make()
        with self.assertRaises(ValueError):
            m.update_settings({"shot_interval": 0.2})

    def test_emergency_stop_releases_everything(self):
        hw, m = self.make()
        m.start()
        self.assertTrue(wait_until(lambda: m.shots >= 1))
        m.emergency_stop()
        self.assertEqual(hw.esc_top.throttle, 0.0)
        self.assertEqual(hw.esc_bottom.throttle, 0.0)
        m.stop()
        self.assertFalse(hw.pan.enabled)
        self.assertFalse(hw.tilt.enabled)


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        cfg = fast_cfg()
        self.hw = sim.create(cfg, realtime=False)
        self.machine = BallMachine(self.hw, cfg)
        self.server = CommandServer(self.machine, "127.0.0.1", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.machine.stop()

    def test_commands(self):
        c = MachineClient("127.0.0.1", self.port)
        self.assertTrue(c.request("ping")["pong"])
        self.assertEqual(len(c.request("modes")["modes"]), 4)
        self.assertTrue(c.request("set_mode", mode="mixed")["ok"])
        self.assertTrue(c.request("set", settings={"tilt_center": 5})["ok"])
        self.assertFalse(c.request("set", settings={"speed": 500})["ok"])
        self.assertFalse(c.request("nope")["ok"])
        c.request("start")
        self.assertTrue(wait_until(lambda: self.machine.shots >= 1))
        st = c.request("stop")["status"]
        self.assertEqual(st["state"], "idle")
        self.assertIn("tilt_deg", st)
        c.close()

    def test_disconnect_stops_machine(self):
        c = MachineClient("127.0.0.1", self.port)
        c.request("start")
        self.assertTrue(wait_until(lambda: self.machine.state == "running"))
        c.close()
        self.assertTrue(wait_until(lambda: self.machine.state == "idle"))


if __name__ == "__main__":
    unittest.main()
