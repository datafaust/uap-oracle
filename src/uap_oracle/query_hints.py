"""Optional narrow query hints applied only to embedding input."""
import hashlib
import json
import re
from typing import Literal

QueryHint = Literal['off', 'dogfighting-v1', 'aviation-v1']
DEFAULT_QUERY_HINT: QueryHint = 'off'
FIGHT = re.compile(r'\bfight one another\b', re.I)
AIRCRAFT = re.compile(r'\baircraft\b', re.I)
# Conservatively skip an entire question containing negation, including contractions.
NEGATION = re.compile(r"\b(?:no|not|never|without|neither|nor|cannot)\b|n['’]t\b", re.I)
HINT = ' Related wording: aircraft dogfighting.'
MILITARY = re.compile(r'\bmilitary\b', re.I)
FIGHTER_PILOTS = re.compile(r'\bfighter pilots\b', re.I)
MILITARY_HINT = ' Related wording: military fighter aircraft; Air Force; USAF; Navy; USN.'


def hint_identity(profile: QueryHint):
    if profile not in ('off', 'dogfighting-v1', 'aviation-v1'):
        raise ValueError(f'unknown query hint: {profile}')
    rules = [FIGHT.pattern, AIRCRAFT.pattern, NEGATION.pattern, HINT]
    if profile == 'aviation-v1':
        rules += [MILITARY.pattern, FIGHTER_PILOTS.pattern, MILITARY_HINT]
    return {'profile': profile, 'rules_sha256': hashlib.sha256(json.dumps(rules).encode()).hexdigest()
            if profile != 'off' else None}


def apply_hint(query: str, preparation: dict, profile: QueryHint):
    identity = hint_identity(profile)
    matches = []
    if profile != 'off' and AIRCRAFT.search(query) and FIGHT.search(query):
        matches.append(('dogfighting', HINT))
    if profile == 'aviation-v1' and MILITARY.search(query) and FIGHTER_PILOTS.search(query):
        matches.append(('military-fighter-pilots', MILITARY_HINT))
    matched = bool(matches)
    blocked = matched and bool(NEGATION.search(query))
    applied = matched and not blocked
    metadata = {**identity, 'matched': matched, 'applied': applied,
                'blocked_by_negation': bool(blocked), 'hint': ''.join(text for _, text in matches).strip() if applied else None,
                'matched_rules': [name for name, _ in matches],
                'applied_rules': [name for name, _ in matches] if applied else []}
    prepared = dict(preparation)
    if applied:
        prepared.update(embedding_text=preparation['embedding_text'] + ''.join(text for _, text in matches), derived=True)
    prepared['query_hint'] = metadata
    return prepared
