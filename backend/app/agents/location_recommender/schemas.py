"""Pydantic v2 input, scoring, and output schemas for the Location Recommender Agent."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance
from ..product_profiler.schemas import ProductProfilerOutput


class ScoringWeights(BaseModel):
    """Configurable weighted scoring model aligned with Master Doc Section 10.1."""

    category_demand: float = Field(default=0.30, ge=0.0, le=1.0)
    cultural_fit: float = Field(default=0.25, ge=0.0, le=1.0)
    price_fit: float = Field(default=0.15, ge=0.0, le=1.0)
    competition_gap: float = Field(default=0.15, ge=0.0, le=1.0)
    regulatory_ease: float = Field(default=0.10, ge=0.0, le=1.0)
    seasonal_fit: float = Field(default=0.05, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_positive_sum(self) -> "ScoringWeights":
        total = (
            self.category_demand
            + self.cultural_fit
            + self.price_fit
            + self.competition_gap
            + self.regulatory_ease
            + self.seasonal_fit
        )
        if total <= 0.0:
            raise ValueError("Scoring weights must sum to a positive value.")
        return self

    def normalized_map(self) -> Dict[str, float]:
        raw = {
            "category_demand": self.category_demand,
            "cultural_fit": self.cultural_fit,
            "price_fit": self.price_fit,
            "competition_gap": self.competition_gap,
            "regulatory_ease": self.regulatory_ease,
            "seasonal_fit": self.seasonal_fit,
        }
        total = sum(raw.values())
        return {k: round(v / total, 6) for k, v in raw.items()}


class LocationRecommenderInput(BaseModel):
    """Input payload for Location Recommender Agent."""

    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)
    product_attributes: List[str] = Field(default_factory=list)
    dietary_characteristics: List[str] = Field(default_factory=list)
    price_band: Optional[str] = Field(default=None, max_length=64)

    expansion_objective: Optional[str] = Field(default=None, max_length=500)
    target_states: Optional[List[str]] = None
    excluded_locations: Optional[List[str]] = None
    budget_constraint: Optional[str] = Field(default=None, max_length=255)
    distribution_constraint: Optional[str] = Field(default=None, max_length=255)
    target_audience: Optional[str] = Field(default=None, max_length=255)
    max_locations: int = Field(default=3, ge=1, le=5)
    scoring_weights: Optional[ScoringWeights] = None
    flexible_geography: bool = False
    expansion_strategy: Optional[str] = Field(default=None, max_length=48)
    selected_locations: List[Dict[str, Any]] = Field(default_factory=list)
    allow_ai_discovery: bool = True

    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)


class CriterionScore(BaseModel):
    criterion: str
    weight: float
    normalized_weight: Optional[float] = None
    raw_score: Optional[float] = None
    contribution: Optional[float] = None
    available: bool
    evidence_count: int = 0
    rationale: str


class DimensionAssessment(BaseModel):
    dimension: str
    label: str
    status: str = Field(default="NOT_VERIFIED")  # SUPPORTED | PARTIAL | NOT_VERIFIED
    evidence_count: int = 0
    summary: str
    gaps: Optional[str] = None


class LocationRecommendationItem(BaseModel):
    location: str
    country: str = "India"
    suggested_cities: List[str] = Field(default_factory=list)
    city_country_validated: bool = True
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    rank: int = Field(..., ge=1)
    overall_suitability_score: Optional[float] = None
    external_suitability_score: Optional[float] = None
    scoring_basis: str = Field(default="KB_SCORED")  # KB_SCORED | PRELIMINARY_EXTERNAL_RESEARCH | INSUFFICIENT_EVIDENCE
    evidence_coverage: float = Field(..., ge=0.0, le=1.0)
    confidence: EvidenceConfidence
    criterion_scores: List[CriterionScore] = Field(default_factory=list)
    market_dimensions: List[DimensionAssessment] = Field(default_factory=list)
    why_selected: str
    matching_attributes: List[str] = Field(default_factory=list)
    supporting_findings: List[str] = Field(default_factory=list)
    cultural_considerations: List[str] = Field(default_factory=list)
    regulatory_considerations: List[str] = Field(default_factory=list)
    product_adaptation_suggestions: List[str] = Field(default_factory=list)
    distribution_considerations: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    missing_evidence: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    assumptions: List[Assumption] = Field(default_factory=list)
    selection_type: str = Field(default="PREFERRED")  # MANDATORY | PREFERRED | AI_DISCOVERED
    is_mandatory: bool = False


class LocationRecommenderOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Location Recommender Agent."""

    product_summary: Dict[str, Any]
    evaluation_scope: Dict[str, Any]
    expansion_strategy: str = Field(default="DISCOVER_BEST_MARKETS")
    mandatory_target_preserved: bool = False
    origin_country_handling: Optional[str] = None
    candidate_locations: List[str] = Field(default_factory=list)
    recommendations: List[LocationRecommendationItem] = Field(default_factory=list)
    supplementary_suggestions: List[LocationRecommendationItem] = Field(default_factory=list)
    insufficient_evidence: bool = False
    confidence: EvidenceConfidence
    citations: List[CitationRead] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
