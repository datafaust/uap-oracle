"""Qwen adapter integrity/usability checks; no services, inference or downloads."""
import csv
import json
from pathlib import Path

import pymupdf
from PIL import Image
import pytest

from uap_oracle import bluebook_qwen as qwen


def response(text='Visible archival text', **kwargs):
    return dict(done=True,done_reason='stop',message=dict(role='assistant',content=text),**kwargs)


def test_usability_does_not_confuse_unreviewed_with_unusable_or_acceptance():
    review=dict(status='not_individually_reviewed',decision='',notes='')
    assert qwen.unusable_reasons('Visible archival text',response(),review)==[]
    for text, reason in [('', 'empty_transcription'),('[NO READABLE TEXT]','model_reports_no_readable_text'),
                         ('```text```','malformed_transcription'),('[illegible]\n'*30,'excessive_repetition'),
                         ('✓\n'*12,'excessive_repetition')]:
        assert reason in qwen.unusable_reasons(text,response(),review)
    capped=response();capped['done_reason']='length'
    assert 'incomplete_or_token_cap' in qwen.unusable_reasons('partial',capped,review)
    for decision in ('Needs correction','Unusable'):
        assert 'explicit_human_review_hold' in qwen.unusable_reasons('text',response(),dict(review,decision=decision))
    assert qwen.unusable_reasons('readable [unclear: name?]',response(),review)==[]


def test_reviews_are_hash_bound_and_preserve_anonymous_decisions_and_notes(tmp_path):
    entries=[dict(object_id='11',case_naid='10',page_number=2,image_sha256='a'*64,transcript_sha256='b'*64)]
    manifest=tmp_path/'review-manifest.json';manifest.write_text(json.dumps(entries))
    path=tmp_path/'decisions.csv'
    row=dict(entries[0],review_decision='Accept',review_notes='notes, with\nnew line')
    def write():
        with path.open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(row));writer.writeheader();writer.writerow(row)
    write();reviews=qwen.read_reviews(path,entries,manifest)
    assert reviews['11']['status']=='human_accepted' and reviews['11']['reviewer']==''
    assert reviews['11']['notes']==row['review_notes']
    for field in ('case_naid','object_id','image_sha256','transcript_sha256','page_number'):
        before=row[field];row[field]='wrong';write()
        with pytest.raises(ValueError):qwen.read_reviews(path,entries,manifest)
        row[field]=before
    row['review_set_id']='wrong';write()
    with pytest.raises(ValueError,match='set ID'):qwen.read_reviews(path,entries,manifest)


@pytest.mark.parametrize('fmt',['JPEG','JPEG2000'])
def test_pdf_is_repeatable_pixel_faithful_and_original_is_unchanged(tmp_path,fmt):
    path=tmp_path/('scan.jpg' if fmt=='JPEG' else 'scan.jp2')
    Image.new('RGB',(20,30),(120,90,40)).save(path,format=fmt)
    before=qwen.sha_file(path)
    p=dict(case_naid='10',object_id='11',local_path=str(path),width=20,height=30,sha256=before,
           verification_status='unverified',human_review_status='not_individually_reviewed')
    item=dict(provenance=p,text='Exact saved text.',title='Synthetic')
    prepared=qwen.prepare_page(item,tmp_path/'output')
    assert qwen.prepare_page(item,tmp_path/'output')==prepared
    assert prepared.pages[0]['extraction_method']=='qwen_vision'
    assert prepared.pages[0]['extraction_status']=='unverified'
    assert prepared.pages[0]['text']==item['text']
    assert qwen.sha_file(path)==before
    with pymupdf.open(prepared.path) as pdf,Image.open(path) as original:
        assert len(pdf)==1 and 'not a NARA original PDF' in pdf.metadata['subject']
        pix=pymupdf.Pixmap(pdf,pdf[0].get_images()[0][0])
        assert pix.samples==original.convert('RGB').tobytes()


def test_wrong_database_is_rejected_before_any_connection(monkeypatch):
    from uap_oracle import settings
    monkeypatch.setattr(settings,'DATABASE_URL','postgresql://user:secret@127.0.0.1:5433/uap_oracle')
    with pytest.raises(ValueError,match='5434'):qwen.target_url()
    monkeypatch.setattr(settings,'DATABASE_URL','postgresql://user:secret@127.0.0.1:5434/uap_bluebook_pilot')
    monkeypatch.setattr(settings,'BLUEBOOK_DATABASE_URL',None)
    with pytest.raises(ValueError,match='both database'):qwen.target_url()


def test_invalid_contract_fails_without_preparing_pdfs(tmp_path):
    path=tmp_path/'input.json';path.write_text('{}')
    index=dict(version=qwen.VERSION,data_root=str(tmp_path),inputs=dict(manifest=dict(path=str(path),sha256='wrong')))
    with pytest.raises(ValueError,match='input changed'):qwen.validate_index(index)


def test_existing_collection_is_not_upserted(monkeypatch):
    from uap_oracle import ingest
    collection=dict(collection_id='bluebook',title='Original title',raw_metadata={})
    class Connection:
        def __init__(self):self.calls=[]
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def commit(self):pass
        def execute(self,sql,params=None):self.calls.append(sql);return self
        def fetchone(self):return (collection,)
    conn=Connection()
    monkeypatch.setattr(ingest,'connect',lambda:conn)
    monkeypatch.setattr(ingest,'register_vector',lambda *a:None)
    monkeypatch.setattr(ingest,'model_version',lambda:'cached')
    monkeypatch.setattr(ingest,'budget_identity',lambda:{})
    result=ingest.ingest(collection,[],source_description='fixture',preserve_collection=True)
    assert result['failed']==0
    assert not any('INSERT INTO collections' in sql for sql in conn.calls)
    with pytest.raises(ValueError,match='refusing to overwrite'):
        ingest.ingest(dict(collection,title='Different'),[],source_description='fixture',preserve_collection=True)


