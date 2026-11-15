from pathlib import Path
from contextlib import contextmanager

import psycopg

from .settings import DATABASE_URL, BLUEBOOK_DATABASE_URL

FAA_COLLECTION = "nara-493468575"
BLUEBOOK_COLLECTION = "nara-597821-ocr-pilot"
LIBRARY_COLLECTIONS = (FAA_COLLECTION, BLUEBOOK_COLLECTION)


class LibraryUnavailable(Exception):
    """A selected library failed; never fall back to a different database."""


@contextmanager
def connect_library(collection_id=None):
    # CLI/import/migrations retain connect() and DATABASE_URL unchanged.
    url = BLUEBOOK_DATABASE_URL if collection_id == BLUEBOOK_COLLECTION else None
    try:
        with psycopg.connect(url or DATABASE_URL, connect_timeout=5) as conn:
            yield conn
    except psycopg.Error as exc:
        raise LibraryUnavailable(
            f"Database unavailable for {collection_id or 'default library'}; check the local database."
        ) from exc


def asset_url(asset_id, collection_id):
    # Explicit routing avoids probing another library (and ambiguous asset IDs).
    suffix = f"?collection_id={BLUEBOOK_COLLECTION}" if collection_id == BLUEBOOK_COLLECTION else ""
    return f"/api/assets/{asset_id}{suffix}"


def connect():
    return psycopg.connect(DATABASE_URL)


def migrate():
    folder = Path(__file__).resolve().parents[2] / "migrations"
    with connect() as conn:
        for path in sorted(folder.glob("*.sql")):
            conn.execute(path.read_text())
