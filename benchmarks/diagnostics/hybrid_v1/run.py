"""Run exactly one frozen two-arm experiment; outputs are append-only timestamped."""
import os
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['PGOPTIONS'] = '-c default_transaction_read_only=on'
import json
import platform
import runpy
import subprocess
import sys
import traceback
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import pymupdf
from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.rerank import rerank_model, reranker_identity
from uap_oracle.evaluate import digest, corpus_snapshot, label_ranks
from uap_oracle.settings import MODEL_CACHE, MODEL_NAME, MODEL_DIM
from uap_oracle.token_audit import audit_tokens
from candidates import Lexical, search
from handoff import finish

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PRIOR = ROOT/'benchmarks/results/fresh-v2-defaults-vs-reference/20261109T151845030197Z'
OLD_REVIEW = ROOT/'benchmarks/reviews/fresh-v2-20261109T151845030197Z'
BASE = runpy.run_path(str(ROOT/'benchmarks/diagnostics/fresh_v2/compare.py'))
HELPERS = runpy.run_path(str(ROOT/'benchmarks/diagnostics/token_budget/evaluate_reference.py'))


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')


def stable(value):
    if isinstance(value, dict):
        return {k: stable(v) for k,v in value.items() if k not in ('elapsed_ms',)}
    if isinstance(value, (tuple,list)):
        return [stable(x) for x in value]
    return value


def identity(result):
    return {k: result[k] for k in ('chunk_id','document_id','passage','page_start','page_end','source')}


def load_items():
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        rows=conn.execute("SELECT c.chunk_id,c.document_id,d.title,c.text,c.page_start,c.page_end,c.metadata,"
            "a.asset_id,a.original_filename,a.sha256,co.collection_id,co.source_system,co.catalog_url,d.source_url,"
            "(SELECT bool_and(p.extraction_status='ok') FROM pages p WHERE p.document_id=c.document_id "
            "AND p.page_number BETWEEN c.page_start AND c.page_end) "
            "FROM chunks c JOIN documents d USING(document_id) JOIN collections co USING(collection_id) "
            "JOIN assets a ON a.document_id=d.document_id AND a.asset_type='original_pdf' "
            "WHERE d.collection_id='nara-493468575' ORDER BY c.chunk_id").fetchall()
    from uap_oracle.text_views import spacing_view
    items=[]
    for r in rows:
        item=dict(chunk_id=r[0],document_id=r[1],title=r[2],passage=r[3],page_start=r[4],page_end=r[5],
            extraction_ok=r[14],match=dict(representation='narrative',text=r[3],sentence_id=None,
            page_spans=r[6]['page_spans'],chunk_char_start=0,chunk_char_end=len(r[3]),retrieval_method='bm25'),
            source=dict(system=r[11],collection_id=r[10],collection_url=r[12],document_url=r[13],
                original_filename=r[8],sha256=r[9],asset_url=f'/api/assets/{r[7]}'))
        derived,_,edits=spacing_view(r[3])
        if edits: item['derived_search_text']=derived
        items.append(item)
    return items


def score_record(q, response, elapsed):
    record={**q, **response,'status':'ok','elapsed_ms':elapsed}
    record['known_source_ranks']=label_ranks(q['known_supporting_sources'],record['results'])
    record['first_known_rank']=min((x['rank'] for x in record['known_source_ranks'] if x['rank']),default=None)
    record['candidate_known_source_ranks']=label_ranks(q['known_supporting_sources'],record['reranking']['candidates'])
    return record


