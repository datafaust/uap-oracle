import pytest
from fastapi.testclient import TestClient
from uap_oracle.api import app
from uap_oracle.glossary import prepare_query
from uap_oracle.query_hints import apply_hint


def test_hint_changes_only_embedding_input_and_requires_aircraft_relationship():
    q = 'Are there reports of unidentified aircraft appearing to fight one another?'
    original = prepare_query(q)
    result = apply_hint(q, original, 'dogfighting-v1')
    assert result['embedding_text'] == q + ' Related wording: aircraft dogfighting.'
    assert result['query_hint']['applied']
    assert original['embedding_text'] == q
    assert not apply_hint(q, original, 'off')['query_hint']['applied']
    for unrelated in ['Aircraft dogfighting?', 'People fight one another?', 'Aircraft maneuvering?']:
        assert not apply_hint(unrelated, prepare_query(unrelated), 'dogfighting-v1')['query_hint']['applied']


@pytest.mark.parametrize('prefix', ['not', 'never', 'without', 'no', "don't", 'don’t'])
def test_negated_questions_do_not_expand(prefix):
    q = f'Are aircraft {prefix} appearing to fight one another?'
    result = apply_hint(q, prepare_query(q), 'dogfighting-v1')
    assert not result['query_hint']['applied']
    assert result['query_hint']['blocked_by_negation']
    assert result['embedding_text'] == q


def test_api_rejects_unknown_hint():
    assert TestClient(app).get('/api/search', params={'q': 'aircraft', 'query_hint': 'unknown'}).status_code == 422


def test_combined_aviation_profile_preserves_dogfighting_and_adds_military_hint():
    q = 'Are there sightings reported by military fighter pilots?'
    preparation = prepare_query(q)
    result = apply_hint(q, preparation, 'aviation-v1')
    assert result['embedding_text'] == q + ' Related wording: military fighter aircraft; Air Force; USAF; Navy; USN.'
    assert result['query_hint']['applied_rules'] == ['military-fighter-pilots']
    assert not apply_hint(q, preparation, 'dogfighting-v1')['query_hint']['applied']
    fight = 'Are there reports of unidentified aircraft appearing to fight one another?'
    assert apply_hint(fight, prepare_query(fight), 'aviation-v1')['embedding_text'] == apply_hint(fight, prepare_query(fight), 'dogfighting-v1')['embedding_text']
    assert preparation['embedding_text'] == q


@pytest.mark.parametrize('q', [
    'Are there sightings not reported by military fighter pilots?',
    'Are there sightings reported by civilian fighter pilots?',
    'Are there sightings reported near a military base?',
    'Are there sightings reported by military transport pilots?',
])
def test_military_hint_skips_negation_and_other_reporting_categories(q):
    result = apply_hint(q, prepare_query(q), 'aviation-v1')
    assert not result['query_hint']['applied']
    assert result['embedding_text'] == q
