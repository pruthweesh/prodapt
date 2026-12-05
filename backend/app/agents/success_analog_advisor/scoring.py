"""Deterministic analog similarity scoring and outcome classification."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from rapidfuzz import fuzz

from ...services.evidence_assessment_service import EvidenceConfidence
from ...services.knowledge_retrieval_service import RetrievedChunk
from .schemas import AnalogOutcome, AnalogSimilarityWeights, SimilarityCriterionScore

_SUCCESS_MARKERS = (
    "succeeded",
    "successful",
    "top-selling",
    "strong adoption",
    "grew",
    "growth",
    "profitable",
    "high repeat",
    "gained traction",
    "expanded",
)

_FAILURE_MARKERS = (
    "failed",
    "failure",
    "withdrawn",
    "discontinued",
    "rejected",
    "poor sales",
    "stalled",
    "banned",
    "exit",
    "unsold",
)

_INCONCLUSIVE_MARKERS = (
    "inconclusive",
    "unclear outcome",
    "pilot ongoing",
    "early stage",
    "mixed results",
)

_CRITERION_MARKERS: Dict[str, tuple[str, ...]] = {
    "product_category": ("biscuit", "snack", "beverage", "spice", "dairy", "food", "drink", "category"),
    "product_characteristics": ("baked", "crispy", "ready", "instant", "organic", "health", "shelf", "pack"),
    "ingredients_or_materials": ("millet", "ragi", "wheat", "spice", "milk", "sugar", "jaggery", "ingredient"),
    "target_audience": ("family", "families", "youth", "urban", "rural", "school", "commuter", "consumer"),
    "price_positioning": ("price", "inr", "rupee", "mass", "premium", "affordable", "margin", "trial pack"),
    "geographic_market": ("karnataka", "kerala", "telangana", "tamil nadu", "india", "bengaluru", "kochi", "hyderabad"),
    "cultural_and_dietary_fit": ("culture", "diet", "vegetarian", "vegan", "taste", "language", "kannada", "malayalam", "telugu"),
    "distribution_model": ("kirana", "retail", "supermarket", "online", "ecommerce", "distributor", "channel"),
    "localization_strategy": ("label", "packaging", "localized", "adapted", "variant", "recipe", "size"),
}


def classify_analog_outcome(text: str) -> AnalogOutcome:
    """Classify documented outcome strictly from explicit evidence markers."""
    low = (text or "").lower()
    has_success = any(m in low for m in _SUCCESS_MARKERS)
    has_failure = any(m in low for m in _FAILURE_MARKERS)
    has_inconclusive = any(m in low for m in _INCONCLUSIVE_MARKERS)

    if has_success and has_failure:
        return AnalogOutcome.MIXED_OUTCOME
    if has_success:
        return AnalogOutcome.DOCUMENTED_SUCCESS
    if has_failure:
        return AnalogOutcome.DOCUMENTED_FAILURE
    if has_inconclusive:
        return AnalogOutcome.INCONCLUSIVE
    return AnalogOutcome.UNKNOWN


def score_analog_chunk(
    *,
    chunk: RetrievedChunk,
    product_ctx: Dict[str, Any],
    target_state: str,
    weights: AnalogSimilarityWeights,
) -> tuple[Optional[float], float, List[SimilarityCriterionScore], List[str], List[str]]:
    """Compute deterministic criterion-level similarity score without treating missing data as zero."""
    low = (chunk.content or "").lower()
    norm_weights = weights.normalized_map()

    criterion_scores: List[SimilarityCriterionScore] = []
    similarities: List[str] = []
    differences: List[str] = []

    available_weight_sum = 0.0
    weighted_sum = 0.0

    # Product tokens per criterion for direct matching
    cat_tok = (product_ctx.get("category") or "").lower()
    ing_toks = [i.lower() for i in (product_ctx.get("ingredients") or []) if i]
    diet_toks = [d.lower() for d in (product_ctx.get("dietary") or []) if d]
    aud_tok = (product_ctx.get("audience") or "").lower()
    price_tok = (product_ctx.get("price_range") or "").lower()

    for criterion, weight in norm_weights.items():
        markers = _CRITERION_MARKERS[criterion]
        criterion_present = any(m in low for m in markers)

        if not criterion_present:
            criterion_scores.append(
                SimilarityCriterionScore(
                    criterion=criterion,
                    weight=weight,
                    normalized_weight=None,
                    raw_score=None,
                    contribution=None,
                    available=False,
                    rationale=f"Missing: '{criterion}' not documented in analog chunk.",
                )
            )
            continue

        score = 0.50 + (0.25 * chunk.final_score)
        if criterion == "product_category" and cat_tok:
            cat_sim = fuzz.token_set_ratio(cat_tok, low)
            if cat_tok in low or cat_sim >= 80.0:
                score += 0.20
                similarities.append(f"Same/similar category ({product_ctx.get('category')})")
        elif criterion == "ingredients_or_materials" and ing_toks:
            matched_ing = [i for i in ing_toks if i in low or fuzz.partial_ratio(i, low) >= 85.0]
            if matched_ing:
                score += 0.20
                similarities.append(f"Shared ingredient/material: {', '.join(matched_ing)}")
            else:
                score -= 0.15
                differences.append("Different documented ingredients/materials")
        elif criterion == "geographic_market":
            if target_state.lower() in low or (chunk.state and chunk.state.lower() == target_state.lower()):
                score += 0.20
                similarities.append(f"Documented in target market ({target_state})")
            else:
                differences.append("Documented in a different comparison market")
        elif criterion == "cultural_and_dietary_fit" and diet_toks:
            if any(d in low for d in diet_toks):
                score += 0.15
                similarities.append("Aligned dietary positioning")
        elif criterion == "target_audience" and aud_tok and any(w in low for w in aud_tok.split() if len(w) > 3):
            score += 0.15
            similarities.append("Overlapping target audience")
        elif criterion == "price_positioning" and price_tok and any(w in low for w in price_tok.split() if len(w) > 2):
            score += 0.15

        clamped = round(max(0.10, min(0.95, score)), 4)
        available_weight_sum += weight
        weighted_sum += weight * clamped
        criterion_scores.append(
            SimilarityCriterionScore(
                criterion=criterion,
                weight=weight,
                normalized_weight=None,
                raw_score=clamped,
                contribution=round(weight * clamped, 4),
                available=True,
                rationale=f"Documented '{criterion}' signal in '{chunk.document_title}'.",
            )
        )

    coverage = round(available_weight_sum, 4)
    if available_weight_sum > 0.0:
        overall = round(weighted_sum / available_weight_sum, 4)
        updated: List[SimilarityCriterionScore] = []
        for cs in criterion_scores:
            if cs.available and cs.raw_score is not None:
                nw = round(cs.weight / available_weight_sum, 4)
                updated.append(
                    cs.model_copy(
                        update={
                            "normalized_weight": nw,
                            "contribution": round(nw * cs.raw_score, 4),
                        }
                    )
                )
            else:
                updated.append(cs)
        criterion_scores = updated
    else:
        overall = None

    return overall, coverage, criterion_scores, similarities, differences


def confidence_for_analog(
    *,
    outcome: AnalogOutcome,
    coverage: float,
    chunk_score: float,
) -> EvidenceConfidence:
    if coverage == 0.0 or chunk_score < 0.15:
        return EvidenceConfidence.INSUFFICIENT
    if outcome in (AnalogOutcome.DOCUMENTED_SUCCESS, AnalogOutcome.DOCUMENTED_FAILURE, AnalogOutcome.MIXED_OUTCOME) and coverage >= 0.45:
        return EvidenceConfidence.HIGH if chunk_score >= 0.55 else EvidenceConfidence.MEDIUM
    if coverage >= 0.25:
        return EvidenceConfidence.MEDIUM
    return EvidenceConfidence.LOW
