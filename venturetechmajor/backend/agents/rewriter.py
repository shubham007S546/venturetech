"""
DocuTrust – Query Rewriter Agent Node.
Rewrites ambiguous or low-quality queries for better retrieval.
"""
from typing import Dict, Any
from config import settings
import logging

logger = logging.getLogger(__name__)


def _rewrite_with_llm(query: str) -> str:
    """Use OpenAI to rewrite the query for better retrieval."""
    if not settings.groq_api_key or settings.groq_api_key.startswith("sk-your"):
        # Demo mode: simple keyword extraction
        stopwords = {"the", "a", "an", "is", "are", "was", "were", "what", "how", "why", "when", "who", "which"}
        words = [w for w in query.lower().split() if w not in stopwords]
        return " ".join(words[:8])

    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.groq_api_key, base_url=settings.openai_base_url)

        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a query optimization expert for document retrieval systems. "
                        "Rewrite the given query to be more specific, using alternative terminology "
                        "and keywords that are likely to appear in corporate documents. "
                        "Return only the rewritten query, nothing else."
                    ),
                },
                {"role": "user", "content": f"Original query: {query}\n\nRewritten query:"},
            ],
            temperature=0.3,
            max_tokens=100,
        )
        rewritten = response.choices[0].message.content.strip()
        logger.info("Query rewritten: '%s' → '%s'", query, rewritten)
        return rewritten
    except Exception as e:
        logger.warning("Query rewriter failed: %s", e)
        return query


def rewriter_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Rewrite the original query to improve retrieval quality."""
    query = state["query"]
    steps = state.get("steps", [])

    steps.append({
        "step": "✏️  Query Rewriter",
        "status": "running",
        "detail": f"Optimizing query: \"{query[:60]}\"",
    })

    rewritten = _rewrite_with_llm(query)

    steps[-1]["status"] = "done"
    steps[-1]["detail"] = f"Rewritten to: \"{rewritten[:80]}\""

    return {
        **state,
        "query_rewritten": rewritten,
        "query": rewritten,   # update active query for next retrieval
        "steps": steps,
    }
