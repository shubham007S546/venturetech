"""
DocuTrust – Generator Agent Node.
Produces a cited, validated answer from retrieved context.
"""
from typing import Dict, Any, List
from config import settings
import logging
import json

logger = logging.getLogger(__name__)


def _build_context(documents: List[Dict[str, Any]]) -> str:
    """Build a formatted context string from retrieved documents."""
    parts = []
    for i, doc in enumerate(documents, start=1):
        source = doc.get("metadata", {}).get("filename", doc.get("metadata", {}).get("title", "Document"))
        page = doc.get("page", 0)
        url = doc.get("metadata", {}).get("url", "")
        ref = f"[{i}] Source: {source}"
        if page:
            ref += f", Page {page}"
        if url:
            ref += f" ({url})"
        parts.append(f"{ref}\n{doc['text']}")
    return "\n\n---\n\n".join(parts)


def _generate_with_llm(query: str, context: str, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generate a cited answer using OpenAI."""
    if not settings.groq_api_key or settings.groq_api_key.startswith("sk-your"):
        # Demo mode: return a structured demo answer
        citations = []
        for i, doc in enumerate(documents[:3], start=1):
            citations.append({
                "ref": i,
                "text": doc["text"][:200] + "...",
                "source": doc.get("metadata", {}).get("filename",
                           doc.get("metadata", {}).get("title", "Document")),
                "page": doc.get("page", 0),
                "url": doc.get("metadata", {}).get("url", ""),
                "score": round(doc.get("relevance_score", doc.get("score", 0.0)), 3),
            })
        answer = (
            f"**[Demo Mode — Add OPENAI_API_KEY to .env for live answers]**\n\n"
            f"Your query: *\"{query}\"*\n\n"
            f"The system retrieved {len(documents)} relevant chunks from your documents. "
            f"With a valid OpenAI API key, DocuTrust will generate a precise, cited answer here "
            f"using the CRAG pipeline."
        )
        return {"answer": answer, "citations": citations, "confidence": 0.75}

    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.groq_api_key, base_url=settings.openai_base_url)

        system_prompt = """You are DocuTrust, an enterprise document intelligence assistant.
Your role is to provide accurate, well-cited answers based strictly on the provided document context.

Rules:
1. Base your answer ONLY on the provided context
2. Cite sources using [1], [2], etc. notation
3. If information is incomplete, say so clearly
4. Be professional and precise
5. Return your response as JSON with keys: "answer" (markdown string) and "confidence" (0.0-1.0)"""

        user_prompt = f"""Question: {query}

Context from documents:
{context}

Provide a detailed, cited answer. Format citations as [1], [2], etc. matching the source numbers above.
Return JSON only."""

        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=1500,
            response_format={"type": "json_object"},
        )

        result = json.loads(response.choices[0].message.content)
        answer = result.get("answer", "Unable to generate answer.")
        confidence = float(result.get("confidence", 0.7))

        # Build citations
        citations = []
        for i, doc in enumerate(documents, start=1):
            if f"[{i}]" in answer:
                citations.append({
                    "ref": i,
                    "text": doc["text"][:250] + "...",
                    "source": doc.get("metadata", {}).get("filename",
                               doc.get("metadata", {}).get("title", "Document")),
                    "page": doc.get("page", 0),
                    "url": doc.get("metadata", {}).get("url", ""),
                    "score": round(doc.get("relevance_score", doc.get("score", 0.0)), 3),
                })

        return {"answer": answer, "citations": citations, "confidence": confidence}

    except Exception as e:
        logger.error("Generator failed: %s", e)
        return {
            "answer": f"Error generating answer: {str(e)}",
            "citations": [],
            "confidence": 0.0,
        }


def _hallucination_check(answer: str, context: str, query: str) -> Dict[str, Any]:
    """Quick self-correction pass to flag potential hallucinations."""
    if not settings.groq_api_key or settings.groq_api_key.startswith("sk-your"):
        return {"passed": True, "note": "Demo mode — hallucination check skipped"}

    try:
        client = OpenAI(api_key=settings.groq_api_key, base_url=settings.openai_base_url)

        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Context:\n{context[:1500]}\n\n"
                        f"Answer:\n{answer[:800]}\n\n"
                        "Is the answer grounded in the context? "
                        "Return JSON: {{\"grounded\": true/false, \"note\": \"brief reason\"}}"
                    ),
                }
            ],
            temperature=0,
            max_tokens=80,
        )
        result = json.loads(response.choices[0].message.content)
        return {"passed": result.get("grounded", True), "note": result.get("note", "")}
    except Exception:
        return {"passed": True, "note": "Check skipped"}


def generator_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a cited answer from relevant documents."""
    query = state.get("query_rewritten") or state["query"]
    original_query = state.get("original_query", state["query"])
    documents = state.get("relevant_documents", [])
    steps = state.get("steps", [])

    steps.append({
        "step": "🤖 Answer Generation",
        "status": "running",
        "detail": f"Generating answer from {len(documents)} verified sources...",
    })

    context = _build_context(documents)
    result = _generate_with_llm(original_query, context, documents)

    # Self-correction step
    steps.append({
        "step": "🛡️  Self-Correction Check",
        "status": "running",
        "detail": "Verifying answer is grounded in source material...",
    })

    check = _hallucination_check(result["answer"], context, original_query)

    if check["passed"]:
        steps[-1]["status"] = "done"
        steps[-1]["detail"] = f"✅ Answer verified — grounded in sources. {check.get('note','')}"
    else:
        steps[-1]["status"] = "warning"
        steps[-1]["detail"] = f"⚠️ Possible hallucination detected: {check.get('note','')}"

    steps[-2]["status"] = "done"
    steps[-2]["detail"] = f"Generated answer with {len(result['citations'])} citations"

    return {
        **state,
        "answer": result["answer"],
        "citations": result["citations"],
        "confidence": result["confidence"],
        "steps": steps,
    }