@pytest.fixture
def candidate(tmp_path):
    source=tmp_path/'source.jp2';display=tmp_path/'input.png'
    Image.new('RGB',(4,6),'white').save(source)
    with Image.open(source) as im:im.convert('RGB').save(display)
    text=tmp_path/'11.txt';text.write_text('Exact visible text.')
    run=dict(inventory_sha256='frozen',prompt='fixture',options={'temperature':0},think=False,stream=False,
             model=dict(name='fixture-qwen',digest='revision'))
    (tmp_path/'run.json').write_text(json.dumps(run))
    raw=dict(case_naid='10',object_id='11',case_page_number='1',success=True,
             input_sha256=qwen.sha_file(source),submitted_path=str(display),submitted_sha256=qwen.sha_file(display),
             response=response(text.read_text(),model='fixture-qwen'))
    response_path=tmp_path/'11.json';response_path.write_text(json.dumps(raw))
    (tmp_path/'selection.json').write_text(json.dumps([dict(object_id='11',image_sha256=qwen.sha_file(source))]))
    row=dict(case_naid='10',object_id='11',case_page_number='1',original_filename='0500.jp2',
             original_url='https://catalog.archives.gov/0500.jp2',original_nara_image_url='https://catalog.archives.gov/0500.jp2',transcript=text.read_text())
    for key,field,path in [('image_href','image_sha256',source),('transcript_href','transcript_sha256',text),
                            ('display_href','display_sha256',display),('response_href','response_sha256',response_path)]:
        row[key]=path.name;row[field]=qwen.sha_file(path)
    approved=dict(row,case_page_candidate='1')
    return row,approved,tmp_path,tmp_path,'frozen',run


def test_candidate_binds_model_source_text_and_catalog_ordinal(candidate):
    assert qwen.validate_candidate(*candidate)[4]=='Exact visible text.'


@pytest.mark.parametrize('damage',['text','mapping','response_identity','model','pixels'])
def test_candidate_integrity_damage_stops_preflight(candidate,damage):
    row,approved,data,folder,inventory,run=candidate
    if damage=='text':(data/'11.txt').write_text('edited transcription')
    elif damage=='mapping':approved['case_page_candidate']='2'
    elif damage=='model':run['model']['digest']='wrong'
    else:
        raw=json.loads((data/'11.json').read_text())
        if damage=='response_identity':raw['object_id']='999'
        else:
            Image.new('RGB',(4,6),'black').save(data/'input.png')
            raw['submitted_sha256']=row['display_sha256']=qwen.sha_file(data/'input.png')
        (data/'11.json').write_text(json.dumps(raw));row['response_sha256']=qwen.sha_file(data/'11.json')
    with pytest.raises(ValueError):qwen.validate_candidate(*candidate)


def test_existing_nara_record_is_blocked_before_any_write(tmp_path,monkeypatch):
    from types import SimpleNamespace
    import psycopg
    from uap_oracle import embeddings,settings
    counts=dict.fromkeys(qwen.TABLES,0);counts.update(pages=274,chunk_embeddings=333,sentence_embeddings=4542)
    baseline=tmp_path/'before.json'
    baseline.write_text(json.dumps(dict(counts=counts,rows={t:[] for t in qwen.TABLES},identity={'user':'uap'})))
    index_path=tmp_path/'index.json';index_path.write_text('{}')
    p=dict(case_naid='10',object_id='11')
    index=dict(inputs={'database_baseline':{'path':str(baseline)}},pages=[{'provenance':p}])
    class Result:
        def __init__(self,rows):self.rows=rows
        def __iter__(self):return iter(self.rows)
        def fetchall(self):return self.rows
        def fetchone(self):return self.rows[0]
    class Connection:
        info=SimpleNamespace(port=5434,dbname='uap_bluebook_pilot',user='uap')
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def execute(self,sql,params=None):
            assert sql.startswith('SELECT'), 'writes forbidden in preflight'
            if 'SELECT md5' in sql:return Result([])
            if 'SELECT DISTINCT embedding_model' in sql:return Result([dict(embedding_model=settings.MODEL_NAME,embedding_version='cached',dim=384)])
            if 'SELECT to_jsonb' in sql:return Result([{'value':{'collection_id':qwen.COLLECTION}}])
            if 'SELECT * FROM documents' in sql:return Result([dict(document_id=qwen.stable_id(qwen.COLLECTION,'10/11.derived.pdf'),metadata=p,
                extraction_version='nara-ocr-pilot-v1',chunking_version=settings.CHUNKING_VERSION)])
            pytest.fail(sql)
    monkeypatch.setattr(qwen,'target_url',lambda:'checked-bluebook')
    def connect(url,**kwargs):
        assert kwargs['options']=='-c default_transaction_read_only=on'
        return Connection()
    monkeypatch.setattr(psycopg,'connect',connect)
    monkeypatch.setattr(embeddings,'model_version',lambda:'cached')
    with pytest.raises(ValueError,match='would be overwritten'):
        qwen.database_preflight(index,index_path)
