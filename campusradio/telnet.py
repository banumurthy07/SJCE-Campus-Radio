"""Minimal client for Liquidsoap's telnet control server."""
from __future__ import annotations

import socket


class TelnetError(RuntimeError):
    pass


def command(cmd: str, host: str = "127.0.0.1", port: int = 1234, timeout: float = 5.0) -> str:
    """Send one command and return the reply (without the trailing END line)."""
    try:
        s = socket.create_connection((host, port), timeout=timeout)
    except OSError as e:
        raise TelnetError(f"cannot reach Liquidsoap telnet on {host}:{port} ({e}); is the station running?") from e
    with s:
        s.sendall(cmd.encode() + b"\n")
        buf = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
            text = buf.decode(errors="replace").replace("\r\n", "\n")
            if text.endswith("END\n"):
                s.sendall(b"quit\n")
                return text[: -len("END\n")].rstrip("\n")
    return buf.decode(errors="replace").strip()
