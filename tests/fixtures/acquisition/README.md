# Acquisition fixture

`tiny.jp2` is a 16 × 12 solid RGB (51, 102, 153) image independently generated
with JPEG 2000 encoding for offline validation tests. It contains no NARA data.
Tests decode these original fixture bytes with existing PyMuPDF; no Pillow
runtime/test dependency or image conversion step is required.
