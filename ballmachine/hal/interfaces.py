"""Donanim soyutlama katmani (HAL) arayuzleri.

Ust katmanlar (makine kontrolcusu) yalnizca bu arayuzleri bilir. Kontrol
birimi degistiginde (Pi 4 -> Pi Zero -> ESP32) sadece bu arayuzlerin yeni bir
uygulamasi yazilir; mod ve kontrol mantigi degismez.
"""


class Stepper(object):
    """STEP/DIR/EN girisli step motor surucusu (A4988, DRV8825, TMC2209...)."""

    def enable(self):
        raise NotImplementedError

    def disable(self):
        raise NotImplementedError

    def move_steps(self, steps, steps_per_sec):
        """Isaretli adim sayisi kadar doner; hareket bitene kadar bloklar."""
        raise NotImplementedError


class Esc(object):
    """BLDC motor icin ESC (servo tipi 50 Hz PWM, 1000-2000 us)."""

    def arm(self):
        """ESC'yi silahlandirir (minimum gazi bir sure uygular)."""
        raise NotImplementedError

    def set_throttle(self, value):
        """value: 0.0..1.0"""
        raise NotImplementedError

    def release(self):
        """Sinyali tamamen keser (kapanis)."""
        raise NotImplementedError


class BallSensor(object):
    """Topun tekerleklere girdigini algilayan sensor (IR bariyer vb.)."""

    def wait_for_ball(self, timeout):
        """timeout sn icinde top gectiyse True. Gecen top bir kez sayilir."""
        raise NotImplementedError

    def close(self):
        pass


class Hardware(object):
    """Makinedeki tum suruculer. ball_sensor opsiyoneldir (None olabilir)."""

    def __init__(self, esc_top, esc_bottom, pan, tilt, ball_sensor=None,
                 close=None):
        self.esc_top = esc_top
        self.esc_bottom = esc_bottom
        self.pan = pan
        self.tilt = tilt
        self.ball_sensor = ball_sensor
        self._close = close

    def steppers(self):
        return (self.pan, self.tilt)

    def close(self):
        if self.ball_sensor:
            self.ball_sensor.close()
        if self._close:
            self._close()
