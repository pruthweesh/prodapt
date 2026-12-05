"""UserSettings ORM model for persisted account, notification, and workspace preferences."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from .user import User


class UserSettings(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    theme: Mapped[str] = mapped_column(String(24), nullable=False, default="light")
    email_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pipeline_alerts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    default_target_state: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    default_currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    compact_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    data_retention_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user: Mapped["User"] = relationship("User", back_populates="settings")
