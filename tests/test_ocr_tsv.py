"""TSV bytes are OCR output: quote characters must never be CSV syntax."""

import csv
import io
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from uap_oracle.extract import extract_pages

FIXTURES = Path(__file__).parent / 'fixtures' / 'ocr'


def extract_with_tsv(monkeypatch, raw, *, page_number=1):
    def tesseract(args, **kwargs):
        assert args == ['tesseract', 'stdin', 'stdout', 'tsv']
        assert set(kwargs) == {'input', 'capture_output', 'timeout', 'check'}
        assert kwargs['input'].startswith(b'\x89PNG\r\n\x1a\n')
        assert kwargs['capture_output'] is True
        assert kwargs['timeout'] == 90 and kwargs['check'] is True
        return SimpleNamespace(stdout=raw)

    monkeypatch.setattr('uap_oracle.extract.subprocess.run', tesseract)
    with pymupdf.open() as pdf:
        for _ in range(page_number - 1):
            page = pdf.new_page()
            page.insert_text((20, 30), ' '.join(['native'] * 14))
        pdf.new_page(width=30, height=30)
        pages = extract_pages(pdf.tobytes())
    assert all(p['extraction_method'] == 'native_pdf' for p in pages[:-1])
    return pages[-1]


def test_minimal_quote_leak_preserves_literal_quote_and_next_word(monkeypatch):
    raw = (FIXTURES / 'quote-leak-minimal.tsv').read_bytes()
    page = extract_with_tsv(monkeypatch, raw)
    assert page['text'] == 'laboratory (address:\n" avenue,'
    assert page['quality_metadata']['ocr_word_count'] == 4
    assert page['quality_metadata']['ocr_mean_confidence'] == 66.8
    assert page['extraction_status'] == 'ok'
    assert '\t' not in page['text']


def test_real_previously_ok_page_has_no_leakage_and_complete_confidence(monkeypatch):
    raw = (FIXTURES / 'bluebook-28929106-page-003.tsv').read_bytes()
    # Establish the misleading pre-fix classification on the identical captured page.
    legacy = list(csv.DictReader(io.StringIO(raw.decode()), delimiter='\t'))
    legacy_words = [r for r in legacy if r.get('text', '').strip()]
    assert len(legacy_words) == 122
    assert round(sum(float(r['conf']) for r in legacy_words) / len(legacy_words), 1) == 60.4
    assert any('\t' in r['text'] for r in legacy_words)

    page = extract_with_tsv(monkeypatch, raw, page_number=3)
    assert page['page_number'] == 3
    assert page['quality_metadata']['ocr_word_count'] == 240
    assert page['quality_metadata']['ocr_mean_confidence'] == 48.8
    assert page['extraction_status'] == 'low_confidence'
    assert page['extraction_method'] == 'ocr'
    assert page['quality_metadata']['native_word_count'] == 0
    assert '\t' not in page['text']
    assert 'avenue, Silver Spris-,. #arylenc) might bring forth definité icen=' in page['text']


def tsv(rows):
    header = 'level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n'
    return (header + '\n'.join('\t'.join(map(str, r)) for r in rows) + '\n').encode()


@pytest.mark.parametrize('token', ['"', '"quoted"', '""', '"unclosed', 'end"', r'path\file', '“quote”'])
def test_literal_ocr_punctuation_does_not_swallow_or_unquote_tokens(monkeypatch, token):
    raw = tsv([[5, 1, 1, 1, 1, 1, 0, 0, 10, 10, 80, token],
               [5, 1, 1, 1, 1, 2, 20, 0, 10, 10, 90, 'next']])
    page = extract_with_tsv(monkeypatch, raw)
    assert page['text'] == token + ' next'
    assert page['quality_metadata']['ocr_word_count'] == 2
    assert page['quality_metadata']['ocr_mean_confidence'] == 85.0


def test_reconstruction_keeps_hierarchical_line_order_and_ignores_empty_records(monkeypatch):
    raw = tsv([[1, 1, 0, 0, 0, 0, 0, 0, 100, 100, -1, ''],
               [4, 1, 1, 1, 1, 0, 0, 0, 100, 10, -1, ''],
               [5, 1, 1, 1, 1, 1, 0, 0, 10, 10, 80, 'first'],
               [5, 1, 1, 1, 1, 2, 20, 0, 10, 10, 90, 'line'],
               [5, 1, 1, 1, 2, 1, 0, 20, 10, 10, 70, 'second'],
               [5, 1, 1, 2, 1, 1, 0, 40, 10, 10, 60, 'paragraph'],
               [5, 1, 2, 1, 1, 1, 0, 60, 10, 10, 50, 'block'],
               [5, 2, 1, 1, 1, 1, 0, 0, 10, 10, 40, 'page']])
    page = extract_with_tsv(monkeypatch, raw)
    assert page['text'] == 'first line\nsecond\nparagraph\nblock\npage'
    assert page['quality_metadata']['ocr_word_count'] == 6
    assert page['quality_metadata']['ocr_mean_confidence'] == 65.0


@pytest.mark.parametrize(('confidence', 'status'), [(59.9, 'low_confidence'), (60, 'ok')])
def test_confidence_threshold_is_unchanged(monkeypatch, confidence, status):
    page = extract_with_tsv(monkeypatch, tsv([[5, 1, 1, 1, 1, 1, 0, 0, 10, 10, confidence, 'text']]))
    assert page['extraction_status'] == status
