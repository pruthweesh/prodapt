"""
backend/app/schemas/compliance_validator.py
Input and output contracts for the Compliance Validator agent.
"""

from __future__ import annotations

from enum import Enum
from typing import List

from pydantic import BaseModel, Field

from app.schemas.common import BaseAgentOutput, TargetMarket
from app.schemas.creative_modifier import CreativeModifierOutput
from app.schemas.visual_adaptation import VisualAdaptationOutput


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class ComplianceValidatorInput(BaseModel):
    target_market: TargetMarket
    creative_output: CreativeModifierOutput
    visual_output: VisualAdaptationOutput


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------

class ComplianceStatus(str, Enum):
    passed = "pass"
    flagged = "flag"


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class ComplianceFlag(BaseModel):
    item: str = Field(..., description="The specific item (text, image, color, etc.) flagged.")
    concern: str = Field(..., description="Clear explanation of the concern.")
    source: str = Field(..., description="The regulation, cultural guide, or source cited.")
    severity: Severity = Field(..., description="Severity of the compliance concern.")


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class ComplianceValidatorOutput(BaseAgentOutput):
    compliance_status: ComplianceStatus = Field(
        ..., description="Overall pass/flag result across all validation paths."
    )
    flags: List[ComplianceFlag] = Field(
        default_factory=list,
        description="Individual compliance flags with grounded explanations.",
    )
    regulatory_notes: List[str] = Field(
        default_factory=list,
        description="Additional regulatory context not captured in individual flags.",
    )
