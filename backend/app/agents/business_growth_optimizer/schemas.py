"""Pydantic v2 input and output schemas for the Business Growth Optimizer Agent."""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from ...schemas.common import Assumption
from ...schemas.knowledge_retrieval import CitationRead
from ...services.evidence_assessment_service import EvidenceConfidence
from ..base import AgentExecutionMeta, AgentExecutionProvenance, FieldProvenance
from ..compliance_validator.schemas import ComplianceValidatorOutput
from ..creative_modifier.schemas import CreativeModifierOutput
from ..cultural_analyst.schemas import CulturalAnalystOutput
from ..location_recommender.schemas import LocationRecommenderOutput
from ..product_profiler.schemas import ProductProfilerOutput, ProfilerEvidenceSummary
from ..success_analog_advisor.schemas import SuccessAnalogAdvisorOutput


class ActionPriority(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class LaunchReadinessLevel(str, Enum):
    READY = "READY"
    CONDITIONAL_ON_COMPLIANCE = "CONDITIONAL_ON_COMPLIANCE"
    NEEDS_FINANCIAL_OR_EVIDENCE_DATA = "NEEDS_FINANCIAL_OR_EVIDENCE_DATA"


class CompetitorComparableInput(BaseModel):
    """Optional user-supplied competitor comparable for pricing benchmarking."""

    competitor_name: str = Field(..., min_length=1, max_length=200)
    channel: str = Field(default="general_retail", max_length=64)
    price: Decimal = Field(..., gt=0)
    currency: str = Field(default="INR", max_length=10)
    unit_quantity: Optional[Decimal] = Field(default=None, gt=0)
    unit_type: str = Field(default="pack", max_length=32)  # g, kg, ml, l, pack, unit
    source_url: Optional[str] = Field(default=None, max_length=500)
    is_recent: bool = True


class BusinessGrowthOptimizerInput(BaseModel):
    """Input payload for Business Growth Optimizer Agent."""

    # Product information
    product_id: Optional[UUID] = None
    product_profile: Optional[ProductProfilerOutput] = None
    product_name: Optional[str] = Field(default=None, max_length=255)
    product_category: Optional[str] = Field(default=None, max_length=120)
    product_type: Optional[str] = Field(default=None, max_length=32)
    product_description: Optional[str] = Field(default=None, max_length=4000)
    ingredients_or_materials: Optional[List[str]] = None
    dietary_characteristics: Optional[List[str]] = None
    packaging_details: Optional[str] = Field(default=None, max_length=500)
    current_selling_price: Optional[Decimal] = Field(default=None, gt=0)
    currency: str = Field(default="INR", max_length=10)
    unit_quantity: Optional[Decimal] = Field(default=None, gt=0)
    unit_type: str = Field(default="pack", max_length=32)
    manufacturing_cost: Optional[Decimal] = Field(default=None, ge=0)
    packaging_cost: Optional[Decimal] = Field(default=None, ge=0)
    distribution_cost: Optional[Decimal] = Field(default=None, ge=0)
    marketing_cost_per_unit: Optional[Decimal] = Field(default=None, ge=0)
    fixed_costs: Optional[Decimal] = Field(default=None, ge=0)
    target_audience: Optional[str] = Field(default=None, max_length=500)
    current_market: Optional[str] = Field(default=None, max_length=255)

    # Previous agent outputs (all 10-agent upstream context for cross-agent synthesis;
    # geo/visual/risk typed as Any to avoid circular import with risk_simulator.schemas)
    location_recommendations: Optional[LocationRecommenderOutput] = None
    cultural_analysis: Optional[CulturalAnalystOutput] = None
    geo_output: Optional[Any] = None
    success_analog_analysis: Optional[SuccessAnalogAdvisorOutput] = None
    creative_output: Optional[CreativeModifierOutput] = None
    visual_output: Optional[Any] = None
    compliance_output: Optional[ComplianceValidatorOutput] = None
    risk_output: Optional[Any] = None

    # Business constraints
    target_location: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=120)
    flexible_geography: bool = False
    business_budget: Optional[Decimal] = Field(default=None, ge=0)
    marketing_budget: Optional[Decimal] = Field(default=None, ge=0)
    distribution_constraints: Optional[str] = Field(default=None, max_length=500)
    production_capacity: Optional[str] = Field(default=None, max_length=255)
    desired_profit_margin: Optional[Decimal] = Field(default=None, ge=0, lt=100)
    expansion_objectives: Optional[List[str]] = None
    preferred_distribution_channels: Optional[List[str]] = None
    competitor_information: Optional[List[CompetitorComparableInput]] = None
    additional_context: Optional[Dict[str, Any]] = None

    # Execution
    job_id: Optional[UUID] = None
    persist_output: bool = False
    request_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned or len(cleaned) < 3 or not cleaned.isalpha():
            raise ValueError("Currency must be a valid 3-letter ISO code (e.g. INR).")
        return cleaned

    @field_validator(
        "product_name",
        "product_category",
        "product_type",
        "product_description",
        "packaging_details",
        "target_audience",
        "current_market",
        "target_location",
        "state",
        "city",
        "distribution_constraints",
        "production_capacity",
        "unit_type",
    )
    @classmethod
    def strip_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class RecommendationDetail(BaseModel):
    """Standardized recommendation item with provenance, evidence, and structured business guidance."""

    description: str
    reason: str
    priority: ActionPriority
    expected_benefit: str
    required_resources: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    evidence_references: List[str] = Field(default_factory=list)
    provenance: FieldProvenance
    confidence: EvidenceConfidence
    human_validation_needed: bool = True
    # Structured business presentation fields (backward-compatible optionals)
    title: Optional[str] = None
    recommendation_category: Optional[str] = None
    what_to_do: Optional[str] = None
    why_recommended: Optional[str] = None
    product_relevance: Optional[str] = None
    location_relevance: Optional[str] = None
    implementation_guidance: List[str] = Field(default_factory=list)
    expected_value: Optional[str] = None
    risks_and_tradeoffs: List[str] = Field(default_factory=list)
    validation_needed: Optional[str] = None
    action_disposition: Optional[str] = None
    suitability: Optional[str] = None