def main():
    cfg=json.loads((HERE/'config.json').read_text())
    raw=(ROOT/cfg['dataset']).read_bytes()
    assert digest(raw)==cfg['dataset_sha256'], 'Frozen dataset mismatch; stop before inference'
    dataset=json.loads(raw)
    assert [q['number'] for q in dataset['questions']]==list(range(1,21))
    assert dataset['questions'][-1]['known_supporting_sources'][0]['filename']=='237UAP00521.pdf'
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=ROOT/'benchmarks/results/hybrid-v1'/stamp
    out.mkdir(parents=True,exist_ok=False)
    print('ARTIFACTS',out,flush=True)
    paths=set(ROOT.glob('benchmarks/diagnostics/**/*.py'))|set(ROOT.glob('benchmarks/*.json'))
    paths|=set(ROOT.glob('tests/*.py'))|set(OLD_REVIEW.rglob('*'))|set(PRIOR.rglob('*'))
    paths|={p for p in MODEL_CACHE.rglob('*') if p.is_file() and '.locks' not in p.parts}
    paths|={HERE/'config.json',ROOT/'benchmarks/hybrid-candidate-design-20261109.md',ROOT/'AGENTS.md',ROOT/'overview.md'}
    paths={p for p in paths if p.is_file()}
    def state():
        result=HELPERS['protected_state']()
        result['additional_files']={str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in sorted(paths)}
        return result
    try:
        save(out/'config.json',cfg)
        (out/'dataset.json').write_bytes(raw)
        (out/'design.md').write_bytes((ROOT/'benchmarks/hybrid-candidate-design-20261109.md').read_bytes())
        (out/'working-tree.patch').write_text(subprocess.check_output(['git','diff','--binary'],text=True))
        manifest=dict(started_at=datetime.now(timezone.utc).isoformat(),git_revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
            git_status=subprocess.check_output(['git','status','--short'],text=True),configuration_sha256=digest((HERE/'config.json').read_bytes()),
            design_sha256=digest((out/'design.md').read_bytes()), runtime=dict(python=platform.python_version(),platform=platform.platform(),
            packages={p:version(p) for p in ('fastembed','onnxruntime','tokenizers','fastapi','psycopg','pymupdf','numpy','httpx')},
            cpu=Path('/proc/cpuinfo').read_text().split('model name')[1].split('\n')[0],
            memory=Path('/proc/meminfo').read_text(),process_snapshot=subprocess.check_output(['ps','-eo','pid,comm,args'],text=True),
            PGOPTIONS=os.environ['PGOPTIONS'],HF_HUB_OFFLINE=os.environ['HF_HUB_OFFLINE']))
        save(out/'manifest.json',manifest)
        before=state(); save(out/'state-before.json',before)
        corpus=corpus_snapshot(cfg['shared']['collection_id']);save(out/'corpus-before.json',corpus)
        assert corpus['document_count']==575 and corpus['chunk_count']==578
        source_audit=BASE['audit_sources'](dataset);save(out/'source-audit.json',source_audit)
        print('SOURCES AND FINGERPRINTS OK',flush=True)
        started=perf_counter(); embedding=model();encoder=rerank_model()
        manifest['model_initialization_ms']=(perf_counter()-started)*1000
        manifest['embedding']=dict(model=MODEL_NAME,version=model_version(),dimension=MODEL_DIM)
        manifest['reranker']=reranker_identity('minilm-v1')
        assert sum(x['count'] for x in corpus['embeddings'] if (x['model'],x['version'],x['dimension'])==(MODEL_NAME,model_version(),MODEL_DIM))==578
        manifest['runtime']['sessions']={}
        for name,instance in [('embedding',embedding),('reranker',encoder)]:
            session=instance.model.model; opts=session.get_session_options()
            manifest['runtime']['sessions'][name]=dict(providers=session.get_providers(),intra_op_threads=opts.intra_op_num_threads,
                inter_op_threads=opts.inter_op_num_threads,execution_mode=str(opts.execution_mode),model_dir=str(instance.model._model_dir))
        started=perf_counter();items=load_items();lexical=Lexical(items,cfg['lexical'])
        manifest['lexical_initialization_ms']=(perf_counter()-started)*1000
        manifest['lexical_statistics']=dict(chunks=len(items),average_tokens=lexical.average,vocabulary=len(lexical.df),
            input_sha256=digest(json.dumps(items,sort_keys=True).encode()))
        save(out/'manifest.json',manifest);save(out/'lexical-inputs.json',items)
        started=perf_counter();tokens=audit_tokens(cfg['shared']['collection_id'])
        tokens['audit_elapsed_ms']=(perf_counter()-started)*1000;save(out/'token-audit.json',tokens);assert tokens['ok'],tokens['issues']
        # All twenty unchanged control paths must reproduce historical rankings and model inputs.
        historical=json.loads((PRIOR/'rep-1-reference/results.json').read_text())['questions']
        preflight=[]
        for q,old in zip(dataset['questions'],historical,strict=True):
            plain=search(q['question'],'control',lexical,cfg)
            trace={};captured=search(q['question'],'control',lexical,cfg,trace)
            row=dict(number=q['number'],plain=plain,captured=captured,trace=trace)
            preflight.append(row);save(out/'control-equivalence.json',preflight)
            assert stable(plain)==stable(captured),f"Instrumented control discrepancy Q{q['number']}"
            for key in ('query_preparation','query_policy','text_view','query_hint','retrieval','results','reranking'):
                assert stable(plain[key])==stable(old[key]),f"Historical control discrepancy Q{q['number']} {key}"
        print('CONTROL EQUIVALENCE PASSED 20/20',flush=True)
        warmups={}
        for arm in ('control','experimental'):
            warmups[arm]=[]
            for i in range(3):
                started=perf_counter();response=search(dataset['questions'][0]['question'],arm,lexical,cfg)
                elapsed=(perf_counter()-started)*1000
                warmups[arm].append(dict(warmup=i+1,elapsed_ms=elapsed,response=response))
                save(out/'warmups.json',warmups)
        runs={arm:[] for arm in ('control','experimental')}
        failures=[]
        for rep in range(1,6):
            order=['control','experimental'] if rep%2 else ['experimental','control']
            for arm in order:
                print('TIMED',rep,arm,flush=True)
                folder=out/f'rep-{rep}-{arm}';folder.mkdir()
                run=dict(configuration=arm,repetition=rep,order=order,questions=[])
                with (folder/'responses.jsonl').open('x') as stream:
                    for q in dataset['questions']:
                        started=perf_counter()
                        try:
                            response=search(q['question'],arm,lexical,cfg)
                            elapsed=(perf_counter()-started)*1000
                            record=score_record(q,response,elapsed)
                        except Exception as exc:
                            elapsed=(perf_counter()-started)*1000
                            record={**q,'status':'error','results':[],'reranking':{},'elapsed_ms':elapsed,
                                'error':repr(exc),'traceback':traceback.format_exc()}
                            failures.append(dict(configuration=arm,repetition=rep,number=q['number'],**record))
                            save(out/'search-failures.json',failures)
                        stream.write(json.dumps(record,ensure_ascii=False)+'\n');stream.flush()
                        run['questions'].append(record)
                save(folder/'results.json',run);runs[arm].append(run)
        save(out/'search-failures.json',failures)
        assert not failures,'Search failures; retained all responses; invalid comparison'
        # Separate untimed instrumentation pass; replay equality with every measurement.
        traces={arm:[] for arm in runs}
        for arm in runs:
            for i,q in enumerate(dataset['questions']):
                trace={}; response=search(q['question'],arm,lexical,cfg,trace)
                traces[arm].append(dict(number=q['number'],response=response,trace=trace))
                save(out/f'traces-{arm}.json',traces[arm])
                for run in runs[arm]:
                    record=run['questions'][i]
                    for key in response:
                        assert stable(record[key])==stable(response[key]),f"Measured/trace mismatch {arm} Q{q['number']}"
        print('UNTIMED TRACE REPLAY PASSED',flush=True)
        citations={}
        for arm in runs:
            for rep,run in enumerate(runs[arm],1):
                citations[f'{arm}-{rep}']=HELPERS['verify_citations'](run)
        # Verify every branch/fusion row and reranker input, beyond final top fives.
        for arm,rows in traces.items():
            extra=[]
            for row in rows:
                for retrieval in row['trace']['retrievals']:
                    extra.extend(retrieval['vector']+retrieval['lexical']+retrieval['fusion']+retrieval['pool'])
                for call in row['trace']['reranker_inputs']: extra.extend(call['candidates'])
            citations[f'branches-{arm}']=HELPERS['verify_citations'](dict(questions=[dict(results=extra,reranking={},known_supporting_sources=[])]))
        assets=set().union(*(set(c['served_asset_hashes']) for c in citations.values()))
        fresh_pages=0
        with connect() as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            for aid in sorted(assets):
                uri,did,ah,dh=conn.execute('SELECT a.storage_uri,a.document_id,a.sha256,d.sha256 FROM assets a JOIN documents d USING(document_id) WHERE asset_id=%s',(aid,)).fetchone()
                assert ah==dh==digest(Path(uri).read_bytes())
                with pymupdf.open(uri) as pdf:
                    for n,text,method,status in conn.execute('SELECT page_number,text,extraction_method,extraction_status FROM pages WHERE document_id=%s',(did,)):
                        assert method=='native_pdf' and status=='ok' and pdf[n-1].get_text(sort=True)==text
                        fresh_pages+=1
        save(out/'citations.json',dict(runs=citations,unique_assets=len(assets),fresh_native_pages=fresh_pages,failures=[]))
        print('CITATIONS PASSED',len(assets),flush=True)
        after=state();save(out/'state-after.json',after)
        save(out/'corpus-after.json',corpus_snapshot(cfg['shared']['collection_id']))
        assert before==after,'Protected state changed'
        assert json.loads((out/'corpus-after.json').read_text())==corpus
        assert digest((ROOT/cfg['dataset']).read_bytes())==cfg['dataset_sha256']
        finish(ROOT,out,dataset,runs,traces,source_audit,OLD_REVIEW)
        save(out/'completion.json',dict(completed_at=datetime.now(timezone.utc).isoformat(),protected_state_unchanged=True,
            corpus_unchanged=True,control_equivalence=True,trace_replay_equivalence=True,search_failures=0,citation_failures=0,
            boundary='Technical experiment complete; human review and final comparative relevance scoring pending'))
        print('COMPLETE',out,flush=True)
    except BaseException:
        (out/'failure.txt').write_text(traceback.format_exc())
        try: save(out/'state-on-failure.json',state())
        except Exception: pass
        raise


if __name__=='__main__': main()
