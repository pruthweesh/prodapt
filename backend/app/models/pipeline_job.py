"""PipelineJob ORM model definition."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from .agent_output import AgentOutput
    from .copilot_conversation import CopilotConversation
    from .copilot_message import CopilotMessage
    from .product import Product
    from .product_variant import ProductVariant


class JobStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class PipelineJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "pipeline_jobs"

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
    status: Mapped[JobStatus] = mapped_column(
        SAEnum(JobStatus, name="job_status"),
        default=JobStatus.PENDING,
        nullable=False,
        index=True,
    )
    current_stage: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expansion_strategy: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    selected_locations: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSONType, nullable=True)
    pipeline_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)

    product: Mapped["Product"] = relationship("Product", back_populates="jobs")
    outputs: Mapped[List["AgentOutput"]] = relationship(
        "AgentOutput",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    variants: Mapped[List["ProductVariant"]] = relationship(
        "ProductVariant",
        back_populates="job",
    )
    copilot_messages: Mapped[List["CopilotMessage"]] = relationship(
        "CopilotMessage",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    copilot_conversations: Mapped[List["CopilotConversation"]] = relationship(
        "CopilotConversation",
        back_populates="job",
        cascade="all, delete-orphan",
    )
