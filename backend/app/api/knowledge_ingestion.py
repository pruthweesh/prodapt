"""Knowledge Base document ingestion API endpoints."""

from __future__ import annotations

import re
from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..config.config import settings
from ..database import get_db
from ..models.knowledge_base import KnowledgeBase, KnowledgeBaseType
from ..models.knowledge_document import DocumentCategory, KnowledgeDocument
from ..models.knowledge_ingestion_job import KnowledgeIngestionJob
from ..models.user import User
from ..schemas.knowledge_ingestion import (
    DocumentIngestionStatusResponse,
    DocumentUploadResponse,
    DocumentVersionRead,
    DocumentVersionsListResponse,
    IngestionJobSummary,
)
from ..services import knowledge_ingestion_service
from ..services.auth_service import ensure_resource_owner, get_current_user
from ..services.document_storage_service import PayloadTooLargeError, StorageValidationError
from ..services.knowledge_ingestion_service import (
    DocumentNotFoundError,
    IngestionConflictError,
    IngestionJobNotFoundError,
    KnowledgeBaseNotFoundError,
)

router = APIRouter(tags=["knowledge-ingestion"])


class KnowledgeBaseCreateRequest(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=200)
    knowledge_type: KnowledgeBaseType = KnowledgeBaseType.KB_A
    description: Optional[str] = Field(default=None, max_length=1000)


class KnowledgeBaseRead(BaseModel):
    id: UUID
    name: str
    display_name: str
    description: Optional[str] = None
    knowledge_type: KnowledgeBaseType
    is_active: bool
    document_count: int = 0

    model_config = ConfigDict(from_attributes=True)


@router.get("/bases", response_model=List[KnowledgeBaseRead])
def list_knowledge_bases(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List knowledge bases accessible to the authenticated user (shared + private)."""
    rows = (
        db.query(KnowledgeBase)
        .filter(
            or_(KnowledgeBase.owner_id.is_(None), KnowledgeBase.owner_id == current_user.id),
            KnowledgeBase.is_active.is_(True),
        )
        .order_by(KnowledgeBase.created_at.desc())
        .all()
    )
    results = []
    for kb in rows:
        doc_count = (
            db.query(KnowledgeDocument)
            .filter(KnowledgeDocument.knowledge_base_id == kb.id)
            .count()
        )
        results.append(
            KnowledgeBaseRead(
                id=kb.id,
                name=kb.name,
                display_name=kb.display_name,
                description=kb.description,
                knowledge_type=kb.knowledge_type,
                is_active=kb.is_active,
                document_count=doc_count,
            )
        )
    return results


@router.post("/bases", response_model=KnowledgeBaseRead, status_code=status.HTTP_201_CREATED)
def create_knowledge_base(
    payload: KnowledgeBaseCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slug_base = re.sub(r"[^a-z0-9]+", "-", payload.display_name.strip().lower()).strip("-")[:80] or "kb"
    unique_name = f"{slug_base}-{str(current_user.id)[:8]}"
    idx = 1
    while db.query(KnowledgeBase).filter(KnowledgeBase.name == unique_name).first() is not None:
        idx += 1
        unique_name = f"{slug_base}-{str(current_user.id)[:8]}-{idx}"

    kb = KnowledgeBase(
        name=unique_name,
        owner_id=current_user.id,
        display_name=payload.display_name.strip(),
        description=payload.description.strip() if payload.description else None,
        knowledge_type=payload.knowledge_type,
        is_active=True,
    )
    db.add(kb)
    db.commit()
    db.refresh(kb)
    return KnowledgeBaseRead(
        id=kb.id,
        name=kb.name,
        display_name=kb.display_name,
        description=kb.description,
        knowledge_type=kb.knowledge_type,
        is_active=kb.is_active,
        document_count=0,
    )


@router.get("/bases/{knowledge_base_id}/documents")
def list_kb_documents(
    knowledge_base_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == knowledge_base_id).first()
    if kb is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found.")
    ensure_resource_owner(kb.owner_id, current_user, resource_label="Knowledge base", allow_shared_null=True)
    docs = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.knowledge_base_id == kb.id)
        .order_by(KnowledgeDocument.created_at.desc())
        .all()
    )
    return {
        "knowledge_base_id": str(kb.id),
        "documents": [
            {
                "id": str(d.id),
                "title": d.title,
                "original_filename": d.original_filename,
                "document_type": d.document_type.value if hasattr(d.document_type, "value") else d.document_type,
                "category": d.category.value if hasattr(d.category, "value") else d.category,
                "state": d.state,
                "version_number": d.version_number,
                "processing_status": d.processing_status.value if hasattr(d.processing_status, "value") else d.processing_status,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in docs
        ],
    }


@router.post(
    "/bases/{knowledge_base_id}/documents/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_knowledge_document(
    knowledge_base_id: UUID,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    document_id: Optional[UUID] = Form(default=None),
    category: Optional[DocumentCategory] = Form(default=None),
    source_name: Optional[str] = Form(default=None),
    source_url: Optional[str] = Form(default=None),
    publisher: Optional[str] = Form(default=None),
    publication_date: Optional[str] = Form(default=None),
    description: Optional[str] = Form(default=None),
    country: Optional[str] = Form(default=None),
    state: Optional[str] = Form(default=None),
    language: Optional[str] = Form(default=None),
    change_summary: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload and ingest a PDF, DOCX, or TXT document into a knowledge base."""
    kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == knowledge_base_id).first()
    if kb is not None:
        ensure_resource_owner(kb.owner_id, current_user, resource_label="Knowledge base", allow_shared_null=True)
    parsed_pub_date: Optional[date] = None
    if publication_date and publication_date.strip():
        try:
            parsed_pub_date = date.fromisoformat(publication_date.strip())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="publication_date must be an ISO date (YYYY-MM-DD).",
            ) from exc
    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
        )
    try:
        outcome = knowledge_ingestion_service.ingest_uploaded_document(
            db=db,
            knowledge_base_id=knowledge_base_id,
            filename=file.filename,
            content=content,
            content_type=file.content_type,
            title=title,
            document_id=document_id,
            category=category,
            source_name=source_name,
            source_url=source_url,
            publisher=publisher,
            publication_date=parsed_pub_date,
            description=description,
            country=country,
            state=state,
            language=language,
            change_summary=change_summary,
        )
    except KnowledgeBaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PayloadTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except StorageValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return DocumentUploadResponse(
        document_id=outcome.document.id,
        knowledge_base_id=outcome.document.knowledge_base_id,
        title=outcome.document.title,
        original_filename=outcome.document.original_filename,
        document_type=outcome.document.document_type,
        document_hash=outcome.document.document_hash,
        version_number=outcome.document.version_number,
        processing_status=outcome.document.processing_status,
        processing_error=outcome.document.processing_error,
        idempotent_duplicate=outcome.idempotent_duplicate,
        version=DocumentVersionRead.model_validate(outcome.version) if outcome.version else None,
        ingestion_job=IngestionJobSummary.model_validate(outcome.job),
    )


