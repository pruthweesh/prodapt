"""ProductAsset ORM model for product images and uploaded specification documents."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, Optional
import uuid

from sqlalchemy import Boolean, Enum as SAEnum, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from .product import Product


class AssetKind(str, Enum):
    IMAGE = "IMAGE"
    DOCUMENT = "DOCUMENT"


class ExtractionStatus(str, Enum):
    PENDING = "PENDING"
    EXTRACTED = "EXTRACTED"
    UNSUPPORTED_VISION = "UNSUPPORTED_VISION"
    FAILED = "FAILED"


class ProductAsset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted metadata and extracted content for a product image or document."""

    __tablename__ = "product_assets"

    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    asset_kind: Mapped[AssetKind] = mapped_column(
        SAEnum(AssetKind, name="product_asset_kind"),
        nullable=False,
        index=True,
    )
    role_or_category: Mapped[str] = mapped_column(String(64), default="reference", nullable=False)
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(128), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(150), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(24), nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extracted_fields: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    extraction_status: Mapped[ExtractionStatus] = mapped_column(
        SAEnum(ExtractionStatus, name="product_extraction_status"),
        default=ExtractionStatus.PENDING,
        nullable=False,
    )
    extraction_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    vision_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    product: Mapped["Product"] = relationship("Product", back_populates="assets")
