"""Read-only Q20 candidate representations; no query or source transformations."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path

from pgvector import Vector
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.text_views import retrieve_spacing


def main():
    helpers = runpy.run_path('benchmarks/diagnostics/q14/expanded_control.py')
    before = helpers['state']()
    baseline = Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
    run = json.loads(baseline.read_text())
    q = next(q for q in run['questions'] if q['number']==20)
    vector = next(model().query_embed(q['query_preparation']['embedding_text']))
    records = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        ranked = retrieve_spacing(conn,vector,model_version(),run['collection_id'],'narrative-sentences',176)
        assert [c['chunk_id'] for c in ranked[:10]] == [c['chunk_id'] for c in q['reranking']['candidates']]
        for rank,c in enumerate(ranked,1):
            if rank>10 and c['source']['original_filename']!='237UAP00605.pdf':
                continue
            parent_score = conn.execute('SELECT 1-(embedding <=> %s) FROM chunk_embeddings '
                                        'WHERE chunk_id=%s AND embedding_version=%s',
                                        (Vector(vector),c['chunk_id'],model_version())).fetchone()[0]
            sentence = conn.execute('SELECT text,1-(embedding <=> %s) AS similarity '
                                    'FROM sentence_embeddings WHERE chunk_id=%s AND embedding_version=%s '
                                    'ORDER BY similarity DESC,sentence_id LIMIT 1',
                                    (Vector(vector),c['chunk_id'],model_version())).fetchone()
            doc,stored,start,end = conn.execute('SELECT document_id,text,page_start,page_end FROM chunks '
                                              'WHERE chunk_id=%s',(c['chunk_id'],)).fetchone()
            assert (doc,stored,start,end)==(c['document_id'],c['passage'],c['page_start'],c['page_end'])
            records.append({'retrieval_rank':rank,'result':c,'narrative_score':parent_score,
                            'best_sentence':{'text':sentence[0],'score':sentence[1]}})
            print(rank,c['source']['original_filename'],c['match']['representation'],
                  'parent',round(parent_score,6),'sentence',round(sentence[1],6),repr(sentence[0]))
    after = helpers['state']()
    assert before==after
    assert len(records)==11
    out=Path('benchmarks/results/q20-expanded-candidate-audit')/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out/'results.json').write_text(json.dumps({'diagnostic_only':True,'baseline':str(baseline),
        'baseline_sha256':helpers['sha'](baseline.read_bytes()),'query':q['question'],
        'query_preparation':q['query_preparation'],'records':records,
        'full_rankings':ranked,'protected_state_unchanged':True,
        'state_before':before,'state_after':after},indent=2)+'\n')
    print('Saved',out)


if __name__=='__main__':
    main()
