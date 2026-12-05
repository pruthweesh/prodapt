"""Pydantic v2 schemas for Knowledge Base document ingestion endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from ..models.knowledge_document import DocumentProcessingStatus, DocumentType
from ..models.knowledge_document_version import VersionProcessingStatus
from ..models.knowledge_ingestion_job import IngestionJobStatus


class IngestionJobSummary(BaseModel):
    id: UUID
    knowledge_base_id: UUID
    document_id: Optional[UUID] = None
    status: IngestionJobStatus
    current_stage: Optional[str] = None
    total_chunks: Optional[int] = None
    processed_chunks: Optional[int] = None
    failed_chunks: Optional[int] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error_message: Optional[str] = None
    processing_metadata: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentVersionRead(BaseModel):
    id: UUID
    document_id: Optional[UUID] = None
    version_number: int
    document_hash: Optional[str] = None
    extracted_text_hash: Optional[str] = None
    processing_status: VersionProcessingStatus
    change_summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentUploadResponse(BaseModel):
    document_id: UUID
    knowledge_base_id: UUID
    title: str
    original_filename: Optional[str] = None
    document_type: DocumentType
    document_hash: Optional[str] = None
    version_number: int
    processing_status: DocumentProcessingStatus
    processing_error: Optional[str] = None
    idempotent_duplicate: bool = False
    version: Optional[DocumentVersionRead] = None
    ingestion_job: IngestionJobSummary


class DocumentIngestionStatusResponse(BaseModel):
    document_id: UUID
    knowledge_base_id: UUID
    title: str
    original_filename: Optional[str] = None
    document_type: DocumentType
    document_hash: Optional[str] = None
    version_number: int
    processing_status: DocumentProcessingStatus
    processing_error: Optional[str] = None
    chunk_count: int
    latest_job: Optional[IngestionJobSummary] = None
    created_at: datetime
    updated_at: datetime


class DocumentVersionsListResponse(BaseModel):
    document_id: UUID
    knowledge_base_id: UUID
    current_version: int
    versions: List[DocumentVersionRead]
