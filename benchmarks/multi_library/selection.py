"""Offline evidence-packaging experiment; never imported by application code."""
import argparse
import hashlib
from collections import Counter
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

from uap_oracle import answering
from uap_oracle.ask_schemas import Evidence
from uap_oracle.evaluate import digest, label_ranks


def source_hits(dataset, question, rows):
    # Same per-library filename + inclusive PDF-page matcher used by run.py.
    return {key: label_ranks([dataset['sources'][key]], [row for row in rows
            if row['source']['collection_id'] == dataset['sources'][key]['collection_id']])[0]['rank']
            for key in question['expected_sources']}


def serialize(value):
    # Match the production prompt serializer, including its default whitespace.
    return json.dumps(value, ensure_ascii=False)


def model_view(item):
    """An allowlist, not a recursive metadata scrub; full Evidence stays intact."""
    result = {key: getattr(item, key) for key in (
        'evidence_id', 'title', 'passage', 'page_start', 'page_end', 'extraction_ok')}
    result.update(collection_id=item.source.collection_id,
                  original_filename=item.source.original_filename)
    if item.asset_type is not None:
        result['asset_type'] = item.asset_type
    if item.source_pages:
        result['source_pages'] = [{key: page[key] for key in (
            'case_naid', 'object_id', 'pdf_page_number', 'case_page_number',
            'verification_status')} for page in item.source_pages]
    return result


def context(items, compact=True):
    return serialize([model_view(item) if compact else item.model_dump() for item in items])


def context_bytes(items, compact=True):
    return len(context(items, compact).encode('utf-8'))


class _ModelEvidence(Evidence):
    def model_dump(self, **kwargs):
        return model_view(self)


def _legacy_equal_allocation(groups: list[list[dict]], max_bytes: int = answering.MAX_EVIDENCE_BYTES) -> list[Evidence]:
    """Frozen baseline allocator: reserve equal byte shares, then reuse space.

    Whole passages and provenance count toward the budget. Skip oversized items
    and revisit them after the fair allocation; raw scores never cross libraries.
    Single-library requests retain their original top-five selection behavior.
    """
    evidence: list[Evidence] = []
    candidates = []
    for group in groups:
        candidates.append([answering.Evidence(
            evidence_id="E-" + hashlib.sha256(json.dumps(
                [item["source"]["collection_id"], item["chunk_id"]],
                separators=(",", ":")).encode()).hexdigest(),
            **{key: item[key] for key in Evidence.model_fields if key != "evidence_id" and key in item}
        ) for item in group[:5]])
    seen = set()
    counts = [0] * len(groups)

    def size(items):
        return len(json.dumps([e.model_dump() for e in items], ensure_ascii=False).encode("utf-8"))

    def take(index, candidate):
        if candidate.evidence_id in seen or size([*evidence, candidate]) > max_bytes:
            return False
        evidence.append(candidate)
        seen.add(candidate.evidence_id)
        counts[index] += 1
        return True

    if len(groups) > 1:
        share = max_bytes // len(groups)
        for index, group in enumerate(candidates):
            allocated = []
            for candidate in group:
                if len(allocated) < 3 and size([*allocated, candidate]) <= share:
                    if take(index, candidate):
                        allocated.append(candidate)
    # Try every rank even when an earlier passage is too large. First target
    # three per library; only then allow up to five to consume spare capacity.
    for cap in ((3, 5) if len(groups) > 1 else (5,)):
        for rank in range(5):
            for index, group in enumerate(candidates):
                if rank < len(group) and counts[index] < cap:
                    take(index, group[rank])
    return evidence



def equal_bytes(groups, compact=False):
    """Reuse the frozen baseline allocator, substituting only its size view.

    This scoped model-class patch is for a sequential offline experiment only.
    Convert selected objects back to the full public Evidence representation.
    """
    with patch.object(answering, 'Evidence', _ModelEvidence if compact else Evidence):
        selected = _legacy_equal_allocation(groups)
    return [Evidence.model_validate(Evidence.model_dump(item)) for item in selected]


def rank_balanced(groups, shorter_first=True):
    """Visit ranks 1..5 across libraries; skip whole items that don't fit.

    At each rank, smaller serialized items go first, with stable identity ties.
    This avoids request-order dependence. No byte reservations, raw score
    comparisons, label access or text truncation. The request-order variant is
    retained as a control, not as the recommendation.
    """
    # Reuse production validation, deduplication and stable ID construction.
    # Large assembly allowance reconstructs candidates, not the selected context.
    candidates = [answering.assemble_evidence(group, max_bytes=10**9) for group in groups]
    selected, seen = [], set()
    for rank in range(5):
        ranked = [group[rank] for group in candidates if rank < len(group)]
        if shorter_first:
            ranked.sort(key=lambda item: (context_bytes([item]), item.source.collection_id, item.evidence_id))
        for item in ranked:
            if (item.evidence_id not in seen and context_bytes([*selected, item])
                    <= answering.MAX_EVIDENCE_BYTES):
                selected.append(item)
                seen.add(item.evidence_id)
    return selected


