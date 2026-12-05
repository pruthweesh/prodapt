"""CopilotMessage ORM model for Prodapt AI Copilot conversation persistence."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, Optional

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, JSONType, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from .copilot_conversation import CopilotConversation
    from .pipeline_job import PipelineJob
    from .product import Product


class CopilotRole(str, Enum):
    USER = "USER"
    ASSISTANT = "ASSISTANT"
    SYSTEM = "SYSTEM"


class CopilotMessage(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "copilot_messages"
    __table_args__ = (
        CheckConstraint(
            "product_id IS NOT NULL OR job_id IS NOT NULL OR conversation_id IS NOT NULL",
            name="ck_copilot_messages_context_present",
        ),
    )

    conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("copilot_conversations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    job_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pipeline_jobs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    role: Mapped[CopilotRole] = mapped_column(
        SAEnum(CopilotRole, name="copilot_role"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    client_request_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    context_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False,
    )

    conversation: Mapped[Optional["CopilotConversation"]] = relationship(
        "CopilotConversation",
        back_populates="messages",
    )
    product: Mapped[Optional["Product"]] = relationship("Product", back_populates="copilot_messages")
    job: Mapped[Optional["PipelineJob"]] = relationship("PipelineJob", back_populates="copilot_messages")
