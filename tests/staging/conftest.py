import socket
import pytest


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError("Unapproved socket")
    connect = socket.socket.connect

    def local_pipe(sock, address):
        # Windows asyncio uses a loopback socketpair for its wake-up pipe.
        if isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1"):
            return connect(sock, address)
        deny()

    # PostgreSQL uses libpq on the hardcoded loopback address.
    monkeypatch.setattr(socket.socket, "connect", local_pipe)
    monkeypatch.setattr(socket, "getaddrinfo", deny)
