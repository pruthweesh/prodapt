"""Deterministic evidence quality and confidence assessment service."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Optional, Set

from .knowledge_retrieval_service import RetrievedChunk

_STALE_DAYS_THRESHOLD = 365 * 5  # 5 years


class EvidenceConfidence(str, enum.Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INSUFFICIENT = "INSUFFICIENT"


@dataclass(frozen=True)
class EvidenceAssessment:
    """Deterministic assessment of retrieved evidence quality."""

    confidence: EvidenceConfidence
    heuristic_score: float
    independent_source_count: int
    total_chunks: int
    stale_source_count: int
    missing_date_count: int
    contradiction_detected: bool
    evidence_domains: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    summary: str = ""


def _detect_basic_contradiction(results: List[RetrievedChunk]) -> bool:
    """Heuristic check for opposing regulatory/factual signals across independent documents."""
    if len(results) < 2:
        return False
    positive_markers = ("is permitted", "is allowed", "approved", "exempt from", "no restriction")
    negative_markers = ("is prohibited", "is banned", "not permitted", "forbidden", "strictly prohibited")

    pos_docs: Set[str] = set()
    neg_docs: Set[str] = set()
    for item in results:
        text_lower = item.content.lower()
        doc_key = item.document_hash or str(item.document_id)
        if any(m in text_lower for m in positive_markers):
            pos_docs.add(doc_key)
        if any(m in text_lower for m in negative_markers):
            neg_docs.add(doc_key)

    # Contradiction only if two distinct sources express opposing signals
    return bool(pos_docs and neg_docs and (pos_docs != neg_docs or len(pos_docs | neg_docs) >= 2))


def assess_evidence(
    results: List[RetrievedChunk],
    *,
    reference_date: Optional[date] = None,
) -> EvidenceAssessment:
    """Assess evidence quality deterministically without fabricating statistical probabilities."""
    today = reference_date or date.today()

    if not results:
        return EvidenceAssessment(
            confidence=EvidenceConfidence.INSUFFICIENT,
            heuristic_score=0.0,
            independent_source_count=0,
            total_chunks=0,
            stale_source_count=0,
            missing_date_count=0,
            contradiction_detected=False,
            limitations=["The knowledge base does not contain enough reliable evidence for this query."],
            summary="No relevant evidence chunks were retrieved.",
        )

    # Deduplicate independent sources by content hash (multiple copies of same file = 1 source)
    # and by document_id when document_hash is absent.
    independent_keys: Set[str] = set()
    url_backed_keys: Set[str] = set()
    stale_sources: Set[str] = set()
    missing_date_sources: Set[str] = set()
    completeness_scores: List[float] = []
    domains: Set[str] = set()

    for item in results:
        source_key = item.document_hash or str(item.document_id)
        independent_keys.add(source_key)
        if item.source_url and item.source_url.strip():
            url_backed_keys.add(source_key)
        domains.add(item.knowledge_type.value)

        if item.effective_until is not None and item.effective_until < today:
            stale_sources.add(source_key)
        elif item.publication_date is not None:
            if (today - item.publication_date) > timedelta(days=_STALE_DAYS_THRESHOLD):
                stale_sources.add(source_key)
        else:
            missing_date_sources.add(source_key)

        fields_present = sum(
            1
            for val in (
                item.document_title,
                item.publisher or item.source_name,
                item.publication_date,
                item.category,
                item.source_url,
            )
            if val is not None
        )
        completeness_scores.append(fields_present / 5.0)

    independent_count = len(independent_keys)
    max_score = max(item.final_score for item in results)
    avg_completeness = sum(completeness_scores) / len(completeness_scores)
    contradiction = _detect_basic_contradiction(results)

    heuristic_score = round(
        min(1.0, (0.60 * max_score) + (0.25 * min(1.0, independent_count / 3.0)) + (0.15 * avg_completeness)),
        4,
    )

    limitations: List[str] = []
    recent_url_count = len(url_backed_keys - stale_sources - missing_date_sources)
    any_url_count = len(url_backed_keys)

    if len(missing_date_sources) > 0:
        limitations.append(
            f"{len(missing_date_sources)} source(s) lack publication dates and are not assumed recent."
        )
    if len(stale_sources) > 0:
        limitations.append(
            f"{len(stale_sources)} source(s) appear outdated or past their effective date."
        )
    if any_url_count == 0:
        limitations.append("Retrieved source(s) lack supporting external source URLs.")
    if independent_count == 1:
        limitations.append("Evidence comes from a single independent document; independent corroboration is absent.")
    if contradiction:
        limitations.append("Conflicting statements detected across retrieved sources; verify primary sources.")

    if max_score < 0.15:
        confidence = EvidenceConfidence.INSUFFICIENT
        limitations.insert(0, "The knowledge base does not contain enough reliable evidence for this query.")
        summary = "Retrieved matches have too low relevance to support reliable conclusions."
    elif contradiction:
        confidence = EvidenceConfidence.LOW
        summary = "Conflicting evidence detected across retrieved sources."
    elif (
        recent_url_count >= 2
        and independent_count >= 2
        and max_score >= 0.45
        and len(stale_sources) == 0
    ):
        confidence = EvidenceConfidence.HIGH
        summary = f"Supported by {recent_url_count} recent, independent URL-cited sources with strong relevance."
    elif any_url_count >= 1 and max_score >= 0.30 and len(stale_sources) < independent_count:
        confidence = EvidenceConfidence.MEDIUM
        summary = (
            f"Supported by {independent_count} source(s) including supporting source URL"
            f"{' (single-source or partial metadata).' if independent_count == 1 or len(missing_date_sources) > 0 else '.'}"
        )
    else:
        confidence = EvidenceConfidence.LOW
        summary = "Limited, unverified, or non-URL-backed evidence; treat findings as provisional."

    return EvidenceAssessment(
        confidence=confidence,
        heuristic_score=heuristic_score,
        independent_source_count=independent_count,
        total_chunks=len(results),
        stale_source_count=len(stale_sources),
        missing_date_count=len(missing_date_sources),
        contradiction_detected=contradiction,
        evidence_domains=sorted(domains),
        limitations=limitations,
        summary=summary,
    )
