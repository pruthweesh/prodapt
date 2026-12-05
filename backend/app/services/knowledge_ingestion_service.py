"""End-to-end knowledge document ingestion, versioning, and job lifecycle service."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, update
from sqlalchemy.orm import Session

from ..config.config import settings
from ..models.base import utcnow
from ..models.embedding_record import EmbeddingRecord, EmbeddingStatus
from ..models.knowledge_base import KnowledgeBase
from ..models.knowledge_chunk import ChunkEmbeddingStatus, ChunkType, KnowledgeChunk
from ..models.knowledge_document import (
    DocumentCategory,
    DocumentProcessingStatus,
    DocumentType,
    KnowledgeDocument,
    SourceType,
)
from ..models.knowledge_document_version import (
    KnowledgeDocumentVersion,
    VersionProcessingStatus,
)
from ..models.knowledge_ingestion_job import IngestionJobStatus, KnowledgeIngestionJob
from .chunking_service import TextChunk, chunk_text
from .document_storage_service import (
    StoredDocument,
    delete_stored_file,
    get_storage_root,
    resolve_stored_file_path,
    validate_and_store_upload,
)
from .embedding_service import get_embedding_provider
from .text_extraction_service import ExtractionError, extract_text_from_bytes

logger = logging.getLogger(__name__)


class IngestionServiceError(RuntimeError):
    """Base domain exception for knowledge ingestion operations."""


class KnowledgeBaseNotFoundError(IngestionServiceError):
    """Raised when the target KnowledgeBase does not exist or is inactive."""


class DocumentNotFoundError(IngestionServiceError):
    """Raised when a requested KnowledgeDocument does not exist."""


class IngestionJobNotFoundError(IngestionServiceError):
    """Raised when a requested KnowledgeIngestionJob does not exist."""


class IngestionConflictError(IngestionServiceError):
    """Raised when a job or document state conflicts with the requested operation."""


@dataclass(frozen=True)
class IngestionOutcome:
    """Result returned by document ingestion or retry operations."""

    document: KnowledgeDocument
    version: Optional[KnowledgeDocumentVersion]
    job: KnowledgeIngestionJob
    idempotent_duplicate: bool = False


def _sanitize_error_message(exc: Exception, storage_root: Optional[Path] = None) -> str:
    """Produce a safe, concise error message without secrets or internal paths."""
    msg = str(exc).strip() or type(exc).__name__
    for secret in (settings.GEMINI_API_KEY, settings.GROQ_API_KEY):
        if secret is not None:
            raw = secret.get_secret_value()
            if raw:
                msg = msg.replace(raw, "[REDACTED]")
    if storage_root is not None:
        msg = msg.replace(str(storage_root), "[STORAGE]")
    return msg[:1000]


def _build_chunks_for_document(
    *,
    pages: List[tuple[int, str]],
    chunk_size: int,
    chunk_overlap: int,
    original_filename: Optional[str],
    source_name: Optional[str],
) -> List[TextChunk]:
    """Chunk extracted pages sequentially while preserving page numbers."""
    all_chunks: List[TextChunk] = []
    next_index = 0
    for page_number, page_text in pages:
        page_chunks = chunk_text(
            page_text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            page_number=page_number,
            base_metadata={
                "original_filename": original_filename,
                "source_name": source_name,
            },
        )
        for ch in page_chunks:
            meta = dict(ch.metadata)
            meta["page_number"] = page_number
            all_chunks.append(
                TextChunk(
                    chunk_index=next_index,
                    content=ch.content,
                    content_hash=ch.content_hash,
                    char_count=ch.char_count,
                    token_count=ch.token_count,
                    page_number=page_number,
                    section_title=ch.section_title,
                    metadata=meta,
                )
            )
            next_index += 1
    return all_chunks


def _persist_extracted_chunks_and_embeddings(
    *,
    db: Session,
    doc: KnowledgeDocument,
    version: KnowledgeDocumentVersion,
    extracted_pages: List[tuple[int, str]],
    chunk_size: int,
    chunk_overlap: int,
    embedding_provider_name: Optional[str],
) -> tuple[int, str]:
    """Create KnowledgeChunk and EmbeddingRecord rows for a document version."""
    text_chunks = _build_chunks_for_document(
        pages=extracted_pages,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        original_filename=doc.original_filename,
        source_name=doc.source_name,
    )
    if not text_chunks:
        raise ExtractionError("Document produced no non-empty text chunks.")

    provider = get_embedding_provider(provider_name=embedding_provider_name)
    embeddings = provider.embed_texts([c.content for c in text_chunks])

    # Replace active chunks on this document (uq_knowledge_chunks_doc_idx is (document_id, chunk_index))
    db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == doc.id).delete(
        synchronize_session=False
    )
    db.flush()

    embedding_state = "embedding_completed"
    for text_chunk, emb_result in zip(text_chunks, embeddings):
        chunk_emb_status = (
            ChunkEmbeddingStatus.COMPLETED
            if emb_result.status == EmbeddingStatus.COMPLETED
            else ChunkEmbeddingStatus.PENDING
        )
        if chunk_emb_status == ChunkEmbeddingStatus.PENDING:
            embedding_state = "embedding_pending"

        chunk_meta = dict(text_chunk.metadata)
        chunk_meta["document_id"] = str(doc.id)
        chunk_meta["document_version_id"] = str(version.id)
        chunk_meta["version_number"] = version.version_number

        chunk_row = KnowledgeChunk(
            document_id=doc.id,
            knowledge_base_id=doc.knowledge_base_id,
            document_version_id=version.id,
            chunk_index=text_chunk.chunk_index,
            content=text_chunk.content,
            content_hash=text_chunk.content_hash,
            token_count=text_chunk.token_count,
            page_number=text_chunk.page_number,
            section_title=text_chunk.section_title,
            chunk_type=ChunkType.TEXT,
            chunk_metadata=chunk_meta,
            embedding_status=chunk_emb_status,
        )
        db.add(chunk_row)
        db.flush()

        embed_row = EmbeddingRecord(
            chunk_id=chunk_row.id,
            embedding_provider=emb_result.provider,
            embedding_model=emb_result.model,
            embedding_dimension=emb_result.dimension,
            embedding_version=emb_result.version,
            embedding_status=emb_result.status,
            vector_data=emb_result.vector,
            embedding_metadata=emb_result.metadata,
        )
        db.add(embed_row)

    return len(text_chunks), embedding_state


def _get_latest_version(db: Session, document_id: UUID) -> Optional[KnowledgeDocumentVersion]:
    return (
        db.query(KnowledgeDocumentVersion)
        .filter(KnowledgeDocumentVersion.document_id == document_id)
        .order_by(KnowledgeDocumentVersion.version_number.desc())
        .first()
    )


def ingest_uploaded_document(
    *,
    db: Session,
    knowledge_base_id: UUID,
    filename: Optional[str],
    content: bytes,
    content_type: Optional[str] = None,
    title: Optional[str] = None,
    document_id: Optional[UUID] = None,
    category: Optional[DocumentCategory] = None,
    source_name: Optional[str] = None,
    source_url: Optional[str] = None,
    publisher: Optional[str] = None,
    publication_date: Optional[Any] = None,
    description: Optional[str] = None,
    country: Optional[str] = None,
    state: Optional[str] = None,
    language: Optional[str] = None,
    change_summary: Optional[str] = None,
    storage_dir: Optional[str | Path] = None,
    max_upload_size_bytes: Optional[int] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
    embedding_provider_name: Optional[str] = None,
) -> IngestionOutcome:
    """Validate, store, extract, version, chunk, and track an uploaded document."""
    kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == knowledge_base_id).first()
    if kb is None or not kb.is_active:
        raise KnowledgeBaseNotFoundError(f"KnowledgeBase {knowledge_base_id} not found or inactive.")

    stored: StoredDocument = validate_and_store_upload(
        knowledge_base_id=knowledge_base_id,
        filename=filename,
        content=content,
        content_type=content_type,
        storage_dir=storage_dir,
        max_upload_size_bytes=max_upload_size_bytes,
    )
    storage_root = get_storage_root(storage_dir)

    existing_doc: Optional[KnowledgeDocument] = None
    is_new_document = False

    if document_id is not None:
        existing_doc = (
            db.query(KnowledgeDocument)
            .filter(
                KnowledgeDocument.id == document_id,
                KnowledgeDocument.knowledge_base_id == knowledge_base_id,
            )
            .first()
        )
        if existing_doc is None:
            delete_stored_file(
                knowledge_base_id=knowledge_base_id,
                stored_filename=stored.stored_filename,
                storage_dir=storage_dir,
            )
            raise DocumentNotFoundError(
                f"Document {document_id} not found in KnowledgeBase {knowledge_base_id}."
            )
    else:
        existing_doc = (
            db.query(KnowledgeDocument)
            .filter(
                KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                KnowledgeDocument.document_hash == stored.sha256_hash,
            )
            .first()
        )

    # Idempotent handling when identical checksum is already completed
    if (
        existing_doc is not None
        and existing_doc.document_hash == stored.sha256_hash
        and existing_doc.processing_status == DocumentProcessingStatus.COMPLETED
    ):
        delete_stored_file(
            knowledge_base_id=knowledge_base_id,
            stored_filename=stored.stored_filename,
            storage_dir=storage_dir,
        )
        latest_ver = _get_latest_version(db, existing_doc.id)
        chunk_count = (
            db.query(func.count(KnowledgeChunk.id))
            .filter(KnowledgeChunk.document_id == existing_doc.id)
            .scalar()
            or 0
        )
        now = utcnow()
        dup_job = KnowledgeIngestionJob(
            document_id=existing_doc.id,
            knowledge_base_id=knowledge_base_id,
            status=IngestionJobStatus.COMPLETED,
            current_stage="DUPLICATE_SKIPPED",
            total_chunks=chunk_count,
            processed_chunks=chunk_count,
            failed_chunks=0,
            started_at=now,
            finished_at=now,
            processing_metadata={
                "idempotent_duplicate": True,
                "document_hash": stored.sha256_hash,
                "version_number": existing_doc.version_number,
            },
        )
        db.add(dup_job)
        db.commit()
        db.refresh(dup_job)
        return IngestionOutcome(
            document=existing_doc,
            version=latest_ver,
            job=dup_job,
            idempotent_duplicate=True,
        )

    # Prepare document & job records
    previous_stored_filename: Optional[str] = None
    if existing_doc is None:
        is_new_document = True
        doc_title = (title or Path(stored.original_filename).stem).strip() or stored.original_filename
        doc = KnowledgeDocument(
            knowledge_base_id=knowledge_base_id,
            title=doc_title[:512],
            original_filename=stored.original_filename,
            stored_filename=stored.stored_filename,
            document_type=stored.document_type,
            source_type=SourceType.FILE_UPLOAD,
            source_name=source_name,
            source_url=source_url.strip() if isinstance(source_url, str) and source_url.strip() else None,
            publisher=publisher.strip() if isinstance(publisher, str) and publisher.strip() else None,
            publication_date=publication_date,
            description=description,
            category=category,
            country=country,
            state=state,
            language=language,
            document_hash=stored.sha256_hash,
            version_number=1,
            processing_status=DocumentProcessingStatus.PENDING,
            metadata_={"size_bytes": stored.size_bytes},
        )
        db.add(doc)
        db.flush()
    else:
        doc = existing_doc
        previous_stored_filename = doc.stored_filename

    job = KnowledgeIngestionJob(
        document_id=doc.id,
        knowledge_base_id=knowledge_base_id,
        status=IngestionJobStatus.RUNNING,
        current_stage="EXTRACTING",
        started_at=utcnow(),
        processing_metadata={"attempt_count": 1, "document_hash": stored.sha256_hash},
    )
    db.add(job)
    db.commit()

    resolved_chunk_size = chunk_size if chunk_size is not None else settings.CHUNK_SIZE_CHARS
    resolved_chunk_overlap = (
        chunk_overlap if chunk_overlap is not None else settings.CHUNK_OVERLAP_CHARS
    )

    try:
        with db.begin_nested():
            extracted = extract_text_from_bytes(content, stored.document_type)

            if is_new_document:
                next_version_number = 1
            else:
                max_ver = (
                    db.query(func.max(KnowledgeDocumentVersion.version_number))
                    .filter(KnowledgeDocumentVersion.document_id == doc.id)
                    .scalar()
                    or 0
                )
                next_version_number = max_ver + 1

            version = KnowledgeDocumentVersion(
                document_id=doc.id,
                version_number=next_version_number,
                document_hash=stored.sha256_hash,
                extracted_text_hash=extracted.extracted_text_hash,
                processing_status=VersionProcessingStatus.CHUNKING,
                change_summary=change_summary
                or ("Initial ingestion" if next_version_number == 1 else f"Version {next_version_number} update"),
            )
            db.add(version)
            db.flush()

            total_chunks, embedding_state = _persist_extracted_chunks_and_embeddings(
                db=db,
                doc=doc,
                version=version,
                extracted_pages=extracted.pages,
                chunk_size=resolved_chunk_size,
                chunk_overlap=resolved_chunk_overlap,
                embedding_provider_name=embedding_provider_name,
            )

            version.processing_status = VersionProcessingStatus.COMPLETED
            doc.original_filename = stored.original_filename
            doc.stored_filename = stored.stored_filename
            doc.document_type = stored.document_type
            doc.document_hash = stored.sha256_hash
            doc.version_number = next_version_number
            doc.processing_status = DocumentProcessingStatus.COMPLETED
            doc.processing_error = None
            doc.metadata_ = {
                **(doc.metadata_ or {}),
                "size_bytes": stored.size_bytes,
                "page_count": extracted.page_count,
                "extracted_text_hash": extracted.extracted_text_hash,
            }

            job.status = IngestionJobStatus.COMPLETED
            job.current_stage = "COMPLETED"
            job.total_chunks = total_chunks
            job.processed_chunks = total_chunks
            job.failed_chunks = 0
            job.finished_at = utcnow()
            job.error_message = None
            job.processing_metadata = {
                **(job.processing_metadata or {}),
                "document_version_id": str(version.id),
                "version_number": next_version_number,
                "embedding_state": embedding_state,
            }

        db.commit()
        db.refresh(doc)
        db.refresh(version)
        db.refresh(job)

        # Remove superseded file only after new version is committed
        if previous_stored_filename and previous_stored_filename != stored.stored_filename:
            delete_stored_file(
                knowledge_base_id=knowledge_base_id,
                stored_filename=previous_stored_filename,
                storage_dir=storage_dir,
            )

        return IngestionOutcome(document=doc, version=version, job=job, idempotent_duplicate=False)

    except Exception as exc:
        safe_msg = _sanitize_error_message(exc, storage_root=storage_root)
        logger.warning("Ingestion failed for document %s: %s", doc.id, safe_msg)

        # Clean up newly uploaded file when ingestion fails so we don't leak orphans
        if not is_new_document or previous_stored_filename:
            delete_stored_file(
                knowledge_base_id=knowledge_base_id,
                stored_filename=stored.stored_filename,
                storage_dir=storage_dir,
            )
        else:
            # For a brand-new failed document, retain the file only if safe for retry
            pass

        if is_new_document:
            doc.processing_status = DocumentProcessingStatus.FAILED
            doc.processing_error = safe_msg

        job.status = IngestionJobStatus.FAILED
        job.current_stage = "FAILED"
        job.finished_at = utcnow()
        job.error_message = safe_msg
        db.commit()
        db.refresh(doc)
        db.refresh(job)
        return IngestionOutcome(document=doc, version=None, job=job, idempotent_duplicate=False)


def retry_ingestion_job(
    *,
    db: Session,
    job_id: UUID,
    storage_dir: Optional[str | Path] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
    embedding_provider_name: Optional[str] = None,
) -> IngestionOutcome:
    """Safely retry a FAILED ingestion job without concurrent duplicate execution."""
    job = db.query(KnowledgeIngestionJob).filter(KnowledgeIngestionJob.id == job_id).first()
    if job is None:
        raise IngestionJobNotFoundError(f"Ingestion job {job_id} not found.")

    if job.status == IngestionJobStatus.RUNNING:
        raise IngestionConflictError("Ingestion job is already running.")
    if job.status == IngestionJobStatus.COMPLETED:
        raise IngestionConflictError("Completed ingestion job cannot be retried.")
    if job.status != IngestionJobStatus.FAILED:
        raise IngestionConflictError(f"Ingestion job in status {job.status.value} cannot be retried.")

    if job.document_id is None:
        raise DocumentNotFoundError("Ingestion job has no associated document.")

    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.id == job.document_id).first()
    if doc is None or not doc.stored_filename:
        raise DocumentNotFoundError("Associated document or stored file is missing.")

    # Atomic state transition from FAILED -> RUNNING to prevent concurrent duplicate execution
    claim_stmt = (
        update(KnowledgeIngestionJob)
        .where(
            KnowledgeIngestionJob.id == job_id,
            KnowledgeIngestionJob.status == IngestionJobStatus.FAILED,
        )
        .values(
            status=IngestionJobStatus.RUNNING,
            current_stage="RETRYING",
            started_at=utcnow(),
            finished_at=None,
            error_message=None,
        )
    )
    result = db.execute(claim_stmt)
    if result.rowcount != 1:
        db.rollback()
        raise IngestionConflictError("Ingestion job was already claimed by another worker.")
    db.commit()
    db.refresh(job)

    attempts = int((job.processing_metadata or {}).get("attempt_count", 1)) + 1
    job.processing_metadata = {**(job.processing_metadata or {}), "attempt_count": attempts}

    storage_root = get_storage_root(storage_dir)
    resolved_chunk_size = chunk_size if chunk_size is not None else settings.CHUNK_SIZE_CHARS
    resolved_chunk_overlap = (
        chunk_overlap if chunk_overlap is not None else settings.CHUNK_OVERLAP_CHARS
    )

    try:
        file_path = resolve_stored_file_path(
            knowledge_base_id=doc.knowledge_base_id,
            stored_filename=doc.stored_filename,
            storage_dir=storage_dir,
        )
        if not file_path.exists():
            raise ExtractionError("Stored document file is unavailable for retry.")
        content = file_path.read_bytes()

        with db.begin_nested():
            extracted = extract_text_from_bytes(content, doc.document_type)
            max_ver = (
                db.query(func.max(KnowledgeDocumentVersion.version_number))
                .filter(KnowledgeDocumentVersion.document_id == doc.id)
                .scalar()
                or 0
            )
            next_version_number = max_ver + 1

            version = KnowledgeDocumentVersion(
                document_id=doc.id,
                version_number=next_version_number,
                document_hash=doc.document_hash,
                extracted_text_hash=extracted.extracted_text_hash,
                processing_status=VersionProcessingStatus.CHUNKING,
                change_summary=f"Retry ingestion (attempt {attempts})",
            )
            db.add(version)
            db.flush()

            total_chunks, embedding_state = _persist_extracted_chunks_and_embeddings(
                db=db,
                doc=doc,
                version=version,
                extracted_pages=extracted.pages,
                chunk_size=resolved_chunk_size,
                chunk_overlap=resolved_chunk_overlap,
                embedding_provider_name=embedding_provider_name,
            )

            version.processing_status = VersionProcessingStatus.COMPLETED
            doc.version_number = next_version_number
            doc.processing_status = DocumentProcessingStatus.COMPLETED
            doc.processing_error = None

            job.status = IngestionJobStatus.COMPLETED
            job.current_stage = "COMPLETED"
            job.total_chunks = total_chunks
            job.processed_chunks = total_chunks
            job.failed_chunks = 0
            job.finished_at = utcnow()
            job.error_message = None
            job.processing_metadata = {
                **(job.processing_metadata or {}),
                "document_version_id": str(version.id),
                "version_number": next_version_number,
                "embedding_state": embedding_state,
            }

        db.commit()
        db.refresh(doc)
        db.refresh(version)
        db.refresh(job)
        return IngestionOutcome(document=doc, version=version, job=job, idempotent_duplicate=False)

    except Exception as exc:
        safe_msg = _sanitize_error_message(exc, storage_root=storage_root)
        job.status = IngestionJobStatus.FAILED
        job.current_stage = "FAILED"
        job.finished_at = utcnow()
        job.error_message = safe_msg
        if doc.processing_status != DocumentProcessingStatus.COMPLETED:
            doc.processing_status = DocumentProcessingStatus.FAILED
            doc.processing_error = safe_msg
        db.commit()
        db.refresh(doc)
        db.refresh(job)
        return IngestionOutcome(document=doc, version=None, job=job, idempotent_duplicate=False)


def get_document_ingestion_status(
    db: Session, document_id: UUID
) -> tuple[KnowledgeDocument, Optional[KnowledgeIngestionJob], int]:
    """Return document, its latest ingestion job, and active chunk count."""
    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.id == document_id).first()
    if doc is None:
        raise DocumentNotFoundError(f"Document {document_id} not found.")

    latest_job = (
        db.query(KnowledgeIngestionJob)
        .filter(KnowledgeIngestionJob.document_id == document_id)
        .order_by(KnowledgeIngestionJob.created_at.desc())
        .first()
    )
    chunk_count = (
        db.query(func.count(KnowledgeChunk.id))
        .filter(KnowledgeChunk.document_id == document_id)
        .scalar()
        or 0
    )
    return doc, latest_job, chunk_count


def list_document_versions(
    db: Session, document_id: UUID
) -> tuple[KnowledgeDocument, List[KnowledgeDocumentVersion]]:
    """Return document and all preserved versions ordered newest-first."""
    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.id == document_id).first()
    if doc is None:
        raise DocumentNotFoundError(f"Document {document_id} not found.")

    versions = (
        db.query(KnowledgeDocumentVersion)
        .filter(KnowledgeDocumentVersion.document_id == document_id)
        .order_by(KnowledgeDocumentVersion.version_number.desc())
        .all()
    )
    return doc, versions
