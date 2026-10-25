"""
backend/app/schemas/business_growth_optimizer.py
Input and output contracts for the Business Growth Optimizer agent.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.common import BaseAgentOutput
from app.schemas.compliance_validator import ComplianceValidatorOutput
from app.schemas.creative_modifier import CreativeModifierOutput
from app.schemas.cultural_analyst import CulturalAnalystOutput
from app.schemas.geo_intelligence import GeoIntelligenceOutput
from app.schemas.risk_simulator import RiskSimulatorOutput
from app.schemas.sales_forecaster import SalesForecasterOutput
from app.schemas.visual_adaptation import VisualAdaptationOutput


# ---------------------------------------------------------------------------
# Input — consumes all prior agent outputs
# ---------------------------------------------------------------------------

class BusinessGrowthOptimizerInput(BaseModel):
    cultural_analysis: CulturalAnalystOutput
    geo_intelligence: GeoIntelligenceOutput
    creative_output: CreativeModifierOutput
    visual_output: VisualAdaptationOutput
    compliance_output: ComplianceValidatorOutput
    sales_forecast: SalesForecasterOutput
    risk_simulation: RiskSimulatorOutput


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------

class PricingGuidance(BaseModel):
    recommended_price_range: str = Field(
        ..., description="Suggested retail price range for this market."
    )
    positioning: str = Field(
        ..., description="Market positioning (e.g. premium, mass-market, value)."
    )
    notes: Optional[str] = Field(None)


class DistributionPlan(BaseModel):
    channels: List[str] = Field(
        ..., description="Recommended distribution channels (geo_intelligence-grounded)."
    )
    priority_locations: List[str] = Field(
        default_factory=list,
        description="Priority location types derived directly from Geo-Intelligence output.",
    )
    notes: Optional[str] = Field(None)


class LaunchTiming(BaseModel):
    recommended_window: str = Field(
        ..., description="Suggested launch window (festival/season-grounded)."
    )
    festival_reference: Optional[str] = Field(
        None,
        description="The festival or seasonal event from the Cultural Analyst output this timing references.",
    )
    notes: Optional[str] = Field(None)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class BusinessGrowthOptimizerOutput(BaseAgentOutput):
    pricing_guidance: PricingGuidance
    marketing_channels: List[str] = Field(
        ..., description="Recommended marketing channels for this market."
    )
    launch_timing: LaunchTiming
    distribution_plan: DistributionPlan
    business_recommendations: List[str] = Field(
        ...,
        description="Prioritised list of actionable business recommendations.",
    )
