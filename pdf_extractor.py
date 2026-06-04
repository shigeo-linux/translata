import os

CHUNK_SIZE = 15_000  # characters per API call — sized for translation workload


def extract_text(filepath):
    """Extract all text from a PDF. Returns (text, page_count)."""
    try:
        from pypdf import PdfReader
    except ImportError:
        raise RuntimeError("pypdf not installed. Run: pip3 install --user pypdf")

    reader = PdfReader(filepath)
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text.strip())
    return '\n\n'.join(pages), len(reader.pages)


def split_chunks(text):
    """Split text into chunks at paragraph boundaries where possible."""
    if len(text) <= CHUNK_SIZE:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = start + CHUNK_SIZE
        if end >= len(text):
            chunks.append(text[start:])
            break
        # Try to split at a paragraph boundary
        split_at = text.rfind('\n\n', start, end)
        if split_at == -1 or split_at <= start:
            # Fall back to splitting at a sentence or word boundary
            split_at = text.rfind('. ', start, end)
            if split_at == -1 or split_at <= start:
                split_at = end
            else:
                split_at += 1  # include the period
        chunks.append(text[start:split_at].strip())
        start = split_at
        while start < len(text) and text[start] in (' ', '\n'):
            start += 1
    return [c for c in chunks if c]
