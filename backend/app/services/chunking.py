import re


def chunk_pages(pages, title, size=180, overlap=30):
    """pages: [(page_number, text)]. Word chunks with overlap; keeps page number and a nearby heading."""
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    chunks, idx = [], 0
    for page, text in pages:
        text = re.sub(r"[ \t]+", " ", text or "").strip()
        if not text:
            continue
        heading = next((ln.strip() for ln in text.splitlines() if 3 < len(ln.strip()) < 80), title)
        words = text.split()
        for start in range(0, len(words), size - overlap):
            piece = words[start:start + size]
            chunks.append({"chunk_index": idx, "page": page, "section": heading, "content": " ".join(piece)})
            idx += 1
            if start + size >= len(words):
                break
    return chunks
