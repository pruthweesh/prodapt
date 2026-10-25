"""
backend/app/schemas/geo_intelligence.py
Input and output contracts for the Geo-Intelligence agent.
"""

from __future__ import annotations

from enum import Enum
from typing import List

from pydantic import BaseModel, Field

from app.schemas.common import BaseAgentOutput, Product, TargetMarket


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class GeoIntelligenceInput(BaseModel):
    product: Product
    target_market: TargetMarket


# ---------------------------------------------------------------------------
# Output sub-models
# ---------------------------------------------------------------------------

class GeoCategory(str, Enum):
    competitor = "competitor"
    distribution = "distribution"
    footfall = "footfall"


class GeoRecommendation(BaseModel):
    lat: float = Field(..., description="Latitude of the recommended location.")
    lng: float = Field(..., description="Longitude of the recommended location.")
    name: str = Field(..., description="Location or venue name.")
    category: GeoCategory = Field(..., description="Type of geo recommendation.")
    rationale: str = Field(..., description="Why this location is recommended.")
    score: int = Field(..., ge=0, le=100, description="Relevance / priority score (0–100).")


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class GeoIntelligenceOutput(BaseAgentOutput):
    geo_recommendations: List[GeoRecommendation] = Field(
        default_factory=list,
        description="Map-ready geo recommendations for the target market.",
    )
