"""Pydantic v2 input and output schemas for the Creative Modifier Agent."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance, FieldProvenance
from ..cultural_analyst.schemas import CulturalAnalystOutput
from ..product_profiler.schemas import ProductProfilerOutput, ProfilerEvidenceSummary
from ..success_analog_advisor.schemas import SuccessAnalogAdvisorOutput


class CreativeSuggestionItem(BaseModel):
    """Structured creative localization suggestion with provenance and review flags."""

    original_content: Optional[str] = None
    localized_content: str
    target_language: str
    intended_audience: str
    reason_for_adaptation: str
    cultural_evidence: Optional[str] = None
    citation_id: Optional[UUID] = None
    creative_rationale: str
    confidence: EvidenceConfidence
    human_review_needed: bool = True
    provenance: FieldProvenance = FieldProvenance.MODEL_INFERENCE


class UnsupportedClaimFlag(BaseModel):
    """Detected claim lacking factual or regulatory backing."""

    claim_text: str
    claim_category: str
    reason: str


class CreativeModifierInput(BaseModel):
    """Input payload for Creative Modifier Agent."""

    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)
    product_description: Optional[str] = Field(default=None, max_length=4000)
    ingredients_or_materials: Optional[List[str]] = None
    dietary_characteristics: Optional[List[str]] = None
    packaging_details: Optional[str] = Field(default=None, max_length=500)

    current_brand_name: Optional[str] = Field(default=None, max_length=255)
    current_product_name: Optional[str] = Field(default=None, max_length=255)
    current_product_description: Optional[str] = Field(default=None, max_length=4000)
    current_marketing_content: Optional[str] = Field(default=None, max_length=4000)

    target_location: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    flexible_geography: bool = False
    cultural_analysis: Optional[CulturalAnalystOutput] = None
    analog_analysis: Optional[SuccessAnalogAdvisorOutput] = None

    target_audience: Optional[str] = Field(default=None, max_length=500)
    preferred_language: Optional[str] = Field(default=None, max_length=64)
    brand_tone: Optional[str] = Field(default=None, max_length=120)
    expansion_objectives: Optional[List[str]] = None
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
        "current_brand_name",
        "current_product_name",
        "current_product_description",
        "current_marketing_content",
        "target_location",
        "state",
        "city",
        "target_audience",
        "preferred_language",
        "brand_tone",
    )
    @classmethod
    def strip_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class CreativeModifierOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Creative Modifier Agent."""

    product_name: str
    target_location: str
    target_language: str

    localized_product_names: List[CreativeSuggestionItem] = Field(default_factory=list)
    localized_descriptions: List[CreativeSuggestionItem] = Field(default_factory=list)
    brand_messaging: List[CreativeSuggestionItem] = Field(default_factory=list)
    marketing_taglines: List[CreativeSuggestionItem] = Field(default_factory=list)
    packaging_front_copy: List[CreativeSuggestionItem] = Field(default_factory=list)
    packaging_back_copy: List[CreativeSuggestionItem] = Field(default_factory=list)
    promotional_content: List[CreativeSuggestionItem] = Field(default_factory=list)
    social_media_content: List[CreativeSuggestionItem] = Field(default_factory=list)
    audience_messaging: List[CreativeSuggestionItem] = Field(default_factory=list)
    regional_language_adaptations: List[CreativeSuggestionItem] = Field(default_factory=list)
    transliteration: List[CreativeSuggestionItem] = Field(default_factory=list)
    visual_direction: List[str] = Field(default_factory=list)
    seasonal_campaign_ideas: List[CreativeSuggestionItem] = Field(default_factory=list)
    positioning_recommendations: List[CreativeSuggestionItem] = Field(default_factory=list)
    recommended_creative_changes: List[str] = Field(default_factory=list)

    cultural_alignment: Dict[str, Any] = Field(default_factory=dict)
    unsupported_claims_detected: List[UnsupportedClaimFlag] = Field(default_factory=list)
    human_review_requirements: List[str] = Field(default_factory=list)
    assumptions: List[Assumption] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    evidence: ProfilerEvidenceSummary
    citations: List[CitationRead] = Field(default_factory=list)
    confidence: EvidenceConfidence
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
