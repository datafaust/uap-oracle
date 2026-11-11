"""Synthetic local reference text only; no copied NARA text fixtures."""

import csv
import hashlib
import io
import json
import os
from pathlib import Path

import pymupdf
import pytest
from test_bluebook_pilot import sample as sample  # noqa: PLC0414 — explicit pytest fixture re-export

from uap_oracle import bluebook_pilot as pilot
from uap_oracle import manual_transcriptions as manual

TEXT = "RESTRICTED\r\n\r\nINCOMING MESSAGE\r\nThis questionnaire con\r\ngive uncertain numbers 1947. No object identified.\r\n"


@pytest.fixture
def inputs(sample, tmp_path, monkeypatch):
    raw, output, _ = sample
    # Known local source image: independently authored fixture, no Catalog text.
    with pymupdf.open() as doc:
        page = doc.new_page(width=600, height=800)
        page.insert_text((40, 50), TEXT.replace("\r\n", "\n"), fontsize=12)
        (raw / "samples/1/page-002.jpg").write_bytes(page.get_pixmap().tobytes("jpeg"))
    case = pilot.inventory(raw)["cases"][0]
    output.mkdir()
    folder = output / "1"
    folder.mkdir()
    proofs = []
    for p in case["pages"]:
        data = (raw / p["local_path"]).read_bytes()
        monkeypatch.setattr(pilot, "urlopen", lambda *a, data=data, **k: io.BytesIO(data))
        proofs.append(pilot.verify_page(raw, p, output / "source-verification", True))
        p["mapping_status"] = "verified_catalog_url_sha256"
    pdf = folder / "1.derived.pdf"
    pdf.write_bytes(pilot.derived_pdf(raw, case["pages"]))
    manifest = {
        "asset_type": "derived_pdf",
        "identity": {
            "case": case,
            "catalog_sha256": pilot.sha_file(raw / "catalog-export-597821-repaired.json"),
        },
        "source_verification": proofs,
        "output_hashes": {pdf.name: pilot.sha_file(pdf)},
    }
    pilot.write_json(folder / "manifest.json", manifest)
    with (output / "pilot-page-map.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=["case_id", "page_num", "naid", "object_id", "source_file"],
        )
        writer.writeheader()
        for p in case["pages"]:
            writer.writerow(
                {
                    "case_id": "1",
                    "naid": "1",
                    "page_num": p["pdf_page_number"],
                    "object_id": p["nara_object"]["objectId"],
                    "source_file": p["nara_object"]["objectFilename"],
                }
            )
    root = tmp_path / "manual"
    (root / "1").mkdir(parents=True)
    path = root / "1/page-001.txt"
    path.write_bytes(TEXT.encode())
    return root, raw, output, path


def parse(inputs, **kwargs):
    root, raw, output, path = inputs
    return manual.parse_page(
        root,
        path,
        raw,
        output,
        source="local_reference_transcription",
        object_id="298",
        **kwargs,
    )
    # Viewer page 1 deliberately maps to PDF page 2, NOT ordinal page 1.


def review(inputs):
    root, raw, output, _ = inputs
    manual.record_review(
        root,
        raw,
        output,
        case="1",
        page=1,
        source="local_reference_transcription",
        object_id="298",
        reviewer="Fixture reviewer",
        note="Synthetic local reference, compared to controlled fixture",
    )
    return manual.validate(root, raw, output)


def test_valid_raw_bytes_line_breaks_and_nonordinal_mapping(inputs):
    p = parse(inputs)
    assert p.raw_text == TEXT == p.ingestion_text
    assert p.content_sha256 == hashlib.sha256(TEXT.encode()).hexdigest()
    assert (p.case_naid, p.viewer_page, p.pdf_page_number, p.object_id) == (
        "1",
        1,
        2,
        "298",
    )
    assert p.provenance["original_jpg"]["nara_object"]["objectFilename"] == "0001.jpg"
    assert p.verification_status == "unreviewed" and not p.indexing_eligible


