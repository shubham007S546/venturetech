"""
DocuTrust – PDF Parser Service using PyMuPDF.
Extracts text chunks with page-level metadata.
"""
import fitz  # PyMuPDF
import uuid
import re
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)

CHUNK_SIZE = 500       # words per chunk
CHUNK_OVERLAP = 50     # word overlap between chunks


def _clean_text(text: str) -> str:
    """Remove excessive whitespace and normalize text."""
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _split_into_chunks(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Split text into overlapping word-based chunks."""
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        if end == len(words):
            break
        start += chunk_size - overlap
    return chunks


def parse_pdf(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """
    Parse a PDF from bytes.

    Returns:
        {
            "filename": str,
            "page_count": int,
            "file_size": int,
            "chunks": [{"chunk_id": str, "text": str, "page": int, "metadata": {}}],
            "full_text": str,
        }
    """
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as e:
        raise ValueError(f"Failed to open PDF '{filename}': {e}")

    page_texts = []
    for page_num, page in enumerate(doc, start=1):
        raw = page.get_text("text")
        cleaned = _clean_text(raw)
        if cleaned:
            page_texts.append((page_num, cleaned))

    full_text = " ".join(t for _, t in page_texts)
    chunks = []

    for page_num, page_text in page_texts:
        page_chunks = _split_into_chunks(page_text)
        for chunk_text in page_chunks:
            chunks.append({
                "chunk_id": str(uuid.uuid4()),
                "text": chunk_text,
                "page": page_num,
                "metadata": {
                    "filename": filename,
                    "page": page_num,
                    "word_count": len(chunk_text.split()),
                },
            })

    logger.info("Parsed '%s': %d pages, %d chunks", filename, doc.page_count, len(chunks))

    return {
        "filename": filename,
        "page_count": doc.page_count,
        "file_size": len(file_bytes),
        "chunks": chunks,
        "full_text": full_text,
    }
