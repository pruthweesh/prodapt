"""Pydantic v2 schemas for Product API endpoints."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..models.product import ProductType


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Unique product name.")
    brand_name: Optional[str] = Field(default=None, max_length=255, description="Optional brand name.")
    product_type: ProductType = Field(default=ProductType.HARD, description="Product type: HARD, SOFT, or IDEA.")
    category: Optional[str] = Field(default=None, max_length=120, description="Product category.")
    subcategory: Optional[str] = Field(default=None, max_length=120, description="Product subcategory.")
    description: Optional[str] = Field(default=None, description="Optional product description.")
    base_price: Optional[Decimal] = Field(default=None, ge=0, description="Origin market base price.")
    currency: str = Field(default="INR", max_length=10, description="Currency code.")
    ingredients_or_materials: Optional[List[str]] = Field(default=None)
    current_markets: Optional[List[str]] = Field(default=None)
    type_details: Optional[Dict[str, Any]] = Field(default=None)
    image_urls: Optional[Dict[str, str]] = Field(default=None)
    brand_asset_urls: Optional[List[str]] = Field(default=None)
    product_metadata: Optional[Dict[str, Any]] = Field(default=None)

    @field_validator("name")
    @classmethod
    def validate_non_empty_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Product name must not be empty or whitespace-only.")
        return stripped


class ProductRead(BaseModel):
    id: UUID
    name: str
    brand_name: Optional[str] = None
    product_type: ProductType
    category: Optional[str] = None
    subcategory: Optional[str] = None
    description: Optional[str] = None
    base_price: Optional[Decimal] = None
    currency: str
    ingredients_or_materials: Optional[List[str]] = None
    current_markets: Optional[List[str]] = None
    type_details: Optional[Dict[str, Any]] = None
    image_urls: Optional[Dict[str, str]] = None
    brand_asset_urls: Optional[List[str]] = None
    product_metadata: Optional[Dict[str, Any]] = None
    profile_status: str = "DRAFT"
    confirmed_profile: Optional[Dict[str, Any]] = None
    profile_confirmed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    brand_name: Optional[str] = Field(default=None, max_length=255)
    product_type: Optional[ProductType] = None
    category: Optional[str] = Field(default=None, max_length=120)
    subcategory: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = None
    base_price: Optional[Decimal] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, max_length=10)
    ingredients_or_materials: Optional[List[str]] = None
    current_markets: Optional[List[str]] = None
    type_details: Optional[Dict[str, Any]] = None
    product_metadata: Optional[Dict[str, Any]] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Product name must not be empty or whitespace-only.")
        return stripped


class ProductListResponse(BaseModel):
    total: int
    products: List[ProductRead]


class ProductProfileConfirmRequest(BaseModel):
    field_overrides: Dict[str, Any] = Field(default_factory=dict)
    accepted_fields: List[str] = Field(default_factory=list)
    rejected_fields: List[str] = Field(default_factory=list)
    resolved_conflicts: List[str] = Field(default_factory=list)
    accept_all_extracted: bool = False
    custom_attributes: Optional[Dict[str, Any]] = None
    accepted_custom_attributes: List[str] = Field(default_factory=list)
    rejected_custom_attributes: List[str] = Field(default_factory=list)
