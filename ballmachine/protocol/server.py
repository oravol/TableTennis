"""Satir tabanli JSON komut sunucusu (TCP). Her satir bir komut/cevap."""
import json
import logging
import socketserver
import threading

from .commands import handle

log = logging.getLogger("server")


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        srv = self.server
        srv.client_joined(self.client_address)
        try:
            for raw in self.rfile:
                line = raw.decode("utf-8").strip()
                if not line:
                    continue
                try:
                    reply = handle(srv.machine, json.loads(line))
                except json.JSONDecodeError as exc:
                    reply = {"ok": False, "error": "Gecersiz JSON: %s" % exc}
                self.wfile.write((json.dumps(reply) + "\n").encode("utf-8"))
        except (ConnectionError, OSError):
            pass
        finally:
            srv.client_left(self.client_address)


class CommandServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, machine, host, port, stop_on_disconnect=True):
        socketserver.ThreadingTCPServer.__init__(self, (host, port), _Handler)
        self.machine = machine
        self.stop_on_disconnect = stop_on_disconnect
        self._clients = 0
        self._clients_lock = threading.Lock()

    def client_joined(self, addr):
        with self._clients_lock:
            self._clients += 1
        log.info("Istemci baglandi: %s", addr)

    def client_left(self, addr):
        with self._clients_lock:
            self._clients -= 1
            last = self._clients == 0
        log.info("Istemci ayrildi: %s", addr)
        # Guvenlik: kontrol eden kimse kalmadiysa makineyi durdur.
        if last and self.stop_on_disconnect and self.machine.state in ("arming", "running"):
            log.warning("Son istemci ayrildi, makine durduruluyor")
            self.machine.stop()
