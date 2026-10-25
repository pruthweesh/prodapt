"""
backend/app/schemas/creative_modifier.py
Input and output contracts for the Creative Modifier agent.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.common import BaseAgentOutput, Product, TargetMarket
from app.schemas.cultural_analyst import CulturalAnalystOutput


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class CreativeModifierInput(BaseModel):
    product: Product
    target_market: TargetMarket
    cultural_analysis: CulturalAnalystOutput


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------

class AdaptationVariant(BaseModel):
    variant_id: str = Field(..., description="Unique variant identifier, e.g. 'v1'.")
    color_direction: str = Field(..., description="Recommended colour palette and direction.")
    imagery_notes: str = Field(..., description="Visual motifs, imagery, and regional style cues.")
    layout_notes: Optional[str] = Field(None, description="Layout or composition guidance.")
    messaging: Optional[str] = Field(None, description="Tagline or messaging direction.")
    packaging_size_change: Optional[str] = Field(
        None, description="SKU / packaging size recommendation."
    )
    feature_changes: List[str] = Field(
        default_factory=list,
        description="Specific feature changes for this market.",
    )
    ingredient_changes: List[str] = Field(
        default_factory=list,
        description="Ingredient substitutions or additions (F&B / FMCG).",
    )
    category_extensions: Dict[str, Any] = Field(
        default_factory=dict,
        description="Category-specific additional fields (packaging, UI, pricing, etc.).",
    )


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class CreativeModifierOutput(BaseAgentOutput):
    variants: List[AdaptationVariant] = Field(
        ..., description="One adaptation brief per visual variant (3 for MVP, up to 5 full)."
    )
