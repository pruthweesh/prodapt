"""Pydantic v2 input, ordinal risk, and scenario schemas for Risk Simulator Agent."""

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
from ..creative_modifier.schemas import CreativeModifierOutput
from ..cultural_analyst.schemas import CulturalAnalystOutput
from ..geo_intelligence.schemas import GeoIntelligenceOutput
from ..location_recommender.schemas import LocationRecommenderOutput
from ..product_profiler.schemas import ProductProfilerOutput, ProfilerEvidenceSummary
from ..success_analog_advisor.schemas import SuccessAnalogAdvisorOutput
from ..visual_adaptation.schemas import VisualAdaptationOutput


class RiskCategory(str, Enum):
    REGULATORY_COMPLIANCE = "REGULATORY_COMPLIANCE"
    CULTURAL_ACCEPTANCE = "CULTURAL_ACCEPTANCE"
    PRODUCT_AND_INGREDIENT = "PRODUCT_AND_INGREDIENT"
    PRICING_AND_PROFITABILITY = "PRICING_AND_PROFITABILITY"
    COMPETITIVE_MARKET = "COMPETITIVE_MARKET"
    DISTRIBUTION_AND_LOGISTICS = "DISTRIBUTION_AND_LOGISTICS"
    MARKETING_AND_BRAND = "MARKETING_AND_BRAND"
    GEOGRAPHIC_INFRASTRUCTURE = "GEOGRAPHIC_INFRASTRUCTURE"
    OPERATIONAL = "OPERATIONAL"
    SEASONAL_DEMAND = "SEASONAL_DEMAND"
    DATA_UNCERTAINTY = "DATA_UNCERTAINTY"


class OrdinalLevel(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNKNOWN = "UNKNOWN"


class RiskSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RiskItem(BaseModel):
    """Individual identified risk with deterministic ordinal severity and mitigation."""

    risk_id: str
    category: RiskCategory
    description: str
    trigger_factors: List[str] = Field(default_factory=list)
    likelihood: OrdinalLevel
    impact: OrdinalLevel
    overall_severity: RiskSeverity
    supporting_evidence: Optional[str] = None
    linked_upstream_reference: Optional[str] = None
    citation_ids: List[UUID] = Field(default_factory=list)
    confidence: EvidenceConfidence
    provenance: FieldProvenance
    recommended_mitigation: str
    responsible_owner: str = "Product / Operations Lead"
    monitoring_indicators: List[str] = Field(default_factory=list)
    residual_risk: RiskSeverity


class RiskScenarioOutcome(BaseModel):
    """Illustrative scenario simulation (qualitative, never a statistical forecast)."""

    scenario_id: str
    scenario_name: str
    is_illustrative: bool = True
    is_statistical_forecast: bool = False
    assumptions: List[str] = Field(default_factory=list)
    input_variables: Dict[str, Any] = Field(default_factory=dict)
    evidence_backed_inputs: List[str] = Field(default_factory=list)
    expected_consequences: List[str] = Field(default_factory=list)
    recommended_contingency: str


class RiskSimulatorInput(BaseModel):
    """Input payload for Risk Simulator Agent integrating all upstream outputs."""

    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)

    location_recommendations: Optional[LocationRecommenderOutput] = None
    cultural_analysis: Optional[CulturalAnalystOutput] = None
    success_analog_analysis: Optional[SuccessAnalogAdvisorOutput] = None
    creative_output: Optional[CreativeModifierOutput] = None
    compliance_output: Optional[ComplianceValidatorOutput] = None
    growth_output: Optional[BusinessGrowthOptimizerOutput] = None
    visual_output: Optional[VisualAdaptationOutput] = None
    geo_output: Optional[GeoIntelligenceOutput] = None

    target_location: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    flexible_geography: bool = False
    additional_risk_notes: Optional[str] = Field(default=None, max_length=1000)

    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator("product_name", "product_category", "product_type", "target_location", "state", "city", "additional_risk_notes")
    @classmethod
    def strip_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class OverallRiskAssessment(BaseModel):
    overall_risk_level: RiskSeverity
    ordinal_framework_note: str = (
        "Deterministic ordinal risk matrix (not statistically calibrated probabilities)."
    )
    total_risks_identified: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    launch_blockers: List[str] = Field(default_factory=list)
    summary: str


class RiskSimulatorOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Risk Simulator Agent."""

    product_name: str
    target_location: str
    overall_risk_assessment: OverallRiskAssessment
    risks: List[RiskItem] = Field(default_factory=list)
    scenarios: List[RiskScenarioOutcome] = Field(default_factory=list)
    mitigation_recommendations: List[str] = Field(default_factory=list)
    missing_upstream_inputs: List[str] = Field(default_factory=list)
    assumptions: List[Assumption] = Field(default_factory=list)
    evidence: ProfilerEvidenceSummary
    citations: List[CitationRead] = Field(default_factory=list)
    confidence: EvidenceConfidence
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
