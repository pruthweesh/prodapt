"""Pydantic v2 input, similarity scoring, and output schemas for Success-Analog Advisor Agent."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance, FieldProvenance
from ..cultural_analyst.schemas import CulturalAnalystOutput
from ..location_recommender.schemas import LocationRecommenderOutput
from ..product_profiler.schemas import ProductProfilerOutput, ProfilerEvidenceSummary


class AnalogOutcome(str, Enum):
    DOCUMENTED_SUCCESS = "DOCUMENTED_SUCCESS"
    DOCUMENTED_FAILURE = "DOCUMENTED_FAILURE"
    MIXED_OUTCOME = "MIXED_OUTCOME"
    INCONCLUSIVE = "INCONCLUSIVE"
    UNKNOWN = "UNKNOWN"


class AnalogSimilarityWeights(BaseModel):
    """Configurable weighted similarity model summing to 1.0 by default."""

    product_category: float = Field(default=0.25, ge=0.0, le=1.0)
    product_characteristics: float = Field(default=0.15, ge=0.0, le=1.0)
    ingredients_or_materials: float = Field(default=0.15, ge=0.0, le=1.0)
    target_audience: float = Field(default=0.10, ge=0.0, le=1.0)
    price_positioning: float = Field(default=0.10, ge=0.0, le=1.0)
    geographic_market: float = Field(default=0.10, ge=0.0, le=1.0)
    cultural_and_dietary_fit: float = Field(default=0.05, ge=0.0, le=1.0)
    distribution_model: float = Field(default=0.05, ge=0.0, le=1.0)
    localization_strategy: float = Field(default=0.05, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_positive_sum(self) -> "AnalogSimilarityWeights":
        total = (
            self.product_category
            + self.product_characteristics
            + self.ingredients_or_materials
            + self.target_audience
            + self.price_positioning
            + self.geographic_market
            + self.cultural_and_dietary_fit
            + self.distribution_model
            + self.localization_strategy
        )
        if total <= 0.0:
            raise ValueError("Analog similarity weights must sum to a positive value.")
        return self

    def normalized_map(self) -> Dict[str, float]:
        raw = {
            "product_category": self.product_category,
            "product_characteristics": self.product_characteristics,
            "ingredients_or_materials": self.ingredients_or_materials,
            "target_audience": self.target_audience,
            "price_positioning": self.price_positioning,
            "geographic_market": self.geographic_market,
            "cultural_and_dietary_fit": self.cultural_and_dietary_fit,
            "distribution_model": self.distribution_model,
            "localization_strategy": self.localization_strategy,
        }
        total = sum(raw.values())
        return {k: round(v / total, 6) for k, v in raw.items()}


class SimilarityCriterionScore(BaseModel):
    criterion: str
    weight: float
    normalized_weight: Optional[float] = None
    raw_score: Optional[float] = None
    contribution: Optional[float] = None
    available: bool
    rationale: str


class AnalogCaseItem(BaseModel):
    """Structured comparison of a single documented historical analog."""

    case_name: str
    original_market: Optional[str] = None
    target_or_comparison_market: Optional[str] = None
    product_category: Optional[str] = None
    documented_outcome: AnalogOutcome
    partially_documented: bool = False
    similarities: List[str] = Field(default_factory=list)
    differences: List[str] = Field(default_factory=list)
    similarity_score: Optional[float] = None
    evidence_coverage: float = Field(..., ge=0.0, le=1.0)
    criterion_scores: List[SimilarityCriterionScore] = Field(default_factory=list)
    transferable_lessons: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    evidence_references: List[str] = Field(default_factory=list)
    citation_ids: List[UUID] = Field(default_factory=list)
    provenance: FieldProvenance = FieldProvenance.KNOWLEDGE_BASE_SUPPORTED
    confidence: EvidenceConfidence


class SuccessAnalogAdvisorInput(BaseModel):
    """Input payload for Success-Analog Advisor Agent."""

    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)
    product_description: Optional[str] = Field(default=None, max_length=4000)
    ingredients_or_materials: Optional[List[str]] = None
    dietary_characteristics: Optional[List[str]] = None
    price_range: Optional[str] = Field(default=None, max_length=120)
    target_audience: Optional[str] = Field(default=None, max_length=500)
    current_market: Optional[str] = Field(default=None, max_length=255)

    target_location: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    flexible_geography: bool = False
    expansion_objectives: Optional[List[str]] = None
    location_recommendation: Optional[LocationRecommenderOutput] = None
    cultural_analysis: Optional[CulturalAnalystOutput] = None

    max_analogs: int = Field(default=5, ge=1, le=10)
    similarity_weights: Optional[AnalogSimilarityWeights] = None
    additional_context: Optional[Dict[str, Any]] = None

    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator(
        "product_name",
        "product_category",
        "product_type",
        "product_description",
        "price_range",
        "target_audience",
        "current_market",
        "target_location",
        "state",
        "city",
    )
    @classmethod
    def strip_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class SuccessAnalogAdvisorOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Success-Analog Advisor Agent."""

    product_name: str
    target_location: str
    overall_assessment: str
    confidence: EvidenceConfidence
    analogs_found: int = 0
    recommended_analogs: List[AnalogCaseItem] = Field(default_factory=list)
    excluded_or_weak_analogs: List[AnalogCaseItem] = Field(default_factory=list)
    analog_similarity_scores: Dict[str, Optional[float]] = Field(default_factory=dict)

    documented_success_factors: List[str] = Field(default_factory=list)
    documented_failure_factors: List[str] = Field(default_factory=list)
    transferable_strategies: List[str] = Field(default_factory=list)
    non_transferable_strategies: List[str] = Field(default_factory=list)
    localization_lessons: List[str] = Field(default_factory=list)
    pricing_lessons: List[str] = Field(default_factory=list)
    packaging_lessons: List[str] = Field(default_factory=list)
    distribution_lessons: List[str] = Field(default_factory=list)
    cultural_lessons: List[str] = Field(default_factory=list)
    regulatory_lessons: List[str] = Field(default_factory=list)

    recommended_actions: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    assumptions: List[Assumption] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    evidence: ProfilerEvidenceSummary
    citations: List[CitationRead] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
