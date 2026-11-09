"""Offline REMARKS layout comparison; embeddings and fixed-pool ranking separated."""
import copy
import json
import re
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pymupdf
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import embed, embed_queries, model, model_version
from uap_oracle.rerank import rerank_model, rerank_results, reranker_identity
from uap_oracle.sentences import sentence_spans
from uap_oracle.text_views import retrieve_spacing
from uap_oracle.token_budget import untruncated

ROOT = Path(__file__).resolve().parents[3]
AUDIT = ROOT / 'benchmarks/results/q36-initial-audit/20261109T001920883395Z/results.json'
FORCED = ROOT / 'benchmarks/results/q36-forced-pool/20261109T002516314709Z/results.json'
DESIGN = ROOT / 'benchmarks/q36-remarks-layout-design-20261108.md'
TARGET = '237UAP00030.pdf'


def select_remarks(text):
    if not re.match(r'\ASKYWATCH INCIDENT[ \t]*\|[ \t]*EXPORTED BY:[^\r\n]*', text.lstrip()):
        return None
    headings = list(re.finditer(r'(?m)^[ \t]*REMARKS[ \t]*\r?$', text))
    footers = list(re.finditer(r'(?m)^SKYWATCH INCIDENT REPORT[ \t]*\|[^\r\n]*', text))
    if len(headings) != 1 or len(footers) != 1 or headings[0].end() >= footers[0].start():
        raise ValueError('Missing or ambiguous exported-SKYWATCH REMARKS/footer')
    start, end = headings[0].end(), footers[0].start()
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end-1].isspace():
        end -= 1
    if start == end:
        raise ValueError('Empty REMARKS')
    return start, end


def selector_checks():
    text = 'SKYWATCH INCIDENT  | EXPORTED BY: TEST\nFORM\nREMARKS\n\nOriginal statement. Later assessment.\n\nSKYWATCH INCIDENT REPORT | DATE: TEST'
    for sample in (text, text.replace('  |', '\t|'), '\n  ' + text):
        a,b = select_remarks(sample)
        assert sample[a:b] == 'Original statement. Later assessment.'
    assert select_remarks(text.replace('SKYWATCH INCIDENT  | EXPORTED BY:', 'SKYWATCH INCIDENT REPORT | EXPORTED BY:')) is None
    for sample in (text.replace('REMARKS', 'DESCRIPTION'), text.replace('SKYWATCH INCIDENT REPORT | DATE: TEST', ''),
                   text.replace('REMARKS', 'REMARKS\nREMARKS'), text + '\nSKYWATCH INCIDENT REPORT | DUPLICATE',
                   text.replace('Original statement. Later assessment.', '')):
        try:
            select_remarks(sample)
        except ValueError:
            pass
        else:
            raise AssertionError('Malformed matching layout should fail')
    return {'valid_whitespace_variants': 3, 'nonmatching_layout': 1, 'invalid_matching_layouts': 5}


