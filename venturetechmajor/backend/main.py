"""
DocuTrust – FastAPI Application Entry Point.
Handles PDF upload, semantic query, document management.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import asyncio
import json
import uuid
import logging
from datetime import datetime
from typing import Optional, List
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse

from config import settings
from db.mongo import connect_db, close_db, documents_col, sessions_col
from models.document import (
    UploadResponse, QueryRequest, QueryResponse, DocumentListItem, AgentStep
)
from services.pdf_parser import parse_pdf
from services.embedder import embed_texts
from services.vector_store import add_chunks, remove_chunks, store_size
from agents.crag_graph import run_crag

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# In-memory document registry (fallback when MongoDB unavailable)
_doc_registry: dict = {}


# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    # Warm up embedding model
    try:
        from services.embedder import get_embed_model
        get_embed_model()
    except Exception as e:
        logger.warning("Embedding model warm-up failed: %s", e)
    yield
    await close_db()


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="DocuTrust API",
    description="Enterprise Advanced RAG Platform with Automated Self-Correction",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "vector_store_size": store_size(),
        "documents_in_memory": len(_doc_registry),
        "timestamp": datetime.utcnow().isoformat(),
    }


# ── Upload Document ───────────────────────────────────────────────────────────
@app.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """Upload and process a PDF document."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    file_bytes = await file.read()
    if len(file_bytes) > 50 * 1024 * 1024:  # 50MB limit
        raise HTTPException(status_code=413, detail="File too large (max 50MB).")

    # Parse PDF
    try:
        parsed = parse_pdf(file_bytes, file.filename)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # Generate embeddings for chunks
    texts = [c["text"] for c in parsed["chunks"]]
    try:
        embeddings = embed_texts(texts) if texts else []
        for i, chunk in enumerate(parsed["chunks"]):
            chunk["embedding"] = embeddings[i] if i < len(embeddings) else []
    except Exception as e:
        logger.warning("Embedding failed: %s — chunks stored without embeddings", e)

    # Create document record
    doc_id = str(uuid.uuid4())
    doc_record = {
        "_id": doc_id,
        "filename": file.filename,
        "file_size": len(file_bytes),
        "page_count": parsed["page_count"],
        "chunk_count": len(parsed["chunks"]),
        "chunks": parsed["chunks"],
        "created_at": datetime.utcnow(),
        "status": "ready",
    }

    # Store in MongoDB (if available)
    try:
        if documents_col is not None:
            await documents_col.insert_one(doc_record)
    except Exception as e:
        logger.warning("MongoDB insert failed: %s", e)

    # Always store in memory
    _doc_registry[doc_id] = doc_record

    # Add to vector store
    add_chunks(doc_id, parsed["chunks"])

    logger.info("Uploaded '%s': %d pages, %d chunks", file.filename, parsed["page_count"], len(parsed["chunks"]))

    return UploadResponse(
        document_id=doc_id,
        filename=file.filename,
        page_count=parsed["page_count"],
        chunk_count=len(parsed["chunks"]),
        message=f"Successfully processed {parsed['page_count']} pages and {len(parsed['chunks'])} text chunks.",
    )


# ── List Documents ────────────────────────────────────────────────────────────
@app.get("/documents", response_model=List[DocumentListItem])
async def list_documents():
    """Return all uploaded documents."""
    docs = []

    if documents_col is not None:
        try:
            cursor = documents_col.find({}, {"chunks": 0}).sort("created_at", -1)
            async for doc in cursor:
                docs.append(DocumentListItem(
                    id=str(doc["_id"]),
                    filename=doc["filename"],
                    file_size=doc.get("file_size", 0),
                    page_count=doc.get("page_count", 0),
                    chunk_count=doc.get("chunk_count", 0),
                    created_at=doc.get("created_at", datetime.utcnow()),
                    status=doc.get("status", "ready"),
                ))
            if docs:
                return docs
        except Exception as e:
            logger.warning("MongoDB list failed: %s", e)

    # Fallback: in-memory
    for doc_id, doc in _doc_registry.items():
        docs.append(DocumentListItem(
            id=doc_id,
            filename=doc["filename"],
            file_size=doc.get("file_size", 0),
            page_count=doc.get("page_count", 0),
            chunk_count=doc.get("chunk_count", 0),
            created_at=doc.get("created_at", datetime.utcnow()),
            status=doc.get("status", "ready"),
        ))
    return docs


