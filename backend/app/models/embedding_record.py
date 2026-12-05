"""Embedding record ORM model (Phase 3)."""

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
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from app.models.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.knowledge_chunk import KnowledgeChunk

class EmbeddingStatus(str, enum.Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

_JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class EmbeddingRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Stores embedding vectors for knowledge chunks.

    In production (PostgreSQL + pgvector) the `vector_data` column would be a pgvector VECTOR.
    For SQLite tests the vectors are stored as JSON arrays.
    """

    __tablename__ = "embedding_records"

    # Inherited primary key 'id'
    chunk_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_chunks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    embedding_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(128), nullable=False)
    embedding_dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    embedding_status: Mapped[EmbeddingStatus] = mapped_column(
        Enum(EmbeddingStatus, name="embedding_status"),
        default=EmbeddingStatus.PENDING,
        nullable=False,
    )
    # Stores list[float] serialised as JSON. In production use pgvector column.
    vector_data: Mapped[Optional[list]] = mapped_column(_JSON_TYPE, nullable=True)
    embedding_metadata: Mapped[Optional[dict]] = mapped_column(_JSON_TYPE, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "chunk_id",
            "embedding_provider",
            "embedding_model",
            "embedding_version",
            name="uq_embedding_records_chunk_provider_model_ver",
        ),
    )

    # Relationships
    chunk: Mapped["KnowledgeChunk"] = relationship(
        "KnowledgeChunk", back_populates="embedding_records"
    )

    def __repr__(self) -> str:
        return (
            f"<EmbeddingRecord id={self.id!r} chunk={self.chunk_id!r} "
            f"provider={self.embedding_provider!r}>"
        )
