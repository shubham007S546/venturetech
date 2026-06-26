"""
DocuTrust – Pydantic models for Documents and Chunks.
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class ChunkModel(BaseModel):
    chunk_id: str
    text: str
    page: int
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = {}


class DocumentModel(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    filename: str
    file_size: int
    page_count: int
    chunks: List[ChunkModel] = []
    summary: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = "ready"  # processing | ready | error

    class Config:
        populate_by_name = True


class DocumentListItem(BaseModel):
    id: str
    filename: str
    file_size: int
    page_count: int
    chunk_count: int
    created_at: datetime
    status: str


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    page_count: int
    chunk_count: int
    message: str


class QueryRequest(BaseModel):
    query: str
    document_ids: Optional[List[str]] = None  # None = search all docs
    top_k: int = 5


class AgentStep(BaseModel):
    step: str
    status: str  # running | done | warning | error
    detail: Optional[str] = None


class QueryResponse(BaseModel):
    answer: str
    citations: List[Dict[str, Any]]
    steps: List[AgentStep]
    query_rewritten: Optional[str] = None
    used_web_fallback: bool = False
    confidence: float = 0.0
