from __future__ import annotations

from typing import List

from app.schemas import DocumentChunk


def chunk_document(url: str, text: str, max_chars: int) -> List[DocumentChunk]:
    clean_text = text.strip()
    if not clean_text:
        return []

    paragraphs = [paragraph.strip() for paragraph in clean_text.split("\n\n") if paragraph.strip()]
    chunks: List[DocumentChunk] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current:
            chunks.append(DocumentChunk(source_url=url, index=len(chunks), text=current.strip()))
            current = ""

    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            flush()
            for start in range(0, len(paragraph), max_chars):
                chunks.append(DocumentChunk(source_url=url, index=len(chunks), text=paragraph[start : start + max_chars]))
            continue

        candidate = paragraph if not current else current + "\n\n" + paragraph
        if len(candidate) <= max_chars:
            current = candidate
        else:
            flush()
            current = paragraph

    flush()
    return chunks
