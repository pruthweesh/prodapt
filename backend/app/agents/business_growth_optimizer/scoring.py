"""Deterministic pricing normalization, comparable validation, and financial calculations."""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from ...services.evidence_assessment_service import EvidenceConfidence
from ...services.knowledge_retrieval_service import RetrievedChunk
from ..base import AgentValidationError, FieldProvenance
from .schemas import (
    BreakEvenAnalysis,
    ChannelPricingRecommendation,
    CompetitorComparableInput,
    CompetitorPriceComparison,
    FinancialScenario,
    ProfitabilityMetrics,
)

_QUANT_TWO = Decimal("0.01")
_PRICE_IN_TEXT_RE = re.compile(r"(?:INR|Rs\.?|₹)\s*(\d+(?:\.\d{1,2})?)", re.IGNORECASE)


def _q2(val: Decimal) -> Decimal:
    return val.quantize(_QUANT_TWO, rounding=ROUND_HALF_UP)


def normalize_unit_price(
    price: Decimal,
    unit_quantity: Optional[Decimal],
    unit_type: str,
) -> Tuple[Optional[Decimal], str]:
    """Normalize g/kg and ml/l prices to base units (per kg / per l) or per-pack."""
    ut = (unit_type or "pack").strip().lower()
    if unit_quantity is None or unit_quantity <= 0:
        return None, ut

    if ut == "g":
        kg_qty = unit_quantity / Decimal("1000")
        return _q2(price / kg_qty), "per_kg"
    if ut == "kg":
        return _q2(price / unit_quantity), "per_kg"
    if ut == "ml":
        l_qty = unit_quantity / Decimal("1000")
        return _q2(price / l_qty), "per_litre"
    if ut == "l":
        return _q2(price / unit_quantity), "per_litre"
    if ut in ("pack", "unit", "piece"):
        return _q2(price / unit_quantity), f"per_{ut}"
    raise AgentValidationError(f"Unsupported unit_type '{unit_type}'.")


def compute_profitability_and_breakeven(
    *,
    currency: str,
    selling_price: Optional[Decimal],
    manufacturing_cost: Optional[Decimal],
    packaging_cost: Optional[Decimal],
    distribution_cost: Optional[Decimal],
    marketing_cost_per_unit: Optional[Decimal],
    fixed_costs: Optional[Decimal],
) -> Tuple[ProfitabilityMetrics, BreakEvenAnalysis, List[FinancialScenario]]:
    """Deterministic Decimal profitability, break-even, and illustrative scenarios."""
    missing: List[str] = []
    if selling_price is None:
        missing.append("current_selling_price")
    if manufacturing_cost is None:
        missing.append("manufacturing_cost")

    if selling_price is None or manufacturing_cost is None:
        prof = ProfitabilityMetrics(
            available=False,
            currency=currency,
            selling_price=selling_price,
            unit_manufacturing_cost=manufacturing_cost,
            packaging_cost=packaging_cost,
            distribution_cost=distribution_cost,
            marketing_cost_per_unit=marketing_cost_per_unit,
            missing_inputs=missing,
            formula_notes=[
                "Profitability metrics unavailable because both selling_price and manufacturing_cost are required."
            ],
        )
        be = BreakEvenAnalysis(
            available=False,
            currency=currency,
            fixed_costs=fixed_costs,
            reason_if_unavailable="Insufficient unit selling price or manufacturing cost for break-even calculation.",
        )
        return prof, be, []

    pkg = packaging_cost or Decimal("0")
    dist = distribution_cost or Decimal("0")
    mkt = marketing_cost_per_unit or Decimal("0")

    total_cogs = _q2(manufacturing_cost + pkg + dist)
    gross_profit = _q2(selling_price - total_cogs)
    gross_margin_pct = _q2((gross_profit / selling_price) * Decimal("100"))

    variable_unit_cost = _q2(total_cogs + mkt)
    contribution_margin = _q2(selling_price - variable_unit_cost)

    formula_notes = [
        f"Total Unit COGS = manufacturing ({manufacturing_cost}) + packaging ({pkg}) + distribution ({dist}) = {total_cogs} {currency}",
        f"Gross Profit = selling_price ({selling_price}) - total_cogs ({total_cogs}) = {gross_profit} {currency}",
        f"Gross Margin (%) = (gross_profit / selling_price) * 100 = {gross_margin_pct}%",
    ]
    if packaging_cost is None:
        missing.append("packaging_cost (treated as 0 only in partial COGS note; supply for exact margin)")
    if distribution_cost is None:
        missing.append("distribution_cost (supply for exact landed margin)")

    prof = ProfitabilityMetrics(
        available=True,
        currency=currency,
        selling_price=_q2(selling_price),
        unit_manufacturing_cost=_q2(manufacturing_cost),
        packaging_cost=_q2(pkg) if packaging_cost is not None else None,
        distribution_cost=_q2(dist) if distribution_cost is not None else None,
        marketing_cost_per_unit=_q2(mkt) if marketing_cost_per_unit is not None else None,
        total_unit_cogs=total_cogs,
        gross_profit=gross_profit,
        gross_margin_pct=gross_margin_pct,
        contribution_margin=contribution_margin,
        missing_inputs=missing,
        formula_notes=formula_notes,
    )

    if fixed_costs is None:
        be = BreakEvenAnalysis(
            available=False,
            currency=currency,
            variable_cost_per_unit=variable_unit_cost,
            contribution_margin_per_unit=contribution_margin,
            reason_if_unavailable="fixed_costs not supplied.",
        )
    elif contribution_margin <= Decimal("0"):
        be = BreakEvenAnalysis(
            available=False,
            currency=currency,
            fixed_costs=_q2(fixed_costs),
            variable_cost_per_unit=variable_unit_cost,
            contribution_margin_per_unit=contribution_margin,
            reason_if_unavailable=(
                "Contribution margin per unit is zero or negative; break-even quantity cannot be computed."
            ),
        )
    else:
        be_qty = _q2(fixed_costs / contribution_margin)
        be = BreakEvenAnalysis(
            available=True,
            currency=currency,
            fixed_costs=_q2(fixed_costs),
            variable_cost_per_unit=variable_unit_cost,
            contribution_margin_per_unit=contribution_margin,
            break_even_quantity=be_qty,
        )

    # Illustrative deterministic scenarios (explicitly labelled illustrative, not forecasts)
    scenarios: List[FinancialScenario] = []
    for label, mult, note in (
        ("conservative", Decimal("0.90"), "Illustrative -10% price pressure scenario."),
        ("base", Decimal("1.00"), "Baseline using supplied price and unit COGS."),
        ("optimistic", Decimal("1.10"), "Illustrative +10% premium/channel uplift scenario."),
    ):
        s_price = _q2(selling_price * mult)
        s_gp = _q2(s_price - total_cogs)
        s_gm = _q2((s_gp / s_price) * Decimal("100")) if s_price > 0 else Decimal("0.00")
        scenarios.append(
            FinancialScenario(
                scenario_name=label,
                is_illustrative_scenario=True,
                assumed_selling_price=s_price,
                assumed_unit_cost=total_cogs,
                gross_profit_per_unit=s_gp,
                gross_margin_pct=s_gm,
                note=note,
            )
        )

    return prof, be, scenarios


