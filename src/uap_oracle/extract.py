"""Page text extraction. OCR runs only when native text is sparse."""

import csv
import io
import subprocess

import pymupdf

from .settings import EXTRACTION_VERSION


def ocr_page(page) -> tuple[str, dict]:
    png = page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")
    result = subprocess.run(["tesseract", "stdin", "stdout", "tsv"], input=png,
                            capture_output=True, timeout=90, check=True)
    # Tesseract writes literal OCR tokens, not CSV-escaped fields. A recognized
    # quote must not consume later rows or become reconstructed source text.
    rows = list(csv.DictReader(io.StringIO(result.stdout.decode("utf-8")),
                               delimiter="\t", quoting=csv.QUOTE_NONE))
    words = [r for r in rows if r.get("text", "").strip()]
    lines = {}
    for r in words:
        key = (r["page_num"], r["block_num"], r["par_num"], r["line_num"])
        lines.setdefault(key, []).append(r["text"])
    confidences = [float(r["conf"]) for r in words if float(r["conf"]) >= 0]
    return "\n".join(" ".join(w) for w in lines.values()), {
        "ocr_word_count": len(words),
        "ocr_mean_confidence": round(sum(confidences) / len(confidences), 1) if confidences else None,
    }


def extract_pages(data: bytes) -> list[dict]:
    doc = pymupdf.open(stream=data, filetype="pdf")
    try:
        if doc.page_count == 0:
            raise ValueError("PDF has no pages")
        result = []
        for number, page in enumerate(doc, 1):
            native = page.get_text(sort=True)
            words = len(native.split())
            method = "native_pdf"
            status = "ok"
            quality = {"native_word_count": words}
            text = native
            if words < 12:
                quality["native_text_before_ocr"] = native
                try:
                    text, ocr_quality = ocr_page(page)
                    quality.update(ocr_quality)
                    method = "ocr"
                    if not text.strip() or (ocr_quality["ocr_mean_confidence"] or 0) < 60:
                        status = "low_confidence"
                except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                    quality["ocr_error"] = str(exc)[:300]
                    status = "failed" if not native.strip() else "low_confidence"
            result.append({"page_number": number, "text": text, "extraction_method": method,
                           "extraction_version": EXTRACTION_VERSION, "extraction_status": status,
                           "quality_metadata": quality})
        return result
    finally:
        doc.close()
