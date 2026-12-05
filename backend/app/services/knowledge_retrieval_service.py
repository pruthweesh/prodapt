"""Modular knowledge retrieval, filtering, and ranking service (KB-A & KB-B)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Sequence
from uuid import UUID

from rank_bm25 import BM25Okapi
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, joinedload

from ..config.config import settings
from ..models.embedding_record import EmbeddingRecord, EmbeddingStatus
from ..models.knowledge_base import KnowledgeBase, KnowledgeBaseType
from ..models.knowledge_chunk import KnowledgeChunk
from ..models.knowledge_document import DocumentCategory, DocumentProcessingStatus, KnowledgeDocument
from ..models.knowledge_document_version import KnowledgeDocumentVersion
from .embedding_service import BaseEmbeddingProvider, get_embedding_provider

_TOKEN_RE = re.compile(r"[A-Za-z0-9\u00C0-\u024F\u0900-\u0D7F]+")
_STOP_WORDS = frozenset(
    {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is", "it", "of", "on", "or", "the", "to", "with"}
)


class RetrievalValidationError(ValueError):
    """Raised when a retrieval query or filter parameter is invalid."""


class RetrievalKBNotFoundError(LookupError):
    """Raised when a requested knowledge base does not exist or is inactive."""


@dataclass(frozen=True)
class RetrievalQuery:
    """Validated structured retrieval query."""

    query: str
    knowledge_base_id: Optional[UUID] = None
    knowledge_types: Optional[List[KnowledgeBaseType]] = None
    document_id: Optional[UUID] = None
    document_version_id: Optional[UUID] = None
    limit: int = 10
    min_score: float = 0.05
    category: Optional[DocumentCategory] = None
    state: Optional[str] = None
    country: Optional[str] = None
    language: Optional[str] = None
    owner_id: Optional[UUID] = None
    restrict_to_shared_only: bool = False


@dataclass(frozen=True)
class RetrievedChunk:
    """Ranked chunk result with transparent scores and safe source metadata."""

    chunk_id: UUID
    knowledge_base_id: UUID
    knowledge_base_name: str
    knowledge_type: KnowledgeBaseType
    document_id: UUID
    document_version_id: Optional[UUID]
    version_number: Optional[int]
    document_title: str
    original_filename: Optional[str]
    document_hash: Optional[str]
    source_name: Optional[str]
    source_url: Optional[str]
    publisher: Optional[str]
    publication_date: Optional[date]
    effective_until: Optional[date]
    last_verified_at: Optional[datetime]
    is_verified: bool
    category: Optional[DocumentCategory]
    state: Optional[str]
    country: Optional[str]
    chunk_index: int
    page_number: Optional[int]
    section_title: Optional[str]
    content: str
    content_hash: str
    lexical_score: float
    semantic_score: Optional[float]
    final_score: float
    retrieval_method: str
    chunk_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalResponse:
    """Complete retrieval output including mode diagnostics and ranked results."""

    normalized_query: str
    retrieval_mode: str
    results: List[RetrievedChunk]
    total_candidates_evaluated: int
    semantic_available: bool
    notes: List[str] = field(default_factory=list)


def normalize_query_text(raw_query: str) -> str:
    """Validate and normalize a search query string."""
    if not isinstance(raw_query, str):
        raise RetrievalValidationError("Query must be a string.")
    cleaned = " ".join(raw_query.strip().split())
    if not cleaned:
        raise RetrievalValidationError("Search query must not be empty or whitespace-only.")
    if len(cleaned) > settings.RETRIEVAL_MAX_QUERY_LENGTH:
        raise RetrievalValidationError(
            f"Search query exceeds maximum length of {settings.RETRIEVAL_MAX_QUERY_LENGTH} characters."
        )
    return cleaned


def tokenize_query(normalized_query: str) -> List[str]:
    """Extract lowercase query tokens, keeping meaningful terms."""
    raw_tokens = [t.lower() for t in _TOKEN_RE.findall(normalized_query)]
    if not raw_tokens:
        return []
    meaningful = [t for t in raw_tokens if len(t) >= 2 and t not in _STOP_WORDS]
    deduped: List[str] = []
    for tok in meaningful or raw_tokens:
        if tok not in deduped:
            deduped.append(tok)
    return deduped[:20]


def _compute_lexical_score(normalized_query: str, query_tokens: Sequence[str], content: str) -> float:
    """Deterministic lexical relevance score in [0.0, 1.0]."""
    if not query_tokens or not content:
        return 0.0
    lower_content = content.lower()
    matched_tokens = sum(1 for tok in query_tokens if tok in lower_content)
    if matched_tokens == 0:
        return 0.0

    coverage = matched_tokens / len(query_tokens)
    total_hits = sum(min(lower_content.count(tok), 5) for tok in query_tokens)
    tf_component = min(1.0, total_hits / (len(query_tokens) * 3.0))
    phrase_bonus = 0.15 if normalized_query.lower() in lower_content else 0.0

    score = min(1.0, (0.65 * coverage) + (0.20 * tf_component) + phrase_bonus)
    return round(score, 6)


def _cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> Optional[float]:
    if len(vec_a) != len(vec_b) or not vec_a:
        return None
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return None
    sim = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, (sim + 1.0) / 2.0))


def _is_genuine_semantic_provider(provider: BaseEmbeddingProvider) -> bool:
    """Only non-mock, configured embedding providers are eligible for semantic ranking."""
    name = (provider.provider_name or "").strip().lower()
    return name not in ("", "none", "disabled", "unconfigured", "mock")


def retrieve_knowledge(
    db: Session,
    query_spec: RetrievalQuery,
    *,
    embedding_provider: Optional[BaseEmbeddingProvider] = None,
) -> RetrievalResponse:
    """Search KB-A and/or KB-B using lexical retrieval and optional genuine semantic ranking."""
    normalized_query = normalize_query_text(query_spec.query)
    if query_spec.limit < 1 or query_spec.limit > settings.RETRIEVAL_MAX_LIMIT:
        raise RetrievalValidationError(
            f"limit must be between 1 and {settings.RETRIEVAL_MAX_LIMIT}."
        )
    if query_spec.min_score < 0.0 or query_spec.min_score > 1.0:
        raise RetrievalValidationError("min_score must be between 0.0 and 1.0.")

    # Validate explicit KB existence before searching (including tenant visibility)
    if query_spec.knowledge_base_id is not None:
        kb = (
            db.query(KnowledgeBase)
            .filter(KnowledgeBase.id == query_spec.knowledge_base_id, KnowledgeBase.is_active.is_(True))
            .first()
        )
        if kb is None:
            raise RetrievalKBNotFoundError(
                f"KnowledgeBase {query_spec.knowledge_base_id} not found or inactive."
            )
        if kb.owner_id is not None:
            if query_spec.restrict_to_shared_only or (
                query_spec.owner_id is not None and kb.owner_id != query_spec.owner_id
            ):
                raise RetrievalKBNotFoundError(
                    f"KnowledgeBase {query_spec.knowledge_base_id} not found or inactive."
                )
        if query_spec.knowledge_types and kb.knowledge_type not in query_spec.knowledge_types:
            return RetrievalResponse(
                normalized_query=normalized_query,
                retrieval_mode="lexical_only",
                results=[],
                total_candidates_evaluated=0,
                semantic_available=False,
                notes=["Requested knowledge_base_id does not match requested knowledge_types."],
            )

    tokens = tokenize_query(normalized_query)
    if not tokens:
        return RetrievalResponse(
            normalized_query=normalized_query,
            retrieval_mode="lexical_only",
            results=[],
            total_candidates_evaluated=0,
            semantic_available=False,
            notes=["Query produced no searchable tokens."],
        )

    base_stmt = (
        db.query(KnowledgeChunk)
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .join(KnowledgeBase, KnowledgeChunk.knowledge_base_id == KnowledgeBase.id)
        .outerjoin(
            KnowledgeDocumentVersion,
            KnowledgeChunk.document_version_id == KnowledgeDocumentVersion.id,
        )
        .options(
            joinedload(KnowledgeChunk.document),
            joinedload(KnowledgeChunk.knowledge_base),
            joinedload(KnowledgeChunk.document_version),
        )
        .filter(
            KnowledgeBase.is_active.is_(True),
            KnowledgeDocument.is_active.is_(True),
            KnowledgeDocument.processing_status == DocumentProcessingStatus.COMPLETED,
        )
    )

    if query_spec.knowledge_base_id is not None:
        base_stmt = base_stmt.filter(KnowledgeChunk.knowledge_base_id == query_spec.knowledge_base_id)
    if query_spec.owner_id is not None:
        base_stmt = base_stmt.filter(
            or_(KnowledgeBase.owner_id.is_(None), KnowledgeBase.owner_id == query_spec.owner_id)
        )
    elif query_spec.restrict_to_shared_only:
        base_stmt = base_stmt.filter(KnowledgeBase.owner_id.is_(None))
    if query_spec.knowledge_types:
        base_stmt = base_stmt.filter(KnowledgeBase.knowledge_type.in_(query_spec.knowledge_types))
    if query_spec.document_id is not None:
        base_stmt = base_stmt.filter(KnowledgeChunk.document_id == query_spec.document_id)

    if query_spec.document_version_id is not None:
        base_stmt = base_stmt.filter(KnowledgeChunk.document_version_id == query_spec.document_version_id)
    else:
        # Default: only chunks tied to the active document version
        base_stmt = base_stmt.filter(
            or_(
                KnowledgeChunk.document_version_id.is_(None),
                KnowledgeDocumentVersion.version_number == KnowledgeDocument.version_number,
            )
        )

    if query_spec.category is not None:
        base_stmt = base_stmt.filter(KnowledgeDocument.category == query_spec.category)
    if query_spec.state:
        base_stmt = base_stmt.filter(KnowledgeDocument.state == query_spec.state.strip())
    if query_spec.country:
        base_stmt = base_stmt.filter(KnowledgeDocument.country == query_spec.country.strip())
    if query_spec.language:
        base_stmt = base_stmt.filter(KnowledgeDocument.language == query_spec.language.strip())

    # Bounded lexical candidate retrieval in DB (works cleanly on both SQLite and PostgreSQL)
    token_filters = [KnowledgeChunk.content.ilike(f"%{tok}%") for tok in tokens]
    candidate_limit = max(query_spec.limit * 10, 100)
    lexical_candidates: List[KnowledgeChunk] = (
        base_stmt.filter(or_(*token_filters)).limit(candidate_limit).all()
    )

    # Optional genuine semantic retrieval
    provider = embedding_provider if embedding_provider is not None else get_embedding_provider()
    semantic_scores: Dict[UUID, float] = {}
    notes: List[str] = []
    semantic_available = _is_genuine_semantic_provider(provider)

    if not semantic_available:
        notes.append(
            f"Semantic retrieval unavailable (provider='{provider.provider_name}'); using lexical_only."
        )
    else:
        query_emb = provider.embed_texts([normalized_query])[0]
        if query_emb.status != EmbeddingStatus.COMPLETED or not query_emb.vector:
            semantic_available = False
            notes.append("Semantic provider did not return a query vector; falling back to lexical_only.")
        else:
            # Query only compatible EmbeddingRecord rows
            emb_rows = (
                db.query(EmbeddingRecord)
                .join(KnowledgeChunk, EmbeddingRecord.chunk_id == KnowledgeChunk.id)
                .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
                .join(KnowledgeBase, KnowledgeChunk.knowledge_base_id == KnowledgeBase.id)
                .outerjoin(
                    KnowledgeDocumentVersion,
                    KnowledgeChunk.document_version_id == KnowledgeDocumentVersion.id,
                )
                .filter(
                    EmbeddingRecord.embedding_status == EmbeddingStatus.COMPLETED,
                    EmbeddingRecord.vector_data.isnot(None),
                    EmbeddingRecord.embedding_provider == provider.provider_name,
                    EmbeddingRecord.embedding_model == provider.model_name,
                    EmbeddingRecord.embedding_dimension == provider.dimension,
                    KnowledgeBase.is_active.is_(True),
                    KnowledgeDocument.is_active.is_(True),
                    KnowledgeDocument.processing_status == DocumentProcessingStatus.COMPLETED,
                )
            )
            if query_spec.knowledge_base_id is not None:
                emb_rows = emb_rows.filter(KnowledgeChunk.knowledge_base_id == query_spec.knowledge_base_id)
            if query_spec.owner_id is not None:
                emb_rows = emb_rows.filter(
                    or_(KnowledgeBase.owner_id.is_(None), KnowledgeBase.owner_id == query_spec.owner_id)
                )
            elif query_spec.restrict_to_shared_only:
                emb_rows = emb_rows.filter(KnowledgeBase.owner_id.is_(None))
            if query_spec.knowledge_types:
                emb_rows = emb_rows.filter(KnowledgeBase.knowledge_type.in_(query_spec.knowledge_types))
            if query_spec.document_id is not None:
                emb_rows = emb_rows.filter(KnowledgeChunk.document_id == query_spec.document_id)
            if query_spec.document_version_id is not None:
                emb_rows = emb_rows.filter(
                    KnowledgeChunk.document_version_id == query_spec.document_version_id
                )
            else:
                emb_rows = emb_rows.filter(
                    or_(
                        KnowledgeChunk.document_version_id.is_(None),
                        KnowledgeDocumentVersion.version_number == KnowledgeDocument.version_number,
                    )
                )

            compatible_records = emb_rows.limit(candidate_limit).all()
            for rec in compatible_records:
                if rec.embedding_metadata and rec.embedding_metadata.get("is_mock"):
                    continue
                if isinstance(rec.vector_data, list):
                    sim = _cosine_similarity(query_emb.vector, rec.vector_data)
                    if sim is not None:
                        semantic_scores[rec.chunk_id] = round(sim, 6)

            if not semantic_scores:
                semantic_available = False
                notes.append("No compatible stored embeddings matched query model/dimension; using lexical_only.")

    # Merge candidates from lexical and genuine semantic sets without duplicates
    candidate_map: Dict[UUID, KnowledgeChunk] = {c.id: c for c in lexical_candidates}
    if semantic_scores:
        missing_ids = [cid for cid in semantic_scores if cid not in candidate_map]
        if missing_ids:
            extra_chunks = (
                base_stmt.filter(KnowledgeChunk.id.in_(missing_ids)).all()
            )
            for ch in extra_chunks:
                candidate_map[ch.id] = ch

    retrieval_mode = "hybrid" if semantic_available else "lexical_bm25" if len(candidate_map) >= 2 else "lexical_only"
    # Optional open-source Okapi BM25 ranking across retrieved candidate corpus (Apache-2.0 rank_bm25)
    bm25_scores: Dict[UUID, float] = {}
    candidates_list = list(candidate_map.values())
    if len(candidates_list) >= 2 and tokens:
        tokenized_corpus = [
            tokenize_query(ch.content) or [w.lower() for w in _TOKEN_RE.findall(ch.content)]
            for ch in candidates_list
        ]
        if any(tokenized_corpus):
            bm25 = BM25Okapi(tokenized_corpus)
            raw_bm25 = bm25.get_scores(tokens)
            for ch, raw_s in zip(candidates_list, raw_bm25):
                val = max(0.0, float(raw_s))
                bm25_scores[ch.id] = round(val / (val + 1.0), 6) if val > 0.0 else 0.0

    scored_results: List[RetrievedChunk] = []

    for chunk in candidates_list:
        base_lex = _compute_lexical_score(normalized_query, tokens, chunk.content)
        bm25_norm = bm25_scores.get(chunk.id)
        if bm25_norm is not None and bm25_norm > 0.0:
            lex_score = round(min(1.0, (0.65 * base_lex) + (0.35 * bm25_norm)), 6)
        else:
            lex_score = base_lex
        sem_score = semantic_scores.get(chunk.id) if semantic_available else None

        if semantic_available and sem_score is not None:
            final_score = round((0.4 * lex_score) + (0.6 * sem_score), 6)
        else:
            final_score = lex_score

        if final_score < query_spec.min_score:
            continue

        doc = chunk.document
        kb_obj = chunk.knowledge_base
        ver_obj = chunk.document_version
        scored_results.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                knowledge_base_id=kb_obj.id,
                knowledge_base_name=kb_obj.name,
                knowledge_type=kb_obj.knowledge_type,
                document_id=doc.id,
                document_version_id=chunk.document_version_id,
                version_number=ver_obj.version_number if ver_obj else doc.version_number,
                document_title=doc.title,
                original_filename=doc.original_filename,
                document_hash=doc.document_hash,
                source_name=doc.source_name,
                source_url=doc.source_url,
                publisher=doc.publisher,
                publication_date=doc.publication_date,
                effective_until=doc.effective_until,
                last_verified_at=doc.last_verified_at,
                is_verified=doc.is_verified,
                category=doc.category,
                state=doc.state,
                country=doc.country,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                section_title=chunk.section_title,
                content=chunk.content,
                content_hash=chunk.content_hash,
                lexical_score=lex_score,
                semantic_score=sem_score,
                final_score=final_score,
                retrieval_method=retrieval_mode,
                chunk_metadata=dict(chunk.chunk_metadata or {}),
            )
        )

    scored_results.sort(
        key=lambda item: (-item.final_score, -item.lexical_score, item.chunk_index, str(item.chunk_id))
    )
    limited = scored_results[: query_spec.limit]

    return RetrievalResponse(
        normalized_query=normalized_query,
        retrieval_mode=retrieval_mode,
        results=limited,
        total_candidates_evaluated=len(candidate_map),
        semantic_available=semantic_available,
        notes=notes,
    )
