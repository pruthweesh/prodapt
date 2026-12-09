"""Shared agent execution framework for independent Prodapt business-analysis agents."""

from __future__ import annotations

from contextvars import ContextVar
from datetime import datetime, timezone
import logging
import re
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar
from uuid import UUID

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..models.agent_output import AgentExecutionStatus, AgentOutput
from ..models.knowledge_base import KnowledgeBaseType
from ..models.knowledge_citation import KnowledgeCitation
from ..models.pipeline_job import PipelineJob
from ..models.product import Product
from ..services import (
    evidence_assessment_service,
    knowledge_citation_service,
    knowledge_rag_service,
    knowledge_retrieval_service,
    llm_service,
)
from ..services.evidence_assessment_service import EvidenceAssessment, EvidenceConfidence
from ..services.knowledge_citation_service import CitationServiceError
from ..services.knowledge_retrieval_service import (
    RetrievalQuery,
    RetrievalResponse,
    RetrievalValidationError,
    RetrievedChunk,
)
from ..services.llm_service import LLMServiceError
from ..tools.web_research import (
    ExternalResearchBundle,
    normalize_external_url,
    research_for_agent_role,
)

logger = logging.getLogger(__name__)

_LAST_AGENT_LLM_TRACE: ContextVar[Optional[Dict[str, Any]]] = ContextVar(
    "_LAST_AGENT_LLM_TRACE",
    default=None,
)

T = TypeVar("T", bound=BaseModel)


class AgentError(RuntimeError):
    """Base error for Phase 4 agent execution."""


class AgentValidationError(ValueError):
    """Raised when agent input or configuration is invalid."""


class AgentNotFoundError(LookupError):
    """Raised when a referenced product, job, or entity does not exist."""


class AgentRetrievalError(AgentError):
    """Raised when knowledge retrieval fails unexpectedly."""


class AgentPersistenceError(AgentError):
    """Raised when persisting an AgentOutput record fails."""


class FieldProvenance(str, Enum):
    DOCUMENT_VERIFIED = "DOCUMENT_VERIFIED"
    IMAGE_OBSERVED = "IMAGE_OBSERVED"
    EXTERNALLY_VERIFIED = "EXTERNALLY_VERIFIED"
    USER_PROVIDED = "USER_PROVIDED"
    MODEL_INFERRED = "MODEL_INFERRED"
    ESTIMATED = "ESTIMATED"
    UNKNOWN = "UNKNOWN"
    CONFLICTING = "CONFLICTING"
    # Legacy aliases preserved for backward compatibility
    USER_SUPPLIED = "USER_SUPPLIED"
    KNOWLEDGE_BASE_SUPPORTED = "KNOWLEDGE_BASE_SUPPORTED"
    MODEL_INFERENCE = "MODEL_INFERENCE"


_ACTIVE_UNIFIED_CONTEXT: ContextVar[Optional[Dict[str, Any]]] = ContextVar(
    "prodapt_active_unified_context",
    default=None,
)


def set_active_unified_context(unified_context: Optional[Dict[str, Any]]):
    return _ACTIVE_UNIFIED_CONTEXT.set(unified_context)


def reset_active_unified_context(token: Any) -> None:
    _ACTIVE_UNIFIED_CONTEXT.reset(token)


class AgentExecutionMode(str, Enum):
    AI_GROUNDED = "AI_GROUNDED"
    DETERMINISTIC_FALLBACK = "DETERMINISTIC_FALLBACK"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ExecutionProvenanceMode(str, Enum):
    LLM_GENERATED = "LLM_GENERATED"
    LLM_WITH_DETERMINISTIC_FALLBACK = "LLM_WITH_DETERMINISTIC_FALLBACK"
    DETERMINISTIC_FALLBACK = "DETERMINISTIC_FALLBACK"
    RULE_BASED = "RULE_BASED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class AgentExecutionProvenance(BaseModel):
    """Standardized execution provenance & reliability separation across all 10 agents."""

    agent_name: Optional[str] = None
    execution_mode: ExecutionProvenanceMode
    final_execution_mode: str = "DETERMINISTIC_FALLBACK"  # LIVE_LLM | CACHED_LLM | DETERMINISTIC_FALLBACK | INSUFFICIENT_EVIDENCE | RULE_BASED
    provenance_status: str = "DETERMINISTIC_FALLBACK"  # LIVE_AI_GENERATED | CACHED_AI_GENERATED | DETERMINISTIC_FALLBACK | INSUFFICIENT_EVIDENCE | PROVIDER_QUOTA_EXHAUSTED
    primary_provider: Optional[str] = None
    actual_provider_used: Optional[str] = None
    actual_model: Optional[str] = None
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    attempt_count: int = 0
    request_token_estimate: Optional[int] = None
    response_token_usage: Optional[int] = None
    total_token_usage: Optional[int] = None
    response_status: Optional[str] = None
    retry_reason: Optional[str] = None
    llm_attempted: bool = False
    llm_succeeded: bool = False
    cached_ai_used: bool = False
    provider_quota_exhausted: bool = False
    fallback_used: bool = False
    fallback_reason: Optional[str] = None
    external_research_used: bool = False
    knowledge_base_used: bool = False
    source_count: int = 0
    independent_source_count: int = 0
    high_quality_source_count: int = 0
    medium_quality_source_count: int = 0
    low_quality_source_count: int = 0
    unverified_source_count: int = 0
    source_quality: str = "UNVERIFIED"  # HIGH | MEDIUM | LOW | UNVERIFIED
    analysis_confidence: str = "INSUFFICIENT"  # HIGH | MEDIUM | LOW | INSUFFICIENT
    recommendation_reliability: str = "INSUFFICIENT"  # HIGH | MEDIUM | LOW | INSUFFICIENT
    validation_status: str = "PASSED"  # PASSED | PASSED_WITH_WARNINGS | FALLBACK_ONLY | INSUFFICIENT_EVIDENCE
    validation_issues: List[str] = Field(default_factory=list)
    generated_at: str = ""


class AgentExecutionMeta(BaseModel):
    """Standardized execution diagnostics returned by every agent."""

    agent_name: str
    execution_status: str
    execution_mode: AgentExecutionMode
    duration_ms: int = Field(..., ge=0)
    llm_used: bool = False
    llm_fallback_reason: Optional[str] = None
    injection_signals_detected: int = 0
    job_id: Optional[UUID] = None
    agent_output_id: Optional[UUID] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None


@dataclass(frozen=True)
class DualKBEvidence:
    """Identifiable KB-A and KB-B retrieval results combined with citations and assessment."""

    kb_a_chunks: List[RetrievedChunk]
    kb_b_chunks: List[RetrievedChunk]
    all_chunks: List[RetrievedChunk]
    citations: List[KnowledgeCitation]
    assessment: EvidenceAssessment
    notes: List[str]


