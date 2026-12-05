"""Pydantic v2 input and output schemas for the Compliance Validator Agent."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead, RetrievedChunkRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance
from ..creative_modifier.schemas import CreativeModifierOutput
from ..product_profiler.schemas import ProductProfilerOutput


class RequirementComplianceStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    PARTIALLY_COMPLIANT = "PARTIALLY_COMPLIANT"
    MISSING_INFORMATION = "MISSING_INFORMATION"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    REQUIRES_HUMAN_REVIEW = "REQUIRES_HUMAN_REVIEW"


class OverallComplianceStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    COMPLIANT_WITH_WARNINGS = "COMPLIANT_WITH_WARNINGS"
    PARTIALLY_COMPLIANT = "PARTIALLY_COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    REQUIRES_HUMAN_REVIEW = "REQUIRES_HUMAN_REVIEW"


class ComplianceSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFORMATIONAL = "INFORMATIONAL"


class RegulatoryEvidenceStatus(str, Enum):
    CONFIRMED_OFFICIAL_REQUIREMENT = "CONFIRMED_OFFICIAL_REQUIREMENT"
    SECONDARY_SOURCE_INDICATION = "SECONDARY_SOURCE_INDICATION"
    UNVERIFIED_CLAIM = "UNVERIFIED_CLAIM"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    HUMAN_VERIFICATION_REQUIRED = "HUMAN_VERIFICATION_REQUIRED"


class ComplianceRequirementItem(BaseModel):
    """Single evaluated regulatory or labeling requirement with traceable source."""

    requirement_name: str
    domain: str
    applicability: str
    observed_information: Optional[str] = None
    compliance_status: RequirementComplianceStatus
    explanation: str
    supporting_regulatory_evidence: Optional[str] = None
    source_document: Optional[str] = None
    source_version: Optional[int] = None
    source_date: Optional[str] = None
    citation_id: Optional[UUID] = None
    severity: ComplianceSeverity
    recommended_corrective_action: Optional[str] = None
    regulatory_evidence_status: Optional[RegulatoryEvidenceStatus] = None
    authority_category: Optional[str] = None
    source_quality_label: Optional[str] = None
    confidence: EvidenceConfidence


class ComplianceValidatorInput(BaseModel):
    """Input payload for Compliance Validator Agent."""

    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)

    ingredients_or_materials: Optional[List[str]] = None
    dietary_characteristics: Optional[List[str]] = None
    nutritional_information: Optional[Dict[str, Any]] = None
    allergen_information: Optional[List[str]] = None
    certifications: Optional[List[str]] = None
    manufacturing_or_sourcing: Optional[str] = Field(default=None, max_length=500)
    packaging_details: Optional[str] = Field(default=None, max_length=500)
    label_content: Optional[str] = Field(default=None, max_length=4000)
    marketing_claims: Optional[List[str]] = None
    creative_output: Optional[CreativeModifierOutput] = None

    target_location: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    flexible_geography: bool = False
    target_country: str = Field(default="India", max_length=64)

    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator(
        "product_name",
        "product_category",
        "product_type",
        "manufacturing_or_sourcing",
        "packaging_details",
        "label_content",
        "target_location",
        "state",
        "city",
        "target_country",
    )
    @classmethod
    def strip_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ComplianceValidatorOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Compliance Validator Agent."""

    product_name: str
    target_location: str
    target_country: str
    overall_compliance_status: OverallComplianceStatus
    compliance_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    confidence: EvidenceConfidence

    requirements_evaluated: int = 0
    compliant_items: List[ComplianceRequirementItem] = Field(default_factory=list)
    non_compliant_items: List[ComplianceRequirementItem] = Field(default_factory=list)
    partially_compliant_items: List[ComplianceRequirementItem] = Field(default_factory=list)
    missing_information_items: List[ComplianceRequirementItem] = Field(default_factory=list)
    not_applicable_items: List[ComplianceRequirementItem] = Field(default_factory=list)
    human_review_items: List[ComplianceRequirementItem] = Field(default_factory=list)

    creative_claims_review: List[ComplianceRequirementItem] = Field(default_factory=list)
    labeling_review: List[ComplianceRequirementItem] = Field(default_factory=list)
    ingredient_review: List[ComplianceRequirementItem] = Field(default_factory=list)
    allergen_review: List[ComplianceRequirementItem] = Field(default_factory=list)
    nutrition_review: List[ComplianceRequirementItem] = Field(default_factory=list)
    packaging_review: List[ComplianceRequirementItem] = Field(default_factory=list)
    advertising_claims_review: List[ComplianceRequirementItem] = Field(default_factory=list)

    critical_issues: List[ComplianceRequirementItem] = Field(default_factory=list)
    high_priority_issues: List[ComplianceRequirementItem] = Field(default_factory=list)
    corrective_actions: List[str] = Field(default_factory=list)
    regulatory_sources: List[RetrievedChunkRead] = Field(default_factory=list)
    citations: List[CitationRead] = Field(default_factory=list)
    assumptions: List[Assumption] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
