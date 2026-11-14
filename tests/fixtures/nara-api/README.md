`records.json` is a **synthetic, reduced** example using NARA's documented
`body.hits.hits[]._source.record` structure and digital-object field names:
https://www.archives.gov/research/catalog/help/api-getting-started

Identifiers target the planned first test; title, filename, URL and text are
invented. No live acquisition is represented. `ocr-synthetic.json` uses a
project-owned discriminator and schema, **not a verified NARA OCR schema**.
Community/local fixture variants in tests use this same explicit contract.

`ocr-real-schema.json` preserves the inspected structure and identifiers from
our saved authentic extracted-text response (2026-11-14, HTTP 200, original
SHA-256 `2084704c5382865ab3e40ac8fef0c5414750279079fd431118a3103101075c9c`).
The text has been replaced with short synthetic content; this fixture is not a
byte-identical acquisition or evidence of actual transcription accuracy.
Tests generate matching fixture-mode acquisition sidecars in temporary storage.
