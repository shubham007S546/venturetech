"""
DocuTrust – Web Search Fallback Agent Node.
Uses Tavily or DuckDuckGo when document retrieval is insufficient.
"""
from typing import Dict, Any, List
from config import settings
import httpx
import logging

logger = logging.getLogger(__name__)


def _search_tavily(query: str) -> List[Dict[str, Any]]:
    """Search using Tavily API."""
    try:
        resp = httpx.post(
            "https://api.tavily.com/search",
            json={
                "api_key": settings.tavily_api_key,
                "query": query,
                "search_depth": "basic",
                "max_results": 3,
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        results = []
        for r in data.get("results", []):
            results.append({
                "chunk_id": f"web_{hash(r.get('url',''))}",
                "text": r.get("content", "")[:800],
                "page": 0,
                "doc_id": "web_search",
                "score": r.get("score", 0.5),
                "relevant": True,
                "relevance_score": r.get("score", 0.5),
                "metadata": {
                    "source": "web",
                    "url": r.get("url", ""),
                    "title": r.get("title", "Web Result"),
                },
            })
        return results
    except Exception as e:
        logger.warning("Tavily search failed: %s", e)
        return []


def _search_duckduckgo(query: str) -> List[Dict[str, Any]]:
    """Fallback DuckDuckGo instant answer."""
    try:
        resp = httpx.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": "1", "skip_disambig": "1"},
            timeout=8,
            follow_redirects=True,
        )
        data = resp.json()
        results = []
        abstract = data.get("AbstractText", "")
        if abstract:
            results.append({
                "chunk_id": f"ddg_{hash(query)}",
                "text": abstract[:800],
                "page": 0,
                "doc_id": "web_search",
                "score": 0.6,
                "relevant": True,
                "relevance_score": 0.6,
                "metadata": {
                    "source": "web",
                    "url": data.get("AbstractURL", "https://duckduckgo.com"),
                    "title": data.get("AbstractSource", "DuckDuckGo"),
                },
            })
        for topic in data.get("RelatedTopics", [])[:2]:
            if isinstance(topic, dict) and topic.get("Text"):
                results.append({
                    "chunk_id": f"ddg_{hash(topic.get('Text',''))}",
                    "text": topic["Text"][:600],
                    "page": 0,
                    "doc_id": "web_search",
                    "score": 0.5,
                    "relevant": True,
                    "relevance_score": 0.5,
                    "metadata": {
                        "source": "web",
                        "url": topic.get("FirstURL", ""),
                        "title": "DuckDuckGo Related",
                    },
                })
        return results
    except Exception as e:
        logger.warning("DuckDuckGo search failed: %s", e)
        return []


def web_search_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Perform web search and append results to relevant_documents."""
    query = state.get("query_rewritten") or state["query"]
    steps = state.get("steps", [])

    steps.append({
        "step": "🌐 Web Fallback Search",
        "status": "running",
        "detail": f"Searching web for: \"{query[:60]}\"",
    })

    web_results = []

    # Try Tavily first, then DuckDuckGo
    if settings.tavily_api_key and not settings.tavily_api_key.startswith("tvly-your"):
        web_results = _search_tavily(query)
        source = "Tavily"
    else:
        web_results = _search_duckduckgo(query)
        source = "DuckDuckGo"

    existing = state.get("relevant_documents", [])
    combined = existing + web_results

    steps[-1]["status"] = "done" if web_results else "warning"
    steps[-1]["detail"] = (
        f"Retrieved {len(web_results)} results from {source}"
        if web_results
        else "Web search returned no results"
    )

    return {
        **state,
        "relevant_documents": combined,
        "used_web_fallback": True,
        "steps": steps,
    }