@router.get(
    "/documents/{document_id}/status",
    response_model=DocumentIngestionStatusResponse,
)
def get_document_status(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve a document's current ingestion status and latest job metadata."""
    try:
        doc, latest_job, chunk_count = knowledge_ingestion_service.get_document_ingestion_status(
            db=db,
            document_id=document_id,
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == doc.knowledge_base_id).first()
    if kb is not None:
        ensure_resource_owner(kb.owner_id, current_user, resource_label="Knowledge document", allow_shared_null=True)

    return DocumentIngestionStatusResponse(
        document_id=doc.id,
        knowledge_base_id=doc.knowledge_base_id,
        title=doc.title,
        original_filename=doc.original_filename,
        document_type=doc.document_type,
        document_hash=doc.document_hash,
        version_number=doc.version_number,
        processing_status=doc.processing_status,
        processing_error=doc.processing_error,
        chunk_count=chunk_count,
        latest_job=IngestionJobSummary.model_validate(latest_job) if latest_job else None,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.get(
    "/documents/{document_id}/versions",
    response_model=DocumentVersionsListResponse,
)
def get_document_versions(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve preserved version metadata for a knowledge document."""
    try:
        doc, versions = knowledge_ingestion_service.list_document_versions(
            db=db,
            document_id=document_id,
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == doc.knowledge_base_id).first()
    if kb is not None:
        ensure_resource_owner(kb.owner_id, current_user, resource_label="Knowledge document", allow_shared_null=True)

    return DocumentVersionsListResponse(
        document_id=doc.id,
        knowledge_base_id=doc.knowledge_base_id,
        current_version=doc.version_number,
        versions=[DocumentVersionRead.model_validate(v) for v in versions],
    )


@router.post(
    "/ingestion-jobs/{job_id}/retry",
    response_model=DocumentUploadResponse,
)
def retry_failed_ingestion_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Safely retry a failed knowledge ingestion job."""
    inj_job = db.query(KnowledgeIngestionJob).filter(KnowledgeIngestionJob.id == job_id).first()
    if inj_job is not None:
        kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == inj_job.knowledge_base_id).first()
        if kb is not None:
            ensure_resource_owner(kb.owner_id, current_user, resource_label="Ingestion job", allow_shared_null=True)
    try:
        outcome = knowledge_ingestion_service.retry_ingestion_job(db=db, job_id=job_id)
    except IngestionJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except IngestionConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return DocumentUploadResponse(
        document_id=outcome.document.id,
        knowledge_base_id=outcome.document.knowledge_base_id,
        title=outcome.document.title,
        original_filename=outcome.document.original_filename,
        document_type=outcome.document.document_type,
        document_hash=outcome.document.document_hash,
        version_number=outcome.document.version_number,
        processing_status=outcome.document.processing_status,
        processing_error=outcome.document.processing_error,
        idempotent_duplicate=outcome.idempotent_duplicate,
        version=DocumentVersionRead.model_validate(outcome.version) if outcome.version else None,
        ingestion_job=IngestionJobSummary.model_validate(outcome.job),
    )
