"""Pydantic v2 input and output schemas for the Visual Adaptation Agent."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance, FieldProvenance
from ..business_growth_optimizer.schemas import BusinessGrowthOptimizerOutput
from ..compliance_validator.schemas import ComplianceValidatorOutput
from ..creative_modifier.schemas import CreativeModifierOutput, UnsupportedClaimFlag
from ..cultural_analyst.schemas import CulturalAnalystOutput
from ..location_recommender.schemas import LocationRecommenderOutput
from ..product_profiler.schemas import ProductProfilerOutput, ProfilerEvidenceSummary


class VisualAdaptationMode(str, Enum):
    DESIGN_RECOMMENDATION_ONLY = "DESIGN_RECOMMENDATION_ONLY"


class VisualRecommendationItem(BaseModel):
    """Structured visual/packaging adaptation recommendation."""

    aspect: str
    existing_design_info: Optional[str] = None
    evidence_supported_observation: Optional[str] = None
    proposed_visual_change: str
    reason_for_change: str
    target_region_or_audience: str
    expected_benefit: str
    cultural_or_regulatory_concern: Optional[str] = None
    confidence: EvidenceConfidence
    provenance: FieldProvenance
    citation_ids: List[UUID] = Field(default_factory=list)
    human_review_required: bool = True


class VisualAdaptationInput(BaseModel):
    """Input payload for Visual Adaptation Agent."""

    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)
    packaging_details: Optional[str] = Field(default=None, max_length=500)
    existing_brand_colors: Optional[List[str]] = None
    existing_imagery_notes: Optional[str] = Field(default=None, max_length=1000)
    brand_logo_provided: bool = False
    product_images_provided: bool = False

    location_recommendations: Optional[LocationRecommenderOutput] = None
    cultural_analysis: Optional[CulturalAnalystOutput] = None
    creative_output: Optional[CreativeModifierOutput] = None
    compliance_output: Optional[ComplianceValidatorOutput] = None
    growth_output: Optional[BusinessGrowthOptimizerOutput] = None

    target_location: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    flexible_geography: bool = False
    preferred_language: Optional[str] = Field(default=None, max_length=64)
    additional_context: Optional[Dict[str, Any]] = None

    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator(
        "product_name",
        "product_category",
        "product_type",
        "packaging_details",
        "existing_imagery_notes",
        "target_location",
        "state",
        "city",
        "preferred_language",
    )
    @classmethod
    def strip_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class VisualAdaptationOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Visual Adaptation Agent."""

    product_name: str
    target_location: str
    target_language: str
    visual_mode: VisualAdaptationMode = VisualAdaptationMode.DESIGN_RECOMMENDATION_ONLY
    image_generated: bool = False

    visual_recommendations: List[VisualRecommendationItem] = Field(default_factory=list)
    color_suitability: List[VisualRecommendationItem] = Field(default_factory=list)
    typography_and_language_placement: List[VisualRecommendationItem] = Field(default_factory=list)
    packaging_hierarchy_and_readability: List[VisualRecommendationItem] = Field(default_factory=list)
    imagery_and_symbols: List[VisualRecommendationItem] = Field(default_factory=list)
    localized_marketing_creatives: List[VisualRecommendationItem] = Field(default_factory=list)

    cultural_sensitivities_flagged: List[str] = Field(default_factory=list)
    unsupported_visual_claims_detected: List[UnsupportedClaimFlag] = Field(default_factory=list)
    human_review_requirements: List[str] = Field(default_factory=list)
    missing_upstream_information: List[str] = Field(default_factory=list)
    assumptions: List[Assumption] = Field(default_factory=list)
    evidence: ProfilerEvidenceSummary
    citations: List[CitationRead] = Field(default_factory=list)
    confidence: EvidenceConfidence
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