def resolve_owner_scope(
    db: Session,
    *,
    product_id: Optional[UUID] = None,
    job_id: Optional[UUID] = None,
) -> Optional[UUID]:
    """Resolve resource owner_id from job_id or product_id for multi-tenant KB scoping."""
    if job_id is not None:
        row = db.query(PipelineJob.owner_id).filter(PipelineJob.id == job_id).first()
        if row is not None and row[0] is not None:
            return row[0]
    if product_id is not None:
        row = db.query(Product.owner_id).filter(Product.id == product_id).first()
        if row is not None and row[0] is not None:
            return row[0]
    return None


def retrieve_dual_kb_evidence(
    db: Session,
    *,
    kb_a_query: Optional[str],
    kb_b_query: Optional[str],
    limit_per_kb: int = 5,
    min_score: float = 0.05,
    state: Optional[str] = None,
    country: Optional[str] = None,
    require_citations: bool = True,
    owner_id: Optional[UUID] = None,
    product_id: Optional[UUID] = None,
    job_id: Optional[UUID] = None,
) -> DualKBEvidence:
    """Retrieve identifiable evidence from KB-A and KB-B using existing retrieval and citation services."""
    kb_a_chunks: List[RetrievedChunk] = []
    kb_b_chunks: List[RetrievedChunk] = []
    notes: List[str] = []
    resolved_owner = owner_id if owner_id is not None else resolve_owner_scope(db, product_id=product_id, job_id=job_id)

    try:
        if kb_a_query and kb_a_query.strip():
            res_a: RetrievalResponse = knowledge_retrieval_service.retrieve_knowledge(
                db=db,
                query_spec=RetrievalQuery(
                    query=kb_a_query,
                    knowledge_types=[KnowledgeBaseType.KB_A],
                    limit=limit_per_kb,
                    min_score=min_score,
                    state=state,
                    country=country,
                    owner_id=resolved_owner,
                ),
            )
            kb_a_chunks = res_a.results
            notes.extend(res_a.notes)

        if kb_b_query and kb_b_query.strip():
            res_b: RetrievalResponse = knowledge_retrieval_service.retrieve_knowledge(
                db=db,
                query_spec=RetrievalQuery(
                    query=kb_b_query,
                    knowledge_types=[KnowledgeBaseType.KB_B],
                    limit=limit_per_kb,
                    min_score=min_score,
                    state=state,
                    country=country,
                    owner_id=resolved_owner,
                ),
            )
            kb_b_chunks = res_b.results
            notes.extend(res_b.notes)
    except RetrievalValidationError as exc:
        raise AgentValidationError(str(exc)) from exc
    except Exception as exc:
        logger.exception("Knowledge retrieval failed in agent execution")
        raise AgentRetrievalError("Knowledge base retrieval failed.") from exc

    # Deduplicate by chunk_id while preserving KB-A and KB-B lists separately
    seen_ids = set()
    all_chunks: List[RetrievedChunk] = []
    for chunk in [*kb_a_chunks, *kb_b_chunks]:
        if chunk.chunk_id not in seen_ids:
            seen_ids.add(chunk.chunk_id)
            all_chunks.append(chunk)

    assessment = evidence_assessment_service.assess_evidence(all_chunks)

    citations: List[KnowledgeCitation] = []
    if require_citations and all_chunks:
        try:
            citations = knowledge_citation_service.create_citations_for_retrieved_chunks(
                db=db,
                retrieved_chunks=all_chunks,
            )
        except CitationServiceError as exc:
            logger.exception("Citation persistence failed in agent execution")
            raise AgentPersistenceError("Failed to persist knowledge citations.") from exc

    return DualKBEvidence(
        kb_a_chunks=kb_a_chunks,
        kb_b_chunks=kb_b_chunks,
        all_chunks=all_chunks,
        citations=citations,
        assessment=assessment,
        notes=notes,
    )


def build_agent_evidence_prompt(
    user_context: str,
    chunks: List[RetrievedChunk],
    *,
    external_prompt_block: Optional[str] = None,
) -> Tuple[str, int]:
    """Wrap retrieved chunks (and optional external web evidence) in sanitized untrusted delimiters."""
    combined_context = user_context
    if external_prompt_block and external_prompt_block.strip():
        combined_context = f"{user_context.rstrip()}\n\n{external_prompt_block.strip()}"
    return knowledge_rag_service.build_grounded_prompt(combined_context, chunks)


def get_unified_product_context_for_agent(
    db: Session,
    *,
    product_id: Optional[UUID] = None,
    job_id: Optional[UUID] = None,
    unified_context: Optional[Dict[str, Any]] = None,
    target_locations: Optional[List[Dict[str, Any]]] = None,
    include_external_research: bool = False,
) -> Optional[Dict[str, Any]]:
    """Return pre-built unified context (explicit or active pipeline ContextVar) before falling back to DB build."""
    if isinstance(unified_context, dict) and unified_context.get("product_id"):
        return unified_context
    active_ctx = _ACTIVE_UNIFIED_CONTEXT.get()
    if isinstance(active_ctx, dict) and active_ctx.get("product_id"):
        if product_id is None or str(active_ctx.get("product_id")) == str(product_id):
            return active_ctx
    if product_id is None:
        return None
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        return None
    job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first() if job_id else None
    from ..services.product_context_service import build_unified_product_context

    return build_unified_product_context(
        db,
        product=product,
        job=job,
        target_locations=target_locations,
        include_external_research=include_external_research,
    )


