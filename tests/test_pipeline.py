import zipfile

import pymupdf
import pytest

from uap_oracle.chunk import make_chunks
from uap_oracle.extract import extract_pages
from uap_oracle.source import document_fields, inventory, safe_member


def pdf_with_texts(*texts):
    doc = pymupdf.open()
    for text in texts:
        page = doc.new_page()
        if text:
            page.insert_text((40, 60), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_zip_paths_and_duplicate_entries(tmp_path):
    assert not safe_member("../escape.pdf")
    assert not safe_member("/absolute.pdf")
    assert not safe_member("a/./b.pdf")
    assert not safe_member("a//b.pdf")
    assert not safe_member("a\\b.pdf")
    zip_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("../escape.pdf", pdf_with_texts("test"))
    with pytest.raises(ValueError, match="unsafe ZIP"):
        inventory(archive=zip_path)


def test_multi_page_and_chunk_page_provenance():
    data = pdf_with_texts("first page has useful words about an airport and aircraft report near runway",
                          "second page has useful words about an observation and a flight at altitude")
    pages = extract_pages(data)
    assert len(pages) == 2
    assert [x["page_number"] for x in pages] == [1, 2]
    assert [x["extraction_method"] for x in pages] == ["native_pdf", "native_pdf"]
    chunks = make_chunks(pages)
    assert len(chunks) == 1
    assert (chunks[0]["page_start"], chunks[0]["page_end"]) == (1, 2)
    assert pages[0]["text"] in chunks[0]["text"]


def test_ocr_fallback_on_blank_page(monkeypatch):
    called = []

    def fake_ocr(page):
        called.append(page.number)
        return "OCR recovered reported lights", {"ocr_word_count": 4, "ocr_mean_confidence": 92.0}

    monkeypatch.setattr("uap_oracle.extract.ocr_page", fake_ocr)
    pages = extract_pages(pdf_with_texts(""))
    assert called == [0]
    assert pages[0]["extraction_method"] == "ocr"
    assert pages[0]["extraction_status"] == "ok"
    assert make_chunks(pages)[0]["page_start"] == 1


def test_malformed_pdf_and_raw_labels():
    with pytest.raises(Exception):
        extract_pages(b"%PDF- malformed")
    title, date, metadata = document_fields(
        "Date: 5/26/2024 12:26 AM (-00 Local)\nTitle: Report\nLatitude: 21.3\nLatitude: -71.2\n"
    )
    assert (title, date) == ("Report", "2024-05-26")
    assert metadata["raw_latitude_values"] == ["21.3", "-71.2"]
    assert "longitude" not in metadata
