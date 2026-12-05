"""CopilotConversation ORM model for Phase 12 AI Copilot conversation management."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import Boolean, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from .copilot_message import CopilotMessage
    from .pipeline_job import PipelineJob
    from .product import Product


class CopilotConversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted conversational thread anchored to a Product/PipelineJob or general chat."""

    __tablename__ = "copilot_conversations"

    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    job_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pipeline_jobs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="New Conversation")
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    active_screen: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    target_location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    conversation_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)

    product: Mapped[Optional["Product"]] = relationship(
        "Product",
        back_populates="copilot_conversations",
    )
    job: Mapped[Optional["PipelineJob"]] = relationship(
        "PipelineJob",
        back_populates="copilot_conversations",
    )
    messages: Mapped[List["CopilotMessage"]] = relationship(
        "CopilotMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="CopilotMessage.created_at",
    )