def format_unified_context_for_agent(unified_context: Optional[Dict[str, Any]]) -> str:
    """Render compact, deduplicated, provenance-preserving product context for all 10 agents."""
    if not isinstance(unified_context, dict) or not unified_context:
        return ""
    lines: List[str] = [
        f"AUTHORITATIVE PRODUCT CONTEXT (status={unified_context.get('profile_status', 'DRAFT')}, version={unified_context.get('profile_version', '1')}):"
    ]
    field_sources = unified_context.get("field_sources") or {}
    seen_keys: set[str] = set()

    def _compact_val(val: Any, limit: int = 140) -> str:
        s = re.sub(r"\s+", " ", str(val)).strip()
        return s[:limit] + ("..." if len(s) > limit else "")

    def _with_prov(key: str, val: Any) -> str:
        fs = field_sources.get(key) if isinstance(field_sources, dict) else None
        prov = fs.get("authoritative_provenance") if isinstance(fs, dict) else None
        cval = _compact_val(val)
        return f"{key}={cval} [{prov}]" if prov else f"{key}={cval}"

    def _collect_facts(raw: Dict[str, Any], max_items: int) -> List[str]:
        out: List[str] = []
        for k, v in raw.items():
            norm = str(k).strip().lower()
            if not norm or norm in seen_keys or v is None or v == "":
                continue
            seen_keys.add(norm)
            out.append(_with_prov(k, v))
            if len(out) >= max_items:
                break
        return out

    confirmed = unified_context.get("confirmed_facts") or {}
    if confirmed:
        items = _collect_facts(confirmed, 16)
        if items:
            lines.append(f"- User-Confirmed Facts: {'; '.join(items)}")
    approved = unified_context.get("approved_extracted_facts") or {}
    if approved:
        items = _collect_facts(approved, 10)
        if items:
            lines.append(f"- Document-Verified / Approved Facts: {'; '.join(items)}")
    unconfirmed = unified_context.get("unconfirmed_extracted_facts") or {}
    if unconfirmed:
        items = _collect_facts(unconfirmed, 10)
        if items:
            lines.append(f"- Extracted Facts (awaiting review; preserve provenance): {'; '.join(items)}")
    comm = unified_context.get("commercial_financials") or {}
    if isinstance(comm, dict) and comm:
        c_curr = comm.get("currency")
        mc_raw = comm.get("manufacturing_cost")
        wp_raw = comm.get("wholesale_price")
        rp_raw = comm.get("retail_price")
        mfg = comm.get("manufacturing_cost_amount")
        if mfg is None:
            mfg = mc_raw.get("original_amount") if isinstance(mc_raw, dict) else mc_raw
        whs = comm.get("wholesale_price_amount")
        if whs is None:
            whs = wp_raw.get("original_amount") if isinstance(wp_raw, dict) else wp_raw
        ret = comm.get("retail_price_amount")
        if ret is None:
            ret = rp_raw.get("original_amount") if isinstance(rp_raw, dict) else rp_raw
        fin_parts = [f"currency={c_curr}"] if c_curr else []
        if mfg is not None:
            fin_parts.append(f"manufacturing_cost={mfg}")
        if whs is not None:
            fin_parts.append(f"wholesale_price={whs}")
        if ret is not None:
            fin_parts.append(f"retail_price={ret}")
        if fin_parts:
            lines.append(f"- Authoritative Commercial Financials: {', '.join(fin_parts)}")
    custom = unified_context.get("custom_attributes") or []
    if custom:
        c_parts = []
        for attr in custom:
            if isinstance(attr, dict):
                nm = attr.get("name") or attr.get("label") or attr.get("key")
                val = attr.get("value")
                norm = str(nm or "").strip().lower()
                if nm and val is not None and norm not in seen_keys:
                    seen_keys.add(norm)
                    tier = attr.get("authoritative_provenance") or attr.get("provenance_tier") or attr.get("source") or "UNKNOWN"
                    c_parts.append(f"{nm}={_compact_val(val, 100)} [{tier}]")
                    if len(c_parts) >= 10:
                        break
        if c_parts:
            lines.append(f"- Custom Domain Attributes: {'; '.join(c_parts)}")
    contradictions = unified_context.get("contradictions") or []
    if contradictions:
        c_labels = [str(c.get("label") or c.get("field") or "unknown") for c in contradictions[:6] if isinstance(c, dict)]
        lines.append(f"- Unresolved Contradictions (do NOT silently resolve): {', '.join(c_labels)}")
    missing = unified_context.get("missing_information") or []
    if missing:
        lines.append(f"- Missing Information (do NOT invent): {', '.join(str(m) for m in missing[:10])}")
    img_intel = unified_context.get("image_intelligence") or {}
    views_ok = 0
    if isinstance(img_intel, dict) and img_intel.get("uploaded_images_count"):
        views_ok = int(img_intel.get("views_succeeded") or 0)
        obs = img_intel.get("direct_visual_observations") or img_intel.get("visually_observed_attributes") or []
        discs = img_intel.get("document_discrepancies") or []
        lines.append(
            f"- Image Intelligence (provider={img_intel.get('processing_provider')}, model={img_intel.get('selected_vision_model')}, "
            f"status={img_intel.get('processing_status')}, views={views_ok}/{img_intel.get('views_detected')}): "
            f"Direct visual={'; '.join(str(x)[:80] for x in obs[:4]) or 'none'}; "
            f"Doc-vs-Image discrepancies={len(discs)}"
        )
    img_notes = unified_context.get("image_notes") or []
    if img_notes and views_ok == 0:
        lines.append(f"- Uploaded Imagery Notes: {' | '.join(str(n)[:120] for n in img_notes[:2])}")
    manifests = unified_context.get("extraction_manifest") or []
    if manifests:
        m_parts = [
            f"{m.get('original_filename')}({m.get('file_type')}: {m.get('processing_status')}, pages/sheets={m.get('total_pages_or_sheets')}, tables={m.get('extracted_table_count')})"
            for m in manifests[:2]
            if isinstance(m, dict)
        ]
        if m_parts:
            lines.append(f"- Extraction Manifests: {'; '.join(m_parts)}")
    doc_excerpts = unified_context.get("document_excerpts") or []
    if doc_excerpts:
        ex_parts = [
            f"{d.get('filename', 'doc')}: {_compact_val(d.get('excerpt') or '', 150)}"
            for d in doc_excerpts[:2]
            if isinstance(d, dict) and d.get("excerpt")
        ]
        if ex_parts:
            lines.append(f"- Uploaded Document Excerpts: {' | '.join(ex_parts)}")
    return "\n".join(lines)


class ExternalResearchSourceRecord(BaseModel):
    """Standardized external source record persisted in agent external_research_notes."""

    title: str
    url: str
    publisher: str = ""
    published_date: Optional[str] = None
    retrieved_at: str = ""
    relevant_claim: str = ""
    snippet: str = ""
    source_classification: str = "GENERAL_WEB"
    authority_category: str = "GENERAL_WEB"
    source_type: str = "GENERAL_WEB"
    quality_label: str = "UNVERIFIED"
    quality_score: float = 0.0
    relevance: str = ""
    verification_state: str = "SEARCH_RESULT_ONLY"
    verification_status: str = "EXTERNAL_UNVERIFIED_SNIPPET"
    url_valid: bool = True
    freshness_status: str = "UNKNOWN_DATE"
    freshness_note: str = ""
    retrieval_age_days: Optional[int] = None
    country: Optional[str] = None
    limitations: List[str] = Field(default_factory=list)


class ExternalResearchEvidence(BaseModel):
    """Standardized external research evidence bundle across all 10 agents."""

    status: str
    query: str
    retrieved_at: str = ""
    cached: bool = False
    warnings: List[str] = Field(default_factory=list)
    evidence_limitations: List[str] = Field(default_factory=list)
    stale_source_count: int = 0
    unknown_date_count: int = 0
    missing_url_count: int = 0
    invalid_url_count: int = 0
    independent_publisher_count: int = 0
    high_quality_count: int = 0
    medium_quality_count: int = 0
    low_quality_count: int = 0
    unverified_count: int = 0
    contradiction_detected: bool = False
    sources: List[ExternalResearchSourceRecord] = Field(default_factory=list)


