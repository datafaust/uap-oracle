"""Deterministic aviation vocabulary hints for query embeddings, never source text."""

import hashlib
import json
import re
from typing import Literal

GlossaryProfile = Literal["off", "aviation-v1"]
DEFAULT_GLOSSARY: GlossaryProfile = "aviation-v1"
CONTRACTIONS = "https://www.faa.gov/air_traffic/publications/atpubs/cnt_html/chap2_section_1.html"
TCAS_SOURCE = "https://www.faa.gov/about/office_org/headquarters_offices/avs/offices/afx/afs400/afs410/airborne-collision-avoidance-system-acas"

# Aliases are retrieval hints, not assertions that a particular device or advisory
# occurred. Generic collision-avoidance wording includes both RA and TA vocabulary.
# Do not infer RA from an alert, or expand ambiguous bare RA/TA/FL tokens.
ENTRIES = (
    ("TCAS", r"\btcas\b|\bcollision[\s-]+avoidance\b",
     "TCAS = Traffic Alert and Collision Avoidance System; RA = resolution advisory; TA = traffic advisory", TCAS_SOURCE),
    ("RA", r"\bresolution advisor(?:y|ies)\b|\btcas\s+ras?\b",
     "RA = resolution advisory", TCAS_SOURCE),
    ("TA", r"\btraffic advisor(?:y|ies)\b|\btcas\s+tas?\b",
     "TA = traffic advisory", TCAS_SOURCE),
    ("ATC", r"\batc\b|\bair traffic control\b", "ATC = air traffic control", CONTRACTIONS),
    ("ARTCC", r"\bartcc\b|\bair route traffic control cent(?:er|re)\b",
     "ARTCC = Air Route Traffic Control Center", CONTRACTIONS),
    ("ACFT", r"\bacft\b", "ACFT = aircraft", CONTRACTIONS),
    ("PIC", r"\bpic\b|\bpilot[\s-]+in[\s-]+command\b", "PIC = pilot in command", CONTRACTIONS),
    ("FL", r"\bFL\s*\d{2,3}\b|\bflight levels?\b", "FL = flight level", CONTRACTIONS),
    ("IFR", r"\bifr\b|\binstrument flight rules\b", "IFR = instrument flight rules", CONTRACTIONS),
    ("VFR", r"\bvfr\b|\bvisual flight rules\b", "VFR = visual flight rules", CONTRACTIONS),
)


def glossary_identity(profile: GlossaryProfile) -> dict:
    if profile not in ("off", "aviation-v1"):
        raise ValueError(f"unknown glossary profile: {profile}")
    return {"profile": profile, "sha256": (hashlib.sha256(
        json.dumps(ENTRIES, ensure_ascii=False).encode()).hexdigest()
        if profile != "off" else None)}


def prepare_query(query: str, profile: GlossaryProfile = DEFAULT_GLOSSARY) -> dict:
    identity = glossary_identity(profile)
    # Normalize punctuation only for matching; preserve original query verbatim.
    matching = query.translate(str.maketrans({"‐": "-", "‑": "-", "–": "-", "—": "-"}))
    terms, definitions, sources = [], [], []
    if profile != "off":
        for term, pattern, definition, source in ENTRIES:
            flags = 0 if term == "FL" else re.IGNORECASE
            if not re.search(pattern, matching, flags):
                continue
            terms.append(term)
            # TCAS already supplies RA and TA definitions, once each.
            if term not in ("RA", "TA") or "TCAS" not in terms:
                definitions.append(definition)
            if source not in sources:
                sources.append(source)
    embedding_text = query + (" " + "; ".join(definitions) + "." if definitions else "")
    return {**identity, "matched_terms": terms, "sources": sources,
            "embedding_text": embedding_text, "derived": bool(definitions)}