def main():
    fixtures = selector_checks()
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    sha = helpers['sha']
    audit, prior = json.loads(AUDIT.read_text()), json.loads(FORCED.read_text())
    query = audit['question']
    assert query == prior['question']
    before = helpers['protected_state']()
    assert before['tables'] == audit['state_after']['tables'] == prior['state_after']['tables']
    paths = [AUDIT, FORCED, DESIGN, Path(__file__).resolve(), ROOT / 'benchmarks/faa_questions_v7.json']
    frozen = {str(p): sha(p.read_bytes()) for p in paths}
    base = json.loads(Path(audit['baseline']).read_text())
    q = next(q for q in base['questions'] if q['number'] == 36)
    assert model_version() == base['embedding']['version']
    identity = reranker_identity('minilm-v1')
    for key in ('model','revision','runtime','provider','threads','max_pair_tokens'):
        assert identity[key] == prior['model'][key]
    affected = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        rows = conn.execute('SELECT d.document_id,d.original_filename,p.page_number,p.text FROM documents d '
            'JOIN pages p USING(document_id) WHERE d.collection_id=%s ORDER BY d.original_filename,p.page_number',
            (base['collection_id'],)).fetchall()
        for did, filename, page, text in rows:
            span = select_remarks(text)
            if span is None:
                continue
            a,b = span
            chunks = conn.execute('SELECT chunk_id,text,metadata FROM chunks WHERE document_id=%s ORDER BY chunk_index', (did,)).fetchall()
            assert len(chunks) == 1
            cid, original, metadata = chunks[0]
            assert original == text and metadata['page_spans'] == [dict(page_number=page,char_start=0,char_end=len(text),selection='full_page_unknown_layout')]
            uri,digest = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE document_id=%s AND asset_type='original_pdf'", (did,)).fetchone()
            assert sha(Path(uri).read_bytes()) == digest
            with pymupdf.open(uri) as pdf:
                assert pdf[page-1].get_text(sort=True) == text
            remarks = text[a:b]
            affected.append(dict(document_id=did,filename=filename,chunk_id=cid,page=page,
                original=original,remarks=remarks,char_start=a,char_end=b,
                removed_prefix=text[:a],removed_suffix=text[b:],asset_sha256=digest))
    assert affected and len({c['document_id'] for c in affected}) == len(affected)
    assert any(c['filename'] == TARGET for c in affected)
    labels = next(q for q in json.loads((ROOT/'benchmarks/faa_questions_v7.json').read_text())['questions'] if q['number']==36)
    target_change = next(c for c in affected if c['filename']==TARGET)
    assert all(e in target_change['remarks'] for s in labels['known_supporting_sources'] if s['filename']==TARGET for e in s['evidence'])
    pool = prior['forced']['ranking']
    pool = sorted(pool, key=lambda c: c['retrieval_rank'])
    assert len(pool) == 11 and pool[-1]['source']['original_filename'] == TARGET
    citation_checks = helpers['verify_citations']({'questions':[{**q,'reranking':{'candidates':pool}}]})
    out = ROOT/'benchmarks/results/q36-remarks-layout'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out/'frozen-inputs.json').write_text(json.dumps(dict(frozen_files=frozen,design=DESIGN.read_text(),
        question=query,affected_layouts=affected,fixed_pool=pool,model=identity,selector_checks=fixtures),indent=2)+'\n')
    print('FROZEN',out,'AFFECTED',len(affected),flush=True)
    captures = []
    stage = None

    def wrap(encoder, kind):
        original = encoder.tokenize
        tokenizer = untruncated(encoder.tokenizer)
        def capture(inputs, **kwargs):
            encodings = original(inputs, **kwargs)
            for value, encoding in zip(inputs, encodings, strict=True):
                ids = [i for i,m in zip(encoding.ids,encoding.attention_mask,strict=True) if m]
                expected = tokenizer.encode(*value) if isinstance(value,tuple) else tokenizer.encode(value)
                assert ids == expected.ids and not encoding.overflowing and len(ids)<=512
                captures.append(dict(stage=stage,kind=kind,input=value,active_token_ids=ids,tokens=len(ids),matches_untruncated=True))
            return encodings
        return capture

    embedding_model = model().model
    reranking_model = rerank_model().model
    embedding_controls, new_reps = [], []
    with patch.object(embedding_model,'tokenize',wrap(embedding_model,'embedding')), patch.object(reranking_model,'tokenize',wrap(reranking_model,'reranking')):
        stage = 'original_query'
        vector = embed_queries([query])[0]
        with connect() as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            register_vector(conn)
            actual = retrieve_spacing(conn,vector,model_version(),base['collection_id'],'narrative-sentences',575)
        assert [r['source']['original_filename'] for r in actual] == [r['filename'] for r in audit['rankings']['combined']]
        assert max(abs(a['score']-b['score']) for a,b in zip(actual,audit['rankings']['combined'],strict=True)) < 1e-6
        for change in affected:
            old_reps = [r for r in audit['target_representations'] if r['document_id']==change['document_id']]
            # This corpus inventory has one match; fail rather than silently omit other controls.
            assert old_reps
            stage = 'original_embedding_controls'
            control_vectors = embed([r['text'] for r in old_reps])
            for rep,v in zip(old_reps,control_vectors,strict=True):
                score = float(np.dot(vector,v)/(np.linalg.norm(vector)*np.linalg.norm(v)))
                assert abs(score-rep['score']) < 1e-5
                embedding_controls.append(dict(text=rep['text'],kind=rep['kind'],saved_score=rep['score'],score=score,delta=abs(score-rep['score'])))
            spans = [('narrative',0,len(change['remarks']))] + [('sentence',a,b) for a,b in sentence_spans(change['remarks'])]
            stage = 'remarks_embeddings'
            texts = [change['remarks'][a:b] for kind,a,b in spans]
            vectors = embed(texts)
            for (kind,a,b),text,v in zip(spans,texts,vectors,strict=True):
                lo,hi = change['char_start']+a,change['char_start']+b
                assert text == change['original'][lo:hi]
                new_reps.append(dict(filename=change['filename'],document_id=change['document_id'],chunk_id=change['chunk_id'],
                    kind=kind,text=text,page=change['page'],char_start=lo,char_end=hi,
                    derived_model_input=True,score=float(np.dot(vector,v)/(np.linalg.norm(vector)*np.linalg.norm(v)))))
        stage = 'fixed_pool_original'
        control,control_meta = rerank_results(query,pool,11)
        expected = prior['forced']['ranking']
        assert [r['chunk_id'] for r in control] == [r['chunk_id'] for r in expected]
        control_delta = max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(control,expected,strict=True))
        assert control_delta < 1e-4
        changes = {c['chunk_id']:c for c in affected}
        treated = [{**c,'passage':changes[c['chunk_id']]['remarks']} if c['chunk_id'] in changes else copy.deepcopy(c) for c in pool]
        stage = 'fixed_pool_remarks'
        treatment,treatment_meta = rerank_results(query,treated,11)
    rankings,summaries = {},{}
    for mode in ('narrative','sentence','combined'):
        changed = {c['document_id'] for c in affected}
        eligible = [r for r in new_reps if mode=='combined' or r['kind']==mode]
        eligible.sort(key=lambda r:(-r['score'],r['kind'],r['chunk_id'],r['char_start']))
        winners = {}
        for rep in eligible:
            winners.setdefault(rep['document_id'],rep)
        ranks = [copy.deepcopy(r) for r in audit['rankings'][mode] if r['document_id'] not in changed] + list(winners.values())
        ranks.sort(key=lambda r:(-r['score'],r['filename'],r['document_id']))
        assert len(ranks)==575
        rankings[mode] = ranks
        target_rank,rep = next((i,r) for i,r in enumerate(ranks,1) if r['filename']==TARGET)
        previous = {r['document_id']:i for i,r in enumerate(audit['rankings'][mode],1)}
        summaries[mode] = dict(before=audit['summaries'][mode],after=dict(rank=target_rank,selected_representation=rep,
            fifth_place_score=ranks[4]['score'],tenth_place_score=ranks[9]['score'],
            target_in_top10=target_rank<=10,margin_over_tenth_other=rep['score']-[r for r in ranks if r['filename']!=TARGET][9]['score']),
            changed_document_ranks=[dict(filename=r['filename'],before=previous[r['document_id']],after=i) for i,r in enumerate(ranks,1) if previous[r['document_id']]!=i])
    target_rank,result = next((i,r) for i,r in enumerate(treatment,1) if r['source']['original_filename']==TARGET)
    unaffected_deltas = {c['chunk_id']:abs(c['rerank_score']-next(r['rerank_score'] for r in treatment if r['chunk_id']==c['chunk_id'])) for c in control if c['chunk_id'] not in changes}
    assert max(unaffected_deltas.values(),default=0)<1e-4
    fifth = [r for r in treatment if r['source']['original_filename']!=TARGET][4]['rerank_score']
    after = helpers['protected_state']()
    assert before==after
    assert frozen=={str(p):sha(p.read_bytes()) for p in paths}
    assert sum(c['kind']=='reranking' for c in captures)==22
    report = dict(question=query,diagnostic_only=True,frozen_files=frozen,affected_layouts=affected,
        selector_checks=fixtures,source_citation_checks=citation_checks,embedding_controls=embedding_controls,
        baseline_575_ranks_scores_reproduced=True,new_representations=new_reps,retrieval_summaries=summaries,
        retrieval_rankings=rankings,reranking=dict(model=identity,control=control,control_metadata=control_meta,
            max_control_difference=control_delta,treatment=treatment,treatment_metadata=treatment_meta,
            target_rank=target_rank,target_score=result['rerank_score'],target_in_top5=target_rank<=5,
            margin_over_fifth_other=result['rerank_score']-fifth,unaffected_score_differences=unaffected_deltas),
        runtime_inputs=captures,protected_state_unchanged=True,state_before=before,state_after=after,
        scope='One layout rule, independent offline embedding-rank and fixed eleven-candidate reranker comparisons; no end-to-end benchmark or production/index/label changes.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('SAVED',out,flush=True)
    for mode,s in summaries.items():
        print('RETRIEVAL',mode,'RANK',s['before']['rank'],'->',s['after']['rank'],'SCORE',s['after']['selected_representation']['score'],'MARGIN',s['after']['margin_over_tenth_other'],flush=True)
    print('RERANK TARGET',target_rank,result['rerank_score'],'MARGIN',report['reranking']['margin_over_fifth_other'],flush=True)
    print('ORDER',[(r['source']['original_filename'],r['rerank_score']) for r in treatment],flush=True)
    print('RUNTIME',len(captures),'embedding',sum(c['kind']=='embedding' for c in captures),'reranking',sum(c['kind']=='reranking' for c in captures),'max',max(c['tokens'] for c in captures),flush=True)


if __name__=='__main__':
    main()