def compare(run, dataset):
    variants = {'baseline': (equal_bytes, False),
                'compact_equal': (lambda groups: equal_bytes(groups, True), True),
                'compact_rank_request_order': (lambda groups: rank_balanced(groups, False), True),
                'compact_rank': (rank_balanced, True)}
    result = {}
    definitions = {q['number']: q for q in dataset['questions']}
    for name, (select, compact) in variants.items():
        records = []
        for saved in run['questions']:
            groups = [s['response']['results'] for s in saved['searches']]
            selected = select(groups)
            full = [item.model_dump() for item in selected]
            if name == 'baseline':
                assert full == saved['response']['evidence'], 'Baseline selection drift'
                assert context_bytes(selected, False) == saved['evidence_bytes']
            hits = source_hits(dataset, definitions[saved['number']], full)
            assert source_hits(dataset, definitions[saved['number']],
                               [row for group in groups for row in group]) == saved['retrieved_source_ranks']
            selected_ids = {item.evidence_id for item in selected}
            previous_citations = {c['evidence_id'] for c in
                                  (saved['response'].get('answer') or {}).get('citations', [])}
            reversed_selected = select(list(reversed(groups)))
            reversed_hits = source_hits(dataset, definitions[saved['number']],
                                        [item.model_dump() for item in reversed_selected])
            payload = context(selected, compact)
            assert len(payload.encode('utf-8')) <= answering.MAX_EVIDENCE_BYTES
            records.append({
                'number': saved['number'], 'passages': len(selected),
                'by_library': dict(Counter(item.source.collection_id for item in selected)),
                'bytes': len(payload.encode('utf-8')),
                'selected_ids': [item.evidence_id for item in selected],
                'model_evidence': json.loads(payload),
                'source_positions': hits,
                'gained_sources': [key for key, pos in hits.items() if pos is not None
                                   and saved['selected_source_positions'][key] is None],
                'lost_sources': [key for key, pos in hits.items() if pos is None
                                 and saved['selected_source_positions'][key] is not None],
                'lost_previous_citation_ids': sorted(previous_citations - selected_ids),
                'reversed_order_lost_sources': [key for key, pos in reversed_hits.items() if pos is None
                                               and saved['selected_source_positions'][key] is not None],
                'reversed_order_same_ids': selected_ids == {item.evidence_id for item in reversed_selected},
                'same_selection_compact_saving': context_bytes(selected, False) - context_bytes(selected),
            })
        retrieved = sum(pos is not None for q in run['questions']
                        for pos in q['retrieved_source_ranks'].values())
        result[name] = {'questions': records, 'summary': {
            'passages': sum(q['passages'] for q in records),
            'by_library': dict(sum((Counter(q['by_library']) for q in records), Counter())),
            'passages_range': [min(q['passages'] for q in records), max(q['passages'] for q in records)],
            'bytes_range': [min(q['bytes'] for q in records), max(q['bytes'] for q in records)],
            'retrieved_expected_source_occurrences': retrieved,
            'selected_expected_source_occurrences': sum(pos is not None for q in records
                                                       for pos in q['source_positions'].values()),
            'all_sources_answerable_of_12': sum(all(pos is not None for pos in q['source_positions'].values())
                                              for q in records if q['number'] <= 12),
            'gains': {q['number']: q['gained_sources'] for q in records if q['gained_sources']},
            'regressions': {q['number']: q['lost_sources'] for q in records if q['lost_sources']},
            'previous_citation_regressions': {q['number']: q['lost_previous_citation_ids']
                                             for q in records if q['lost_previous_citation_ids']},
            'reversed_order_regressions': {q['number']: q['reversed_order_lost_sources']
                                           for q in records if q['reversed_order_lost_sources']},
            'order_invariant_question_count': sum(q['reversed_order_same_ids'] for q in records),
        }}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    folder = Path(__file__).parent
    reviews = json.loads((folder / 'reviews.json').read_text())
    raw = args.run.read_bytes()
    if digest(raw) != reviews['run_sha256']:
        raise ValueError('Saved run does not match frozen reviews')
    run = json.loads(raw)
    dataset_path = folder / 'questions.json'
    if digest(dataset_path.read_bytes()) != run['dataset_sha256']:
        raise ValueError('Frozen dataset changed')
    dataset = json.loads(dataset_path.read_bytes())
    if ([q['number'] for q in run['questions']] != list(range(1, 16))
            or [q['number'] for q in dataset['questions']] != list(range(1, 16))):
        raise ValueError('Expected the frozen 15-question run')
    # answering.py is now replaced by the winning strategy; the baseline
    # allocator above preserves its historical control. Other paths must match.
    for name, expected in run['implementation_sha256'].items():
        if name != 'answering.py' and digest((root / 'src/uap_oracle' / name).read_bytes()) != expected:
            raise ValueError(f'Production implementation changed: {name}')
    # Check the actual output file before writing prompts/passages anywhere.
    subprocess.run(['git', 'check-ignore', '-q', str(args.output.resolve())], cwd=root, check=True)
    result = {'run_sha256': digest(raw), 'dataset_sha256': run['dataset_sha256'],
              'experiment_sha256': digest(Path(__file__).read_bytes()),
              'budget_bytes': answering.MAX_EVIDENCE_BYTES,
              'strategies': compare(run, dataset)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    for name, value in result['strategies'].items():
        print(name, json.dumps(value['summary']))


if __name__ == '__main__':
    main()
