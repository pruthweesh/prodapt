"""
backend/app/schemas/risk_simulator.py
Input and output contracts for the Risk Simulator agent.
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.common import BaseAgentOutput, TargetMarket
from app.schemas.compliance_validator import ComplianceValidatorOutput
from app.schemas.cultural_analyst import CulturalAnalystOutput
from app.schemas.geo_intelligence import GeoIntelligenceOutput


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class RiskSimulatorInput(BaseModel):
    target_market: TargetMarket
    cultural_analysis: CulturalAnalystOutput
    geo_intelligence: GeoIntelligenceOutput
    compliance_output: ComplianceValidatorOutput


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------

class RiskLevel(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class RiskCategory(str, Enum):
    regulatory = "regulatory"
    cultural = "cultural"
    market = "market"
    economic_political = "economic_political"
    currency_trade = "currency_trade"


class RiskFlag(BaseModel):
    category: RiskCategory = Field(..., description="Type of risk.")
    description: str = Field(..., description="Clear description of the risk.")
    linked_compliance_flag: Optional[str] = Field(
        None,
        description="Reference to a ComplianceFlag item if this risk derives from one.",
    )
    severity: RiskLevel = Field(..., description="Assessed severity of this risk.")
    mitigation: Optional[str] = Field(None, description="Suggested mitigation action.")


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class RiskSimulatorOutput(BaseAgentOutput):
    risk_flags: List[RiskFlag] = Field(
        default_factory=list,
        description="Individual identified risks.",
    )
    risk_level: RiskLevel = Field(
        ...,
        description="Overall risk level for this market entry.",
    )
    mitigation_notes: List[str] = Field(
        default_factory=list,
        description="High-level mitigation guidance.",
    )