def build_channel_pricing_recommendations(
    *,
    channels: List[str],
    currency: str,
    unit_label: str,
    competitor_inputs: List[CompetitorComparableInput],
    kb_chunks: List[RetrievedChunk],
    citation_by_chunk: Dict[UUID, UUID],
) -> Tuple[List[ChannelPricingRecommendation], List[CompetitorPriceComparison]]:
    """Enforce Master Doc Section 10.5 & Feature 12: no recommended price without a cited comparable."""
    comparisons: List[CompetitorPriceComparison] = []

    for comp in competitor_inputs:
        if comp.currency.strip().upper() != currency:
            raise AgentValidationError(
                f"Currency mismatch: competitor '{comp.competitor_name}' uses {comp.currency}, expected {currency}."
            )
        norm_p, norm_u = normalize_unit_price(comp.price, comp.unit_quantity, comp.unit_type)
        comparisons.append(
            CompetitorPriceComparison(
                competitor_name=comp.competitor_name,
                channel=comp.channel.strip().lower(),
                observed_price=_q2(comp.price),
                currency=currency,
                normalized_price_per_base_unit=norm_p,
                normalized_unit=norm_u,
                source_url=comp.source_url,
                is_recent=comp.is_recent,
                is_verified_comparable=bool(comp.source_url),
            )
        )

    # Also extract price comparables documented in KB-B / KB-A chunks that have citations or source_url
    kb_comparables: List[Tuple[str, Decimal, Optional[str], Optional[UUID]]] = []
    for ch in kb_chunks:
        cit_id = citation_by_chunk.get(ch.chunk_id)
        if not ch.source_url and not cit_id:
            continue
        for match in _PRICE_IN_TEXT_RE.finditer(ch.content):
            val = Decimal(match.group(1))
            if val > 0:
                kb_comparables.append((ch.content.lower(), val, ch.source_url or f"chunk:{ch.chunk_id}", cit_id))

    recommendations: List[ChannelPricingRecommendation] = []
    for channel in channels:
        ch_key = channel.strip().lower()
        ch_comps = [c for c in comparisons if c.channel == ch_key and c.is_verified_comparable]
        ch_kb = [item for item in kb_comparables if ch_key.split("_")[0] in item[0]]

        prices: List[Decimal] = [c.observed_price for c in ch_comps] + [item[1] for item in ch_kb]
        sources: List[str] = [c.source_url for c in ch_comps if c.source_url] + [item[2] for item in ch_kb if item[2]]
        cit_ids: List[UUID] = [item[3] for item in ch_kb if item[3] is not None]
        recent_count = sum(1 for c in ch_comps if c.is_recent) + len(ch_kb)

        if not prices or not sources:
            recommendations.append(
                ChannelPricingRecommendation(
                    channel=channel,
                    recommended_price=None,
                    currency=currency,
                    unit_label=unit_label,
                    comparable_count=0,
                    evidence_sources=[],
                    citation_ids=[],
                    rationale="No cited comparable price retrieved for this channel; price intentionally omitted.",
                    confidence=EvidenceConfidence.LOW,
                    provenance=FieldProvenance.UNKNOWN,
                    human_validation_needed=True,
                )
            )
            continue

        avg_price = _q2(sum(prices) / Decimal(len(prices)))
        if len(prices) >= 2 and recent_count >= 2:
            conf = EvidenceConfidence.HIGH
        else:
            conf = EvidenceConfidence.MEDIUM

        recommendations.append(
            ChannelPricingRecommendation(
                channel=channel,
                recommended_price=avg_price,
                currency=currency,
                unit_label=unit_label,
                comparable_count=len(prices),
                evidence_sources=sources,
                citation_ids=cit_ids,
                rationale=f"Derived from {len(prices)} cited comparable(s) for channel '{channel}'.",
                confidence=conf,
                provenance=FieldProvenance.KNOWLEDGE_BASE_SUPPORTED,
                human_validation_needed=True,
            )
        )

    return recommendations, comparisons
