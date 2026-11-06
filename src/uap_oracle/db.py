from pathlib import Path

import psycopg

from .settings import DATABASE_URL


def connect():
    return psycopg.connect(DATABASE_URL)


def migrate():
    sql = (Path(__file__).resolve().parents[2] / "migrations" / "001_initial.sql").read_text()
    with connect() as conn:
        conn.execute(sql)
