# Quoted Tesseract TSV regression data

`bluebook-28929106-page-003.tsv` is the unchanged derived TSV capture from the
five-case pilot: case NAID 28929106, PDF page 3. It is OCR output, not an original
NARA asset or a corrected transcription. The pre-fix page was classified `ok`
(mean confidence 60.4, 122 parsed words) despite embedded TSV rows in its text.
The same bytes contain 240 nonempty word records (mean confidence 48.8) when
quotes are treated as literal OCR characters.

`quote-leak-minimal.tsv` retains the header and five unchanged rows from that
capture: four word tokens and one intervening line record. A standalone ASCII
quote causes default CSV parsing to swallow the following row. The old result
is still `ok` (69.4); correct parsing retains four words (66.8) and the quote.
The deliberately incomplete page excerpt is a parser fixture, not a source page.

Both fixtures exercise reconstruction without running Tesseract, depending on
local source scans, or changing engine execution/configuration. The full page
also verifies the previously misleading `ok` status against identical OCR bytes.
