"""Only the newly created disposable database is modified by these tests."""
import os
import socket
from uuid import uuid4

import pytest
from sqlalchemy import text

TEST_DB = "moon_test_" + uuid4().hex
os.environ["MOON_DB"] = TEST_DB


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    connect = socket.socket.connect

    def loopback_only(sock, address):
        if isinstance(address, tuple) and address[0] not in {"127.0.0.1", "::1"}:
            raise AssertionError("Offline tests must not contact external hosts")
        return connect(sock, address)

    # HTTP runs in process. PostgreSQL uses libpq on the fixed loopback address.
    monkeypatch.setattr(socket.socket, "connect", loopback_only)


@pytest.fixture(scope="session", autouse=True)
def isolated_database():
    from db.manage import migrate, seed
    from services.settings import database
    from services.store import engine

    with database(owner=True, name="postgres").connect().execution_options(isolation_level="AUTOCOMMIT") as admin:
        admin.execute(text(f"CREATE DATABASE {TEST_DB}"))
        try:
            for _ in range(2):
                migrate()
                seed()
            owner = database(owner=True)
            try:
                yield owner
            finally:
                owner.dispose()
        finally:
            engine.dispose()
            admin.execute(text(f"DROP DATABASE {TEST_DB}"))


@pytest.fixture(autouse=True)
def empty_queue(isolated_database, tmp_path, monkeypatch):
    monkeypatch.setattr("services.worker.queue.EVIDENCE", tmp_path)
    monkeypatch.setattr("services.api.assessment.EVIDENCE", tmp_path)
    monkeypatch.setattr("services.api.console.EVIDENCE", tmp_path)
    with isolated_database.begin() as conn:
        if conn.scalar(text("SELECT current_database()")) != TEST_DB:
            raise RuntimeError("Unexpected database")
        conn.execute(text("TRUNCATE hosted_downloads, reports, reviews, trials, runs"))
