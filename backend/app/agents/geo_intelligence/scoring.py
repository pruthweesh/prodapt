"""Deterministic geographic criterion scoring without fabricating missing dimensions."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ...services.knowledge_retrieval_service import RetrievedChunk
from .schemas import GeoCriterionScore, GeoDataOrigin, GeoScoringWeights

_GEO_KEYWORDS: Dict[str, tuple[str, ...]] = {
    "accessibility_and_logistics": (
        "logistics",
        "transport",
        "highway",
        "port",
        "airport",
        "supply chain",
        "warehouse",
        "cold chain",
        "accessibility",
        "connectivity",
    ),
    "retail_and_market_concentration": (
        "retail",
        "kirana",
        "supermarket",
        "mall",
        "modern trade",
        "outlet",
        "commercial",
        "market",
        "store",
        "hub",
    ),
    "regional_demand_indicators": (
        "demand",
        "consumption",
        "growth",
        "popular",
        "adoption",
        "spending",
        "sales",
        "preference",
    ),
    "urban_rural_and_audience_suitability": (
        "urban",
        "rural",
        "metro",
        "tier",
        "demographic",
        "youth",
        "family",
        "families",
        "population",
        "city",
    ),
    "competitive_proximity": (
        "competit",
        "incumbent",
        "brand",
        "saturated",
        "density",
        "crowded",
        "gap",
    ),
}

_NEGATIVE_GEO_MARKERS = ("saturated", "congested", "poor connectivity", "restricted", "prohibited")


def score_geo_criteria(
    *,
    chunks: List[RetrievedChunk],
    weights: GeoScoringWeights,
) -> Tuple[Optional[float], float, List[GeoCriterionScore], List[str]]:
    """Score geographic dimensions strictly from retrieved KB chunks."""
    norm_weights = weights.normalized_map()
    criterion_scores: List[GeoCriterionScore] = []
    excluded: List[str] = []
    avail_weight_sum = 0.0
    weighted_sum = 0.0

    for criterion, weight in norm_weights.items():
        kws = _GEO_KEYWORDS[criterion]
        matching = [ch for ch in chunks if any(kw in ch.content.lower() for kw in kws)]
        if not matching:
            excluded.append(criterion)
            criterion_scores.append(
                GeoCriterionScore(
                    criterion=criterion,
                    weight=weight,
                    normalized_weight=None,
                    raw_score=None,
                    contribution=None,
                    available=False,
                    data_origin=GeoDataOrigin.UNAVAILABLE,
                    rationale=f"Unavailable: no geographic/regional evidence retrieved for '{criterion}'.",
                )
            )
            continue

        avg_rel = sum(c.final_score for c in matching) / len(matching)
        neg = any(nm in ch.content.lower() for ch in matching for nm in _NEGATIVE_GEO_MARKERS)
        raw_score = round(max(0.15, min(0.95, 0.50 + (0.40 * avg_rel) - (0.15 if neg else 0.0))), 4)
        avail_weight_sum += weight
        weighted_sum += weight * raw_score
        criterion_scores.append(
            GeoCriterionScore(
                criterion=criterion,
                weight=weight,
                normalized_weight=None,
                raw_score=raw_score,
                contribution=round(weight * raw_score, 4),
                available=True,
                data_origin=GeoDataOrigin.KNOWLEDGE_BASE_EVIDENCE,
                rationale=f"Supported by {len(matching)} retrieved KB chunk(s).",
            )
        )

    coverage = round(avail_weight_sum, 4)
    if avail_weight_sum > 0.0:
        overall = round(weighted_sum / avail_weight_sum, 4)
        updated: List[GeoCriterionScore] = []
        for cs in criterion_scores:
            if cs.available and cs.raw_score is not None:
                nw = round(cs.weight / avail_weight_sum, 4)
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

    return overall, coverage, criterion_scores, excluded
