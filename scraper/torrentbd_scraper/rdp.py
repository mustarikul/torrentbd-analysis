"""Minimal Firefox DevTools (RDP) TCP client.

Only the small subset needed to evaluate async JavaScript in a tab's page
console is implemented.  The connection is local to the already-running
Firefox instance and never extracts browser cookies.
"""
from __future__ import annotations

import json
import socket
import time


class RDPError(RuntimeError):
    pass


class RDP:
    def __init__(self, host: str = "127.0.0.1", port: int = 6000, timeout: float = 90.0):
        self.host = host
        self.port = port
        self.sock = socket.create_connection((host, port), timeout=10)
        self.sock.settimeout(timeout)
        self.buf = b""
        self.events: list[dict] = []
        self.greeting = self._read_packet()

    def _read_packet(self) -> dict:
        while b":" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("DevTools server closed the connection")
            self.buf += chunk
        i = self.buf.index(b":")
        n = int(self.buf[:i])
        while len(self.buf) < i + 1 + n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("DevTools server closed the connection")
            self.buf += chunk
        body = self.buf[i + 1 : i + 1 + n]
        self.buf = self.buf[i + 1 + n :]
        return json.loads(body.decode("utf-8"))

    def send(self, to: str, type_: str, **fields) -> None:
        msg = {"to": to, "type": type_}
        msg.update(fields)
        payload = json.dumps(msg, separators=(",", ":")).encode("utf-8")
        self.sock.sendall(str(len(payload)).encode("ascii") + b":" + payload)

    def read_until(self, expected_from: str, timeout: float | None = None) -> dict:
        old = self.sock.gettimeout()
        if timeout is not None:
            self.sock.settimeout(timeout)
        deadline = time.time() + (timeout if timeout is not None else 10**6)
        try:
            while True:
                msg = self._read_packet()
                if msg.get("from") == expected_from and ("type" not in msg or "error" in msg):
                    if "error" in msg:
                        raise RDPError(f"{msg.get('error')}: {msg.get('message')}")
                    return msg
                self.events.append(msg)
                if time.time() > deadline:
                    raise TimeoutError(f"no reply from {expected_from}")
        finally:
            self.sock.settimeout(old)

    def request(self, to: str, type_: str, timeout: float | None = None, **fields) -> dict:
        self.send(to, type_, **fields)
        return self.read_until(to, timeout=timeout)

    def close(self) -> None:
        try:
            self.sock.close()
        except Exception:
            pass
