"""
DocuTrust – Pydantic models for Sessions (interaction trace logs).
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class SessionLog(BaseModel):
    step: str
    status: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class SessionModel(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    query: str
    document_ids: List[str] = []
    steps: List[SessionLog] = []
    answer: Optional[str] = None
    citations: List[Dict[str, Any]] = []
    query_rewritten: Optional[str] = None
    used_web_fallback: bool = False
    confidence: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
