"""Backend secimi. Yeni kontrol birimi = yeni bir backend modulu."""


def create_hardware(backend, cfg):
    if backend == "sim":
        from . import sim
        return sim.create(cfg)
    if backend == "rpi":
        from . import rpi  # pigpio yalnizca Pi'de gerekli
        return rpi.create(cfg)
    raise ValueError("Bilinmeyen backend: %s (sim | rpi)" % backend)
