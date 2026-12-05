"""Product ORM model definition."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, List, Optional
import uuid

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from .copilot_conversation import CopilotConversation
    from .copilot_message import CopilotMessage
    from .pipeline_job import PipelineJob
    from .product_asset import ProductAsset
    from .product_variant import ProductVariant


class ProductType(str, Enum):
    HARD = "HARD"
    SOFT = "SOFT"
    IDEA = "IDEA"


class Product(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("base_price IS NULL OR base_price >= 0", name="ck_products_base_price_non_negative"),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    product_type: Mapped[ProductType] = mapped_column(
        SAEnum(ProductType, name="product_type"),
        default=ProductType.HARD,
        nullable=False,
        index=True,
    )
    category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    subcategory: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    base_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    ingredients_or_materials: Mapped[Optional[List[str]]] = mapped_column(JSONType, nullable=True)
    current_markets: Mapped[Optional[List[str]]] = mapped_column(JSONType, nullable=True)
    type_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    image_urls: Mapped[Optional[Dict[str, str]]] = mapped_column(JSONType, nullable=True)
    brand_asset_urls: Mapped[Optional[List[str]]] = mapped_column(JSONType, nullable=True)
    product_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    brand_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    profile_status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)
    confirmed_profile: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    profile_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    assets: Mapped[List["ProductAsset"]] = relationship(
        "ProductAsset",
        back_populates="product",
        cascade="all, delete-orphan",
    )

    variants: Mapped[List["ProductVariant"]] = relationship(
        "ProductVariant",
        back_populates="product",
        cascade="all, delete-orphan",
    )
    jobs: Mapped[List["PipelineJob"]] = relationship(
        "PipelineJob",
        back_populates="product",
        cascade="all, delete-orphan",
    )
    copilot_messages: Mapped[List["CopilotMessage"]] = relationship(
        "CopilotMessage",
        back_populates="product",
        cascade="all, delete-orphan",
    )
    copilot_conversations: Mapped[List["CopilotConversation"]] = relationship(
        "CopilotConversation",
        back_populates="product",
        cascade="all, delete-orphan",
    )
