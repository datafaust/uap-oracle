"""Read-only implementation audit against the saved pre-implementation experiment."""
import hashlib
import json
from pathlib import Path
from uap_oracle.db import connect

root = Path.cwd()
old = json.loads((root / 'benchmarks/results/multiquery-flights-20261106T201359231422Z/results.json').read_text())
sha = lambda data: hashlib.sha256(data).hexdigest()
with connect() as conn:
    conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    tables = {t: sha(json.dumps(conn.execute(f'SELECT row_to_json(t)::text FROM {t} t ORDER BY row_to_json(t)::text').fetchall()).encode())
              for t in old['state_after']['tables']}
    assets = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE asset_type='original_pdf'").fetchall()
assert tables == old['state_after']['tables'], 'stored records changed'
assert all(sha(Path(p).read_bytes()) == expected for p, expected in assets)
assert sha((root / 'benchmarks/faa_questions.json').read_bytes()) == old['dataset_sha256']
profiles = {}
for name in ['control', 'spacing-control', 'raw', 'live']:
    path = next((root / ('benchmarks/results/follow-policy-' + name)).glob('*/results.json'))
    profiles[name] = json.loads(path.read_text())
    assert profiles[name]['corpus_unchanged']
expected = json.loads((root / 'benchmarks/results/multiquery-flights-20261106T201359231422Z/follow_only_policy.json').read_text())
ids = lambda q: [r['document_id'] for r in q['results']]
assert all(ids(a) == ids(b) for a, b in zip(profiles['live']['questions'], expected['questions'], strict=True))
changes = [{'number': a['number'], 'before': a['first_known_rank'], 'after': b['first_known_rank']}
           for a,b in zip(profiles['control']['questions'],profiles['live']['questions'],strict=True)
           if a['known_source_ranks'] != b['known_source_ranks']]
result = {'all_nine_tables_unchanged': True, 'original_assets_hash_verified': len(assets),
          'benchmark_labels_unchanged': True, 'all_live_top_five_match_prior_experiment': True,
          'known_source_rank_changes': changes, 'profiles': {k: v['metrics'] for k,v in profiles.items()}}
output = root / 'benchmarks/results/follow-policy-integrity.json'
output.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
