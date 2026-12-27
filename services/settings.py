import os
from pathlib import Path


TENANTS = {"cedar": "Cedar Toys", "isolated": "Isolation test"}
EVIDENCE = Path(".local/evidence")


def require_fixture():
    expected = dict(APP_ENV="local", MODEL_MODE="fixture",
                    LIVE_ENABLED="false", BILLING_MODE="disabled")
    if any(os.getenv(k) != v for k, v in expected.items()):
        raise RuntimeError("Only local, offline, unbilled fixtures are supported")


def database(owner=False, name=None):
    from sqlalchemy import URL, create_engine
    from sqlalchemy.pool import NullPool, QueuePool
    require_fixture()
    url = URL.create(
        "postgresql+psycopg2",
        username="postgres" if owner else "moon_app",
        password=os.environ["POSTGRES_PASSWORD" if owner else "APP_PASSWORD"],
        host="127.0.0.1", port=55432,
        database=name or os.environ.get("MOON_DB", "moonsentry"),
    )
    return create_engine(url, poolclass=NullPool if owner else QueuePool, hide_parameters=True, pool_pre_ping=True,
                         connect_args={"connect_timeout": 3, "options": "-c timezone=UTC"})
