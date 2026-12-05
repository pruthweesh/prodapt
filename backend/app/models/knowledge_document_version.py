"""Knowledge document version ORM model (Phase 3)."""

import enum
from datetime import datetime
from typing import Optional, TYPE_CHECKING, List
from uuid import uuid4, UUID

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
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
    from app.models.knowledge_chunk import KnowledgeChunk
    from app.models.knowledge_citation import KnowledgeCitation
    from app.models.knowledge_document import KnowledgeDocument

class VersionProcessingStatus(str, enum.Enum):
    PENDING = "PENDING"
    EXTRACTING = "EXTRACTING"
    CHUNKING = "CHUNKING"
    EMBEDDING = "EMBEDDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class KnowledgeDocumentVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks versioning of knowledge documents."""

    __tablename__ = "knowledge_document_versions"

    # Inherited primary key from UUIDPrimaryKeyMixin
    document_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    document_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extracted_text_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    processing_status: Mapped[VersionProcessingStatus] = mapped_column(
        Enum(VersionProcessingStatus, name="version_processing_status"),
        default=VersionProcessingStatus.PENDING,
        nullable=False,
    )
    change_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "version_number",
            name="uq_knowledge_document_versions_doc_ver",
        ),
    )

    # Relationships
    document: Mapped[Optional["KnowledgeDocument"]] = relationship(
        "KnowledgeDocument", back_populates="versions"
    )
    chunks: Mapped[List["KnowledgeChunk"]] = relationship(
        "KnowledgeChunk",
        back_populates="document_version",
    )
    citations: Mapped[List["KnowledgeCitation"]] = relationship(
        "KnowledgeCitation",
        back_populates="document_version",
    )

    def __repr__(self) -> str:
        return f"<KnowledgeDocumentVersion doc={self.document_id!r} v={self.version_number}>"
