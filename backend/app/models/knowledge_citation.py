"""Knowledge citation ORM model (Phase 3)."""

import enum
from datetime import date, datetime
from typing import Optional, TYPE_CHECKING
from uuid import uuid4, UUID
import uuid

from sqlalchemy import (
    Integer,
    Date,
    DateTime,
    Enum,
    ForeignKey,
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
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.knowledge_document_version import KnowledgeDocumentVersion

class CitationSourceType(str, enum.Enum):
    OFFICIAL_GOVERNMENT = "OFFICIAL_GOVERNMENT"
    OFFICIAL_REGULATORY = "OFFICIAL_REGULATORY"
    OFFICIAL_RESEARCH = "OFFICIAL_RESEARCH"
    PEER_REVIEWED = "PEER_REVIEWED"
    REPUTABLE_INDUSTRY_REPORT = "REPUTABLE_INDUSTRY_REPORT"
    REPUTABLE_NEWS = "REPUTABLE_NEWS"
    COMPANY_PRIMARY_SOURCE = "COMPANY_PRIMARY_SOURCE"
    SECONDARY_SOURCE = "SECONDARY_SOURCE"
    USER_PROVIDED_UNVERIFIED = "USER_PROVIDED_UNVERIFIED"
    UNKNOWN = "UNKNOWN"

_JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class KnowledgeCitation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Traceable citation for retrieved knowledge chunks."""

    __tablename__ = "knowledge_citations"

    # Inherited primary key 'id'
    document_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    document_version_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_document_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    chunk_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_chunks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    citation_key: Mapped[str] = mapped_column(String(256), unique=True, nullable=False, index=True)
    source_title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    publisher: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    section_title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    publication_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source_type: Mapped[CitationSourceType] = mapped_column(
        Enum(CitationSourceType, name="citation_source_type"),
        default=CitationSourceType.UNKNOWN,
        nullable=False,
    )
    citation_metadata: Mapped[Optional[dict]] = mapped_column("citation_metadata", _JSON_TYPE, nullable=True)

    # Relationships
    document: Mapped[Optional["KnowledgeDocument"]] = relationship(
        "KnowledgeDocument", back_populates="citations"
    )
    document_version: Mapped[Optional["KnowledgeDocumentVersion"]] = relationship(
        "KnowledgeDocumentVersion", back_populates="citations"
    )
    chunk: Mapped[Optional["KnowledgeChunk"]] = relationship(
        "KnowledgeChunk", back_populates="citations"
    )

    def __repr__(self) -> str:
        return f"<KnowledgeCitation key={self.citation_key!r}>"
