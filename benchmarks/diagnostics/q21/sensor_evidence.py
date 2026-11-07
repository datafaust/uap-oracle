"""Bounded diagnostic rules; no natural-language query parser or production use.

Every recognized statement retains its exact verbatim span. Missing statements
are unknown, never negative. Generic radar and alerts are distinct from ATC and
TCAS observation. Conflicting explicit statements remain conflicting.
"""
import re

from uap_oracle.sentences import sentence_spans

VERSION = 'diagnostic-sensor-evidence-v1'
FIELDS = ['atc_observation', 'tcas_observation', 'tcas_alert', 'unspecified_radar_observation']
OBS = r'(?:OBSERVED|OBERSVED)'
# Anchoring prevents matching a statement embedded in a question or hypothetical.
RULES = [
    ('atc_observation', 'not_observed', rf'^(?:THE\s+)?UAP\s+(?:WAS\s+)?NOT\s+{OBS}\s+(?:ON|BY)\s+ATC\s+(?:FACILITY\s+)?RADAR(?:\s+SYSTEMS)?\.'),
    ('atc_observation', 'observed', rf'^(?:THE\s+)?UAP\s+(?:WAS\s+)?{OBS}\s+(?:ON|BY)\s+ATC\s+(?:FACILITY\s+)?RADAR(?:\s+SYSTEMS)?\.'),
    ('atc_observation', 'observed', rf'^HOWEVER,\s+UAP\s+(?:WAS\s+)?{OBS}\s+ON\s+ATC\s+(?:FACILITY\s+)?RADAR\.'),
    ('atc_observation', 'not_observed', rf'^THE\s+UAP\s+WAS\s+NOT\s+{OBS}\s+ON\s+RADAR\s+BY\s+ATC\.'),
    ('atc_observation', 'not_observed', rf'^ATC\s+REPORTED\s+NO\s+UAP\s+{OBS}\s+ON\s+RADAR\.'),
    ('atc_observation', 'not_observed', r'^NO\s+PRIMARY\s+OR\s+SECONDARY\s+RADAR\s+RETURNS\s+DEPICTED\s+ON\s+ATC\s+FACILITY\s+RADAR\.'),
    ('tcas_observation', 'not_observed', rf'^UAP\s+(?:WAS\s+)?NOT\s+{OBS}\s+ON\s+TCAS\.'),
    ('tcas_observation', 'observed', rf'^UAP\s+(?:WAS\s+)?{OBS}\s+ON\s+TCAS\.'),
    ('tcas_alert', 'reported', r'^(?:PIC\s+REPORTS\s+RECEIVING|UNITED\s+\d+\s+ALSO\s+REPORTED\s+RECEIVING|RECEIVED)\s+(?:A\s+)?TCAS\s+(?:RA|TA)\b[^.!?]*\.'),
    ('tcas_alert', 'not_reported', r'^NO\s+TCAS\s+ALERTS\s+WERE\s+RECEIVED\.'),
    ('unspecified_radar_observation', 'not_observed', rf'^(?:THE\s+)?UAP\s+(?:WAS\s+)?NOT\s+{OBS}\s+(?:ON|BY)\s+RADAR\.'),
    ('unspecified_radar_observation', 'not_observed', r'^NO\s+RADAR\s+RETURN\s+IS\s+BEING\s+OBSERVED\.'),
    ('unspecified_radar_observation', 'not_observed', r'^NO\s+PRIMARY\s+TARGETS\s+OBSERVED\s+ON\s+RADAR\.'),
]


def extract(text):
    evidence = {field: [] for field in FIELDS}
    for start, end in sentence_spans(text):
        sentence = text[start:end]
        for index, (field, value, pattern) in enumerate(RULES):
            match = re.match(pattern, sentence, re.I)
            if match:
                a, b = start + match.start(), start + match.end()
                evidence[field].append({'value': value, 'text': text[a:b], 'chunk_char_start': a,
                                        'chunk_char_end': b, 'rule_index': index})
    states = {}
    for field, spans in evidence.items():
        values = {s['value'] for s in spans}
        states[field] = next(iter(values)) if len(values) == 1 else 'conflict' if values else 'not_stated'
    return {'states': states, 'evidence': evidence, 'version': VERSION}


def assess(extraction, requirements):
    """Supported only if every clause has explicit evidence; no score threshold."""
    details = {}
    for field, expected in requirements.items():
        actual = extraction['states'][field]
        details[field] = ('unknown' if actual == 'not_stated' else 'conflict' if actual == 'conflict'
                          else 'supports' if actual == expected else 'contradicts')
    outcome = ('conflict' if 'conflict' in details.values() else 'contradicts' if 'contradicts' in details.values()
               else 'insufficient' if 'unknown' in details.values() else 'supports')
    return {'outcome': outcome, 'clauses': details}
