from __future__ import annotations

import socket


def is_port_available(host: str, port: int) -> bool:
    """Return True if TCP port can be bound on the given host."""
    bind_host = "0.0.0.0" if host in {"0.0.0.0", "::"} else host
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((bind_host, int(port)))
            return True
        except OSError:
            return False


def find_free_port(start_port: int = 8520, host: str = "0.0.0.0", max_tries: int = 100) -> int:
    """Find a free TCP port starting from start_port."""
    port = int(start_port)
    for candidate in range(port, port + max(1, int(max_tries))):
        if is_port_available(host, candidate):
            return candidate
    raise RuntimeError(f"No free port found from {start_port} to {port + max_tries - 1}")