class CompetitorPriceComparison(BaseModel):
    competitor_name: str
    channel: str
    observed_price: Decimal
    currency: str
    normalized_price_per_base_unit: Optional[Decimal] = None
    normalized_unit: Optional[str] = None
    source_url: Optional[str] = None
    citation_id: Optional[UUID] = None
    is_recent: bool = True
    is_verified_comparable: bool = False


class ChannelPricingRecommendation(BaseModel):
    channel: str
    recommended_price: Optional[Decimal] = None
    currency: str
    unit_label: str
    comparable_count: int = 0
    evidence_sources: List[str] = Field(default_factory=list)
    citation_ids: List[UUID] = Field(default_factory=list)
    rationale: str
    confidence: EvidenceConfidence
    provenance: FieldProvenance
    human_validation_needed: bool = True


class ProfitabilityMetrics(BaseModel):
    available: bool
    currency: str
    selling_price: Optional[Decimal] = None
    unit_manufacturing_cost: Optional[Decimal] = None
    packaging_cost: Optional[Decimal] = None
    distribution_cost: Optional[Decimal] = None
    marketing_cost_per_unit: Optional[Decimal] = None
    total_unit_cogs: Optional[Decimal] = None
    gross_profit: Optional[Decimal] = None
    gross_margin_pct: Optional[Decimal] = None
    gross_margin_verified: bool = True
    contribution_margin: Optional[Decimal] = None
    missing_inputs: List[str] = Field(default_factory=list)
    formula_notes: List[str] = Field(default_factory=list)


class BreakEvenAnalysis(BaseModel):
    available: bool
    currency: str
    fixed_costs: Optional[Decimal] = None
    variable_cost_per_unit: Optional[Decimal] = None
    contribution_margin_per_unit: Optional[Decimal] = None
    break_even_quantity: Optional[Decimal] = None
    reason_if_unavailable: Optional[str] = None


class FinancialScenario(BaseModel):
    scenario_name: str
    is_illustrative_scenario: bool = True
    assumed_selling_price: Decimal
    assumed_unit_cost: Decimal
    gross_profit_per_unit: Decimal
    gross_margin_pct: Decimal
    note: str


class DistributionChannelRecommendation(BaseModel):
    channel: str
    suitability: str
    reason: str
    estimated_operational_requirements: List[str] = Field(default_factory=list)
    benefits: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    evidence_references: List[str] = Field(default_factory=list)
    confidence: EvidenceConfidence
    human_validation_needed: bool = True
    # Structured 12-field business upgrade fields
    title: Optional[str] = None
    what_to_do: Optional[str] = None
    why_recommended: Optional[str] = None
    product_relevance: Optional[str] = None
    location_relevance: Optional[str] = None
    implementation_guidance: List[str] = Field(default_factory=list)
    expected_value: Optional[str] = None
    evidence: List[str] = Field(default_factory=list)
    risks_and_tradeoffs: List[str] = Field(default_factory=list)
    priority: Optional[str] = None
    validation_needed: Optional[str] = None
    action_disposition: Optional[str] = None


class LandedCostComponent(BaseModel):
    component: str
    category: str
    status: str = Field(default="UNVERIFIED_REQUIRED")  # SUPPLIED | CALCULATED_REFERENCE | UNVERIFIED_REQUIRED
    amount: Optional[Decimal] = None
    currency: Optional[str] = None
    notes: str


