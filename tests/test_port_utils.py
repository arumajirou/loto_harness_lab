from __future__ import annotations

import socket

from loto_harness_lab.observability.port_utils import find_free_port, is_port_available


def test_find_free_port_skips_busy_port() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    busy = sock.getsockname()[1]
    try:
        assert not is_port_available("127.0.0.1", busy)
        free = find_free_port(busy, host="127.0.0.1", max_tries=5)
        assert free != busy
    finally:
        sock.close()
