"""Knowledge ingestion job ORM model (Phase 3)."""

import enum
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from uuid import uuid4, UUID

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from app.models.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.knowledge_base import KnowledgeBase
    from app.models.knowledge_document import KnowledgeDocument

class IngestionJobStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

_JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class KnowledgeIngestionJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks the progress of a document ingestion pipeline run."""

    __tablename__ = "knowledge_ingestion_jobs"

    # Inherited primary key 'id'
    document_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    knowledge_base_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[IngestionJobStatus] = mapped_column(
        Enum(IngestionJobStatus, name="ingestion_job_status"),
        default=IngestionJobStatus.PENDING,
        nullable=False,
        index=True,
    )
    current_stage: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    total_chunks: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    processed_chunks: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    failed_chunks: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    processing_metadata: Mapped[Optional[dict]] = mapped_column(_JSON_TYPE, nullable=True)

    # Relationships
    document: Mapped[Optional["KnowledgeDocument"]] = relationship(
        "KnowledgeDocument", back_populates="ingestion_jobs"
    )
    knowledge_base: Mapped["KnowledgeBase"] = relationship(
        "KnowledgeBase", back_populates="ingestion_jobs"
    )

    def __repr__(self) -> str:
        return f"<KnowledgeIngestionJob id={self.id!r} status={self.status!r}>"