class LandedCostModel(BaseModel):
    source_currency: str
    target_currency: str
    unit_manufacturing_cost: Optional[Decimal] = None
    wholesale_reference_price: Optional[Decimal] = None
    retail_reference_price: Optional[Decimal] = None
    domestic_wholesale_spread: Optional[Decimal] = None
    domestic_wholesale_margin_pct: Optional[Decimal] = None
    domestic_retail_spread: Optional[Decimal] = None
    domestic_retail_gross_margin_pct: Optional[Decimal] = None
    wholesale_to_retail_spread: Optional[Decimal] = None
    export_net_margin_verified: bool = False
    unverified_cost_count: int = 0
    verified_supplied_subtotal: Optional[Decimal] = None
    estimated_total_landed_cost: Optional[Decimal] = None
    fx_rate_applied: Optional[Decimal] = None
    fx_rate_date: Optional[str] = None
    fx_rate_source: Optional[str] = None
    missing_cost_inputs: List[str] = Field(default_factory=list)
    components: List[LandedCostComponent] = Field(default_factory=list)
    interpretation_note: str


class OpportunityTrackOption(BaseModel):
    track_key: str  # ORIGINAL_CONTINUATION | MODIFIED_ORIGINAL | LOCATION_INSPIRED_COLLECTION | COMPLEMENTARY_PRODUCTS
    title: str
    rank: int = Field(..., ge=1)
    composite_score: float
    suitability: str
    evidence_confidence: str
    commercial_opportunity_potential: str
    summary: str
    target_customer_segments: List[str] = Field(default_factory=list)
    recommended_channels: List[str] = Field(default_factory=list)
    what_to_change_or_build: List[str] = Field(default_factory=list)
    what_to_keep_intact: List[str] = Field(default_factory=list)
    cultural_and_craft_alignment: str
    operational_requirements: List[str] = Field(default_factory=list)
    key_risks: List[str] = Field(default_factory=list)
    validation_steps: List[str] = Field(default_factory=list)
    criterion_breakdown: Dict[str, float] = Field(default_factory=dict)


class BusinessGrowthOptimizerOutput(BaseModel):
    """Strict Pydantic v2 response returned by the Business Growth Optimizer Agent."""

    product_name: str
    target_location: str
    overall_business_assessment: str
    launch_readiness: LaunchReadinessLevel

    market_entry_strategy: List[RecommendationDetail] = Field(default_factory=list)
    target_customer_segments: List[str] = Field(default_factory=list)
    market_entry_priorities: List[str] = Field(default_factory=list)
    launch_sequence: List[str] = Field(default_factory=list)

    pricing_analysis: Dict[str, Any] = Field(default_factory=dict)
    pricing_recommendations: List[ChannelPricingRecommendation] = Field(default_factory=list)
    competitor_price_comparisons: List[CompetitorPriceComparison] = Field(default_factory=list)

    financial_analysis: Dict[str, Any] = Field(default_factory=dict)
    profitability_metrics: ProfitabilityMetrics
    break_even_analysis: BreakEvenAnalysis
    financial_scenarios: List[FinancialScenario] = Field(default_factory=list)

    distribution_strategy: List[DistributionChannelRecommendation] = Field(default_factory=list)
    marketing_strategy: List[RecommendationDetail] = Field(default_factory=list)
    customer_acquisition_strategy: List[RecommendationDetail] = Field(default_factory=list)
    growth_opportunities: List[RecommendationDetail] = Field(default_factory=list)
    short_term_actions: List[RecommendationDetail] = Field(default_factory=list)
    long_term_actions: List[RecommendationDetail] = Field(default_factory=list)

    business_risks: List[str] = Field(default_factory=list)
    operational_requirements: List[str] = Field(default_factory=list)
    # Cross-agent validation, domain synthesis, and keep-unchanged guidance
    product_domain: Optional[str] = None
    target_country: Optional[str] = None
    keep_unchanged: List[str] = Field(default_factory=list)
    no_modification_justified: bool = False
    synthesized_recommendations: List[RecommendationDetail] = Field(default_factory=list)
    cross_agent_conflicts: List[str] = Field(default_factory=list)
    layered_product_intelligence: Optional[Dict[str, Any]] = None
    strategy_b_adaptation_proposal: Optional[Dict[str, Any]] = None
    strategy_b_value_discovery: Optional[Dict[str, Any]] = None
    strategy_b_opportunity_portfolio: List[OpportunityTrackOption] = Field(default_factory=list)
    landed_cost_model: Optional[LandedCostModel] = None
    assumptions: List[Assumption] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    evidence: ProfilerEvidenceSummary
    citations: List[CitationRead] = Field(default_factory=list)
    confidence: EvidenceConfidence
    warnings: List[str] = Field(default_factory=list)
    external_research_notes: Optional[Dict[str, Any]] = None
    execution_provenance: Optional[AgentExecutionProvenance] = None
    execution: AgentExecutionMeta
