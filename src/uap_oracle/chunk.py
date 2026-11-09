from collections.abc import Callable

from .settings import CHUNKING_VERSION
from .token_budget import budget_identity, fits, split_spans

MAX_CHARS = 2000


def make_chunks(pages: list[dict], *,
                select_span: Callable[[str], tuple[int, int, str]] | None = None) -> list[dict]:
    chunks = []
    current = []

    def flush():
        nonlocal current
        if current:
            chunks.append({"chunk_index": len(chunks), "text": "\n".join(x[1] for x in current),
                           "page_start": current[0][0], "page_end": current[-1][0],
                           "chunking_strategy": "narrative_page_aware" if select_span else "page_aware",
                           "chunking_version": CHUNKING_VERSION,
                           "metadata": {"token_budget": budget_identity(),
                                        "page_numbers": [x[0] for x in current],
                                        "page_spans": [dict(page_number=x[0], char_start=x[2],
                                                            char_end=x[3], selection=x[4])
                                                       for x in current]}})
            current = []

    for page in pages:
        text = page["text"]
        begin, end, selection = (select_span(text) if select_span else
                                 (0, len(text), "full_page"))
        text = text[begin:end]
        if not text.strip():
            continue
        for start, stop in split_spans(text, MAX_CHARS):
            part = text[start:stop]
            combined = "\n".join([x[1] for x in current] + [part])
            if current and (len(combined) > MAX_CHARS or not fits(combined)):
                flush()
            current.append((page["page_number"], part, begin + start,
                            begin + stop, selection))
    flush()
    return chunks
