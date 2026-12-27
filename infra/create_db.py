from sqlalchemy import text
from services.settings import database

with database(owner=True, name="postgres").connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
    if not conn.scalar(text("SELECT 1 FROM pg_database WHERE datname='moonsentry'")):
        conn.execute(text("CREATE DATABASE moonsentry"))
