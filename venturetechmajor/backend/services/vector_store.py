"""
DocuTrust – Vector Store Service.
In-memory + MongoDB hybrid store for chunk retrieval.
"""
from typing import List, Dict, Any, Optional
from services.embedder import embed_query, cosine_similarity
import logging

logger = logging.getLogger(__name__)

# In-memory store: list of {doc_id, chunk_id, text, page, embedding, metadata}
_store: List[Dict[str, Any]] = []


def add_chunks(doc_id: str, chunks: List[Dict[str, Any]]):
    """Add embedded chunks to the in-memory store."""
    for chunk in chunks:
        if chunk.get("embedding"):
            _store.append({
                "doc_id": doc_id,
                "chunk_id": chunk["chunk_id"],
                "text": chunk["text"],
                "page": chunk.get("page", 0),
                "embedding": chunk["embedding"],
                "metadata": chunk.get("metadata", {}),
            })
    logger.info("Added %d chunks for doc %s. Store size: %d", len(chunks), doc_id, len(_store))


def remove_chunks(doc_id: str):
    """Remove all chunks for a document."""
    global _store
    before = len(_store)
    _store = [c for c in _store if c["doc_id"] != doc_id]
    logger.info("Removed %d chunks for doc %s", before - len(_store), doc_id)


def retrieve(
    query: str,
    doc_ids: Optional[List[str]] = None,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    Retrieve top-k chunks by cosine similarity.

    Args:
        query: natural language question
        doc_ids: optional filter by document IDs (None = all docs)
        top_k: number of results

    Returns:
        List of chunk dicts with "score" field added
    """
    if not _store:
        return []

    q_emb = embed_query(query)

    pool = _store
    if doc_ids:
        pool = [c for c in _store if c["doc_id"] in doc_ids]

    if not pool:
        return []

    scored = []
    for chunk in pool:
        score = cosine_similarity(q_emb, chunk["embedding"])
        scored.append({**chunk, "score": score})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


def store_size() -> int:
    return len(_store)
