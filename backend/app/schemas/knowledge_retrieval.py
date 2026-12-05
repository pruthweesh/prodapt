"""Pydantic v2 schemas for knowledge retrieval, grounded answers, and citations."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..models.knowledge_base import KnowledgeBaseType
from ..models.knowledge_citation import CitationSourceType
from ..models.knowledge_document import DocumentCategory
from ..services.evidence_assessment_service import EvidenceConfidence


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    knowledge_base_id: Optional[UUID] = None
    knowledge_types: Optional[List[KnowledgeBaseType]] = None
    document_id: Optional[UUID] = None
    document_version_id: Optional[UUID] = None
    limit: int = Field(default=10, ge=1, le=50)
    min_score: float = Field(default=0.05, ge=0.0, le=1.0)
    category: Optional[DocumentCategory] = None
    state: Optional[str] = Field(default=None, max_length=64)
    country: Optional[str] = Field(default=None, max_length=64)
    language: Optional[str] = Field(default=None, max_length=32)

    @field_validator("query")
    @classmethod
    def validate_non_empty_query(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Search query must not be empty or whitespace-only.")
        return stripped


class KnowledgeAnswerRequest(KnowledgeSearchRequest):
    generate_answer: bool = True
    require_citations: bool = True


class RetrievedChunkRead(BaseModel):
    chunk_id: UUID
    knowledge_base_id: UUID
    knowledge_base_name: str
    knowledge_type: KnowledgeBaseType
    document_id: UUID
    document_version_id: Optional[UUID] = None
    version_number: Optional[int] = None
    document_title: str
    original_filename: Optional[str] = None
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    publisher: Optional[str] = None
    publication_date: Optional[date] = None
    category: Optional[DocumentCategory] = None
    state: Optional[str] = None
    country: Optional[str] = None
    chunk_index: int
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    content: str
    lexical_score: float
    semantic_score: Optional[float] = None
    final_score: float
    retrieval_method: str


class KnowledgeSearchResponse(BaseModel):
    query: str
    retrieval_mode: str
    semantic_available: bool
    total_candidates_evaluated: int
    results: List[RetrievedChunkRead]
    notes: List[str] = Field(default_factory=list)


class CitationRead(BaseModel):
    id: UUID
    document_id: Optional[UUID] = None
    document_version_id: Optional[UUID] = None
    chunk_id: Optional[UUID] = None
    citation_key: str
    source_title: Optional[str] = None
    source_url: Optional[str] = None
    publisher: Optional[str] = None
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    publication_date: Optional[date] = None
    last_verified_at: Optional[datetime] = None
    source_type: CitationSourceType
    citation_metadata: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvidenceAssessmentRead(BaseModel):
    confidence: EvidenceConfidence
    heuristic_score: float
    independent_source_count: int
    total_chunks: int
    stale_source_count: int
    missing_date_count: int
    contradiction_detected: bool
    evidence_domains: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    summary: str


class KnowledgeAnswerResponse(BaseModel):
    query: str
    answer: Optional[str] = None
    generation_status: str
    key_findings: List[str] = Field(default_factory=list)
    supporting_evidence: List[RetrievedChunkRead] = Field(default_factory=list)
    citations: List[CitationRead] = Field(default_factory=list)
    evidence_confidence: EvidenceConfidence
    evidence_assessment: EvidenceAssessmentRead
    retrieval_method: str
    limitations: List[str] = Field(default_factory=list)
    injection_signals_detected: int = 0
