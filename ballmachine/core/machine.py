"""Makine kontrolcusu: modu calistirir, motorlari HAL uzerinden surer.

Toplar yercekimiyle duser; makine topun ne zaman gelecegini belirlemez.
Akis her atis icin:
    1. Siradaki atisi uret (mod)
    2. Tekerlek hizlarini ayarla, oturmasini bekle
    3. Pan/tilt eksenlerini hedef aciya getir
    4. Bekle:
       - top sensoru varsa: top gecene kadar (her top = bir atis)
       - yoksa: shot_interval saniye (zaman tabanli degisim)

Bu dosya CPython (threading) kullanir. ESP32'ye geciste ayni akis
MicroPython'da basit bir dongu olarak yazilir; spin.py ve modes.py
oldugu gibi kullanilir.
"""
import logging
import threading
import time

from .modes import DEFAULT_SETTINGS, MODES, create_mode, validate_settings
from .spin import clamp, wheel_speeds

log = logging.getLogger("machine")

AXES = ("pan", "tilt")


class BallMachine(object):
    def __init__(self, hw, cfg, rng=None, clock=time.monotonic):
        self.hw = hw
        self.cfg = cfg
        self.rng = rng
        self.clock = clock

        defaults = dict(cfg.get("defaults", {}))
        mode_name = defaults.pop("mode", "flat")
        self.settings = dict(DEFAULT_SETTINGS)
        self.settings.update(validate_settings(defaults))
        self.mode = create_mode(mode_name, rng)

        self._lock = threading.RLock()
        self._stop_evt = threading.Event()
        self._thread = None
        self._armed = False

        self.state = "idle"  # idle | arming | running | error
        self.shots = 0       # uygulanan atis ayari sayisi
        self.balls = 0       # sensorle sayilan top (sensor yoksa 0)
        self.last_shot = None
        self.last_error = None
        self.angles = {"pan": 0.0, "tilt": 0.0}
        self.wheels = (0.0, 0.0)

    # ---- Komut API'si (arayuzler bunu cagirir) ---------------------------
    def set_mode(self, name):
        with self._lock:
            self.mode = create_mode(name, self.rng)

    def update_settings(self, changes):
        clean = validate_settings(changes)
        min_iv = self.cfg.get("safety", {}).get("min_shot_interval", 0.1)
        if "shot_interval" in clean and clean["shot_interval"] < min_iv:
            raise ValueError("shot_interval en az %s sn olabilir" % min_iv)
        with self._lock:
            self.settings.update(clean)

    def start(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_evt.clear()
            self.last_error = None
            self._thread = threading.Thread(target=self._run, name="machine",
                                            daemon=True)
            self._thread.start()

    def stop(self, timeout=10.0):
        self._stop_evt.set()
        t = self._thread
        if t and t.is_alive() and t is not threading.current_thread():
            t.join(timeout)

    def emergency_stop(self):
        """Dongu beklenmeden cikislari hemen guvenli duruma alir."""
        self._stop_evt.set()
        self._safe_outputs(release_steppers=True)
        log.warning("ACIL STOP: step suruculer serbest, eksen konumlari "
                    "artik guvenilir degil (homing gerekir)")

    def shutdown(self):
        self.stop()
        self._safe_outputs(release_steppers=True)
        for esc in (self.hw.esc_top, self.hw.esc_bottom):
            try:
                esc.release()
            except Exception:
                log.exception("ESC kapatilamadi")
        self.hw.close()

    def status(self):
        with self._lock:
            return {
                "state": self.state,
                "mode": self.mode.name,
                "settings": dict(self.settings),
                "ball_sensor": self.hw.ball_sensor is not None,
                "shots": self.shots,
                "balls": self.balls,
                "last_shot": self.last_shot.as_dict() if self.last_shot else None,
                "pan_deg": round(self.angles["pan"], 2),
                "tilt_deg": round(self.angles["tilt"], 2),
                "wheels": [round(self.wheels[0], 3), round(self.wheels[1], 3)],
                "last_error": self.last_error,
            }

    def mode_list(self):
        return [{"name": n, "label": c.label} for n, c in MODES.items()]

    # ---- Calisma dongusu -------------------------------------------------
    def _run(self):
        try:
            if not self._armed:
                self.state = "arming"
                self._arm_escs()
            if self._stop_evt.is_set():
                return
            for st in self.hw.steppers():
                st.enable()
            self.state = "running"
            first = True
            while not self._stop_evt.is_set():
                with self._lock:
                    settings = dict(self.settings)
                    mode = self.mode
                shot = mode.next_shot(settings)
                self._apply_wheels(shot, first)
                first = False
                for axis in AXES:
                    if self._stop_evt.is_set():
                        break
                    self._move_axis(axis, getattr(shot, axis))
                if self._stop_evt.is_set():
                    break
                with self._lock:
                    self.shots += 1
                    self.last_shot = shot
                log.info("Atis #%d hazir: %r", self.shots, shot)
                self._wait_next(settings)
        except Exception as exc:
            log.exception("Calisma hatasi")
            self.last_error = str(exc)
            self.state = "error"
        finally:
            self._safe_outputs()
            if self.state != "error":
                self.state = "idle"

    def _wait_next(self, settings):
        sensor = self.hw.ball_sensor
        if sensor is None:
            self._stop_evt.wait(settings["shot_interval"])
            return
        while not self._stop_evt.is_set():
            if sensor.wait_for_ball(0.2):
                with self._lock:
                    self.balls += 1
                log.info("Top #%d gecti", self.balls)
                return

    def _arm_escs(self):
        threads = [threading.Thread(target=e.arm)
                   for e in (self.hw.esc_top, self.hw.esc_bottom)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self._armed = True

    def _apply_wheels(self, shot, first):
        w = self.cfg["wheels"]
        top, bottom = wheel_speeds(shot.speed, shot.spin, w["max_spin_ratio"])
        limit = w.get("max_throttle", 1.0)   # guvenlik: baski teker devir siniri
        top, bottom = top * limit, bottom * limit
        old_top, old_bottom = self.wheels
        self.hw.esc_top.set_throttle(top)
        self.hw.esc_bottom.set_throttle(bottom)
        self.wheels = (top, bottom)
        # Tekerleklerin yeni hiza oturmasini bekle (hiz degisimiyle orantili).
        if first:
            wait = w["spinup_seconds"] * max(top, bottom)
        else:
            delta = max(abs(top - old_top), abs(bottom - old_bottom))
            wait = w["spinup_seconds"] * delta if delta > w["settle_threshold"] else 0
        if wait > 0:
            self._stop_evt.wait(wait)

    def _move_axis(self, axis, target_deg):
        c = self.cfg[axis]
        target = clamp(target_deg, c["min_deg"], c["max_deg"])
        steps = int(round((target - self.angles[axis]) * c["steps_per_degree"]))
        if steps:
            getattr(self.hw, axis).move_steps(steps, c["steps_per_sec"])
            self.angles[axis] += steps / float(c["steps_per_degree"])

    def _safe_outputs(self, release_steppers=False):
        """Tekerlekleri durdurur. Normal durdurmada step motorlar enerjili
        kalir: tilt ekseni kafanin agirligiyla dusmesin ve konum kaybolmasin.
        Acil stop ve kapanista suruculer tamamen serbest birakilir."""
        for esc in (self.hw.esc_top, self.hw.esc_bottom):
            try:
                if self._armed:
                    esc.set_throttle(0.0)
            except Exception:
                log.exception("ESC durdurulamadi")
        if not release_steppers:
            self.wheels = (0.0, 0.0)
            return
        for st in self.hw.steppers():
            try:
                st.disable()
            except Exception:
                log.exception("Step surucu kapatilamadi")
        self.wheels = (0.0, 0.0)
