"""PC tarafi istemci: makineye TCP ile komut gonderir."""
import json
import socket
import threading


class MachineClient(object):
    def __init__(self, host, port, timeout=3.0):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self._file = self.sock.makefile("rwb")
        self._lock = threading.Lock()

    def request(self, cmd, **fields):
        msg = dict(fields)
        msg["cmd"] = cmd
        with self._lock:
            self._file.write((json.dumps(msg) + "\n").encode("utf-8"))
            self._file.flush()
            line = self._file.readline()
        if not line:
            raise ConnectionError("Baglanti kapandi")
        return json.loads(line.decode("utf-8"))

    def close(self):
        try:
            self._file.close()
        finally:
            self.sock.close()