@pytest.mark.parametrize(
    "body,source,removed",
    [
        (
            manual.PREAMBLE + "\n\nU.S. AIR FORCE con\nnot can",
            "nara_extracted_ocr",
            True,
        ),
        (
            manual.PREAMBLE.replace("\n", "\r\n") + "\r\nBody",
            "nara_extracted_ocr",
            True,
        ),
        (
            "INCOMING MESSAGE\nRESTRICTED\ncon\ngive",
            "nara_community_transcription",
            False,
        ),
        ("U.S. AIR FORCE\ncon\ngive", "nara_extracted_ocr", False),
        (
            "Optical Character Recognition (OCR) Extracted Text\nBody",
            "nara_extracted_ocr",
            False,
        ),
        (" " + manual.PREAMBLE + "\nBody", "nara_extracted_ocr", False),
        (manual.PREAMBLE + " extra\nBody", "nara_extracted_ocr", False),
    ],
)
def test_preamble_and_sources(inputs, body, source, removed):
    root, raw, output, path = inputs
    path.write_bytes(body.encode())
    p = manual.parse_page(root, path, raw, output, source=source, object_id="299")
    assert p.raw_text == body
    assert (p.ingestion_text != body) == removed
    assert not p.indexing_eligible  # availability/source signal is not review


@pytest.mark.parametrize(
    "body,source,error",
    [
        ("", "local_reference_transcription", "empty"),
        (" \n---", "local_reference_transcription", "substantive"),
        (manual.PREAMBLE, "nara_extracted_ocr", "empty"),
        (manual.PREAMBLE + "\nBody", "nara_community_transcription", "conflicts"),
        ("body", None, "explicit"),
        ("body", "unknown", "explicit"),
        ("body\x00", "nara_extracted_ocr", "NUL"),
    ],
)
def test_invalid_text_source(inputs, body, source, error):
    root, raw, output, path = inputs
    path.write_bytes(body.encode())
    with pytest.raises(ValueError, match=error):
        manual.parse_page(root, path, raw, output, source=source, object_id="299")


