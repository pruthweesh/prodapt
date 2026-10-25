"""
backend/app/schemas/cultural_analyst.py
Input and output contracts for the Cultural Analyst agent.
"""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field

from app.schemas.common import BaseAgentOutput, Product, TargetMarket


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class CulturalAnalystInput(BaseModel):
    product: Product
    target_market: TargetMarket


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------

class Festival(BaseModel):
    name: str = Field(..., description="Festival name.")
    timing: str = Field(..., description="Typical timing / season.")
    relevance_to_product: str = Field(..., description="Why this festival matters for the product.")


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class CulturalAnalystOutput(BaseAgentOutput):
    demographics_summary: str = Field(
        ..., description="Summary of the target market's demographic profile."
    )
    cultural_notes: List[str] = Field(
        default_factory=list,
        description="Key cultural observations relevant to product adaptation.",
    )
    relevant_festivals: List[Festival] = Field(
        default_factory=list,
        description="Festivals or seasonal periods relevant to the product.",
    )
    preferences_and_taboos: List[str] = Field(
        default_factory=list,
        description="Notable consumer preferences and cultural taboos.",
    )
