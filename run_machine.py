"""Makineyi baslatir ve komut sunucusunu acar.

Raspberry Pi uzerinde:   python3 run_machine.py --backend rpi
PC'de simulasyonla:      python run_machine.py --backend sim
"""
import argparse
import logging

from ballmachine.config import load_config
from ballmachine.core.machine import BallMachine
from ballmachine.hal import create_hardware
from ballmachine.protocol.server import CommandServer


def main():
    ap = argparse.ArgumentParser(description="Masa tenisi top makinesi")
    ap.add_argument("--backend", default="sim", choices=["sim", "rpi"])
    ap.add_argument("--config", default=None, help="JSON konfig dosyasi")
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    cfg = load_config(args.config)
    host = args.host or cfg["server"]["host"]
    port = args.port or cfg["server"]["port"]

    machine = BallMachine(create_hardware(args.backend, cfg), cfg)
    server = CommandServer(machine, host, port,
                           cfg.get("safety", {}).get("stop_on_disconnect", True))
    logging.info("Backend=%s, komut sunucusu %s:%d", args.backend, host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        machine.shutdown()


if __name__ == "__main__":
    main()
