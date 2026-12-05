"""Pydantic v2 input, scoring, and output schemas for the Geo-Intelligence Agent."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead, RetrievedChunkRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance
from ..product_profiler.schemas import ProductProfilerOutput, ProfilerEvidenceSummary


class GeoProviderStatus(str, Enum):
    NOT_CONFIGURED = "NOT_CONFIGURED"
    USER_COORDINATES_ONLY = "USER_COORDINATES_ONLY"


class GeoDataOrigin(str, Enum):
    VERIFIED_GEO_DATA = "VERIFIED_GEO_DATA"
    KNOWLEDGE_BASE_EVIDENCE = "KNOWLEDGE_BASE_EVIDENCE"
    EXTERNAL_WEB_EVIDENCE = "EXTERNAL_WEB_EVIDENCE"
    USER_PROVIDED = "USER_PROVIDED"
    UNAVAILABLE = "UNAVAILABLE"


class GeoScoringWeights(BaseModel):
    """Documented deterministic geographic scoring weights summing to 1.0."""

    accessibility_and_logistics: float = Field(default=0.25, ge=0.0, le=1.0)
    retail_and_market_concentration: float = Field(default=0.25, ge=0.0, le=1.0)
    regional_demand_indicators: float = Field(default=0.20, ge=0.0, le=1.0)
    urban_rural_and_audience_suitability: float = Field(default=0.15, ge=0.0, le=1.0)
    competitive_proximity: float = Field(default=0.15, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_positive_sum(self) -> "GeoScoringWeights":
        total = (
            self.accessibility_and_logistics
            + self.retail_and_market_concentration
            + self.regional_demand_indicators
            + self.urban_rural_and_audience_suitability
            + self.competitive_proximity
        )
        if total <= 0.0:
            raise ValueError("Geo scoring weights must sum to a positive value.")
        return self

    def normalized_map(self) -> Dict[str, float]:
        raw = {
            "accessibility_and_logistics": self.accessibility_and_logistics,
            "retail_and_market_concentration": self.retail_and_market_concentration,
            "regional_demand_indicators": self.regional_demand_indicators,
            "urban_rural_and_audience_suitability": self.urban_rural_and_audience_suitability,
            "competitive_proximity": self.competitive_proximity,
        }
        total = sum(raw.values())
        return {k: round(v / total, 6) for k, v in raw.items()}


class GeoIntelligenceInput(BaseModel):
    """Input payload for Geo-Intelligence Agent."""

    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)

    target_location: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    flexible_geography: bool = False
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    urban_focus: Optional[str] = Field(default=None, max_length=64)
    distribution_notes: Optional[str] = Field(default=None, max_length=500)
    scoring_weights: Optional[GeoScoringWeights] = None

    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> "GeoIntelligenceInput":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together.")
        return self

    @field_validator("product_name", "product_category", "product_type", "target_location", "state", "city", "urban_focus", "distribution_notes")
    @classmethod
    def strip_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class GeoCriterionScore(BaseModel):
    criterion: str
    weight: float
    normalized_weight: Optional[float] = None
    raw_score: Optional[float] = None
    contribution: Optional[float] = None
    available: bool
    data_origin: GeoDataOrigin
    rationale: str


class GeoIndicatorItem(BaseModel):
    indicator_name: str
    value: Optional[str] = None
    data_origin: GeoDataOrigin
    source_url: Optional[str] = None
    observation_date: Optional[str] = None
    citation_id: Optional[UUID] = None
    note: Optional[str] = None


class GeoIntelligenceOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Geo-Intelligence Agent."""

    product_name: str
    location_identity: Dict[str, Any]
    gis_provider_status: GeoProviderStatus
    coordinates_available: bool
    suitability_status: str  # SUITABLE | MODERATE | LIMITED | INSUFFICIENT_EVIDENCE
    overall_geo_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    evidence_coverage: float = Field(..., ge=0.0, le=1.0)
    confidence: EvidenceConfidence

    criterion_scores: List[GeoCriterionScore] = Field(default_factory=list)
    excluded_criteria: List[str] = Field(default_factory=list)
    geographic_indicators: List[GeoIndicatorItem] = Field(default_factory=list)
    distribution_and_accessibility: List[str] = Field(default_factory=list)
    competitive_geographic_observations: List[str] = Field(default_factory=list)
    opportunities: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)

    data_freshness: Dict[str, Any] = Field(default_factory=dict)
    missing_data_warnings: List[str] = Field(default_factory=list)
    human_validation_requirements: List[str] = Field(default_factory=list)
    assumptions: List[Assumption] = Field(default_factory=list)
    evidence: ProfilerEvidenceSummary
    citations: List[CitationRead] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
