import zipfile

import pymupdf
import pytest

from uap_oracle.chunk import make_chunks
from uap_oracle.extract import extract_pages
from uap_oracle.source import document_fields, faa_narrative_span, inventory, safe_member

pytestmark = pytest.mark.usefixtures("offline_tokenizers")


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


@pytest.mark.parametrize("header,heading,footer", [
    ("SKYWATCH INCIDENT REPORT", "REMARKS", "\nSKYWATCH INCIDENT REPORT | PAGE 1 of 1"),
    ("Washington Operations Center", "DESCRIPTION", ""),
])
def test_narrative_chunks_preserve_verbatim_offsets(header, heading, footer):
    narrative = "The UFO is apparently tracking the aircraft.\nTwo Latitude labels remain unchanged."
    text = f"{header}\nDate: 2007\n\n{heading}\n\n{narrative}\n{footer}"
    pages = [{"page_number": 1, "text": text}]
    chunk = make_chunks(pages, select_span=faa_narrative_span)[0]
    assert chunk["text"] == narrative
    span = chunk["metadata"]["page_spans"][0]
    assert text[span["char_start"]:span["char_end"]] == narrative
    assert span["selection"] == "narrative"
    assert pages[0]["text"] == text


@pytest.mark.parametrize("text,selection", [
    ("Other document\nDESCRIPTION\nImportant content", "full_page_unknown_layout"),
    ("SKYWATCH INCIDENT REPORT\nNo section", "full_page_missing_narrative"),
    ("SKYWATCH INCIDENT REPORT\nREMARKS\n\nSKYWATCH INCIDENT REPORT | PAGE 1", "full_page_empty_narrative"),
])
def test_unrecognized_or_empty_narrative_preserves_page(text, selection):
    chunk = make_chunks([{"page_number": 2, "text": text}], select_span=faa_narrative_span)[0]
    assert chunk["text"] == text
    assert chunk["metadata"]["page_spans"][0]["selection"] == selection
    assert chunk["page_start"] == chunk["page_end"] == 2


def test_long_narrative_and_continuation_page_offsets():
    pages = [{"page_number": 1, "text": "Washington Operations Center\nDESCRIPTION\n" + "word " * 600},
             {"page_number": 2, "text": "Continuation without a heading retains all its text."}]
    chunks = make_chunks(pages, select_span=faa_narrative_span)
    assert len(chunks) >= 2
    for chunk in chunks:
        spans = chunk["metadata"]["page_spans"]
        assert chunk["text"] == "\n".join(pages[s["page_number"] - 1]["text"][s["char_start"]:s["char_end"]]
                                            for s in spans)
    assert chunks[-1]["metadata"]["page_spans"][-1]["selection"] == "full_page_unknown_layout"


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