@pytest.mark.parametrize(
    "problem,error",
    [
        ("encoding", "utf-8"),
        ("missing", "missing"),
        ("bad_case", "expected"),
        ("bad_name", "expected"),
        ("zero", "expected"),
        ("noncanonical", "expected"),
        ("unknown_case", "missing"),
        ("unknown_page", "nonexistent"),
        ("unknown_object", "missing/ambiguous"),
        ("unconfirmed", "Confirm original"),
        ("jpg_changed", "hash changed"),
        ("pdf_changed", "PDF hash"),
        ("csv_changed", "inconsistent"),
        ("ambiguous_object", "ambiguous"),
        ("catalog_changed", "catalog changed"),
        ("nested", "expected"),
        ("symlink", "symlink"),
    ],
)
def test_input_and_mapping_failures(inputs, problem, error):
    root, raw, output, path = inputs
    obj = "299"
    if problem == "encoding":
        path.write_bytes(b"\xff")
    elif problem == "missing":
        path.unlink()
    elif problem in ("bad_case", "unknown_case", "nested"):
        path = (
            root / {"bad_case": "oops", "unknown_case": "999", "nested": "1/nested"}[problem] / "page-001.txt"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Body")
    elif problem in ("bad_name", "zero", "noncanonical", "unknown_page"):
        path = path.with_name(
            {
                "bad_name": "page-1.txt",
                "zero": "page-000.txt",
                "noncanonical": "page-0001.txt",
                "unknown_page": "page-003.txt",
            }[problem]
        )
        path.write_text("Body")
    elif problem == "unknown_object":
        obj = "999"
    elif problem == "unconfirmed":
        obj = None
    elif problem == "jpg_changed":
        (raw / "samples/1/page-001.jpg").write_bytes(b"changed")
    elif problem == "pdf_changed":
        (output / "1/1.derived.pdf").write_bytes(b"changed")
    elif problem == "csv_changed":
        (output / "pilot-page-map.csv").write_text(
            "case_id,page_num,naid,object_id,source_file\n1,1,1,999,9000.jpg\n"
        )
    elif problem == "ambiguous_object":
        m = output / "1/manifest.json"
        value = json.loads(m.read_bytes())
        value["identity"]["case"]["pages"].append(value["identity"]["case"]["pages"][0])
        pilot.write_json(m, value)
    elif problem == "catalog_changed":
        (raw / "catalog-export-597821-repaired.json").write_text("[]")
    elif problem == "symlink":
        saved = path.with_suffix(".saved")
        path.rename(saved)
        path.symlink_to(saved)
    with pytest.raises((ValueError, OSError), match=error):
        manual.parse_page(
            root,
            path,
            raw,
            output,
            source="local_reference_transcription",
            object_id=obj,
        )


def test_unsafe_paths(inputs):
    root, *_ = inputs
    for rel in ("../outside", "/etc/passwd", "1/../../etc/passwd", "1\\evil"):
        with pytest.raises(ValueError, match="unsafe"):
            manual.safe_file(root, rel)


def test_review_quality_gate_and_changed_text(inputs, monkeypatch):
    with pytest.raises(ValueError, match="ingestion blocked"):
        manual.ingest_validated([parse(inputs)])
    before = {p: pilot.sha_file(p) for p in inputs[1].rglob("*.jpg")}
    items, errors = review(inputs)
    assert not errors and len(items) == 1 and items[0].indexing_eligible
    assert before == {p: pilot.sha_file(p) for p in before}
    inputs[3].write_text("Changed text")
    assert "changed since review" in manual.validate(*inputs[:3])[1][0]["error"]


def test_nara_permission_gate_even_after_image_review(inputs):
    root, raw, output, _ = inputs
    manual.record_review(
        root,
        raw,
        output,
        case="1",
        page=1,
        source="nara_community_transcription",
        object_id="299",
        reviewer="Reviewer",
        note="Image checked",
    )
    items, errors = manual.validate(root, raw, output)
    assert not errors and items[0].verification_status == "image_verified" and not items[0].indexing_eligible
    with pytest.raises(ValueError, match="permission unresolved"):
        manual.ingest_validated(items)


def test_duplicate_page_and_nested_tree(inputs):
    root, raw, output, path = inputs
    path.with_name("page-002.txt").write_text("Body")
    _items, errors = manual.validate(root, raw, output, source="nara_extracted_ocr", object_id="299")
    assert any("duplicate" in e["error"] for e in errors)
    nested = root / "1/nested"
    nested.mkdir()
    (nested / "extra.txt").write_text("Body")
    assert any("nested" in e["error"] for e in manual.validate(root, raw, output)[1])


def test_review_conflict_and_no_database_validation(inputs, monkeypatch):
    review(inputs)
    monkeypatch.setattr(manual, "connect", lambda: pytest.fail("validation touched database"))
    assert not manual.validate(*inputs[:3])[1]
    assert (
        "source declaration conflicts"
        in manual.validate(*inputs[:3], source="nara_extracted_ocr")[1][0]["error"]
    )
    assert "object ID conflicts" in manual.validate(*inputs[:3], object_id="299")[1][0]["error"]


def test_cli_validate_and_review(inputs, monkeypatch, capsys):
    from uap_oracle.cli import main

    root, raw, output, _ = inputs
    base = ["uap", "manual-transcriptions"]
    paths = ["--input", str(root), "--raw", str(raw), "--pilot", str(output)]
    select = [
        "--case",
        "1",
        "--page",
        "1",
        "--source",
        "local_reference_transcription",
        "--object-id",
        "298",
    ]
    monkeypatch.setattr("sys.argv", base + ["validate"] + paths + select)
    main()
    assert "Indexing eligible: no" in capsys.readouterr().out
    monkeypatch.setattr(
        "sys.argv",
        base
        + ["review"]
        + paths
        + select
        + ["--reviewer", "Reviewer", "--note", "Compared image", "--image-verified"],
    )
    main()
    monkeypatch.setattr("sys.argv", base + ["validate"] + paths)
    main()
    assert "Indexing eligible: yes" in capsys.readouterr().out


@pytest.mark.skipif(
    os.getenv("UAP_TEST_DB") != "1",
    reason="requires isolated pgvector database and actual BGE model",
)
def test_manual_database_roundtrip(inputs, monkeypatch, capsys, manual_db_guard):
    from fastapi.testclient import TestClient
    from pgvector.psycopg import register_vector

    from uap_oracle import api
    from uap_oracle.context import add_adjacent_context
    from uap_oracle.db import connect
    from uap_oracle.embeddings import embed_queries, model_version
    from uap_oracle.hybrid import load_lexical_index
    from uap_oracle.retrieval import retrieve_original
    from uap_oracle.settings import ASSET_DIR, DATABASE_URL
    from uap_oracle.text_views import retrieve_spacing

    # Never run this fixed collection fixture against the normal application DB.
    assert "/uap_manual_test" in DATABASE_URL, "use a separate uap_manual_test* database"
    assert "manual-test" in str(ASSET_DIR), "use isolated manual-test assets"
    with connect() as conn:
        assert not conn.execute(
            "SELECT 1 FROM collections WHERE collection_id=%s", (manual.COLLECTION,)
        ).fetchone()
    root, raw, output, path = inputs
    originals = {p: pilot.sha_file(p) for p in raw.rglob("*.jpg")}
    pdf_hash = pilot.sha_file(output / "1/1.derived.pdf")
    items, errors = review(inputs)
    assert not errors and items[0].raw_text == TEXT
    from uap_oracle.cli import main

    monkeypatch.setattr(
        "sys.argv",
        [
            "uap",
            "manual-transcriptions",
            "ingest",
            "--input",
            str(root),
            "--raw",
            str(raw),
            "--pilot",
            str(output),
        ],
    )
    main()
    first_output = capsys.readouterr().out
    first = json.loads(first_output[first_output.index('{\n  "run_id"') :])
    assert (first["processed"], first["failed"]) == (1, 0)

    def snapshot():
        with connect() as conn:
            return {
                t: conn.execute(
                    f"SELECT row_to_json(x)::text FROM {t} x ORDER BY row_to_json(x)::text"
                ).fetchall()
                for t in (
                    "documents",
                    "pages",
                    "chunks",
                    "assets",
                    "chunk_embeddings",
                    "sentence_embeddings",
                )
            }

    before = snapshot()
    second = manual.ingest_validated(items)
    assert (second["processed"], second["skipped"], second["failed"]) == (0, 1, 0)
    assert before == snapshot()
    query = "No object identified"
    vector = embed_queries([query])[0]
    with connect() as conn:
        register_vector(conn)
        rows = retrieve_original(conn, vector, model_version(), manual.COLLECTION, "narrative", 5)
        assert len(rows) == 1
        result = rows[0]
        assert result["passage"] == TEXT
        assert (result["page_start"], result["page_end"]) == (2, 2)
        assert result["source"]["document_url"] is None
        assert result["source"]["original_filename"] == "1.derived.pdf"
        assert result["asset_type"] == "derived_pdf"
        ref = result["source_pages"][0]
        assert (ref["viewer_page"], ref["pdf_page_number"], ref["object_id"]) == (
            1,
            2,
            "298",
        )
        assert ref["object_url"].startswith("https://catalog.archives.gov/")
        assert ref["jpg_sha256"] == pilot.sha_file(raw / "samples/1/page-002.jpg")
        lex = load_lexical_index(conn, manual.COLLECTION)
        assert lex.retrieve(query)[0]["source_pages"] == result["source_pages"]
        spaced = retrieve_spacing(conn, vector, model_version(), manual.COLLECTION, "narrative", 5)
        assert spaced[0]["asset_type"] == "derived_pdf"
    assert add_adjacent_context(rows)[0]["context"]["passages"] == []
    with TestClient(api.app) as client:
        response = client.get(
            "/api/search",
            params={"q": query, "collection_id": manual.COLLECTION, "glossary": "off"},
        )
        assert response.status_code == 200, response.text
        evidence = response.json()["results"][0]
        assert evidence["source_pages"] == result["source_pages"]
        response = client.get(result["source"]["asset_url"])
        assert response.status_code == 200
        assert hashlib.sha256(response.content).hexdigest() == pdf_hash
        with pymupdf.open(stream=response.content, filetype="pdf") as doc:
            assert (
                hashlib.sha256(doc.extract_image(doc[1].get_images()[0][0])["image"]).hexdigest()
                == ref["jpg_sha256"]
            )
    with connect() as conn:
        record = conn.execute("SELECT text,quality_metadata FROM pages").fetchone()
        assert record[0] == TEXT and record[1]["content_sha256"] == hashlib.sha256(TEXT.encode()).hexdigest()
        raw_asset = conn.execute(
            "SELECT storage_uri FROM assets WHERE asset_type='external_page_text'"
        ).fetchone()[0]
        assert Path(raw_asset).read_bytes() == TEXT.encode()
    # Text change must invalidate review. After deliberate re-review it replaces,
    # rather than duplicates, the active page/chunks/vectors.
    path.write_bytes((TEXT + "\r\n").encode())
    assert manual.validate(root, raw, output)[1]
    items, errors = review(inputs)
    assert not errors
    assert manual.ingest_validated(items)["processed"] == 1
    with connect() as conn:
        for table, count in [
            ("documents", 1),
            ("pages", 1),
            ("chunks", 1),
            ("chunk_embeddings", 1),
            ("assets", 3),
        ]:
            assert conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == count
        assert conn.execute("SELECT count(*) FROM processing_runs").fetchone()[0] == 3
        assert (
            conn.execute("SELECT count(*) FROM processing_events WHERE status='skipped'").fetchone()[0] == 1
        )
    # Add the other PDF page through a different viewer number; later selected
    # imports must retain the first approved page.
    (root / "1/page-002.txt").write_text("CASE 1 PAGE 1")
    manual.record_review(
        root,
        raw,
        output,
        case="1",
        page=2,
        source="local_reference_transcription",
        object_id="299",
        reviewer="Fixture reviewer",
        note="Compared against generated CASE 1 PAGE 1 image",
    )
    added, errors = manual.validate(root, raw, output, case="1", page=2)
    assert not errors and manual.ingest_validated(added)["processed"] == 1
    assert manual.ingest_validated(items)["skipped"] == 1
    with connect() as conn:
        assert conn.execute("SELECT page_number FROM pages ORDER BY page_number").fetchall() == [(1,), (2,)]
        assert conn.execute("SELECT count(*) FROM chunks").fetchone()[0] == 2
        assert conn.execute("SELECT count(*) FROM chunk_embeddings").fetchone()[0] == 2
    from dataclasses import replace

    unchanged = snapshot()
    assert manual.ingest_validated([replace(items[0], viewer_page=2)])["failed"] == 1
    assert unchanged == snapshot()

    def broken(*args):
        raise RuntimeError("controlled failure")

    monkeypatch.setattr(manual, "import_case", broken)
    assert manual.ingest_validated(items)["failed"] == 1
    assert unchanged == snapshot()
    with connect() as conn:
        assert conn.execute(
            "SELECT status,failure_count FROM processing_runs ORDER BY started_at DESC LIMIT 1"
        ).fetchone() == ("partial_failure", 1)
        assert (
            "controlled failure"
            in conn.execute(
                "SELECT message FROM processing_events WHERE status='failed' ORDER BY event_id DESC LIMIT 1"
            ).fetchone()[0]
        )
    assert originals == {p: pilot.sha_file(p) for p in originals}
    assert pdf_hash == pilot.sha_file(output / "1/1.derived.pdf")


@pytest.fixture
def manual_db_guard():
    from uap_oracle.db import connect
    from uap_oracle.settings import ASSET_DIR, DATABASE_URL

    assert "/uap_manual_test" in DATABASE_URL
    assert "manual-test" in str(ASSET_DIR)
    yield
    with connect() as conn:
        conn.execute("DELETE FROM documents WHERE collection_id=%s", (manual.COLLECTION,))
        conn.execute(
            "DELETE FROM processing_events WHERE run_id IN (SELECT run_id FROM processing_runs WHERE collection_id=%s)",
            (manual.COLLECTION,),
        )
        conn.execute("DELETE FROM processing_runs WHERE collection_id=%s", (manual.COLLECTION,))
        conn.execute("DELETE FROM collections WHERE collection_id=%s", (manual.COLLECTION,))


@pytest.mark.parametrize("contents", ["[]", '{"1/page-001.txt":null}', '{"1/page-001.txt":{}}'])
def test_malformed_review_registry(inputs, contents):
    root, raw, output, _ = inputs
    (root / "reviews.json").write_text(contents)
    assert "review" in manual.validate(root, raw, output)[1][0]["error"]


def test_review_registry_symlink_rejected(inputs):
    root, raw, output, _ = inputs
    (root / "reviews.json").symlink_to(root / "absent")
    assert "symlink" in manual.validate(root, raw, output)[1][0]["error"]


def test_no_implicit_image_review(inputs):
    root, raw, output, _ = inputs
    with pytest.raises(ValueError, match="nonempty"):
        manual.record_review(
            root,
            raw,
            output,
            case="1",
            page=1,
            source="local_reference_transcription",
            object_id="298",
            reviewer=" ",
            note=" ",
        )
    assert not (root / "reviews.json").exists()
