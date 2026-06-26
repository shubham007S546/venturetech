"""
DocuTrust – Retriever Agent Node.
Performs semantic retrieval from the vector store.
"""
from typing import Dict, Any
from services.vector_store import retrieve
import logging

logger = logging.getLogger(__name__)


def retriever_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Retrieve top-k relevant chunks for the query.
    Updates state with 'documents' key.
    """
    query = state["query"]
    doc_ids = state.get("document_ids")
    top_k = state.get("top_k", 5)

    steps = state.get("steps", [])
    steps.append({
        "step": "🔍 Semantic Retrieval",
        "status": "running",
        "detail": f"Searching vector store for: \"{query[:80]}...\""
                  if len(query) > 80 else f"Searching vector store for: \"{query}\"",
    })

    documents = retrieve(query=query, doc_ids=doc_ids, top_k=top_k)

    steps[-1]["status"] = "done"
    steps[-1]["detail"] = f"Retrieved {len(documents)} candidate chunks"

    logger.info("Retriever: found %d docs for query '%s'", len(documents), query[:60])

    return {**state, "documents": documents, "steps": steps}
