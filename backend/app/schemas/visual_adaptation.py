"""
backend/app/schemas/visual_adaptation.py
Input and output contracts for the Visual Adaptation agent.
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.common import BaseAgentOutput
from app.schemas.creative_modifier import AdaptationVariant


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class BrandAssets(BaseModel):
    logo_url: Optional[str] = Field(None, description="URL of the brand logo asset.")
    reference_urls: List[str] = Field(
        default_factory=list,
        description="URLs of existing packaging / poster / UI reference assets.",
    )


class VisualAdaptationInput(BaseModel):
    creative_brief_variants: List[AdaptationVariant] = Field(
        ..., description="Adaptation briefs from the Creative Modifier agent."
    )
    brand_assets: BrandAssets


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------

class VisualStatus(str, Enum):
    generated = "generated"
    failed = "failed"
    brief_only = "brief_only"  # fallback: no image, brief preserved


class GeneratedVariant(BaseModel):
    variant_id: str = Field(..., description="Matches the variant_id from the creative brief.")
    generation_prompt: str = Field(..., description="The prompt sent to the image model.")
    brief_reference: str = Field(
        ..., description="References the source variant_id from the creative brief."
    )
    asset_url: Optional[str] = Field(
        None,
        description="URL of the generated asset. None if generation failed.",
    )
    generation_notes: Optional[str] = Field(
        None, description="Notes from the generation process (model used, seed, etc.)."
    )
    status: VisualStatus = Field(
        VisualStatus.generated,
        description="Outcome: generated, failed, or brief_only fallback.",
    )
    # Populated by downstream agents:
    compliance_status: Optional[str] = Field(None)
    forecast_score: Optional[float] = Field(None)
    risk_flags: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class VisualAdaptationOutput(BaseAgentOutput):
    generated_variants: List[GeneratedVariant] = Field(
        ...,
        description="3 variants for MVP; up to 5 for full implementation.",
    )
