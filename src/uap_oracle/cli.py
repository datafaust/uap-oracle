import argparse
import hashlib
import json
from pathlib import Path

import pymupdf

from .db import migrate
from .source import inventory, load_collection, load_source
from .glossary import DEFAULT_GLOSSARY
from .sentences import DEFAULT_RETRIEVAL
from .rerank import DEFAULT_CANDIDATE_LIMIT, DEFAULT_RERANKER
from .query_hints import DEFAULT_QUERY_HINT
from .query_policy import DEFAULT_QUERY_POLICY
from .text_views import DEFAULT_TEXT_VIEW
from .hybrid import DEFAULT_SEARCH_MODE


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(prog="uap")
    sub = parser.add_subparsers(dest="command", required=True)
    from .manual_transcriptions import add_cli, run_cli
    add_cli(sub)
    sub.add_parser("migrate")
    pilot = sub.add_parser("index-bluebook-ocr", help="Index a validated unverified Blue Book OCR manifest")
    pilot.add_argument("--index", type=Path, required=True)
    pilot.add_argument("--raw-root", type=Path, default=Path("data/raw/nara/597821"))
    pilot.add_argument("--output", type=Path, default=Path("data/derived/bluebook-index-pilot"))
    search = sub.add_parser("search", help="Query the existing standard retrieval pipeline")
    search.add_argument("query")
    search.add_argument("--collection")
    search.add_argument("--limit", type=int, default=5, choices=range(1, 51))
    sentences = sub.add_parser("index-sentences")
    sentences.add_argument("--collection", default="nara-493468575")
    token_audit = sub.add_parser("audit-tokens")
    token_audit.add_argument("--collection", default="nara-493468575")
    evaluation = sub.add_parser("evaluate")
    evaluation.add_argument("--questions", type=Path, default=Path("benchmarks/faa_questions.json"))
    evaluation.add_argument("--limit", type=int, default=5, choices=range(1, 51), metavar="1-50")
    evaluation.add_argument("--output-dir", type=Path, default=Path("benchmarks/results"))
    evaluation.add_argument("--glossary", choices=("off", "aviation-v1"), default=DEFAULT_GLOSSARY)
    evaluation.add_argument("--retrieval", choices=("narrative", "narrative-sentences"), default=DEFAULT_RETRIEVAL)
    evaluation.add_argument("--reranker", choices=("off", "minilm-v1"), default=DEFAULT_RERANKER)
    evaluation.add_argument("--candidate-limit", type=int, choices=range(1, 51), default=DEFAULT_CANDIDATE_LIMIT, metavar="1-50")
    evaluation.add_argument("--query-policy", choices=("off", "follow-flights-v1"), default=DEFAULT_QUERY_POLICY)
    evaluation.add_argument("--text-view", choices=("original", "reviewed-spacing-v1"), default=DEFAULT_TEXT_VIEW)
    evaluation.add_argument("--query-hint", choices=["off", "dogfighting-v1", "aviation-v1"], default=DEFAULT_QUERY_HINT)
    evaluation.add_argument("--search-mode", choices=("standard", "hybrid-v1"), default=DEFAULT_SEARCH_MODE,
                            help="hybrid-v1 selects the fixed reviewed pipeline, overriding individual search settings; limit must be <=10")
    for name in ("inventory", "ingest"):
        p = sub.add_parser(name)
        p.add_argument("--config", type=Path, default=Path("config/sources.yaml"))
        p.add_argument("--source", default="nara-493468575")
        p.add_argument("--metadata", type=Path)
        group = p.add_mutually_exclusive_group()
        group.add_argument("--zip", type=Path)
        group.add_argument("--pdf-dir", type=Path)
        p.add_argument("--limit", type=int)
    from .nara_api import add_parser, run as run_nara
    add_parser(sub)
    args = parser.parse_args()
    if args.command == "index-bluebook-ocr":
        from .bluebook_index import index_pilot
        if not args.output.resolve().is_relative_to(Path("data").resolve()):
            parser.error("generated outputs must be under Git-ignored data/")
        try:
            result = index_pilot(args.index, args.raw_root, args.output)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        if result["failed"]:
            raise SystemExit(1)
        return
    if args.command == "search":
        from .api import search
        print(json.dumps(search(q=args.query, limit=args.limit, collection_id=args.collection), indent=2))
        return
    if args.command == "nara":
        try:
            result = run_nara(args)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        if result.get("status") in ("unsupported_schema", "identity_mismatch", "missing_text"):
            raise SystemExit(1)
        return
    if args.command == "manual-transcriptions":
        run_cli(args)
        return
    if args.command == "audit-tokens":
        from .token_audit import audit_tokens
        result = audit_tokens(args.collection)
        print(json.dumps(result, indent=2))
        if not result["ok"]:
            raise SystemExit(1)
        return
    if args.command == "evaluate":
        from .evaluate import evaluate
        output, errors = evaluate(args.questions, args.limit, args.output_dir, args.glossary, args.retrieval,
                                  args.reranker, args.candidate_limit, args.query_policy, args.text_view, args.query_hint,
                                  search_mode=args.search_mode)
        print(f"Evaluation saved to {output}")
        if errors:
            raise SystemExit(1)
        return
    if args.command == "index-sentences":
        from .sentences import index_sentences
        result = index_sentences(args.collection)
        print(json.dumps(result, indent=2))
        if result["failed"]:
            raise SystemExit(1)
        return
    if args.command == "migrate":
        migrate()
        print("migration applied")
        return
    source = load_source(args.config, args.source)
    metadata = args.metadata or Path(source["metadata"]["path"])
    pdf_dir = args.pdf_dir if args.pdf_dir else (None if args.zip else Path(source["documents"]["path"]))
    files = inventory(pdf_dir, args.zip)
    if args.limit is not None:
        if args.limit < 1:
            parser.error("--limit must be positive")
        files = files[:args.limit]
    collection = load_collection(metadata, source)
    input_hashes = {"metadata_sha256": file_sha256(metadata),
                    "zip_sha256": file_sha256(args.zip) if args.zip else None}
    if args.command == "inventory":
        rows = []
        for f in files:
            try:
                data = f.read()
                with pymupdf.open(stream=data, filetype="pdf") as pdf:
                    page_count = pdf.page_count
                rows.append({"name": f.name, "size_bytes": len(data),
                             "sha256": hashlib.sha256(data).hexdigest(), "page_count": page_count})
            except Exception as exc:
                rows.append({"name": f.name, "error": f"{type(exc).__name__}: {exc}"})
        print(json.dumps({"collection_id": collection["collection_id"],
                          "expected_item_count": collection["expected_item_count"],
                          "file_count": len(files), **input_hashes, "files": rows}, indent=2))
    else:
        from .ingest import ingest
        print(json.dumps(ingest(collection, files, source_description=str(args.zip or pdf_dir),
                                input_hashes=input_hashes), indent=2))


if __name__ == "__main__":
    main()
