"""Entirely offline acquisition tests; JP2 fixture is an independently generated solid image."""
import csv
import io
import json
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

import pymupdf
import pytest

from uap_oracle import bluebook_acquire as b
from uap_oracle import nara_api as n

JP2 = (Path(__file__).parent / 'fixtures/acquisition/tiny.jp2').read_bytes()


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr('socket.socket.connect', Mock(side_effect=AssertionError('live network forbidden')))
    monkeypatch.setattr(b.Pacer, 'wait', lambda self: None)


def csv_file(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


@pytest.fixture
def batch(tmp_path, monkeypatch):
    root = tmp_path / 'data'
    output = root / 'acquisition/test'
    with pymupdf.open() as doc:
        page = doc.new_page(width=64,height=48)
        page.insert_text((4,20),'TEST',fontsize=8)
        jpg = page.get_pixmap().tobytes('jpeg')
    records, rows, images = [], [], {}
    for case, formats in [('101', ['.jpg','.jp2']), ('202',['.jpg'])]:
        objects = []
        for ordinal, suffix in enumerate(formats,1):
            obj = case + str(ordinal)
            url = f'https://catalog.archives.gov/test/{obj}{suffix}'
            objects.append({'objectId':obj,'objectFilename':obj+suffix,'objectUrl':url})
            images[url] = jpg if suffix == '.jpg' else JP2
            rows.append(dict(case_naid=case,case_page_candidate=str(ordinal),object_id=obj,
                             original_filename=obj+suffix,original_url=url,local_jpg='',jpg_sha256='',
                             mapping_status='ordinal_candidate_unverified',existing_api_ocr_artifacts=''))
        records.append({'naId':int(case),'title':'Controlled fixture','digitalObjects':objects})
    catalog = root / 'raw/nara/597821/catalog-export-597821-repaired.json'
    catalog.parent.mkdir(parents=True); catalog.write_bytes(n.encoded(records))
    cases_file, pages_file = tmp_path/'cases.csv', tmp_path/'objects.csv'
    csv_file(cases_file,[dict(case_naid=str(r['naId']),digital_object_count=str(len(r['digitalObjects']))) for r in records])
    csv_file(pages_file,rows)
    selected,hashes=b.load_selection(cases_file,pages_file,root,['101','202'])
    calls=[]
    def api_response(route,params,**kwargs):
        calls.append(('api',route,params.copy()))
        if route=='records/search':
            record=next(r for r in records if str(r['naId'])==params['naId_is'])
            return n.encoded({'body':{'hits':{'hits':[{'_source':{'record':record}}]}}}),200
        return n.encoded({'naId':route.split('/')[1],'page':1,'limit':1,'total':1,
                          'digitalObjects':[{'objectId':params['objectId'],'extractedText':'Original local fixture text.\n'}]}),200
    def image_response(url,**kwargs):
        calls.append(('image',url)); return images[url]
    monkeypatch.setattr(n,'request_json',api_response)
    monkeypatch.setattr(b,'request_image',image_response)
    return dict(root=root,output=output,rows=selected,hashes=hashes,calls=calls,images=images,
                api_response=api_response,records=records,cases=cases_file,pages=pages_file)


def execute(batch,**kwargs):
    return b.execute(batch['rows'],batch['hashes'],batch['root'],batch['output'],**kwargs)


def test_jpg_jp2_decode_and_reject_truncation(batch):
    for row in batch['rows']:
        data=batch['images'][row['original_url']]
        result=b.validate_image(data,Path(row['original_filename']).suffix)
        assert result['sha256']==n.digest(data) and result['width']>0
        with pytest.raises((ValueError,RuntimeError)):
            b.validate_image(data[:-5],Path(row['original_filename']).suffix)
    with pytest.raises(ValueError): b.validate_image(JP2,'.jpg')
    with pytest.raises(ValueError): b.validate_image(b'<html>not an image</html>','.jp2')


@pytest.mark.parametrize('url',[
    'http://catalog.archives.gov/a.jpg','https://catalog.archives.gov.evil/a.jpg',
    'https://user:secret@catalog.archives.gov/a.jpg','https://catalog.archives.gov:443/a.jpg',
    'https://catalog.archives.gov/a.jpg?q=secret','https://catalog.archives.gov/%2e%2e/a.jp2',
    'https://catalog.archives.gov/a.pdf','https://catalog.archives.gov/a.jpg#x',
])
def test_unsafe_url(url):
    with pytest.raises(ValueError): b.image_url(url)


class Response(io.BytesIO):
    status=200
    def __init__(self,data,url): super().__init__(data); self.url=url
    def geturl(self): return self.url


def test_bounded_image_transport_and_no_credentials(batch,monkeypatch):
    # Test the real transport instead of the batch's simulated transport.
    # Fixture monkeypatch retains original function via class below, supplied explicitly.
    request_image=REAL_IMAGE_REQUEST
    row=batch['rows'][0]; url=row['original_url']; data=batch['images'][url]
    starts=[]
    opener=Mock(); opener.open.side_effect=[URLError('secret'),Response(data,url)]
    monkeypatch.setattr(b,'build_opener',Mock(return_value=opener)); monkeypatch.setattr(b.time,'sleep',Mock())
    assert request_image(url,before_request=lambda:starts.append(1))==data
    assert len(starts)==2 and opener.open.call_count==2
    request=opener.open.call_args.args[0]
    assert request.get_header('X-api-key') is None
    assert opener.open.call_args.kwargs['timeout']==60
    opener.open.side_effect=None; opener.open.return_value=Response(data,url)
    with pytest.raises(ValueError,match='byte limit'): request_image(url,max_bytes=4)
    opener.open.side_effect=HTTPError(url,302,'secret',{},None)
    with pytest.raises(n.RequestFailure): request_image(url)


REAL_IMAGE_REQUEST=b.request_image


def test_dry_run_selection_and_zero_changes(batch,monkeypatch,capsys):
    before={p:p.read_bytes() for p in batch['root'].rglob('*') if p.is_file()}
    monkeypatch.setattr('sys.argv',['acquire','--case-manifest',str(batch['cases']),
        '--object-manifest',str(batch['pages']),'--data-root',str(batch['root']),'--cases','202','101'])
    b.main(); result=json.loads(capsys.readouterr().out)
    assert result['selected_cases']==['101','202'] and result['expected_objects']==3
    assert result['estimated_requests']==8 and result['live_requests_made']==0
    assert not batch['calls'] and not batch['output'].exists()
    assert before=={p:p.read_bytes() for p in batch['root'].rglob('*') if p.is_file()}


def test_complete_and_resume_without_duplicate_requests(batch):
    first=execute(batch)
    assert {v['state'] for v in first['operations'].values()}=={'completed'}
    assert len(batch['calls'])==8
    before={p:p.read_bytes() for p in batch['root'].rglob('*') if p.is_file()}
    again=execute(batch)
    assert again==first and len(batch['calls'])==8
    assert before=={p:p.read_bytes() for p in batch['root'].rglob('*') if p.is_file()}
    for row in batch['rows']:
        path,receipt=b.image_paths(row,batch['output'])
        assert path.suffix==Path(row['original_filename']).suffix
        assert path.read_bytes()==batch['images'][row['original_url']]
        assert json.loads(receipt.read_bytes())['identity']['object_id']==row['object_id']
        ocr=first['operations'][f'{row["case_naid"]}/{row["object_id"]}/ocr']
        assert ocr['verification_status']=='unverified'
    jp2row=n.extract(Path(first['operations']['101/1012/ocr']['artifact_path']),
                     Path(first['operations']['101/metadata']['artifact_path']))['records'][0]
    assert jp2row['original_image_format']=='jp2' and 'original_jpg_filename' not in jp2row


def test_interruption_after_image_publication_is_recoverable(batch,monkeypatch):
    original=b.checkpoint
    def checkpoint(path,value):
        if value['operations']['101/1011/image']['state']=='completed':
            raise KeyboardInterrupt('simulated crash before checkpoint')
        original(path,value)
    monkeypatch.setattr(b,'checkpoint',checkpoint)
    with pytest.raises(KeyboardInterrupt): execute(batch)
    assert len(batch['calls'])==2
    monkeypatch.setattr(b,'checkpoint',original)
    assert all(v['state']=='completed' for v in execute(batch)['operations'].values())
    assert len(batch['calls'])==8  # Completed metadata/image never redownloaded.


def test_receipt_first_partial_publication(batch,monkeypatch):
    original=n.immutable_write
    destination,receipt=b.image_paths(batch['rows'][0],batch['output'])
    def publish(path,data):
        if path==destination: raise KeyboardInterrupt('lost after receipt')
        original(path,data)
    monkeypatch.setattr(n,'immutable_write',publish)
    with pytest.raises(KeyboardInterrupt): execute(batch)
    assert receipt.exists() and not destination.exists()
    saved=receipt.read_bytes()
    monkeypatch.setattr(n,'immutable_write',original)
    assert all(v['state']=='completed' for v in execute(batch)['operations'].values())
    assert receipt.read_bytes()==saved


def test_failed_request_stays_failed_until_explicit_retry(batch,monkeypatch):
    original=batch['api_response']
    def fail(route,params,**kwargs):
        if route.startswith('extractedText/'):
            raise n.RequestFailure('secret',http_status=404)
        return original(route,params,**kwargs)
    monkeypatch.setattr(n,'request_json',fail)
    result=execute(batch)
    assert result['paused'] and result['operations']['101/1011/ocr']['state']=='failed'
    assert result['operations']['101/1012/image']['state']=='pending'
    assert 'secret' not in json.dumps(result)
    count=len(batch['calls']); assert execute(batch)['paused'] and len(batch['calls'])==count
    monkeypatch.setattr(n,'request_json',original)
    assert all(v['state']=='completed' for v in execute(batch,retry_failed=True)['operations'].values())


@pytest.mark.parametrize('payload,expected',[(None,'unavailable'),('empty_objects','failed'),('wrong_object','failed')])
def test_missing_ocr_vs_identity_conflicts(batch,monkeypatch,payload,expected):
    original=batch['api_response']
    def response(route,params,**kwargs):
        data,status=original(route,params,**kwargs)
        if route.startswith('extractedText/'):
            value=json.loads(data)
            if payload=='empty_objects': value['digitalObjects']=[]
            elif payload=='wrong_object': value['digitalObjects'][0]['objectId']='9999'
            else: value['digitalObjects'][0]['extractedText']=None
            return n.encoded(value),status
        return data,status
    monkeypatch.setattr(n,'request_json',response)
    result=execute(batch)
    state=result['operations']['101/1011/ocr']
    assert state['state']==expected and Path(state['artifact_path']).exists()
    count=len(batch['calls']);execute(batch);assert len(batch['calls'])==count
    assert state['verification_status']=='unverified'


def test_candidate_provenance_not_inferred_and_pilot_untouched(batch):
    row=batch['rows'][0];root=batch['root']
    local='raw/nara/597821/samples/101/page-001.jpg'
    row.update(local_jpg=local,jpg_sha256=n.digest(batch['images'][row['original_url']]))
    image=b.safe_path(root,local);image.parent.mkdir(parents=True);image.write_bytes(batch['images'][row['original_url']])
    before=image.read_bytes()
    state=b.image_state(row,root,batch['output'])
    assert state['state']=='pending' and state['reason']=='source_verification'
    without=execute(batch)
    assert without['operations']['101/1011/image']['state']=='pending'
    assert not any(c[0]=='image' and c[1]==row['original_url'] for c in batch['calls'])
    assert execute(batch,verify_existing=True)['operations']['101/1011/image']['state']=='completed'
    assert image.read_bytes()==before
    # A legacy pilot proof is reused offline and never rewritten.
    identity={'case_naid':'101','objectId':'1011','objectFilename':row['original_filename'],
              'objectUrl':row['original_url'],'sha256':row['jpg_sha256']}
    proof=root / f'derived/bluebook-pilot/source-verification/{n.digest(json.dumps(identity,sort_keys=True).encode())}.json'
    n.immutable_write(proof,n.encoded({'identity':identity,'remote_sha256':row['jpg_sha256'],'method':'catalog_url_bytes_sha256'}))
    _,receipt=b.image_paths(row,batch['output']);receipt.unlink()
    proof_before=proof.read_bytes();count=len(batch['calls'])
    assert b.image_state(row,root,batch['output'])['state']=='completed'
    assert count==len(batch['calls']) and proof.read_bytes()==proof_before and image.read_bytes()==before


def test_remote_mismatch_never_overwrites_local(batch,monkeypatch):
    row=batch['rows'][0];root=batch['root']
    row.update(local_jpg='raw/nara/597821/samples/101/page-001.jpg',jpg_sha256=n.digest(batch['images'][row['original_url']]))
    path=root / row['local_jpg'];path.parent.mkdir(parents=True);path.write_bytes(batch['images'][row['original_url']])
    before=path.read_bytes()
    monkeypatch.setattr(b,'request_image',lambda *a,**k:batch['images'][row['original_url']]+b'changed')
    # Different valid bytes, not just a decoder failure.
    other=bytearray(before);other[20]^=1
    monkeypatch.setattr(b,'request_image',lambda *a,**k:bytes(other))
    with pytest.raises((ValueError,RuntimeError)): b.acquire_image(row,root,batch['output'],lambda:None)
    assert path.read_bytes()==before


def test_invalid_mapping_duplicates_and_symlinks(batch):
    rows=[dict(r) for r in batch['rows']]
    rows[0]['object_id']=rows[1]['object_id'];csv_file(batch['pages'],rows)
    with pytest.raises(ValueError):b.load_selection(batch['cases'],batch['pages'],batch['root'],['101'])
    with pytest.raises(ValueError):b.safe_path(batch['root'],'../escape')
    link=batch['root']/'link';link.symlink_to('/tmp')
    with pytest.raises(ValueError):b.safe_path(batch['root'],'link/escape')
    path,_=b.image_paths(batch['rows'][0],batch['output'])
    path.parent.mkdir(parents=True);path.write_bytes(batch['images'][batch['rows'][0]['original_url']])
    with pytest.raises(ValueError,match='no provenance'):b.image_state(batch['rows'][0],batch['root'],batch['output'])


def test_api_receipt_first_crash_resume(batch,monkeypatch):
    original=n.immutable_write
    def publish(path,data):
        if path.parent.name=='extracted-text' and not path.name.endswith('.acquisition.json'):
            raise KeyboardInterrupt('lost after acquisition sidecar')
        original(path,data)
    monkeypatch.setattr(n,'immutable_write',publish)
    with pytest.raises(KeyboardInterrupt):execute(batch)
    folder=batch['root']/'raw/nara/api/extracted-text'
    assert len(list(folder.glob('*.acquisition.json')))==1
    assert len(list(folder.glob('*.json')))==1  # no incomplete raw file
    monkeypatch.setattr(n,'immutable_write',original)
    assert all(v['state']=='completed' for v in execute(batch)['operations'].values())
    assert len(list(folder.glob('101-1011-*.acquisition.json')))==1


def test_legacy_orphan_response_blocks_refetch_and_preserves_bytes(batch):
    folder=batch['root']/'raw/nara/api/extracted-text';folder.mkdir(parents=True)
    path=folder/'101-1011-orphan.json';path.write_text('{}')
    with pytest.raises(ValueError,match='without provenance'):execute(batch)
    assert path.read_text()=='{}' and not batch['calls']


def test_corrupted_receipt_and_hash_block_network(batch):
    execute(batch)
    row=batch['rows'][0];destination,receipt=b.image_paths(row,batch['output'])
    meta=json.loads(receipt.read_bytes());meta['identity']['object_id']='9999'
    receipt.write_bytes(n.encoded(meta))
    count=len(batch['calls'])
    with pytest.raises(ValueError,match='identity/hash'):execute(batch)
    assert count==len(batch['calls']) and destination.read_bytes()==batch['images'][row['original_url']]


def test_legacy_downloader_never_overwrites_and_cleans_temp(batch,monkeypatch):
    row=batch['rows'][0];path=batch['root']/'legacy.jpg'
    path.write_bytes(batch['images'][row['original_url']]);before=path.read_bytes()
    with pytest.raises(ValueError,match='existing image'):b.download_image(row['original_url'],path)
    assert path.read_bytes()==before and not batch['calls']
    path.unlink()
    monkeypatch.setattr(n.os,'link',Mock(side_effect=OSError('disk full')))
    with pytest.raises(OSError):b.download_image(row['original_url'],path)
    assert not path.exists() and not list(path.parent.glob('tmp*'))


def test_new_image_collision_preserves_complete_file(batch,monkeypatch):
    row=batch['rows'][0];destination,_=b.image_paths(row,batch['output'])
    # Simulate a competing writer between preflight and atomic publication.
    def response(url,**kwargs):
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes(b'competing evidence')
        return batch['images'][url]
    monkeypatch.setattr(b,'request_image',response)
    with pytest.raises(ValueError,match='immutable artifact conflict'):
        b.acquire_image(row,batch['root'],batch['output'],lambda:None)
    assert destination.read_bytes()==b'competing evidence'


def test_image_retry_after_and_attempt_limit(batch,monkeypatch):
    row=batch['rows'][0];url=row['original_url']
    opener=Mock();opener.open.side_effect=HTTPError(url,429,'private',{'Retry-After':'7'},None)
    monkeypatch.setattr(b,'build_opener',Mock(return_value=opener))
    sleep=Mock();monkeypatch.setattr(b.time,'sleep',sleep)
    with pytest.raises(n.RequestFailure):REAL_IMAGE_REQUEST(url)
    assert opener.open.call_count==3 and [c.args[0] for c in sleep.call_args_list]==[7,7]


REAL_PACER_WAIT=b.Pacer.wait
# The autouse guard patches instances only while a test is running; capture method at import.
def test_pacing_every_request_start(monkeypatch):
    clock=[0.0];sleeps=[]
    monkeypatch.setattr(b.time,'monotonic',lambda:clock[0])
    def sleep(delay):sleeps.append(delay);clock[0]+=delay
    monkeypatch.setattr(b.time,'sleep',sleep)
    p=b.Pacer()
    REAL_PACER_WAIT(p);REAL_PACER_WAIT(p)
    assert clock[0]==1 and sleeps==[1]
    clock[0]+=4;REAL_PACER_WAIT(p)
    assert sleeps[-1]==0


def test_incorrect_catalog_mapping_and_unknown_subset(batch):
    rows=[dict(r) for r in batch['rows']]
    rows[0]['object_id']='9999'
    csv_file(batch['pages'],rows)
    with pytest.raises(ValueError,match='differs from catalog'):
        b.load_selection(batch['cases'],batch['pages'],batch['root'],['101'])
    with pytest.raises(ValueError,match='subset'):
        b.load_selection(batch['cases'],batch['pages'],batch['root'],['9999'])


def test_cli_explicit_execution_uses_same_manifest(batch,monkeypatch,capsys):
    case_before=batch['cases'].read_bytes();pages_before=batch['pages'].read_bytes()
    monkeypatch.setattr('sys.argv',['acquire','--case-manifest',str(batch['cases']),
        '--object-manifest',str(batch['pages']),'--data-root',str(batch['root']),
        '--output',str(batch['output']),'--cases','101','--execute'])
    b.main();result=json.loads(capsys.readouterr().out)
    assert result['status']=='completed' and result['ledger']['selected_cases']==['101']
    assert len(batch['calls'])==5
    assert case_before==batch['cases'].read_bytes() and pages_before==batch['pages'].read_bytes()


def test_request_failures_shared_across_subset_queues(batch,monkeypatch):
    original=batch['api_response']
    def fail(route,params,**kwargs):
        if route.startswith('extractedText/'):
            raise n.RequestFailure('private',http_status=403)
        return original(route,params,**kwargs)
    monkeypatch.setattr(n,'request_json',fail)
    assert execute(batch)['paused']
    before=len(batch['calls'])
    # Choosing another subset must not bypass a prior failed operation's review gate.
    result=b.execute(batch['rows'][:2],batch['hashes'],batch['root'],batch['output'])
    assert result['paused'] and len(batch['calls'])==before
    monkeypatch.setattr(n,'request_json',original)
    result=b.execute(batch['rows'][:2],batch['hashes'],batch['root'],batch['output'],retry_failed=True)
    assert all(s['state']=='completed' for s in result['operations'].values())


@pytest.mark.parametrize('text', ['Source OCR text', None])
def test_ocr_only_without_metadata_or_images_and_resume(batch, monkeypatch, text):
    full = b.plan(batch['rows'], batch['hashes'], batch['root'], batch['output'])
    full_path = b.ledger_path(full, batch['output'])
    b.checkpoint(full_path, full)
    before = full_path.read_bytes()
    original = batch['api_response']
    def response(route, params, **kwargs):
        assert route.startswith('extractedText/')
        data, status = original(route, params, **kwargs)
        value = json.loads(data)
        value['digitalObjects'][0]['extractedText'] = text
        return n.encoded(value), status
    monkeypatch.setattr(n, 'request_json', response)
    monkeypatch.setattr(b, 'image_state', Mock(side_effect=AssertionError('image work forbidden')))
    result = execute(batch, ocr_only=True)
    assert result['request_scope'] == 'ocr_only'
    assert len(result['operations']) == 3 and all(k.endswith('/ocr') for k in result['operations'])
    expected = 'completed' if text else 'unavailable'
    assert {s['state'] for s in result['operations'].values()} == {expected}
    assert all(s['verification_status'] == 'unverified' for s in result['operations'].values())
    assert len(batch['calls']) == 3
    assert not (batch['root'] / 'raw/nara/api/records').exists()
    assert not (batch['output'] / 'images').exists()
    assert b.ledger_path(result, batch['output']) != full_path
    assert full_path.read_bytes() == before
    assert b.summary(result)['estimated_requests'] == 0
    monkeypatch.setattr(n, 'request_json', Mock(side_effect=AssertionError('resume requested network')))
    assert execute(batch, ocr_only=True)['operations'] == result['operations']


def test_ocr_only_reuses_cache_and_retains_failed_request_gate(batch, monkeypatch):
    n.fetch(batch['root'], 'extracted-text', '101', '1011')
    original = batch['api_response']
    def fail(route, params, **kwargs):
        assert params['objectId'] != '1011'
        raise n.RequestFailure('private', http_status=403)
    monkeypatch.setattr(n, 'request_json', fail)
    result = execute(batch, ocr_only=True)
    assert result['operations']['101/1011/ocr']['state'] == 'completed'
    assert result['operations']['101/1012/ocr']['state'] == 'failed'
    assert result['operations']['202/2021/ocr']['state'] == 'pending'
    assert result['paused'] and 'private' not in json.dumps(result)
    monkeypatch.setattr(n, 'request_json', Mock(side_effect=AssertionError('failed request retried')))
    assert execute(batch, ocr_only=True)['paused']
    monkeypatch.setattr(n, 'request_json', original)
    assert not execute(batch, ocr_only=True, retry_failed=True).get('paused')
    assert len(batch['calls']) == 3  # Initial cached response plus two missing responses.


def test_ocr_only_cli_and_conflicting_image_flag(batch, monkeypatch, capsys):
    argv = ['acquire', '--case-manifest', str(batch['cases']), '--object-manifest',
            str(batch['pages']), '--data-root', str(batch['root']), '--cases', '101', '--ocr-only']
    monkeypatch.setattr('sys.argv', argv)
    b.main()
    dry = json.loads(capsys.readouterr().out)
    assert dry['request_scope'] == 'ocr_only' and dry['estimated_requests'] == 2
    assert dry['metadata_responses_requiring_acquisition'] == dry['images_requiring_acquisition'] == 0
    assert not batch['calls'] and not batch['output'].exists()
    monkeypatch.setattr('sys.argv', argv + ['--execute'])
    b.main()
    result = json.loads(capsys.readouterr().out)
    assert result['status'] == 'completed' and len(batch['calls']) == 2
    assert all(c[0] == 'api' and c[1].startswith('extractedText/') for c in batch['calls'])
    monkeypatch.setattr('sys.argv', argv + ['--verify-existing', '--execute'])
    with pytest.raises(SystemExit) as error:
        b.main()
    assert error.value.code == 2
    with pytest.raises(ValueError, match='cannot verify images'):
        execute(batch, ocr_only=True, verify_existing=True)


def test_provenance_only_requires_cached_ocr_before_any_requests(batch):
    with pytest.raises(ValueError, match='validated cached OCR'):
        execute(batch, provenance_only=True, verify_existing=True)
    assert not batch['calls']
    with pytest.raises(ValueError, match='mutually exclusive'):
        execute(batch, provenance_only=True, ocr_only=True)


def test_provenance_only_excludes_null_images_and_preserves_other_ledgers(batch, monkeypatch):
    original = batch['api_response']
    def response(route, params, **kwargs):
        data, status = original(route, params, **kwargs)
        value = json.loads(data)
        if route.startswith('extractedText/') and params['objectId'] == '1012':
            value['digitalObjects'][0]['extractedText'] = None
        return n.encoded(value), status
    monkeypatch.setattr(n, 'request_json', response)
    execute(batch, ocr_only=True)
    full = b.plan(batch['rows'], batch['hashes'], batch['root'], batch['output'])
    full_path = b.ledger_path(full, batch['output'])
    b.checkpoint(full_path, full)
    before = full_path.read_bytes()
    batch['calls'].clear()
    def metadata_only(route, params, **kwargs):
        assert route == 'records/search'
        return original(route, params, **kwargs)
    monkeypatch.setattr(n, 'request_json', metadata_only)
    result = execute(batch, provenance_only=True, verify_existing=True)
    assert result['request_scope'] == 'provenance_only'
    assert '101/1012/image' not in result['operations']
    assert result['operations']['101/1012/ocr']['state'] == 'unavailable'
    assert len(batch['calls']) == 4  # Two metadata + two nonempty-page images.
    assert full_path.read_bytes() == before
    assert b.ledger_path(result, batch['output']) != full_path
    monkeypatch.setattr(n, 'request_json', Mock(side_effect=AssertionError('unexpected API request')))
    monkeypatch.setattr(b, 'request_image', Mock(side_effect=AssertionError('unexpected image request')))
    assert execute(batch, provenance_only=True, verify_existing=True) == result
    assert b.summary(b.plan(batch['rows'], batch['hashes'], batch['root'], batch['output'],
                            provenance_only=True), True)['estimated_requests'] == 0


def test_provenance_only_cli_plan_and_execute(batch, monkeypatch, capsys):
    execute(batch, ocr_only=True)
    batch['calls'].clear()
    argv = ['acquire', '--case-manifest', str(batch['cases']), '--object-manifest',
            str(batch['pages']), '--data-root', str(batch['root']), '--output',
            str(batch['output']), '--cases', '101', '--provenance-only', '--verify-existing']
    monkeypatch.setattr('sys.argv', argv)
    b.main()
    dry = json.loads(capsys.readouterr().out)
    assert dry['request_scope'] == 'provenance_only' and dry['estimated_requests'] == 3
    assert dry['ocr_responses_requiring_acquisition'] == 0 and not batch['calls']
    monkeypatch.setattr('sys.argv', argv + ['--execute'])
    b.main()
    assert json.loads(capsys.readouterr().out)['status'] == 'completed'
    assert len(batch['calls']) == 3
    assert not any(c[0] == 'api' and c[1].startswith('extractedText/') for c in batch['calls'])
    monkeypatch.setattr('sys.argv', argv + ['--ocr-only'])
    with pytest.raises(SystemExit) as error:
        b.main()
    assert error.value.code == 2


def test_provenance_only_rejects_invalid_cached_ocr_before_network(batch, monkeypatch):
    original = batch['api_response']
    def response(route, params, **kwargs):
        data, status = original(route, params, **kwargs)
        value = json.loads(data)
        value['digitalObjects'][0]['objectId'] = '9999'
        return n.encoded(value), status
    monkeypatch.setattr(n, 'request_json', response)
    n.fetch(batch['root'], 'extracted-text', '101', '1011')
    count = len(batch['calls'])
    with pytest.raises(ValueError, match='validated cached OCR'):
        execute(batch, provenance_only=True, verify_existing=True)
    assert len(batch['calls']) == count


def test_normal_scope_recovers_jp2_after_cached_null_without_ocr_requests(batch, monkeypatch):
    original = batch['api_response']
    def null_response(route, params, **kwargs):
        data, status = original(route, params, **kwargs)
        payload = json.loads(data)
        if route.startswith('extractedText/'):
            payload['digitalObjects'][0]['extractedText'] = None
        return n.encoded(payload), status
    monkeypatch.setattr(n, 'request_json', null_response)
    scoped = execute(batch, ocr_only=True)
    assert all(v['state']=='unavailable' for v in scoped['operations'].values())
    assert b.summary(b.plan(batch['rows'], batch['hashes'], batch['root'], batch['output']))['estimated_requests']==5
    protected = {p:p.read_bytes() for p in (batch['root']/'raw/nara/api/extracted-text').glob('*')}
    batch['calls'].clear()
    def metadata_only(route, params, **kwargs):
        assert route == 'records/search', 'cached null OCR must never be refetched'
        return original(route, params, **kwargs)
    monkeypatch.setattr(n, 'request_json', metadata_only)
    result = execute(batch)
    assert b.summary(result)['operation_states']=={'completed':5,'unavailable':3}
    assert len(batch['calls'])==5
    jp2, receipt = b.image_paths(batch['rows'][1], batch['output'])
    assert jp2.read_bytes()==JP2 and receipt.is_file()
    assert protected == {p:p.read_bytes() for p in protected}
    monkeypatch.setattr(n,'request_json',Mock(side_effect=AssertionError('resumption API request')))
    monkeypatch.setattr(b,'request_image',Mock(side_effect=AssertionError('resumption image request')))
    assert execute(batch)==result
    assert b.summary(b.plan(batch['rows'],batch['hashes'],batch['root'],batch['output']))['estimated_requests']==0
