"""
backend/app/schemas/sales_forecaster.py
Input and output contracts for the Sales Forecaster agent.
"""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import BaseAgentOutput, TargetMarket
from app.schemas.compliance_validator import ComplianceValidatorOutput
from app.schemas.creative_modifier import CreativeModifierOutput
from app.schemas.cultural_analyst import CulturalAnalystOutput
from app.schemas.geo_intelligence import GeoIntelligenceOutput
from app.schemas.visual_adaptation import VisualAdaptationOutput


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class SalesForecasterInput(BaseModel):
    target_market: TargetMarket
    cultural_analysis: CulturalAnalystOutput
    geo_intelligence: GeoIntelligenceOutput
    creative_output: CreativeModifierOutput
    visual_output: VisualAdaptationOutput
    compliance_output: ComplianceValidatorOutput


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------

class VariantForecast(BaseModel):
    variant_id: str = Field(..., description="Matches the variant_id from visual output.")
    success_probability: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Estimated probability of commercial success (0.0 – 1.0).",
    )
    forecast_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Normalised success score for comparison (0–100).",
    )
    key_growth_drivers: List[str] = Field(
        default_factory=list,
        description="Primary factors expected to drive adoption.",
    )
    benchmark_notes: str = Field(
        "", description="Comparable benchmarks or category reference points."
    )
    reasoning: str = Field(..., description="Transparent reasoning behind this forecast.")


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class SalesForecasterOutput(BaseAgentOutput):
    variant_forecasts: List[VariantForecast] = Field(
        ...,
        description="Per-variant forecast. Order matches generated_variants.",
    )
