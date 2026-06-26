"""
DocuTrust – Grader Agent Node.
Evaluates document relevance using an LLM-based cross-encoder approach.
"""
from typing import Dict, Any, List
from config import settings
import logging

logger = logging.getLogger(__name__)

RELEVANCE_THRESHOLD = 0.5  # below this → trigger rewrite/web fallback


def _grade_with_llm(query: str, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Use OpenAI to score relevance of each chunk."""
    if not settings.groq_api_key or settings.groq_api_key.startswith("sk-your"):
        # Demo mode: use embedding score as proxy
        for doc in documents:
            doc["relevance_score"] = doc.get("score", 0.5)
            doc["relevant"] = doc.get("score", 0.5) >= RELEVANCE_THRESHOLD
        return documents

    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.groq_api_key, base_url=settings.openai_base_url)

        graded = []
        for doc in documents:
            prompt = f"""You are a relevance grader for a document retrieval system.

Question: {query}

Retrieved Chunk:
{doc['text'][:600]}

Is this chunk relevant to the question? Answer with a JSON object:
{{"relevant": true/false, "score": 0.0-1.0, "reason": "brief explanation"}}

Only return the JSON, nothing else."""

            response = client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=100,
            )
            import json
            try:
                result = json.loads(response.choices[0].message.content.strip())
                doc["relevant"] = result.get("relevant", False)
                doc["relevance_score"] = result.get("score", 0.0)
                doc["relevance_reason"] = result.get("reason", "")
            except Exception:
                doc["relevant"] = doc.get("score", 0.0) >= RELEVANCE_THRESHOLD
                doc["relevance_score"] = doc.get("score", 0.0)
            graded.append(doc)
        return graded
    except Exception as e:
        logger.warning("Grader LLM failed: %s — falling back to embedding scores", e)
        for doc in documents:
            doc["relevance_score"] = doc.get("score", 0.5)
            doc["relevant"] = doc.get("score", 0.5) >= RELEVANCE_THRESHOLD
        return documents


def grader_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Grade each retrieved document for relevance.
    Sets 'web_search_needed' if too few relevant docs.
    """
    documents = state.get("documents", [])
    query = state["query"]
    steps = state.get("steps", [])

    steps.append({
        "step": "📊 Relevance Grading",
        "status": "running",
        "detail": f"Evaluating {len(documents)} chunks for relevance...",
    })

    graded_docs = _grade_with_llm(query, documents)
    relevant_docs = [d for d in graded_docs if d.get("relevant", False)]

    web_search_needed = len(relevant_docs) < 2

    steps[-1]["status"] = "done" if not web_search_needed else "warning"
    steps[-1]["detail"] = (
        f"✅ {len(relevant_docs)}/{len(graded_docs)} chunks are relevant"
        if not web_search_needed
        else f"⚠️ Only {len(relevant_docs)} relevant chunks — triggering query rewrite"
    )

    logger.info(
        "Grader: %d/%d relevant, web_search_needed=%s",
        len(relevant_docs), len(graded_docs), web_search_needed
    )

    return {
        **state,
        "documents": graded_docs,
        "relevant_documents": relevant_docs,
        "web_search_needed": web_search_needed,
        "steps": steps,
    }