def collect_external_web_evidence(
    agent_role: str,
    *,
    product_name: Optional[str],
    category: Optional[str] = None,
    location: Optional[str] = None,
    country: str = "India",
    key_terms: Optional[List[str]] = None,
    max_results: int = 3,
) -> Tuple[str, Dict[str, Any]]:
    """Execute role-scoped web research via shared Tavily tool and format prompt + standardized metadata."""
    from ..services.geography_service import infer_target_country

    resolved_country = infer_target_country(location, default=country or "India")
    bundle: ExternalResearchBundle = research_for_agent_role(
        agent_role,
        product_name=product_name,
        category=category,
        location=location,
        country=resolved_country,
        key_terms=key_terms,
        max_results=max_results,
    )
    records = [
        ExternalResearchSourceRecord(
            title=r.title,
            url=r.url,
            publisher=r.publisher,
            published_date=r.published_date,
            retrieved_at=r.retrieved_at,
            relevant_claim=r.snippet[:320],
            snippet=r.snippet[:280],
            source_classification=r.authority_category,
            authority_category=r.authority_category,
            source_type=r.source_type,
            quality_label=r.quality_label,
            quality_score=r.quality_score,
            relevance=r.relevance_note,
            verification_state=r.verification_state,
            verification_status=r.verification_status,
            url_valid=r.url_valid,
            freshness_status=r.freshness_status,
            freshness_note=r.freshness_note,
            retrieval_age_days=r.retrieval_age_days,
            country=getattr(r, "country", None) or resolved_country,
            limitations=list(r.limitations),
        )
        for r in bundle.results
    ]
    evidence_obj = ExternalResearchEvidence(
        status=bundle.status,
        query=bundle.query,
        retrieved_at=bundle.retrieved_at,
        cached=bundle.cached,
        warnings=list(bundle.warnings),
        evidence_limitations=list(bundle.evidence_limitations),
        stale_source_count=bundle.stale_source_count,
        unknown_date_count=bundle.unknown_date_count,
        missing_url_count=bundle.missing_url_count,
        invalid_url_count=bundle.invalid_url_count,
        independent_publisher_count=bundle.independent_publisher_count,
        high_quality_count=bundle.high_quality_count,
        medium_quality_count=bundle.medium_quality_count,
        low_quality_count=bundle.low_quality_count,
        unverified_count=bundle.unverified_count,
        contradiction_detected=bundle.contradiction_detected,
        sources=records,
    )
    meta: Dict[str, Any] = evidence_obj.model_dump()
    if not bundle.results:
        return "", meta

    rows = []
    for idx, r in enumerate(bundle.results, start=1):
        rows.append(
            f"[EXT-{idx}] ({r.authority_category} | Quality={r.quality_label} | {r.verification_state} | {r.freshness_status}) {r.title} | "
            f"Publisher: {r.publisher} | Published: {r.published_date or 'unknown'} | "
            f"URL: {r.url} | Retrieved: {r.retrieved_at}\n"
            f"Snippet: {str(r.snippet or '')[:320]}"
        )
    block = (
        f"EXTERNAL_WEB_EVIDENCE (role={agent_role}, query={bundle.query}, status={bundle.status}):\n"
        + "\n\n".join(rows)
    )
    return block, meta


def build_enriched_agent_prompt(
    db: Session,
    *,
    agent_role: str,
    user_context: str,
    chunks: List[RetrievedChunk],
    product_id: Optional[UUID] = None,
    job_id: Optional[UUID] = None,
    product_name: Optional[str] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    country: str = "India",
    product_profile: Optional[Any] = None,
    warnings: Optional[List[str]] = None,
    max_external_results: int = 3,
    precollected_external: Optional[Tuple[str, Dict[str, Any]]] = None,
    unified_context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, int, Dict[str, Any]]:
    """Enrich an agent prompt with unified product intelligence and role-scoped web research."""
    unified_ctx = get_unified_product_context_for_agent(
        db,
        product_id=product_id,
        job_id=job_id,
        unified_context=unified_context,
    )
    enriched_context = user_context.rstrip()
    key_terms: List[str] = []

    uc_block = format_unified_context_for_agent(unified_ctx)
    custom_attrs_for_domain: List[Dict[str, Any]] = []
    if uc_block:
        enriched_context = f"{enriched_context}\n\n{uc_block}"
        for attr in (unified_ctx or {}).get("custom_attributes") or []:
            if isinstance(attr, dict) and attr.get("name"):
                custom_attrs_for_domain.append(attr)
                key_terms.append(str(attr["name"]))
    elif product_profile is not None:
        identity = getattr(product_profile, "product_profile", None)
        if identity is not None:
            custom_attrs = getattr(identity, "custom_attributes", None) or {}
            if isinstance(custom_attrs, dict) and custom_attrs:
                c_line = "; ".join(f"{k}={v}" for k, v in list(custom_attrs.items())[:12])
                enriched_context = f"{enriched_context}\n\nCUSTOM DOMAIN ATTRIBUTES: {c_line}"
                for k, v in list(custom_attrs.items())[:4]:
                    custom_attrs_for_domain.append({"name": str(k), "value": str(v)})
                    key_terms.append(str(k))
            missing = getattr(identity, "missing_information", None) or []
            if missing:
                enriched_context = (
                    f"{enriched_context}\nMISSING PRODUCT INFO (do NOT invent): {', '.join(str(m) for m in missing[:10])}"
                )
            contradictions = getattr(identity, "contradictions", None) or []
            if contradictions:
                c_labels = [str(c.get("label") or c.get("field") or "") for c in contradictions[:6] if isinstance(c, dict)]
                enriched_context = f"{enriched_context}\nUNRESOLVED CONTRADICTIONS: {', '.join(c_labels)}"

    from ..services.geography_service import infer_target_country
    from ..services.product_domain_service import classify_product_domain, get_domain_research_dimensions

    resolved_country = infer_target_country(location, default=country or "India")
    domain_spec = classify_product_domain(
        product_name=product_name,
        category=category,
    )
    enriched_context = (
        f"{enriched_context}\n\n"
        f"PRODUCT DOMAIN GUARDRAIL ({domain_spec.domain_label} | Target={resolved_country}): "
        f"{domain_spec.unnecessary_change_guardrail} "
        f"Respect target country rules for {resolved_country} (do NOT impose unrelated domestic laws or fabricate statistics)."
    )
    domain_terms = get_domain_research_dimensions(
        product_name=product_name,
        category=category,
        custom_attributes=custom_attrs_for_domain,
        target_country=resolved_country,
    )
    for dt in domain_terms:
        if dt and dt not in key_terms:
            key_terms.append(dt)

    if precollected_external is not None:
        ext_block, ext_meta = precollected_external
    else:
        ext_block, ext_meta = collect_external_web_evidence(
            agent_role,
            product_name=product_name,
            category=category,
            location=location,
            country=resolved_country,
            key_terms=key_terms[:5] or None,
            max_results=max_external_results,
        )
    if warnings is not None and ext_meta.get("status") not in (None, "DISABLED", "API_KEY_MISSING"):
        for w in ext_meta.get("warnings") or []:
            if w and w not in warnings:
                warnings.append(w)

    prompt_text, signals = build_agent_evidence_prompt(
        enriched_context,
        chunks,
        external_prompt_block=ext_block,
    )
    return prompt_text, signals, ext_meta