# ── Delete Document ───────────────────────────────────────────────────────────
@app.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    """Remove a document from the system."""
    if doc_id not in _doc_registry and documents_col is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    remove_chunks(doc_id)
    _doc_registry.pop(doc_id, None)

    try:
        if documents_col is not None:
            await documents_col.delete_one({"_id": doc_id})
    except Exception as e:
        logger.warning("MongoDB delete failed: %s", e)

    return {"message": "Document deleted successfully.", "doc_id": doc_id}


# ── Query (SSE Streaming) ─────────────────────────────────────────────────────
@app.post("/query/stream")
async def query_stream(request: QueryRequest):
    """
    Run CRAG pipeline and stream agent step events via Server-Sent Events.
    """
    async def event_generator():
        try:
            # Send start event
            yield f"data: {json.dumps({'type': 'start', 'query': request.query})}\n\n"
            await asyncio.sleep(0.05)

            # Run CRAG pipeline
            result = await run_crag(
                query=request.query,
                document_ids=request.document_ids,
                top_k=request.top_k,
            )

            # Stream each step
            for step in result["steps"]:
                yield f"data: {json.dumps({'type': 'step', 'step': step})}\n\n"
                await asyncio.sleep(0.15)

            # Send final result
            payload = {
                "type": "result",
                "answer": result["answer"],
                "citations": result["citations"],
                "query_rewritten": result.get("query_rewritten"),
                "used_web_fallback": result.get("used_web_fallback", False),
                "confidence": result.get("confidence", 0.0),
            }
            yield f"data: {json.dumps(payload)}\n\n"

            # Log session to MongoDB
            try:
                if sessions_col is not None:
                    session = {
                        "query": request.query,
                        "document_ids": request.document_ids or [],
                        "steps": result["steps"],
                        "answer": result["answer"],
                        "citations": result["citations"],
                        "query_rewritten": result.get("query_rewritten"),
                        "used_web_fallback": result.get("used_web_fallback", False),
                        "confidence": result.get("confidence", 0.0),
                        "created_at": datetime.utcnow(),
                    }
                    await sessions_col.insert_one(session)
            except Exception as e:
                logger.warning("Session log failed: %s", e)

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as e:
            logger.error("Stream error: %s", e)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ── Query (Regular JSON) ──────────────────────────────────────────────────────
@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """Run CRAG pipeline and return full result as JSON."""
    result = await run_crag(
        query=request.query,
        document_ids=request.document_ids,
        top_k=request.top_k,
    )
    return QueryResponse(
        answer=result["answer"],
        citations=result["citations"],
        steps=[AgentStep(**s) for s in result["steps"]],
        query_rewritten=result.get("query_rewritten"),
        used_web_fallback=result.get("used_web_fallback", False),
        confidence=result.get("confidence", 0.0),
    )


# ── Sessions ──────────────────────────────────────────────────────────────────
@app.get("/sessions")
async def list_sessions(limit: int = Query(20, ge=1, le=100)):
    """Return recent query sessions."""
    if sessions_col is None:
        return []
    try:
        cursor = sessions_col.find({}, {"chunks": 0}).sort("created_at", -1).limit(limit)
        sessions = []
        async for s in cursor:
            s["_id"] = str(s["_id"])
            s["created_at"] = s.get("created_at", datetime.utcnow()).isoformat()
            sessions.append(s)
        return sessions
    except Exception as e:
        logger.warning("Sessions fetch failed: %s", e)
        return []


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.app_host, port=settings.app_port, reload=True)
