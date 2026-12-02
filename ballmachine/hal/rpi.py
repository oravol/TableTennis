"""Raspberry Pi backend'i (Pi 4 / Pi Zero), pigpio kutuphanesi ile.

pigpio, servo darbelerini ve step darbelerini donanim zamanlamali (DMA)
uretir; Python'un zamanlama titresimi motorlara yansimaz.
Kurulum (Pi uzerinde):
    sudo apt install pigpio python3-pigpio
    sudo systemctl enable --now pigpiod
"""
import threading
import time

import pigpio

from .interfaces import BallSensor, Esc, Hardware, Stepper

# pigpio wave islemleri tek bir global kaynak; esanli kullanimi engelle.
_WAVE_LOCK = threading.Lock()
_CHUNK = 500  # bir wave'e sigdirilacak adim sayisi


class PigpioStepper(Stepper):
    def __init__(self, pi, step, dir, enable=None, invert_dir=False):
        self.pi = pi
        self.step = step
        self.dir = dir
        self.en = enable
        self.invert_dir = invert_dir
        for pin in (step, dir) + ((enable,) if enable is not None else ()):
            pi.set_mode(pin, pigpio.OUTPUT)
        pi.write(step, 0)
        self.disable()

    def enable(self):
        if self.en is not None:
            self.pi.write(self.en, 0)  # EN aktif-dusuk (A4988/TMC2209)

    def disable(self):
        if self.en is not None:
            self.pi.write(self.en, 1)

    def move_steps(self, steps, steps_per_sec):
        steps = int(steps)
        if steps == 0:
            return
        forward = (steps > 0) != self.invert_dir
        self.pi.write(self.dir, 1 if forward else 0)
        time.sleep(0.0001)  # DIR kurulum suresi
        half_us = max(2, int(500000 / float(steps_per_sec)))
        mask = 1 << self.step
        remaining = abs(steps)
        with _WAVE_LOCK:
            while remaining > 0:
                n = min(remaining, _CHUNK)
                pulses = []
                for _ in range(n):
                    pulses.append(pigpio.pulse(mask, 0, half_us))
                    pulses.append(pigpio.pulse(0, mask, half_us))
                self.pi.wave_clear()
                self.pi.wave_add_generic(pulses)
                wid = self.pi.wave_create()
                self.pi.wave_send_once(wid)
                while self.pi.wave_tx_busy():
                    time.sleep(0.001)
                self.pi.wave_delete(wid)
                remaining -= n


class PigpioEsc(Esc):
    def __init__(self, pi, pin, min_us=1000, max_us=2000, arm_seconds=3.0):
        self.pi = pi
        self.pin = pin
        self.min_us = min_us
        self.max_us = max_us
        self.arm_seconds = arm_seconds

    def arm(self):
        self.pi.set_servo_pulsewidth(self.pin, self.min_us)
        time.sleep(self.arm_seconds)

    def set_throttle(self, value):
        value = max(0.0, min(1.0, float(value)))
        us = int(self.min_us + value * (self.max_us - self.min_us))
        self.pi.set_servo_pulsewidth(self.pin, us)

    def release(self):
        self.pi.set_servo_pulsewidth(self.pin, 0)


class PigpioBallSensor(BallSensor):
    """IR bariyer / optik sensor. Kenar pigpio callback'i ile yakalanir,
    glitch filtresi titresimi bastirir."""

    def __init__(self, pi, pin, active_low=True, glitch_us=2000):
        self.pi = pi
        self._event = threading.Event()
        pi.set_mode(pin, pigpio.INPUT)
        pi.set_pull_up_down(pin, pigpio.PUD_UP if active_low else pigpio.PUD_DOWN)
        pi.set_glitch_filter(pin, glitch_us)
        edge = pigpio.FALLING_EDGE if active_low else pigpio.RISING_EDGE
        self._cb = pi.callback(pin, edge, self._on_edge)

    def _on_edge(self, gpio, level, tick):
        self._event.set()

    def wait_for_ball(self, timeout):
        if self._event.wait(timeout):
            self._event.clear()
            return True
        return False

    def close(self):
        self._cb.cancel()


def create(cfg):
    pi = pigpio.pi()
    if not pi.connected:
        raise RuntimeError("pigpiod calismiyor: sudo systemctl enable --now pigpiod")
    e = cfg["esc"]
    s = cfg["steppers"]

    def esc(name):
        return PigpioEsc(pi, e[name]["pin"], e["min_us"], e["max_us"],
                         e["arm_seconds"])

    def stepper(name):
        c = s[name]
        return PigpioStepper(pi, c["step"], c["dir"], c.get("enable"),
                             c.get("invert_dir", False))

    sensor = None
    bs = cfg.get("ball_sensor", {})
    if bs.get("enabled"):
        sensor = PigpioBallSensor(pi, bs["pin"], bs.get("active_low", True),
                                  bs.get("glitch_us", 2000))
    return Hardware(esc("top"), esc("bottom"), stepper("pan"),
                    stepper("tilt"), sensor, close=pi.stop)
