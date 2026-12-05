"""Knowledge retrieval, grounded answer, and citation lookup API endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.knowledge_base import KnowledgeBase
from ..models.user import User
from ..schemas.knowledge_retrieval import (
    CitationRead,
    EvidenceAssessmentRead,
    KnowledgeAnswerRequest,
    KnowledgeAnswerResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    RetrievedChunkRead,
)
from ..services import knowledge_citation_service, knowledge_rag_service, knowledge_retrieval_service
from ..services.auth_service import ensure_resource_owner, get_current_user
from ..services.knowledge_citation_service import CitationNotFoundError, CitationServiceError
from ..services.knowledge_retrieval_service import (
    RetrievalKBNotFoundError,
    RetrievalQuery,
    RetrievalValidationError,
    RetrievedChunk,
)

router = APIRouter(tags=["knowledge-retrieval"])


def _to_chunk_read(item: RetrievedChunk) -> RetrievedChunkRead:
    return RetrievedChunkRead(
        chunk_id=item.chunk_id,
        knowledge_base_id=item.knowledge_base_id,
        knowledge_base_name=item.knowledge_base_name,
        knowledge_type=item.knowledge_type,
        document_id=item.document_id,
        document_version_id=item.document_version_id,
        version_number=item.version_number,
        document_title=item.document_title,
        original_filename=item.original_filename,
        source_name=item.source_name,
        source_url=item.source_url,
        publisher=item.publisher,
        publication_date=item.publication_date,
        category=item.category,
        state=item.state,
        country=item.country,
        chunk_index=item.chunk_index,
        page_number=item.page_number,
        section_title=item.section_title,
        content=item.content,
        lexical_score=item.lexical_score,
        semantic_score=item.semantic_score,
        final_score=item.final_score,
        retrieval_method=item.retrieval_method,
    )


def _to_retrieval_query(payload: KnowledgeSearchRequest, *, owner_id: UUID) -> RetrievalQuery:
    return RetrievalQuery(
        query=payload.query,
        knowledge_base_id=payload.knowledge_base_id,
        knowledge_types=payload.knowledge_types,
        document_id=payload.document_id,
        document_version_id=payload.document_version_id,
        limit=payload.limit,
        min_score=payload.min_score,
        category=payload.category,
        state=payload.state,
        country=payload.country,
        language=payload.language,
        owner_id=owner_id,
    )


@router.post("/search", response_model=KnowledgeSearchResponse)
def search_knowledge(
    payload: KnowledgeSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search KB-A and/or KB-B and return ranked chunks with safe source metadata."""
    if payload.knowledge_base_id is not None:
        kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == payload.knowledge_base_id).first()
        if kb is not None:
            ensure_resource_owner(kb.owner_id, current_user, resource_label="Knowledge base", allow_shared_null=True)
    try:
        res = knowledge_retrieval_service.retrieve_knowledge(
            db=db,
            query_spec=_to_retrieval_query(payload, owner_id=current_user.id),
        )
    except RetrievalKBNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RetrievalValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return KnowledgeSearchResponse(
        query=res.normalized_query,
        retrieval_mode=res.retrieval_mode,
        semantic_available=res.semantic_available,
        total_candidates_evaluated=res.total_candidates_evaluated,
        results=[_to_chunk_read(item) for item in res.results],
        notes=res.notes,
    )


@router.post("/answer", response_model=KnowledgeAnswerResponse)
def answer_knowledge_query(
    payload: KnowledgeAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve evidence, persist citations, assess confidence, and optionally generate a grounded answer."""
    if payload.knowledge_base_id is not None:
        kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == payload.knowledge_base_id).first()
        if kb is not None:
            ensure_resource_owner(kb.owner_id, current_user, resource_label="Knowledge base", allow_shared_null=True)
    try:
        outcome = knowledge_rag_service.generate_grounded_answer(
            db=db,
            query_spec=_to_retrieval_query(payload, owner_id=current_user.id),
            generate_answer=payload.generate_answer,
            require_citations=payload.require_citations,
        )
    except RetrievalKBNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RetrievalValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except CitationServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist knowledge citations.",
        ) from exc

    return KnowledgeAnswerResponse(
        query=outcome.query,
        answer=outcome.answer,
        generation_status=outcome.generation_status,
        key_findings=outcome.key_findings,
        supporting_evidence=[_to_chunk_read(item) for item in outcome.supporting_evidence],
        citations=[CitationRead.model_validate(c) for c in outcome.citations],
        evidence_confidence=outcome.evidence_assessment.confidence,
        evidence_assessment=EvidenceAssessmentRead(
            confidence=outcome.evidence_assessment.confidence,
            heuristic_score=outcome.evidence_assessment.heuristic_score,
            independent_source_count=outcome.evidence_assessment.independent_source_count,
            total_chunks=outcome.evidence_assessment.total_chunks,
            stale_source_count=outcome.evidence_assessment.stale_source_count,
            missing_date_count=outcome.evidence_assessment.missing_date_count,
            contradiction_detected=outcome.evidence_assessment.contradiction_detected,
            evidence_domains=outcome.evidence_assessment.evidence_domains,
            limitations=outcome.evidence_assessment.limitations,
            summary=outcome.evidence_assessment.summary,
        ),
        retrieval_method=outcome.retrieval_mode,
        limitations=outcome.limitations,
        injection_signals_detected=outcome.injection_signals_detected,
    )


@router.get("/citations/{citation_id}", response_model=CitationRead)
def get_citation(
    citation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve metadata for a persisted KnowledgeCitation."""
    try:
        citation = knowledge_citation_service.get_citation_by_id(db=db, citation_id=citation_id)
    except CitationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return CitationRead.model_validate(citation)
