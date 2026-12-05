"""Evidence-based citation persistence and lookup service."""

from __future__ import annotations

from typing import List
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..models.knowledge_citation import CitationSourceType, KnowledgeCitation
from ..models.knowledge_chunk import KnowledgeChunk
from .knowledge_retrieval_service import RetrievedChunk


class CitationServiceError(RuntimeError):
    """Base error for knowledge citation operations."""


class CitationValidationError(CitationServiceError):
    """Raised when a citation references a missing or unretrieved chunk."""


class CitationNotFoundError(CitationServiceError):
    """Raised when a requested citation does not exist."""


def _build_citation_key(chunk_id: UUID, document_version_id: UUID | None) -> str:
    ver_part = document_version_id.hex[:12] if document_version_id else "current"
    return f"cit-{chunk_id.hex}-{ver_part}"


def create_citations_for_retrieved_chunks(
    db: Session,
    retrieved_chunks: List[RetrievedChunk],
) -> List[KnowledgeCitation]:
    """Persist or reuse traceable KnowledgeCitation rows for retrieved chunks."""
    if not retrieved_chunks:
        return []

    chunk_ids = [item.chunk_id for item in retrieved_chunks]
    existing_chunks = {
        c.id: c for c in db.query(KnowledgeChunk).filter(KnowledgeChunk.id.in_(chunk_ids)).all()
    }
    for item in retrieved_chunks:
        if item.chunk_id not in existing_chunks:
            raise CitationValidationError(
                f"Cannot cite chunk {item.chunk_id}: chunk does not exist in database."
            )

    persisted: List[KnowledgeCitation] = []
    try:
        for item in retrieved_chunks:
            key = _build_citation_key(item.chunk_id, item.document_version_id)
            meta = {
                "knowledge_base_id": str(item.knowledge_base_id),
                "knowledge_base_name": item.knowledge_base_name,
                "knowledge_type": item.knowledge_type.value,
                "original_filename": item.original_filename,
                "chunk_index": item.chunk_index,
                "version_number": item.version_number,
                "retrieval_score": item.final_score,
                "lexical_score": item.lexical_score,
                "semantic_score": item.semantic_score,
                "retrieval_method": item.retrieval_method,
            }
            existing = (
                db.query(KnowledgeCitation)
                .filter(KnowledgeCitation.citation_key == key)
                .first()
            )
            if existing is not None:
                existing.citation_metadata = {**(existing.citation_metadata or {}), **meta}
                persisted.append(existing)
                continue

            citation = KnowledgeCitation(
                document_id=item.document_id,
                document_version_id=item.document_version_id,
                chunk_id=item.chunk_id,
                citation_key=key,
                source_title=item.document_title or item.original_filename,
                source_url=item.source_url,
                publisher=item.publisher,
                page_number=item.page_number,
                section_title=item.section_title,
                publication_date=item.publication_date,
                last_verified_at=item.last_verified_at,
                source_type=(
                    CitationSourceType.COMPANY_PRIMARY_SOURCE
                    if item.is_verified
                    else CitationSourceType.UNKNOWN
                ),
                citation_metadata=meta,
            )
            try:
                with db.begin_nested():
                    db.add(citation)
                    db.flush()
                persisted.append(citation)
            except IntegrityError:
                # Concurrent branch inserted the same citation_key first; reuse that row.
                existing = (
                    db.query(KnowledgeCitation)
                    .filter(KnowledgeCitation.citation_key == key)
                    .first()
                )
                if existing is None:
                    raise
                existing.citation_metadata = {**(existing.citation_metadata or {}), **meta}
                persisted.append(existing)

        db.commit()
        for cit in persisted:
            db.refresh(cit)
        return persisted
    except SQLAlchemyError as exc:
        try:
            db.rollback()
        except SQLAlchemyError:
            pass
        raise CitationServiceError("Failed to persist knowledge citations.") from exc


def get_citation_by_id(db: Session, citation_id: UUID) -> KnowledgeCitation:
    """Fetch a persisted KnowledgeCitation by UUID or raise CitationNotFoundError."""
    citation = db.query(KnowledgeCitation).filter(KnowledgeCitation.id == citation_id).first()
    if citation is None:
        raise CitationNotFoundError(f"Citation {citation_id} not found.")
    return citation
