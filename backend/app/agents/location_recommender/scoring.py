"""Deterministic, transparent location scoring engine aligned with Master Doc Section 10.1."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from ...services.evidence_assessment_service import EvidenceConfidence, assess_evidence
from ...services.knowledge_retrieval_service import RetrievedChunk
from .schemas import CriterionScore, ScoringWeights

_CRITERION_KEYWORDS: Dict[str, tuple[str, ...]] = {
    "category_demand": (
        "demand",
        "growth",
        "market",
        "consumption",
        "popular",
        "adoption",
        "sales",
        "awareness",
        "preference",
        "snack",
        "beverage",
        "biscuit",
        "millet",
    ),
    "cultural_fit": (
        "culture",
        "cultural",
        "tradition",
        "diet",
        "dietary",
        "food habit",
        "language",
        "kannada",
        "malayalam",
        "telugu",
        "taste",
        "local",
        "consumer",
    ),
    "price_fit": (
        "price",
        "pricing",
        "afford",
        "inr",
        "rupee",
        "mass market",
        "mid",
        "premium",
        "value",
        "pack",
        "margin",
    ),
    "competition_gap": (
        "competit",
        "incumbent",
        "saturated",
        "gap",
        "niche",
        "brand",
        "share",
        "unorganized",
        "crowded",
    ),
    "regulatory_ease": (
        "regulat",
        "fssai",
        "bis",
        "label",
        "labelling",
        "compliance",
        "license",
        "permit",
        "mandatory",
        "rule",
        "standard",
    ),
    "seasonal_fit": (
        "season",
        "climate",
        "monsoon",
        "summer",
        "winter",
        "festival",
        "onam",
        "ugadi",
        "dasara",
        "weather",
        "humidity",
    ),
}

_NEGATIVE_MARKERS = (
    "prohibited",
    "banned",
    "saturated",
    "declining",
    "high barrier",
    "restricted",
    "mismatch",
)


@dataclass(frozen=True)
class ScoredCandidate:
    location: str
    overall_suitability_score: Optional[float]
    evidence_coverage: float
    confidence: EvidenceConfidence
    criterion_scores: List[CriterionScore]
    missing_evidence: List[str]


def _chunk_matches_state(chunk: RetrievedChunk, state: str) -> bool:
    state_lower = state.lower()
    if chunk.state and chunk.state.strip().lower() == state_lower:
        return True
    if state_lower in (chunk.content or "").lower():
        return True
    if state_lower in (chunk.document_title or "").lower():
        return True
    return False


def score_candidate_location(
    *,
    location: str,
    chunks: List[RetrievedChunk],
    weights: ScoringWeights,
    product_keywords: Optional[List[str]] = None,
) -> ScoredCandidate:
    """Deterministically score a candidate state from retrieved evidence without fabricating missing criteria."""
    state_chunks = [c for c in chunks if _chunk_matches_state(c, location)]
    norm_weights = weights.normalized_map()

    criterion_scores: List[CriterionScore] = []
    missing_evidence: List[str] = []
    available_weight_sum = 0.0
    weighted_score_sum = 0.0

    for criterion, weight in norm_weights.items():
        keywords = _CRITERION_KEYWORDS[criterion]
        matching = [
            ch
            for ch in state_chunks
            if any(kw in ch.content.lower() for kw in keywords)
        ]

        if not matching:
            missing_evidence.append(
                f"No retrieved KB evidence for '{criterion}' in {location}."
            )
            criterion_scores.append(
                CriterionScore(
                    criterion=criterion,
                    weight=weight,
                    normalized_weight=None,
                    raw_score=None,
                    contribution=None,
                    available=False,
                    evidence_count=0,
                    rationale=f"Unavailable: no knowledge base evidence found for {criterion} in {location}.",
                )
            )
            continue

        # Compute deterministic score in [0.20, 0.95] from retrieval relevance & product alignment
        avg_rel = sum(c.final_score for c in matching) / len(matching)
        prod_bonus = 0.0
        if product_keywords:
            lower_joined = " ".join(c.content.lower() for c in matching)
            hits = sum(1 for pk in product_keywords if pk and pk.lower() in lower_joined)
            prod_bonus = min(0.15, 0.05 * hits)

        neg_penalty = 0.0
        lower_joined = " ".join(c.content.lower() for c in matching)
        if any(nm in lower_joined for nm in _NEGATIVE_MARKERS):
            neg_penalty = 0.20

        raw_score = round(max(0.10, min(0.95, 0.45 + (0.45 * avg_rel) + prod_bonus - neg_penalty)), 4)
        available_weight_sum += weight
        weighted_score_sum += weight * raw_score

        criterion_scores.append(
            CriterionScore(
                criterion=criterion,
                weight=weight,
                normalized_weight=None,  # populated below once available_weight_sum is known
                raw_score=raw_score,
                contribution=round(weight * raw_score, 4),
                available=True,
                evidence_count=len(matching),
                rationale=f"Supported by {len(matching)} retrieved chunk(s) in {location}.",
            )
        )

    evidence_coverage = round(available_weight_sum, 4)
    if available_weight_sum > 0.0:
        overall_score = round(weighted_score_sum / available_weight_sum, 4)
        # Populate normalized weights over available criteria for full transparency
        updated_scores: List[CriterionScore] = []
        for cs in criterion_scores:
            if cs.available and cs.raw_score is not None:
                norm_w = round(cs.weight / available_weight_sum, 4)
                updated_scores.append(
                    cs.model_copy(
                        update={
                            "normalized_weight": norm_w,
                            "contribution": round(norm_w * cs.raw_score, 4),
                        }
                    )
                )
            else:
                updated_scores.append(cs)
        criterion_scores = updated_scores
    else:
        overall_score = None

    assessment = assess_evidence(state_chunks)
    confidence = assessment.confidence
    if overall_score is None:
        confidence = EvidenceConfidence.INSUFFICIENT
    elif evidence_coverage < 0.40 and confidence == EvidenceConfidence.HIGH:
        confidence = EvidenceConfidence.MEDIUM

    return ScoredCandidate(
        location=location,
        overall_suitability_score=overall_score,
        evidence_coverage=evidence_coverage,
        confidence=confidence,
        criterion_scores=criterion_scores,
        missing_evidence=missing_evidence,
    )


def rank_scored_candidates(candidates: List[ScoredCandidate]) -> List[ScoredCandidate]:
    """Deterministically rank candidates by suitability score, coverage, and name."""
    return sorted(
        candidates,
        key=lambda item: (
            item.overall_suitability_score is not None,
            item.overall_suitability_score if item.overall_suitability_score is not None else -1.0,
            item.evidence_coverage,
            item.location,
        ),
        reverse=True,
    )
