from pathlib import Path

import psycopg

from .settings import DATABASE_URL


def connect():
    return psycopg.connect(DATABASE_URL)


def migrate():
    folder = Path(__file__).resolve().parents[2] / "migrations"
    with connect() as conn:
        for path in sorted(folder.glob("*.sql")):
            conn.execute(path.read_text())
