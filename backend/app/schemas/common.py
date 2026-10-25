"""
backend/app/schemas/common.py
Shared Pydantic v2 primitives used across all agent schemas.
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Shared enumerations
# ---------------------------------------------------------------------------

class Confidence(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class RegionType(str, Enum):
    state = "state"
    country = "country"
    city = "city"


# ---------------------------------------------------------------------------
# Shared sub-models
# ---------------------------------------------------------------------------

class Assumption(BaseModel):
    field: str = Field(..., description="The field or decision that was assumed.")
    assumption: str = Field(..., description="What was assumed.")
    confidence: Confidence = Field(..., description="Confidence in the assumption.")


# ---------------------------------------------------------------------------
# Shared input models
# ---------------------------------------------------------------------------

class Product(BaseModel):
    name: str = Field(..., description="Product name.")
    category: str = Field(..., description="Product category (e.g. FMCG, SaaS, F&B).")
    description: str = Field(..., description="Brief product description.")
    base_price: Optional[float] = Field(None, description="Current/origin market price, if known.")


class TargetMarket(BaseModel):
    name: str = Field(..., description="Human-readable market name (e.g. 'Tamil Nadu').")
    country: str = Field(..., description="ISO country name or code.")
    region_type: RegionType = Field(..., description="Granularity of the target market.")


# ---------------------------------------------------------------------------
# Base output (all agents extend this)
# ---------------------------------------------------------------------------

class BaseAgentOutput(BaseModel):
    confidence: Confidence = Field(..., description="Overall confidence in this output.")
    rationale: str = Field(..., description="Why the conclusion was reached.")
    assumptions: List[Assumption] = Field(
        default_factory=list,
        description="Explicit assumptions made where data was missing.",
    )
    data_sources_used: List[str] = Field(
        default_factory=list,
        description="Data sources consulted to produce this output.",
    )
