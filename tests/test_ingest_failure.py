"""Exercise failure boundaries without touching a live database."""
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from uap_oracle import ingest as importer
from uap_oracle import bluebook_index


@pytest.mark.parametrize('stop,attempted', [(True, 2), (False, 3)])
def test_failure_preserves_committed_page_and_audit(monkeypatch, stop, attempted):
    conn = MagicMock()
    conn.__enter__.return_value = conn
    monkeypatch.setattr(importer, 'connect', lambda: conn)
    monkeypatch.setattr(importer, 'register_vector', lambda c: None)
    monkeypatch.setattr(importer, 'upsert_collection', lambda c, item: None)
    monkeypatch.setattr(importer, 'model_version', lambda: 'test')
    monkeypatch.setattr(importer, 'budget_identity', lambda: {})
    calls = []

    def import_page(c, collection, item):
        calls.append(item.name)
        if item.name == 'broken':
            raise ValueError('controlled failure')
        return 'processed'

    monkeypatch.setattr(importer, 'import_one', import_page)
    result = importer.ingest(
        {'collection_id': 'test'},
        [SimpleNamespace(name=name) for name in ('first', 'broken', 'last')],
        source_description='fixture', stop_on_failure=stop)
    assert calls == ['first', 'broken', 'last'][:attempted]
    assert (result['processed'], result['skipped'], result['failed']) == (attempted - 1, 0, 1)
    assert conn.rollback.call_count == 1
    event, finished = conn.execute.call_args_list[-2:]
    assert 'INSERT INTO processing_events' in event.args[0]
    assert event.args[1][1:] == ('broken', 'ValueError: controlled failure')
    assert 'UPDATE processing_runs' in finished.args[0]
    assert finished.args[1][:4] == ('partial_failure', attempted - 1, 0, 1)


def test_bluebook_stops_after_failure(monkeypatch, tmp_path):
    index = tmp_path / 'index.json'
    index.write_text('{}')
    monkeypatch.setattr(bluebook_index, 'prepare', lambda *args: [])
    ingest = MagicMock(return_value={'failed': 0})
    monkeypatch.setattr(bluebook_index, 'ingest', ingest)
    bluebook_index.index_pilot(index, tmp_path / 'raw', tmp_path / 'output')
    assert ingest.call_args.kwargs['stop_on_failure'] is True
