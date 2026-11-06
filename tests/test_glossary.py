import pytest

from uap_oracle.glossary import prepare_query


def test_collision_avoidance_adds_vocabulary_without_changing_question():
    query = "Did aircraft receive collision-avoidance alerts during any reported UAP encounters?"
    prepared = prepare_query(query)
    assert prepared["embedding_text"].startswith(query + " ")
    assert prepared["matched_terms"] == ["TCAS"]
    assert "RA = resolution advisory" in prepared["embedding_text"]
    assert "TA = traffic advisory" in prepared["embedding_text"]
    assert prepared["sources"] and prepared["sha256"]


def test_negation_is_preserved_and_definitions_are_not_duplicated():
    query = "TCAS RA not observed; no resolution advisory."
    prepared = prepare_query(query)
    assert prepared["embedding_text"].startswith(query)
    assert prepared["embedding_text"].count("RA = resolution advisory") == 1
    assert prepared["matched_terms"] == ["TCAS", "RA"]


@pytest.mark.parametrize("query", ["brown objects", "return mentions of aircraft being followed.",
                                  "camera tracking", "RA and TA", "Miami, FL", "catcas"])
def test_unrelated_words_and_ambiguous_abbreviations_are_unchanged(query):
    prepared = prepare_query(query)
    assert prepared["embedding_text"] == query
    assert prepared["matched_terms"] == []


def test_aviation_abbreviations_boundaries_and_off_switch():
    query = "ATC ARTCC ACFT PIC FL350 IFR VFR"
    prepared = prepare_query(query)
    assert prepared["matched_terms"] == ["ATC", "ARTCC", "ACFT", "PIC", "FL", "IFR", "VFR"]
    assert prepare_query(query, "off")["embedding_text"] == query
    assert prepare_query(query, "off")["sha256"] is None
    with pytest.raises(ValueError, match="unknown glossary"):
        prepare_query(query, "unknown")


def test_unicode_hyphen_and_original_query_preservation():
    query = "collision‑avoidance system did not detect it"
    assert prepare_query(query)["embedding_text"].startswith(query + " ")
