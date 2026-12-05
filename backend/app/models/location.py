"""Location ORM model for target markets and geographic regions."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import CheckConstraint, Float, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from .product_variant import ProductVariant


class Location(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "locations"
    __table_args__ = (
        CheckConstraint("latitude IS NULL OR (latitude >= -90 AND latitude <= 90)", name="ck_locations_latitude_range"),
        CheckConstraint("longitude IS NULL OR (longitude >= -180 AND longitude <= 180)", name="ck_locations_longitude_range"),
        Index("ix_locations_country_state_district_city", "country", "state", "district", "city"),
    )

    country: Mapped[str] = mapped_column(String(100), default="India", nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    district: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    postal_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    geo_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)

    variants: Mapped[List["ProductVariant"]] = relationship(
        "ProductVariant",
        back_populates="location",
    )
