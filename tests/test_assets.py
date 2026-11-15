import hashlib
from contextlib import contextmanager

import pymupdf
import pytest
from fastapi.testclient import TestClient

from uap_oracle import api


@pytest.fixture
def asset_client(tmp_path, monkeypatch):
    root = tmp_path / "assets"
    root.mkdir()
    path = root / "original.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Original page one")
        pdf.new_page().insert_text((72, 72), "Original page two")
        data = pdf.tobytes()
    path.write_bytes(data)
    row = [str(path), "source/report.pdf", hashlib.sha256(data).hexdigest()]

    class Connection:
        def execute(self, sql, params):
            assert "asset_type='original_pdf'" in sql
            assert params == ("test-asset",)
            return self

        def fetchone(self):
            return row

    @contextmanager
    def connect(collection_id=None):
        yield Connection()

    monkeypatch.setattr(api, "connect", connect)
    monkeypatch.setattr(api, "ASSET_DIR", root)
    with TestClient(api.app) as client:
        yield client, path, row, data


def test_original_pdf_is_inline_with_unchanged_bytes(asset_client):
    client, _, _, data = asset_client
    response = client.get("/api/assets/test-asset")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'inline; filename="report.pdf"'
    assert response.headers["content-type"] == "application/pdf"
    assert int(response.headers["content-length"]) == len(data)
    assert response.content == data


@pytest.mark.parametrize("failure,status", [
    ("unknown", 404), ("missing", 404), ("outside", 404), ("tampered", 409),
])
def test_inline_pdf_preserves_asset_checks(asset_client, failure, status):
    client, path, row, data = asset_client
    if failure == "unknown":
        row.clear()
    elif failure == "missing":
        path.unlink()
    elif failure == "outside":
        outside = path.parent.parent / "outside.pdf"
        outside.write_bytes(data)
        row[0] = str(outside)
    else:
        path.write_bytes(data + b"tampered")
    response = client.get("/api/assets/test-asset")
    assert response.status_code == status
    assert "content-disposition" not in response.headers
    assert response.content != data
