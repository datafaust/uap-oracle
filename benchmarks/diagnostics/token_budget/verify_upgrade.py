"""Verify token-safe upgrade, source preservation and repeat ingestion.

Requires the pre-upgrade protected-source-fingerprints.json and original
full-corpus inventory. DATABASE_URL selects the database being verified.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from uap_oracle.api import app
from uap_oracle.db import connect
from uap_oracle.ingest import ingest
from uap_oracle.embeddings import model
from uap_oracle.rerank import rerank_model
from uap_oracle.source import faa_narrative_span, inventory, load_collection, load_source
from uap_oracle.token_audit import audit_tokens
from uap_oracle.token_budget import embedding_tokenizer, rerank_tokenizer


def fingerprints(tables, protected=False):
    result = {}
    with connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        for table in tables:
            expression = ("(to_jsonb(t) - 'chunking_version' - 'ingested_at')::text"
                          if protected and table == "documents" else "row_to_json(t)::text")
            rows = conn.execute(f"SELECT {expression} FROM {table} t").fetchall()
            result[table] = hashlib.sha256("\n".join(sorted(r[0] for r in rows)).encode()).hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot-dir", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    expected = json.loads((args.snapshot_dir / "protected-source-fingerprints.json").read_text())
    assert fingerprints(expected, protected=True) == expected, "source records changed"
    token_audit = audit_tokens("nara-493468575")
    assert token_audit["ok"], token_audit["issues"]

    # Reuse the existing whole-corpus page/asset/parent/sentence provenance audit.
    helper = Path(__file__).resolve().parents[1] / "full_corpus/ingest_checkpoint.py"
    spec = importlib.util.spec_from_file_location("checkpoint", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = json.loads(args.inventory.read_text())
    source_audit = module.audit(manifest)
    # Verify all selected characters remain covered in order, not only that each
    # individual chunk is a valid substring. This catches gaps and overlaps.
    with connect() as conn:
        documents = conn.execute("SELECT document_id FROM documents WHERE collection_id='nara-493468575'").fetchall()
        for (did,) in documents:
            spans_by_page = {}
            for (metadata,) in conn.execute("SELECT metadata FROM chunks WHERE document_id=%s ORDER BY chunk_index", (did,)):
                for span in metadata["page_spans"]:
                    spans_by_page.setdefault(span["page_number"], []).append((span["char_start"], span["char_end"]))
            for page, text in conn.execute("SELECT page_number,text FROM pages WHERE document_id=%s", (did,)):
                start, end, _ = faa_narrative_span(text)
                if not text[start:end].strip():
                    continue
                spans = spans_by_page[page]
                assert spans[0][0] == start and spans[-1][1] == end
                assert all(left[1] == right[0] for left, right in zip(spans, spans[1:]))

    client = TestClient(app)
    searches = []
    captured = {"embedding_inputs": 0, "rerank_pairs": 0, "max_embedding_tokens": 0, "max_pair_tokens": 0}

    def capture(original, tokenizer, kind, max_key):
        def tokenize(inputs, **kwargs):
            actual = original(inputs, **kwargs)
            expected = tokenizer.encode_batch(inputs)
            for runtime, full in zip(actual, expected, strict=True):
                active = [i for i, mask in zip(runtime.ids, runtime.attention_mask, strict=True) if mask]
                assert active == full.ids, "actual inference tokenization truncated or changed its input"
                captured[kind] += 1
                captured[max_key] = max(captured[max_key], len(active))
            return actual
        return tokenize

    embedding = model().model
    reranker = rerank_model().model
    with patch.object(embedding, "tokenize", capture(embedding.tokenize, embedding_tokenizer(), "embedding_inputs", "max_embedding_tokens")), \
         patch.object(reranker, "tokenize", capture(reranker.tokenize, rerank_tokenizer(), "rerank_pairs", "max_pair_tokens")):
        searches = focused_searches(client)
    assert captured["embedding_inputs"] and captured["rerank_pairs"]

    tables = ("collections", "documents", "pages", "chunks", "chunk_embeddings", "sentence_embeddings", "assets")
    before = fingerprints(tables)
    source = load_source(Path("config/sources.yaml"), "nara-493468575")
    repeat = ingest(load_collection(Path(manifest["metadata_path"]), source),
                    inventory(Path(manifest["pdf_dir"])), source_description=manifest["pdf_dir"])
    assert repeat["processed"] == 0 and repeat["failed"] == 0 and repeat["skipped"] == source_audit["counts"]["documents"]
    assert fingerprints(tables) == before
    args.output.write_text(json.dumps({"protected_sources_unchanged": True, "selected_text_coverage_complete": True,
        "token_audit": token_audit, "source_audit": source_audit, "actual_inference_tokenization": captured,
        "focused_searches": searches, "repeat": repeat, "repeat_fingerprints_unchanged": True}, indent=2) + "\n")
    print(json.dumps({"ok": True, "counts": source_audit["counts"], "token_maxima": token_audit["maxima"],
                      "focused_searches": len(searches), "actual_inference_tokenization": captured, "repeat": repeat}, indent=2))


def focused_searches(client):
    searches = []
    for retrieval in ("narrative", "narrative-sentences"):
        for view in ("original", "reviewed-spacing-v1"):
            response = client.get("/api/search", params={
                "q": "reports listing multiple aircraft sightings of a balloon with a basket",
                "collection_id": "nara-493468575", "limit": 5, "candidate_limit": 10,
                "retrieval": retrieval, "text_view": view, "reranker": "minilm-v1"})
            assert response.status_code == 200, response.text
            result = response.json()
            assert any(r["source"]["original_filename"] == "237UAP00153.pdf" for r in result["results"])
            for item in result["results"]:
                asset = client.get(item["source"]["asset_url"])
                assert asset.status_code == 200
                assert hashlib.sha256(asset.content).hexdigest() == item["source"]["sha256"]
            searches.append(result)

    return searches


if __name__ == "__main__":
    main()
