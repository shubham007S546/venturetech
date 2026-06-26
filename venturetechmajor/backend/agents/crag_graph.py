"""
DocuTrust – CRAG LangGraph Pipeline.
Implements Corrective RAG with conditional routing.

Graph:
  retrieve → grade → [decide] → generate        (if enough relevant docs)
                              → rewrite → retrieve → web_search → generate  (if low relevance)
"""
from typing import Dict, Any, TypedDict, List, Optional
from langgraph.graph import StateGraph, END
from agents.retriever import retriever_node
from agents.grader import grader_node
from agents.rewriter import rewriter_node
from agents.web_search import web_search_node
from agents.generator import generator_node
import logging

logger = logging.getLogger(__name__)


# ── State Schema ─────────────────────────────────────────────────────────────
class CRAGState(TypedDict):
    query: str
    original_query: str
    document_ids: Optional[List[str]]
    top_k: int
    documents: List[Dict[str, Any]]
    relevant_documents: List[Dict[str, Any]]
    web_search_needed: bool
    query_rewritten: Optional[str]
    answer: str
    citations: List[Dict[str, Any]]
    confidence: float
    used_web_fallback: bool
    steps: List[Dict[str, Any]]
    rewrite_attempted: bool


# ── Routing Functions ─────────────────────────────────────────────────────────
def decide_to_generate(state: CRAGState) -> str:
    """Route: if web_search_needed and not yet rewritten → rewrite, else → generate."""
    if state.get("web_search_needed") and not state.get("rewrite_attempted"):
        logger.info("Router: low relevance → rewrite query")
        return "rewrite"
    logger.info("Router: sufficient context → generate")
    return "generate"


def decide_after_rewrite(state: CRAGState) -> str:
    """After rewrite, always try re-retrieval then web search."""
    return "retrieve"


# ── Build Graph ───────────────────────────────────────────────────────────────
def _mark_rewrite_attempted(state: CRAGState) -> CRAGState:
    """Mark that rewrite has been attempted to prevent infinite loops."""
    return {**state, "rewrite_attempted": True}


def build_crag_graph() -> StateGraph:
    workflow = StateGraph(CRAGState)

    # Add nodes
    workflow.add_node("retrieve", retriever_node)
    workflow.add_node("grade", grader_node)
    workflow.add_node("rewrite", rewriter_node)
    workflow.add_node("mark_rewrite", _mark_rewrite_attempted)
    workflow.add_node("re_retrieve", retriever_node)   # second retrieval pass
    workflow.add_node("web_search", web_search_node)
    workflow.add_node("generate", generator_node)

    # Entry point
    workflow.set_entry_point("retrieve")

    # Edges
    workflow.add_edge("retrieve", "grade")
    workflow.add_conditional_edges(
        "grade",
        decide_to_generate,
        {
            "rewrite": "rewrite",
            "generate": "generate",
        },
    )
    workflow.add_edge("rewrite", "mark_rewrite")
    workflow.add_edge("mark_rewrite", "re_retrieve")
    workflow.add_edge("re_retrieve", "web_search")
    workflow.add_edge("web_search", "generate")
    workflow.add_edge("generate", END)

    return workflow.compile()


# Singleton compiled graph
_graph = None


def get_crag_graph():
    global _graph
    if _graph is None:
        _graph = build_crag_graph()
    return _graph


async def run_crag(
    query: str,
    document_ids: Optional[List[str]] = None,
    top_k: int = 5,
) -> Dict[str, Any]:
    """
    Run the CRAG pipeline for a query.

    Returns:
        {answer, citations, steps, query_rewritten, used_web_fallback, confidence}
    """
    graph = get_crag_graph()

    initial_state: CRAGState = {
        "query": query,
        "original_query": query,
        "document_ids": document_ids,
        "top_k": top_k,
        "documents": [],
        "relevant_documents": [],
        "web_search_needed": False,
        "query_rewritten": None,
        "answer": "",
        "citations": [],
        "confidence": 0.0,
        "used_web_fallback": False,
        "steps": [],
        "rewrite_attempted": False,
    }

    try:
        final_state = await graph.ainvoke(initial_state)
    except Exception as e:
        logger.error("CRAG graph error: %s", e)
        # Fallback: run sync
        final_state = graph.invoke(initial_state)

    return {
        "answer": final_state.get("answer", ""),
        "citations": final_state.get("citations", []),
        "steps": final_state.get("steps", []),
        "query_rewritten": final_state.get("query_rewritten"),
        "used_web_fallback": final_state.get("used_web_fallback", False),
        "confidence": final_state.get("confidence", 0.0),
    }
