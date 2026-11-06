# Aviation query glossary

`aviation-v1` appends deterministic vocabulary definitions to query embedding
input. It is the default for search and evaluation; `off` reproduces unexpanded
queries. Original query text, narrative embeddings, evidence passages, page text,
and PDFs remain unchanged. No reindexing or model training is required.

Definitions are retrieval hints, not observations or identifications. In
particular, a collision-avoidance alert is not automatically a resolution
advisory: TCAS hints include both RA and TA terminology. Negation in the original
question is retained. Vocabulary expansion alone does not enforce negation.

The curated vocabulary and matching rules live in
[`glossary.py`](../src/uap_oracle/glossary.py). FAA sources were reviewed on
2026-11-06. Definitions and aliases are locally curated derived data, not FAA
annotations of these UAP records. No web request occurs during search.

| Term | Meaning | Trigger policy |
|---|---|---|
| TCAS | Traffic Alert and Collision Avoidance System | TCAS or collision-avoidance wording; includes related RA/TA definitions |
| RA | Resolution advisory | Explicit resolution-advisory wording or TCAS RA; bare RA is ambiguous |
| TA | Traffic advisory | Explicit traffic-advisory wording or TCAS TA; bare TA is ambiguous |
| ATC | Air traffic control | Acronym or full phrase |
| ARTCC | Air Route Traffic Control Center | Acronym or full phrase |
| ACFT | Aircraft | ACFT only; ordinary aircraft mentions do not trigger expansion |
| PIC | Pilot in command | Acronym or full phrase |
| FL | Flight level | Uppercase FL followed by 2–3 digits, or lowercase flight-level phrase; bare FL is ambiguous |
| IFR | Instrument flight rules | Acronym or full phrase |
| VFR | Visual flight rules | Acronym or full phrase |

Sources:

- [FAA ACAS/TCAS explanation](https://www.faa.gov/about/office_org/headquarters_offices/avs/offices/afx/afs400/afs410/airborne-collision-avoidance-system-acas)
- [FAA aeronautical contractions](https://www.faa.gov/air_traffic/publications/atpubs/cnt_html/chap2_section_1.html)

Responses expose `query_preparation`: profile, glossary SHA-256, matched rules,
source URLs, derived-data flag, and actual embedding input. Definitions are
deduplicated. Matching considers original query text only, never its appended
definitions, and does not use benchmark filenames or labels.

```sh
curl --get 'http://127.0.0.1:8000/api/search' --data-urlencode 'q=collision-avoidance alerts'
curl --get 'http://127.0.0.1:8000/api/search' --data-urlencode 'q=collision-avoidance alerts' --data 'glossary=off'
uv run uap evaluate --glossary aviation-v1
uv run uap evaluate --glossary off
```

Evaluation artifacts record the glossary profile/hash, implementation hash, and
each query's derived input. See the
[glossary benchmark](../benchmarks/baseline-003-glossary.md). Only Q21 and Q22
triggered these rules in the existing 26-question dataset; other vocabulary has
matching tests but needs broader human-reviewed retrieval evaluation.
