"""Fail-closed overlay joins must preserve frozen OCR and identity."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).parents[1]/'scripts'))
import bluebook_image_recovery_overlay as overlay


def fixture(tmp_path):
    proof=tmp_path/'proof.json'; proof.write_text('proof')
    metadata=tmp_path/'metadata.json'; metadata.write_text('metadata')
    approved=dict(case_naid='123', object_id='456', original_filename='page.jp2',
                  original_url='https://catalog.archives.gov/page.jp2',case_page_candidate='2')
    frozen=dict(approved,case_page_number='2',image_status='missing',ocr_sha256='frozen-null',
                ocr_response='ocr.json',ocr_quality='not_scored',ingestion_status='not_indexed')
    image=dict(state='completed',path=str(tmp_path/'image.jp2'),sha256='verified',receipt=str(proof))
    return frozen, approved, image, metadata


def test_merge_updates_only_acquisition_fields(tmp_path):
    frozen,approved,image,metadata=fixture(tmp_path)
    before=dict(frozen)
    result=overlay.merge_row(frozen,approved,image,metadata,tmp_path)
    assert frozen==before
    assert result['image_sha256']=='verified' and result['image_status']=='verified'
    for k in ('ocr_sha256','ocr_response','ocr_quality','ingestion_status','case_page_number','object_id'):
        assert result[k]==frozen[k]


@pytest.mark.parametrize('field',['case_naid','object_id','original_filename','original_url','case_page_candidate'])
def test_identity_or_ordinal_discrepancy_stops_merge(tmp_path,field):
    frozen,approved,image,metadata=fixture(tmp_path)
    approved[field]='changed'
    with pytest.raises(ValueError): overlay.merge_row(frozen,approved,image,metadata,tmp_path)


def test_missing_provenance_stops_merge(tmp_path):
    frozen,approved,image,metadata=fixture(tmp_path)
    image['state']='pending'
    with pytest.raises(ValueError): overlay.merge_row(frozen,approved,image,metadata,tmp_path)


def test_exact_recovered_object_set():
    ids=overlay.recovered_ids()
    assert len(ids)==72
    assert {'302531386','302531403','302546615','302546632','302573582','302573617'}<=ids
    assert '28989299' not in ids
