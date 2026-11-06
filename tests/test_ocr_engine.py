import subprocess

import pymupdf
import pytest

from uap_oracle.extract import extract_pages


def tesseract_works():
    try:
        return subprocess.run(["tesseract", "--version"], capture_output=True, timeout=5).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


@pytest.mark.skipif(not tesseract_works(), reason="Tesseract is unavailable on this host")
def test_scanned_page_uses_real_ocr():
    source = pymupdf.open()
    page = source.new_page(width=612, height=792)
    page.insert_text((50, 100), "AIRCRAFT REPORTED BRIGHT LIGHTS NEAR AIRPORT", fontsize=18)
    image = page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")
    source.close()
    scanned = pymupdf.open()
    page = scanned.new_page(width=612, height=792)
    page.insert_image(page.rect, stream=image)
    data = scanned.tobytes()
    scanned.close()
    result = extract_pages(data)[0]
    assert result["extraction_method"] == "ocr"
    assert result["extraction_status"] == "ok"
    assert "AIRCRAFT REPORTED" in result["text"].upper()
    assert result["quality_metadata"]["ocr_mean_confidence"] >= 60
