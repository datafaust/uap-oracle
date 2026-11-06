from .settings import CHUNKING_VERSION

MAX_CHARS = 2000


def make_chunks(pages: list[dict]) -> list[dict]:
    chunks = []
    current = []
    length = 0

    def flush():
        nonlocal current, length
        if current:
            chunks.append({"chunk_index": len(chunks), "text": "\n".join(x[1] for x in current),
                           "page_start": current[0][0], "page_end": current[-1][0],
                           "chunking_strategy": "page_aware", "chunking_version": CHUNKING_VERSION,
                           "metadata": {"page_numbers": [x[0] for x in current]}})
            current, length = [], 0

    for page in pages:
        text = page["text"]
        if not text.strip():
            continue
        # Long pages split at character boundaries; each span still cites its PDF page.
        for start in range(0, len(text), MAX_CHARS):
            part = text[start:start + MAX_CHARS]
            if current and length + len(part) + 1 > MAX_CHARS:
                flush()
            current.append((page["page_number"], part))
            length += len(part) + 1
    flush()
    return chunks
