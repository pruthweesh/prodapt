"""Knowledge chunk ORM model (Phase 3)."""

import enum
from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from uuid import uuid4, UUID

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from app.models.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.embedding_record import EmbeddingRecord
    from app.models.knowledge_base import KnowledgeBase
    from app.models.knowledge_citation import KnowledgeCitation
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.knowledge_document_version import KnowledgeDocumentVersion

class ChunkType(str, enum.Enum):
    TEXT = "TEXT"
    TABLE = "TABLE"
    HEADING = "HEADING"
    LIST = "LIST"

class ChunkEmbeddingStatus(str, enum.Enum):
    PENDING = "PENDING"
    GENERATING = "GENERATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

_JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class KnowledgeChunk(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A single chunk of text derived from a knowledge document."""

    __tablename__ = "knowledge_chunks"

    # Inherited primary key 'id'
    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    knowledge_base_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_version_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_document_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    token_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    section_title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    chunk_type: Mapped[ChunkType] = mapped_column(
        Enum(ChunkType, name="chunk_type"),
        default=ChunkType.TEXT,
        nullable=False,
    )
    chunk_metadata: Mapped[Optional[dict]] = mapped_column("metadata", _JSON_TYPE, nullable=True)
    embedding_status: Mapped[ChunkEmbeddingStatus] = mapped_column(
        Enum(ChunkEmbeddingStatus, name="chunk_embedding_status"),
        default=ChunkEmbeddingStatus.PENDING,
        nullable=False,
        index=True,
    )

    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_knowledge_chunks_doc_idx"),
        Index("ix_knowledge_chunks_kb_embedding", "knowledge_base_id", "embedding_status"),
    )

    # Relationships
    document: Mapped["KnowledgeDocument"] = relationship(
        "KnowledgeDocument", back_populates="chunks"
    )
    knowledge_base: Mapped["KnowledgeBase"] = relationship("KnowledgeBase")
    document_version: Mapped[Optional["KnowledgeDocumentVersion"]] = relationship(
        "KnowledgeDocumentVersion", back_populates="chunks"
    )
    embedding_records: Mapped[List["EmbeddingRecord"]] = relationship(
        "EmbeddingRecord",
        back_populates="chunk",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    citations: Mapped[List["KnowledgeCitation"]] = relationship(
        "KnowledgeCitation",
        back_populates="chunk",
    )

    def __repr__(self) -> str:
        return f"<KnowledgeChunk id={self.id!r} doc={self.document_id!r} idx={self.chunk_index}>"
