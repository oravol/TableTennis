"""Simulasyon backend'i: donanim olmadan PC'de gelistirme ve test icin."""
import logging
import time

from .interfaces import BallSensor, Esc, Hardware, Stepper

log = logging.getLogger("sim")


class SimStepper(Stepper):
    def __init__(self, name, realtime=True):
        self.name = name
        self.position = 0
        self.enabled = False
        self.realtime = realtime

    def enable(self):
        self.enabled = True

    def disable(self):
        self.enabled = False

    def move_steps(self, steps, steps_per_sec):
        if not self.enabled:
            raise RuntimeError("%s: surucu etkin degil" % self.name)
        steps = int(steps)
        if steps and self.realtime:
            time.sleep(abs(steps) / float(steps_per_sec))
        self.position += steps
        log.debug("%s: %+d adim -> konum %d", self.name, steps, self.position)


class SimEsc(Esc):
    def __init__(self, name):
        self.name = name
        self.throttle = 0.0
        self.armed = False

    def arm(self):
        self.armed = True
        self.throttle = 0.0
        log.info("%s: silahlandi", self.name)

    def set_throttle(self, value):
        if not self.armed:
            raise RuntimeError("%s: ESC silahlanmadi" % self.name)
        self.throttle = max(0.0, min(1.0, float(value)))
        log.debug("%s: gaz %.2f", self.name, self.throttle)

    def release(self):
        self.throttle = 0.0
        self.armed = False


class SimBallSensor(BallSensor):
    """Yercekimiyle gelen toplari sabit aralikla 'algilar'."""

    def __init__(self, period):
        self.period = float(period)
        self._next = time.monotonic() + self.period

    def wait_for_ball(self, timeout):
        now = time.monotonic()
        if now < self._next:
            time.sleep(min(timeout, self._next - now))
        if time.monotonic() >= self._next:
            self._next = max(self._next + self.period, time.monotonic())
            return True
        return False


def create(cfg, realtime=True):
    sensor = None
    bs = (cfg or {}).get("ball_sensor", {})
    if bs.get("enabled"):
        sensor = SimBallSensor(bs.get("sim_period", 1.5))
    return Hardware(SimEsc("esc_top"), SimEsc("esc_bottom"),
                    SimStepper("pan", realtime), SimStepper("tilt", realtime),
                    sensor)
