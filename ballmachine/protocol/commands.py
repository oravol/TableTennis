"""Tasima katmanindan bagimsiz komut isleyici.

Mesajlar JSON nesneleridir: {"cmd": "...", ...}. Ayni isleyici TCP, seri
port veya ileride LCD/encoder menusu tarafindan kullanilabilir.

Komutlar:
  ping | modes | status | start | stop | estop
  set_mode  {"mode": "topspin"}
  set       {"settings": {"speed": 60, "spin": 40, ...}}
"""
from ..core.modes import PLACEMENTS


def handle(machine, msg):
    try:
        cmd = msg.get("cmd")
        if cmd == "ping":
            return {"ok": True, "pong": True}
        if cmd == "modes":
            return {"ok": True, "modes": machine.mode_list(),
                    "placements": list(PLACEMENTS)}
        if cmd == "status":
            return {"ok": True, "status": machine.status()}
        if cmd == "set_mode":
            machine.set_mode(msg["mode"])
        elif cmd == "set":
            machine.update_settings(msg.get("settings", {}))
        elif cmd == "start":
            machine.start()
        elif cmd == "stop":
            machine.stop()
        elif cmd == "estop":
            machine.emergency_stop()
        else:
            return {"ok": False, "error": "Bilinmeyen komut: %s" % cmd}
        return {"ok": True, "status": machine.status()}
    except (KeyError, ValueError, TypeError) as exc:
        return {"ok": False, "error": str(exc)}
