import os
import re
from pathlib import Path


TENANTS = {"cedar": "Cedar Toys", "isolated": "Isolation test"}
EVIDENCE = Path(".local/evidence")
HOSTED = ("ci", "staging", "production")


def environment():
    return os.environ.get("APP_ENV", "local")


def hosted():
    return environment() in HOSTED


def require_testing():
    if not hosted():
        return require_fixture()
    if (os.environ.get("MODEL_MODE"), os.environ.get("LIVE_ENABLED"), os.environ.get("BILLING_MODE")) != (
            "synthetic", "false", "disabled"):
        raise RuntimeError("Only synthetic testing is enabled")


def require_fixture():
    expected = dict(APP_ENV="local", MODEL_MODE="fixture",
                    LIVE_ENABLED="false", BILLING_MODE="disabled")
    if any(os.getenv(k) != v for k, v in expected.items()):
        raise RuntimeError("Only local, offline, unbilled fixtures are supported")


def database(owner=False, name=None):
    from sqlalchemy import URL, create_engine
    from sqlalchemy.pool import NullPool, QueuePool
    require_testing()
    if hosted():
        db = name or os.environ["HOSTED_DB_NAME"]
        if name != "postgres" and not re.fullmatch(rf"moon_{environment()}(?:_[a-f0-9]{{8,32}})?", db):
            raise RuntimeError("Database name must be bound to this environment")
        user = os.environ.get("HOSTED_DB_OWNER", "postgres") if owner else "moon_app"
        password = os.environ["HOSTED_OWNER_PASSWORD" if owner else "HOSTED_APP_PASSWORD"]
        sslmode = os.environ.get("HOSTED_DB_SSLMODE", "disable")
        if environment() == "production" and sslmode != "verify-full":
            raise RuntimeError("Production database requires verified TLS")
        url = URL.create("postgresql+psycopg2", username=user, password=password,
                         host=os.environ["HOSTED_DB_HOST"], port=int(os.environ.get("HOSTED_DB_PORT", "5432")),
                         database=db)
        options = {"connect_timeout": 3, "options": "-c timezone=UTC", "sslmode": sslmode}
        if os.environ.get("HOSTED_DB_CA"):
            options["sslrootcert"] = os.environ["HOSTED_DB_CA"]
        return create_engine(url, poolclass=NullPool if owner else QueuePool, hide_parameters=True,
                             pool_pre_ping=True, connect_args=options)
    url = URL.create(
        "postgresql+psycopg2",
        username="postgres" if owner else "moon_app",
        password=os.environ["POSTGRES_PASSWORD" if owner else "APP_PASSWORD"],
        host="127.0.0.1", port=55432,
        database=name or os.environ.get("MOON_DB", "moonsentry"),
    )
    return create_engine(url, poolclass=NullPool if owner else QueuePool, hide_parameters=True, pool_pre_ping=True,
                         connect_args={"connect_timeout": 3, "options": "-c timezone=UTC"})
