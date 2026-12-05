"""ExpansionPlaybook ORM model definition – Phase 11."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class ExpansionPlaybook(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted Expansion Playbook metadata and synthesized 17-section report."""

    __tablename__ = "expansion_playbooks"

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pipeline_jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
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
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    target_location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    completion_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PARTIAL")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    playbook_data: Mapped[Dict[str, Any]] = mapped_column(JSONType, nullable=False)
    missing_sections: Mapped[Optional[List[str]]] = mapped_column(JSONType, nullable=True)
    pdf_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False,
    )

    job = relationship("PipelineJob")
    product = relationship("Product")
