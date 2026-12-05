"""Pydantic v2 input and output schemas for the Cultural Analyst Agent."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance, FieldProvenance
from ..location_recommender.schemas import LocationRecommenderOutput
from ..product_profiler.schemas import ProductProfilerOutput, ProfilerEvidenceSummary


class CulturalCompatibility(str, Enum):
    HIGH_COMPATIBILITY = "HIGH_COMPATIBILITY"
    MODERATE_COMPATIBILITY = "MODERATE_COMPATIBILITY"
    LOW_COMPATIBILITY = "LOW_COMPATIBILITY"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class LocationScopeLevel(str, Enum):
    CITY = "CITY"
    STATE = "STATE"
    INSUFFICIENT = "INSUFFICIENT"


class AdaptationPriority(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    NONE = "NONE"


class CulturalFinding(BaseModel):
    """Single structured cultural observation or inference with traceable provenance."""

    finding: str
    explanation: str
    evidence_reference: Optional[str] = None
    citation_id: Optional[UUID] = None
    evidence_strength: str
    provenance: FieldProvenance
    is_verified_observation: bool = False


class CulturalAdaptationItem(BaseModel):
    """Recommended localization/cultural adaptation."""

    adaptation: str
    rationale: str
    priority: AdaptationPriority
    provenance: FieldProvenance
    evidence_reference: Optional[str] = None


class CulturalAnalystInput(BaseModel):
    """Input payload for Cultural Analyst Agent."""

    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)
    product_description: Optional[str] = Field(default=None, max_length=4000)
    ingredients_or_materials: Optional[List[str]] = None
    dietary_characteristics: Optional[List[str]] = None
    packaging_details: Optional[str] = Field(default=None, max_length=500)
    current_target_audience: Optional[str] = Field(default=None, max_length=500)
    expansion_objectives: Optional[List[str]] = None

    target_location: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    flexible_geography: bool = False
    location_recommendation: Optional[LocationRecommenderOutput] = None
    additional_context: Optional[Dict[str, Any]] = None

    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator(
        "product_name",
        "product_category",
        "product_type",
        "product_description",
        "packaging_details",
        "current_target_audience",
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


class CulturalAnalystOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Cultural Analyst Agent."""

    product_name: str
    target_location: str
    location_scope: LocationScopeLevel
    overall_cultural_compatibility: CulturalCompatibility
    compatibility_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    confidence: EvidenceConfidence

    language_considerations: List[CulturalFinding] = Field(default_factory=list)
    dietary_considerations: List[CulturalFinding] = Field(default_factory=list)
    religious_and_cultural_sensitivities: List[CulturalFinding] = Field(default_factory=list)
    taste_and_preference_analysis: List[CulturalFinding] = Field(default_factory=list)
    packaging_and_visual_preferences: List[CulturalFinding] = Field(default_factory=list)
    consumer_behavior: List[CulturalFinding] = Field(default_factory=list)
    festival_and_seasonal_opportunities: List[CulturalFinding] = Field(default_factory=list)
    product_naming_and_messaging: List[CulturalFinding] = Field(default_factory=list)

    positive_cultural_factors: List[CulturalFinding] = Field(default_factory=list)
    cultural_barriers: List[CulturalFinding] = Field(default_factory=list)
    recommended_adaptations: List[CulturalAdaptationItem] = Field(default_factory=list)
    adaptation_priority: AdaptationPriority = AdaptationPriority.NONE

    unverified_assumptions: List[Assumption] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    evidence: ProfilerEvidenceSummary
    citations: List[CitationRead] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
