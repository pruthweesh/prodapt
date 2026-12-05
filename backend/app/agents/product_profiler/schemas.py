"""Pydantic v2 input and output schemas for the Product Profiler Agent."""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from ...models.product import ProductType
from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead, EvidenceAssessmentRead, RetrievedChunkRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance, FieldProvenance


class ReadinessStatus(str, Enum):
    READY_FOR_LOCATION_ANALYSIS = "READY_FOR_LOCATION_ANALYSIS"
    READY_WITH_MISSING_INFORMATION = "READY_WITH_MISSING_INFORMATION"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    NOT_ENOUGH_INFORMATION = "NOT_ENOUGH_INFORMATION"


class ProvenancedValue(BaseModel):
    """A single profiled fact or finding with explicit source provenance."""

    label: str
    value: Optional[Any] = None
    provenance: FieldProvenance
    verified: bool = False
    note: Optional[str] = None


class ProductIdentityProfile(BaseModel):
    product_id: Optional[UUID] = None
    name: Optional[str] = None
    product_type: Optional[ProductType] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    description: Optional[str] = None
    existing_market: Optional[str] = None
    selling_price: Optional[Decimal] = None
    currency: Optional[str] = None
    certifications: List[str] = Field(default_factory=list)
    manufacturing_or_sourcing: Optional[str] = None
    expansion_objectives: List[str] = Field(default_factory=list)
    custom_attributes: Dict[str, Any] = Field(default_factory=dict)
    missing_information: List[str] = Field(default_factory=list)
    contradictions: List[Dict[str, Any]] = Field(default_factory=list)
    impacted_analyses: List[str] = Field(default_factory=list)
    field_provenance: Dict[str, FieldProvenance] = Field(default_factory=dict)


class ReadinessAssessment(BaseModel):
    status: ReadinessStatus
    ready_for_location_analysis: bool
    reasons: List[str] = Field(default_factory=list)
    essential_missing: List[str] = Field(default_factory=list)
    clarification_needed: List[str] = Field(default_factory=list)
    optional_missing: List[str] = Field(default_factory=list)


class ProfilerEvidenceSummary(BaseModel):
    kb_a_count: int = 0
    kb_b_count: int = 0
    kb_a_chunks: List[RetrievedChunkRead] = Field(default_factory=list)
    kb_b_chunks: List[RetrievedChunkRead] = Field(default_factory=list)
    assessment: EvidenceAssessmentRead


class ProductProfilerInput(BaseModel):
    """Input payload for Product Profiler Agent (supports product_id or inline details)."""

    product_id: Optional[UUID] = None
    name: Optional[str] = Field(default=None, max_length=255)
    product_type: Optional[str] = Field(default=None, max_length=32)
    category: Optional[str] = Field(default=None, max_length=120)
    subcategory: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=4000)
    ingredients_or_materials: Optional[List[str]] = None
    product_attributes: Optional[List[str]] = None
    packaging_details: Optional[str] = Field(default=None, max_length=500)
    current_target_audience: Optional[str] = Field(default=None, max_length=500)
    existing_market: Optional[str] = Field(default=None, max_length=255)
    current_selling_price: Optional[Decimal] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, max_length=10)
    dietary_characteristics: Optional[List[str]] = None
    certifications: Optional[List[str]] = None
    manufacturing_or_sourcing: Optional[str] = Field(default=None, max_length=500)
    expansion_objectives: Optional[List[str]] = None
    additional_info: Optional[Dict[str, Any]] = None
    unified_context: Optional[Dict[str, Any]] = None

    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator("name", "category", "subcategory", "description", "packaging_details", "current_target_audience", "existing_market", "currency", "manufacturing_or_sourcing")
    @classmethod
    def strip_optional_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ProductProfilerOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Product Profiler Agent."""

    product_profile: ProductIdentityProfile
    product_attributes: List[ProvenancedValue] = Field(default_factory=list)
    ingredients_and_materials: ProvenancedValue
    dietary_attributes: List[ProvenancedValue] = Field(default_factory=list)
    target_segments: List[ProvenancedValue] = Field(default_factory=list)
    market_positioning: Dict[str, ProvenancedValue] = Field(default_factory=dict)
    packaging_characteristics: ProvenancedValue
    cultural_considerations: List[ProvenancedValue] = Field(default_factory=list)
    regulatory_considerations: List[ProvenancedValue] = Field(default_factory=list)
    strengths: List[ProvenancedValue] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    expansion_opportunities: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    assumptions: List[Assumption] = Field(default_factory=list)
    expansion_readiness: ReadinessAssessment
    evidence: ProfilerEvidenceSummary
    citations: List[CitationRead] = Field(default_factory=list)
    confidence: EvidenceConfidence
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
