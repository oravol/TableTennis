"""Calisma modlari: her mod, siradaki atisin (Shot) parametrelerini uretir.

Yeni bir mod eklemek icin Mode'dan turetip next_shot() yazmak ve MODES
sozlugune eklemek yeterlidir. Arayuzler (PC, LCD+encoder) mod listesini
buradan okur.
"""
import random

DEFAULT_SETTINGS = {
    "speed": 50,             # 0..100  top hizi
    "spin": 50,              # 0..100  falso miktari (yonu moda gore belirlenir)
    "shot_interval": 2.0,    # sn; top sensoru yoksa ayarlarin degisme araligi
    "pan_center": 0.0,       # derece, yatay hedef merkezi (+ sag)
    "pan_spread": 0.0,       # derece, merkezden sapma
    "pan_placement": "fixed",
    "tilt_center": 0.0,      # derece, dikey aci merkezi (+ yukari)
    "tilt_spread": 0.0,
    "tilt_placement": "fixed",
    "mix": ["flat", "topspin", "backspin"],  # karisik modda kullanilacak tipler
    "speed_jitter": 0,       # karisik modda hiza eklenecek +/- rastgele sapma
}

PLACEMENTS = ("fixed", "alternate", "random")
KINDS = ("flat", "topspin", "backspin")


class Shot(object):
    """Tek bir atisin hedef degerleri."""

    def __init__(self, kind, speed, spin, pan, tilt):
        self.kind = kind    # "flat" | "topspin" | "backspin"
        self.speed = speed  # 0..100
        self.spin = spin    # -100..100 (isaretli)
        self.pan = pan      # derece
        self.tilt = tilt    # derece

    def as_dict(self):
        return {"kind": self.kind, "speed": self.speed, "spin": self.spin,
                "pan": self.pan, "tilt": self.tilt}

    def __repr__(self):
        return "Shot(%s, speed=%s, spin=%s, pan=%.1f, tilt=%.1f)" % (
            self.kind, self.speed, self.spin, self.pan, self.tilt)


def signed_spin(kind, amount):
    if kind == "topspin":
        return abs(amount)
    if kind == "backspin":
        return -abs(amount)
    return 0


class Placement(object):
    """Bir eksenin (pan veya tilt) hedef acisini atistan atisa uretir."""

    def __init__(self, axis, rng=None):
        self.axis = axis
        self.rng = rng or random
        self.count = 0

    def next_angle(self, settings):
        center = float(settings[self.axis + "_center"])
        spread = abs(float(settings[self.axis + "_spread"]))
        style = settings[self.axis + "_placement"]
        self.count += 1
        if style == "alternate" and spread > 0:
            return center + (spread if self.count % 2 else -spread)
        if style == "random" and spread > 0:
            return center + self.rng.uniform(-spread, spread)
        return center


class Mode(object):
    name = "base"
    label = "Temel"

    def __init__(self, rng=None):
        self.rng = rng or random
        self.pan = Placement("pan", self.rng)
        self.tilt = Placement("tilt", self.rng)

    def make_shot(self, kind, speed, settings):
        return Shot(kind, speed, signed_spin(kind, settings["spin"]),
                    self.pan.next_angle(settings),
                    self.tilt.next_angle(settings))

    def next_shot(self, settings):
        raise NotImplementedError


class SingleKindMode(Mode):
    kind = "flat"

    def next_shot(self, settings):
        return self.make_shot(self.kind, settings["speed"], settings)


class FlatMode(SingleKindMode):
    name = "flat"
    label = "Duz top"
    kind = "flat"


class TopspinMode(SingleKindMode):
    name = "topspin"
    label = "Topspin (ileri falso)"
    kind = "topspin"


class BackspinMode(SingleKindMode):
    name = "backspin"
    label = "Backspin (kesme)"
    kind = "backspin"


class MixedMode(Mode):
    """Her atista `mix` listesinden rastgele bir tip secer."""
    name = "mixed"
    label = "Karisik"

    def next_shot(self, settings):
        kind = self.rng.choice(settings.get("mix") or ["flat"])
        speed = settings["speed"]
        jitter = int(settings.get("speed_jitter", 0))
        if jitter:
            speed = max(0, min(100, speed + self.rng.randint(-jitter, jitter)))
        return self.make_shot(kind, speed, settings)


MODES = {}
for _cls in (FlatMode, TopspinMode, BackspinMode, MixedMode):
    MODES[_cls.name] = _cls


def create_mode(name, rng=None):
    if name not in MODES:
        raise ValueError("Bilinmeyen mod: %s" % name)
    return MODES[name](rng)


def validate_settings(settings):
    """Ayarlari dogrular; hatali anahtar/degerde ValueError."""
    out = {}
    for key, value in settings.items():
        if key not in DEFAULT_SETTINGS:
            raise ValueError("Bilinmeyen ayar: %s" % key)
        if key in ("speed", "spin"):
            value = int(value)
            if not 0 <= value <= 100:
                raise ValueError("%s 0..100 arasinda olmali" % key)
        elif key == "shot_interval":
            value = float(value)
            if not 0.1 <= value <= 60:
                raise ValueError("shot_interval 0.1..60 sn arasinda olmali")
        elif key in ("pan_center", "pan_spread", "tilt_center", "tilt_spread"):
            value = float(value)
        elif key == "speed_jitter":
            value = int(value)
            if not 0 <= value <= 50:
                raise ValueError("speed_jitter 0..50 arasinda olmali")
        elif key in ("pan_placement", "tilt_placement"):
            if value not in PLACEMENTS:
                raise ValueError("%s: %s" % (key, ", ".join(PLACEMENTS)))
        elif key == "mix":
            value = list(value)
            for k in value:
                if k not in KINDS:
                    raise ValueError("mix icinde gecersiz tip: %s" % k)
            if not value:
                raise ValueError("mix bos olamaz")
        out[key] = value
    return out