def merge_external_research_notes(
    existing: Optional[Dict[str, Any]],
    incoming: Optional[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Consolidate external research notes across multi-location calls without duplicate URLs."""
    if not incoming:
        return existing
    if not existing:
        return dict(incoming)
    merged = dict(existing)
    seen_urls = {
        normalize_external_url(str(s.get("url") or ""))
        for s in merged.get("sources") or []
        if isinstance(s, dict) and s.get("url")
    }
    sources = list(merged.get("sources") or [])
    for src in incoming.get("sources") or []:
        if not isinstance(src, dict):
            continue
        u = normalize_external_url(str(src.get("url") or ""))
        if u and u not in seen_urls:
            seen_urls.add(u)
            sources.append(src)
    merged["sources"] = sources
    if sources:
        merged["status"] = "OK"
    merged["stale_source_count"] = sum(1 for s in sources if s.get("freshness_status") == "POTENTIALLY_OUTDATED")
    merged["unknown_date_count"] = sum(1 for s in sources if s.get("freshness_status") == "UNKNOWN_DATE")
    merged["missing_url_count"] = max(int(merged.get("missing_url_count") or 0), int(incoming.get("missing_url_count") or 0))
    merged["invalid_url_count"] = max(int(merged.get("invalid_url_count") or 0), int(incoming.get("invalid_url_count") or 0))
    merged["independent_publisher_count"] = len({str(s.get("publisher") or "").lower() for s in sources if s.get("publisher")})
    merged["high_quality_count"] = sum(1 for s in sources if s.get("quality_label") == "HIGH")
    merged["medium_quality_count"] = sum(1 for s in sources if s.get("quality_label") == "MEDIUM")
    merged["low_quality_count"] = sum(1 for s in sources if s.get("quality_label") == "LOW")
    merged["unverified_count"] = sum(1 for s in sources if s.get("quality_label") == "UNVERIFIED")
    combined_conflict = bool(merged.get("contradiction_detected") or incoming.get("contradiction_detected"))
    warns = list(merged.get("warnings") or [])
    for w in incoming.get("warnings") or []:
        if w and w not in warns:
            warns.append(w)
    lims = list(merged.get("evidence_limitations") or [])
    for lim in incoming.get("evidence_limitations") or []:
        if lim and lim not in lims:
            lims.append(lim)
    if not combined_conflict and len(sources) >= 2:
        from ..tools.web_research import ExternalResearchResult, _detect_external_contradictions

        pseudo_results = [
            ExternalResearchResult(
                title=str(s.get("title") or ""),
                url=str(s.get("url") or ""),
                snippet=str(s.get("snippet") or s.get("relevant_claim") or ""),
                publisher=str(s.get("publisher") or ""),
            )
            for s in sources
            if isinstance(s, dict)
        ]
        found_c, c_msg = _detect_external_contradictions(pseudo_results)
        if found_c:
            combined_conflict = True
            if c_msg and c_msg not in warns:
                warns.append(c_msg)
            if c_msg and c_msg not in lims:
                lims.append(c_msg)
    merged["contradiction_detected"] = combined_conflict
    merged["warnings"] = warns
    merged["evidence_limitations"] = lims
    return merged


def build_agent_execution_provenance(
    *,
    agent_name: Optional[str] = None,
    execution_mode: AgentExecutionMode,
    llm_used: bool,
    llm_fallback_reason: Optional[str] = None,
    llm_trace: Optional[Dict[str, Any]] = None,
    kb_chunks_count: int = 0,
    kb_independent_count: int = 0,
    kb_confidence: Optional[str] = None,
    kb_stale_count: int = 0,
    kb_contradiction: bool = False,
    external_notes: Optional[Dict[str, Any]] = None,
    uses_deterministic_rules: bool = True,
    partial_llm_fallback: bool = False,
    human_review_required: bool = False,
) -> AgentExecutionProvenance:
    """Compute standardized execution provenance and separated reliability labels."""
    trace = dict(llm_trace or _LAST_AGENT_LLM_TRACE.get() or {})
    _LAST_AGENT_LLM_TRACE.set(None)
    if execution_mode == AgentExecutionMode.INSUFFICIENT_EVIDENCE and not llm_fallback_reason and not llm_used:
        llm_attempted = False
        llm_succeeded = False
        llm_provider = None
        llm_model = None
        primary_provider = trace.get("primary_provider")
        actual_provider = None
        actual_model = None
    else:
        llm_attempted = bool(trace.get("llm_attempted", llm_used or bool(llm_fallback_reason)))
        llm_succeeded = bool(llm_used and trace.get("llm_succeeded", llm_used))
        llm_provider = trace.get("llm_provider") if llm_attempted else None
        llm_model = trace.get("llm_model") if llm_attempted else None
        primary_provider = trace.get("primary_provider") if llm_attempted else None
        actual_provider = (trace.get("actual_provider_used") or llm_provider) if llm_succeeded else None
        actual_model = (trace.get("actual_model") or llm_model) if llm_succeeded else None

    attempt_count = int(trace.get("attempt_count") or (1 if llm_attempted and not trace.get("cached") else 0))
    req_tokens = trace.get("request_token_estimate")
    resp_tokens = trace.get("response_token_usage")
    tot_tokens = trace.get("total_token_usage")
    resp_status = trace.get("response_status")
    retry_reason = trace.get("retry_reason")

    fallback_used = bool(
        partial_llm_fallback
        or (llm_attempted and not llm_succeeded)
        or execution_mode == AgentExecutionMode.DETERMINISTIC_FALLBACK
    )
    reason = llm_fallback_reason or (trace.get("error_summary") if fallback_used else None)

    ext = external_notes if isinstance(external_notes, dict) else {}
    ext_sources = [s for s in (ext.get("sources") or []) if isinstance(s, dict)]
    ext_high = sum(1 for s in ext_sources if s.get("quality_label") == "HIGH")
    ext_med = sum(1 for s in ext_sources if s.get("quality_label") == "MEDIUM")
    ext_low = sum(1 for s in ext_sources if s.get("quality_label") == "LOW")
    ext_unver = sum(1 for s in ext_sources if s.get("quality_label") == "UNVERIFIED")
    ext_indep = len({str(s.get("publisher") or "").lower() for s in ext_sources if s.get("publisher")})
    ext_contradiction = bool(ext.get("contradiction_detected"))
    ext_stale = int(ext.get("stale_source_count") or 0)

    # Treat KB-A/KB-B chunks cleanly: retrieved chunks with known docs are medium/high according to kb_confidence
    kb_high = 0
    kb_med = 0
    kb_low = 0
    if kb_independent_count > 0:
        if str(kb_confidence) == "HIGH" and kb_stale_count == 0 and not kb_contradiction:
            kb_high = kb_independent_count
        elif str(kb_confidence) in {"HIGH", "MEDIUM"}:
            kb_med = kb_independent_count
        else:
            kb_low = kb_independent_count

    total_sources = len(ext_sources) + kb_chunks_count
    total_indep = ext_indep + kb_independent_count
    high_cnt = ext_high + kb_high
    med_cnt = ext_med + kb_med
    low_cnt = ext_low + kb_low
    unver_cnt = ext_unver

    # Determine controlled Section 7 execution_mode
    if execution_mode == AgentExecutionMode.INSUFFICIENT_EVIDENCE:
        prov_mode = ExecutionProvenanceMode.INSUFFICIENT_EVIDENCE
    elif llm_succeeded and (partial_llm_fallback or fallback_used):
        prov_mode = ExecutionProvenanceMode.LLM_WITH_DETERMINISTIC_FALLBACK
    elif llm_succeeded:
        prov_mode = ExecutionProvenanceMode.LLM_GENERATED
    elif llm_attempted and not llm_succeeded:
        prov_mode = ExecutionProvenanceMode.DETERMINISTIC_FALLBACK
    elif uses_deterministic_rules:
        prov_mode = ExecutionProvenanceMode.RULE_BASED
    else:
        prov_mode = ExecutionProvenanceMode.DETERMINISTIC_FALLBACK

    quota_exhausted = bool(trace.get("quota_exhausted") or trace.get("daily_quota_exhausted"))
    cached_ai_used = bool(trace.get("cached")) and llm_succeeded
    if not quota_exhausted and reason:
        rlow = str(reason).lower()
        quota_exhausted = any(tok in rlow for tok in ("quota", "429", "rate limit", "rate_limit", "resource_exhausted", "cooldown"))

    if execution_mode == AgentExecutionMode.INSUFFICIENT_EVIDENCE and not quota_exhausted:
        prov_status = "INSUFFICIENT_EVIDENCE"
        final_mode = "INSUFFICIENT_EVIDENCE"
    elif quota_exhausted and not llm_succeeded:
        prov_status = "PROVIDER_QUOTA_EXHAUSTED"
        final_mode = "DETERMINISTIC_FALLBACK"
    elif cached_ai_used:
        prov_status = "CACHED_AI_GENERATED"
        final_mode = "CACHED_LLM"
    elif llm_succeeded:
        prov_status = "LIVE_AI_GENERATED"
        final_mode = "LIVE_LLM"
    elif execution_mode == AgentExecutionMode.INSUFFICIENT_EVIDENCE:
        prov_status = "INSUFFICIENT_EVIDENCE"
        final_mode = "INSUFFICIENT_EVIDENCE"
    elif not llm_attempted and prov_mode == ExecutionProvenanceMode.RULE_BASED:
        prov_status = "DETERMINISTIC_FALLBACK"
        final_mode = "RULE_BASED"
    else:
        prov_status = "DETERMINISTIC_FALLBACK"
        final_mode = "DETERMINISTIC_FALLBACK"

    # Separated Concept 1: source_quality (HIGH | MEDIUM | LOW | UNVERIFIED)
    if total_sources == 0:
        source_quality = "UNVERIFIED"
    elif high_cnt >= 2 and not kb_contradiction and not ext_contradiction:
        source_quality = "HIGH"
    elif high_cnt >= 1 or med_cnt >= 1:
        source_quality = "MEDIUM" if (ext_indep + kb_independent_count) < 2 or kb_contradiction or ext_contradiction else (
            "HIGH" if high_cnt >= 1 and (ext_indep + kb_independent_count) >= 2 and kb_stale_count == 0 else "MEDIUM"
        )
    elif low_cnt >= 1:
        source_quality = "LOW"
    else:
        source_quality = "UNVERIFIED"

    # Separated Concept 2: analysis_confidence (HIGH | MEDIUM | LOW | INSUFFICIENT)
    has_conflict = bool(kb_contradiction or ext_contradiction)
    if execution_mode == AgentExecutionMode.INSUFFICIENT_EVIDENCE or total_sources == 0:
        analysis_confidence = "INSUFFICIENT"
    elif source_quality == "HIGH" and total_indep >= 2 and not has_conflict:
        analysis_confidence = "HIGH"
    elif source_quality in {"HIGH", "MEDIUM"}:
        analysis_confidence = "LOW" if has_conflict and total_indep < 2 else "MEDIUM"
    else:
        analysis_confidence = "LOW"

    # Separated Concept 3: recommendation_reliability (HIGH | MEDIUM | LOW | INSUFFICIENT)
    if analysis_confidence == "INSUFFICIENT":
        rec_reliability = "INSUFFICIENT"
    elif human_review_required or has_conflict or (ext_stale > 0 and source_quality != "HIGH"):
        rec_reliability = "LOW" if analysis_confidence == "LOW" or (source_quality in {"LOW", "UNVERIFIED"}) else "MEDIUM"
    elif analysis_confidence == "HIGH" and total_indep >= 2 and not fallback_used:
        rec_reliability = "HIGH"
    elif analysis_confidence in {"HIGH", "MEDIUM"}:
        rec_reliability = "MEDIUM"
    else:
        rec_reliability = "LOW"

    return AgentExecutionProvenance(
        agent_name=agent_name,
        execution_mode=prov_mode,
        final_execution_mode=final_mode,
        provenance_status=prov_status,
        primary_provider=primary_provider,
        actual_provider_used=actual_provider,
        actual_model=actual_model,
        llm_provider=llm_provider,
        llm_model=llm_model,
        attempt_count=attempt_count,
        request_token_estimate=req_tokens,
        response_token_usage=resp_tokens,
        total_token_usage=tot_tokens,
        response_status=resp_status,
        retry_reason=retry_reason,
        llm_attempted=llm_attempted,
        llm_succeeded=llm_succeeded,
        cached_ai_used=cached_ai_used,
        provider_quota_exhausted=quota_exhausted and not llm_succeeded,
        fallback_used=fallback_used,
        fallback_reason=reason,
        external_research_used=bool(ext.get("status") == "OK" and len(ext_sources) > 0),
        knowledge_base_used=kb_chunks_count > 0,
        source_count=total_sources,
        independent_source_count=total_indep,
        high_quality_source_count=high_cnt,
        medium_quality_source_count=med_cnt,
        low_quality_source_count=low_cnt,
        unverified_source_count=unver_cnt,
        source_quality=source_quality,
        analysis_confidence=analysis_confidence,
        recommendation_reliability=rec_reliability,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


def apply_execution_provenance(
    output: Any,
    *,
    kb_chunks_count: int = 0,
    kb_independent_count: int = 0,
    kb_confidence: Optional[str] = None,
    kb_stale_count: int = 0,
    kb_contradiction: bool = False,
    uses_deterministic_rules: bool = True,
    partial_llm_fallback: bool = False,
    human_review_required: bool = False,
    enforce_confidence_cap: bool = True,
) -> Any:
    """Populate output.execution_provenance and enforce conservative confidence bounds across all 10 agents."""
    exec_meta = getattr(output, "execution", None)
    if exec_meta is None:
        return output
    ext_notes = getattr(output, "external_research_notes", None)
    prov = build_agent_execution_provenance(
        agent_name=exec_meta.agent_name,
        execution_mode=exec_meta.execution_mode,
        llm_used=bool(exec_meta.llm_used),
        llm_fallback_reason=exec_meta.llm_fallback_reason,
        kb_chunks_count=kb_chunks_count,
        kb_independent_count=kb_independent_count,
        kb_confidence=kb_confidence,
        kb_stale_count=kb_stale_count,
        kb_contradiction=kb_contradiction,
        external_notes=ext_notes,
        uses_deterministic_rules=uses_deterministic_rules,
        partial_llm_fallback=partial_llm_fallback,
        human_review_required=human_review_required,
    )
    if enforce_confidence_cap and hasattr(output, "confidence"):
        cur = getattr(output, "confidence", None)
        ext_dict = ext_notes if isinstance(ext_notes, dict) else {}
        ext_conflict = bool(ext_dict.get("contradiction_detected"))
        ext_sources = ext_dict.get("sources") or []
        if isinstance(cur, EvidenceConfidence):
            if kb_chunks_count == 0 and ext_sources:
                # External-only evidence cannot earn HIGH unless multi-publisher HIGH-quality authoritative
                if prov.high_quality_source_count == 0 or prov.source_quality in {"LOW", "UNVERIFIED"}:
                    if cur in {EvidenceConfidence.HIGH, EvidenceConfidence.MEDIUM}:
                        setattr(output, "confidence", EvidenceConfidence.LOW)
                elif prov.independent_source_count < 2 and cur == EvidenceConfidence.HIGH:
                    setattr(output, "confidence", EvidenceConfidence.MEDIUM)
            if (kb_contradiction or ext_conflict) and getattr(output, "confidence", None) == EvidenceConfidence.HIGH:
                setattr(output, "confidence", EvidenceConfidence.MEDIUM)
            # Re-align provenance analysis/rec confidence with final output confidence floor
            final_conf = getattr(output, "confidence", None)
            if isinstance(final_conf, EvidenceConfidence) and final_conf == EvidenceConfidence.LOW:
                if prov.analysis_confidence in {"HIGH", "MEDIUM"}:
                    prov.analysis_confidence = "LOW"
                if prov.recommendation_reliability in {"HIGH", "MEDIUM"}:
                    prov.recommendation_reliability = "LOW"

    val_issues: List[str] = []
    if prov.provenance_status == "INSUFFICIENT_EVIDENCE":
        val_issues.append("Insufficient KB or external evidence to substantiate conclusions.")
    if prov.fallback_used and not prov.llm_succeeded:
        val_issues.append(f"Deterministic fallback active ({prov.fallback_reason or 'provider unavailable'}).")
    if prov.source_quality in ("LOW", "UNVERIFIED") and prov.source_count > 0:
        val_issues.append(f"External/KB source quality is {prov.source_quality} ({prov.high_quality_source_count} high-quality sources).")
    prov.validation_issues = val_issues
    if prov.provenance_status == "INSUFFICIENT_EVIDENCE":
        prov.validation_status = "INSUFFICIENT_EVIDENCE"
    elif prov.fallback_used and not prov.llm_succeeded:
        prov.validation_status = "FALLBACK_ONLY"
    elif val_issues:
        prov.validation_status = "PASSED_WITH_WARNINGS"
    else:
        prov.validation_status = "PASSED"

    exec_meta.execution_provenance = prov
    if hasattr(output, "execution_provenance"):
        setattr(output, "execution_provenance", prov)
    return output


def build_agent_chat_prompt(
    system_prompt: str,
    user_context: str,
    chunks: List[RetrievedChunk],
) -> Tuple[str, str, int]:
    """Build sanitized system + user prompt strings via LangChain ChatPromptTemplate."""
    grounded_prompt, signals = build_agent_evidence_prompt(user_context, chunks)
    template = ChatPromptTemplate.from_messages(
        [
            ("system", "{system_instructions}"),
            ("human", "{grounded_prompt}"),
        ]
    )
    messages = template.format_messages(
        system_instructions=system_prompt,
        grounded_prompt=grounded_prompt,
    )
    return str(messages[0].content), str(messages[1].content), signals


def validate_llm_cited_chunks(
    cited_chunk_ids: List[str],
    chunks: List[RetrievedChunk],
) -> Tuple[List[str], bool]:
    """Filter cited chunk IDs returned by an LLM against actually retrieved chunks."""
    valid_ids = {str(ch.chunk_id) for ch in chunks}
    filtered = [cid for cid in (cited_chunk_ids or []) if cid in valid_ids]
    had_unverified = any(cid not in valid_ids for cid in (cited_chunk_ids or []))
    return filtered, had_unverified


def build_agent_kb_tools(
    db: Session,
    *,
    owner_id: Optional[UUID] = None,
):
    """Create LangChain @tool wrappers over KB-A and KB-B retrieval scoped to owner_id."""

    @tool("search_regional_regulatory_kb")
    def search_regional_regulatory_kb(query: str, state: Optional[str] = None, country: Optional[str] = None) -> List[Dict[str, Any]]:
        """Search KB-A for regional consumer, cultural, geographic, and regulatory evidence."""
        res = knowledge_retrieval_service.retrieve_knowledge(
            db=db,
            query_spec=RetrievalQuery(
                query=query,
                knowledge_types=[KnowledgeBaseType.KB_A],
                limit=5,
                state=state,
                country=country,
                owner_id=owner_id,
            ),
        )
        return [
            {
                "chunk_id": str(c.chunk_id),
                "document_title": c.document_title,
                "source_url": c.source_url,
                "score": c.final_score,
                "content": c.content[:400],
            }
            for c in res.results
        ]

    @tool("search_product_analog_kb")
    def search_product_analog_kb(query: str, state: Optional[str] = None, country: Optional[str] = None) -> List[Dict[str, Any]]:
        """Search KB-B for historical product expansion analogs and pricing case studies."""
        res = knowledge_retrieval_service.retrieve_knowledge(
            db=db,
            query_spec=RetrievalQuery(
                query=query,
                knowledge_types=[KnowledgeBaseType.KB_B],
                limit=5,
                state=state,
                country=country,
                owner_id=owner_id,
            ),
        )
        return [
            {
                "chunk_id": str(c.chunk_id),
                "document_title": c.document_title,
                "source_url": c.source_url,
                "score": c.final_score,
                "content": c.content[:400],
            }
            for c in res.results
        ]

    return [search_regional_regulatory_kb, search_product_analog_kb]


def invoke_agent_llm(
    *,
    prompt: str,
    schema: Type[T],
    system_prompt: str,
) -> Tuple[Optional[T], Optional[str]]:
    """Invoke structured LLM output with safe fallback and provenance trace recording."""
    llm_service.clear_last_llm_invocation_trace()
    _LAST_AGENT_LLM_TRACE.set({"llm_attempted": True, "llm_succeeded": False})
    try:
        result = llm_service.generate_structured_output(
            prompt=prompt,
            schema=schema,
            system=system_prompt,
            use_cache=None,
        )
        validated = result if isinstance(result, schema) else schema.model_validate(result)
        trace = llm_service.get_last_llm_invocation_trace() or {}
        req_est = trace.get("request_token_estimate") or max(1, (len(prompt) + len(system_prompt or "")) // 4)
        _LAST_AGENT_LLM_TRACE.set(
            {
                "llm_attempted": True,
                "llm_succeeded": True,
                "primary_provider": trace.get("primary_provider"),
                "actual_provider_used": trace.get("actual_provider_used") or trace.get("llm_provider"),
                "actual_model": trace.get("actual_model") or trace.get("llm_model"),
                "llm_provider": trace.get("llm_provider"),
                "llm_model": trace.get("llm_model"),
                "attempt_count": trace.get("attempt_count", 0 if trace.get("cached") else 1),
                "request_token_estimate": req_est,
                "response_token_usage": trace.get("response_token_usage"),
                "total_token_usage": trace.get("total_token_usage"),
                "response_status": trace.get("response_status") or ("CACHED_HIT" if trace.get("cached") else "OK"),
                "retry_reason": trace.get("retry_reason"),
                "cached": bool(trace.get("cached", False)),
                "quota_exhausted": bool(trace.get("quota_exhausted", False)),
                "daily_quota_exhausted": bool(trace.get("daily_quota_exhausted", False)),
                "fallback_used": bool(trace.get("fallback_used", False)),
                "error_summary": trace.get("error_summary"),
            }
        )
        return validated, None
    except (LLMServiceError, ValidationError, ValueError, TypeError) as exc:
        trace = llm_service.get_last_llm_invocation_trace() or {}
        req_est = trace.get("request_token_estimate") or max(1, (len(prompt) + len(system_prompt or "")) // 4)
        quota_flag = bool(
            trace.get("quota_exhausted")
            or trace.get("daily_quota_exhausted")
            or "quota" in str(exc).lower()
            or "daily limit" in str(exc).lower()
        )
        err_sum = trace.get("error_summary") or str(exc) or "LLM provider unavailable or returned invalid structured output."
        if quota_flag:
            reason_msg = f"Provider quota exhausted ({err_sum[:140]})."
        else:
            reason_msg = "LLM provider unavailable or returned invalid structured output."
        _LAST_AGENT_LLM_TRACE.set(
            {
                "llm_attempted": True,
                "llm_succeeded": False,
                "primary_provider": trace.get("primary_provider"),
                "actual_provider_used": trace.get("actual_provider_used"),
                "actual_model": trace.get("actual_model"),
                "llm_provider": trace.get("llm_provider"),
                "llm_model": trace.get("llm_model"),
                "attempt_count": trace.get("attempt_count", 1),
                "request_token_estimate": req_est,
                "response_token_usage": trace.get("response_token_usage"),
                "total_token_usage": trace.get("total_token_usage"),
                "response_status": trace.get("response_status") or ("QUOTA_EXHAUSTED" if quota_flag else "FAILED"),
                "retry_reason": trace.get("retry_reason"),
                "cached": False,
                "quota_exhausted": quota_flag,
                "daily_quota_exhausted": bool(trace.get("daily_quota_exhausted", False)),
                "fallback_used": True,
                "error_summary": err_sum,
            }
        )
        logger.warning("Agent LLM invocation fell back (%s): %s", schema.__name__, type(exc).__name__)
        return None, reason_msg
    except Exception as exc:
        req_est = max(1, (len(prompt) + len(system_prompt or "")) // 4)
        _LAST_AGENT_LLM_TRACE.set(
            {
                "llm_attempted": True,
                "llm_succeeded": False,
                "attempt_count": 1,
                "request_token_estimate": req_est,
                "response_status": "FAILED",
                "fallback_used": True,
                "error_summary": f"LLM execution failed ({type(exc).__name__}).",
            }
        )
        logger.exception("Unexpected error during agent LLM invocation")
        return None, f"LLM execution failed ({type(exc).__name__})."


def reset_last_agent_llm_trace() -> None:
    """Clear current contextvar LLM trace before starting an independent agent run."""
    _LAST_AGENT_LLM_TRACE.set(None)


def persist_agent_output(
    db: Session,
    *,
    job_id: UUID,
    agent_name: str,
    status: AgentExecutionStatus,
    output_data: Optional[Dict[str, Any]],
    confidence: Optional[str],
    rationale: Optional[str],
    error_message: Optional[str] = None,
    execution_metadata: Optional[Dict[str, Any]] = None,
    request_id: Optional[str] = None,
) -> AgentOutput:
    """Persist an AgentOutput row for an existing PipelineJob with retry deduplication."""
    job = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
    if job is None:
        raise AgentNotFoundError(f"PipelineJob {job_id} not found.")

    if request_id:
        existing_rows = (
            db.query(AgentOutput)
            .filter(AgentOutput.job_id == job_id, AgentOutput.agent_name == agent_name)
            .order_by(AgentOutput.created_at.desc())
            .all()
        )
        for row in existing_rows:
            if (row.execution_metadata or {}).get("request_id") == request_id:
                return row

    meta = dict(execution_metadata or {})
    if request_id:
        meta["request_id"] = request_id

    record = AgentOutput(
        job_id=job_id,
        agent_name=agent_name,
        status=status,
        output_data=output_data,
        confidence=confidence,
        rationale=rationale,
        error_message=error_message,
        execution_metadata=meta,
    )
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Failed to persist AgentOutput for job %s (%s)", job_id, agent_name)
        raise AgentPersistenceError("Failed to persist agent output.") from exc


class ExecutionTimer:
    """Simple monotonic timer for agent execution duration."""

    def __init__(self) -> None:
        self._start = time.perf_counter()

    def elapsed_ms(self) -> int:
        return max(0, int((time.perf_counter() - self._start) * 1000))
