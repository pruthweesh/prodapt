"""Knowledge document ORM model (Phase 3)."""

import enum
from datetime import date, datetime
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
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

from uuid import UUID
from app.models.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.knowledge_base import KnowledgeBase
    from app.models.knowledge_chunk import KnowledgeChunk
    from app.models.knowledge_citation import KnowledgeCitation
    from app.models.knowledge_document_version import KnowledgeDocumentVersion
    from app.models.knowledge_ingestion_job import KnowledgeIngestionJob

class DocumentType(str, enum.Enum):
    PDF = "PDF"
    DOCX = "DOCX"
    TXT = "TXT"
    MARKDOWN = "MARKDOWN"
    CSV = "CSV"
    JSON = "JSON"
    STRUCTURED = "STRUCTURED"

class SourceType(str, enum.Enum):
    FILE_UPLOAD = "FILE_UPLOAD"
    URL_FETCH = "URL_FETCH"
    STRUCTURED_RECORD = "STRUCTURED_RECORD"

class DocumentCategory(str, enum.Enum):
    CULTURE = "CULTURE"
    TRADITIONS = "TRADITIONS"
    FESTIVALS = "FESTIVALS"
    FOOD_HABITS = "FOOD_HABITS"
    DIETARY_PREFERENCES = "DIETARY_PREFERENCES"
    LANGUAGE = "LANGUAGE"
    CULTURAL_SENSITIVITY = "CULTURAL_SENSITIVITY"
    REGULATIONS = "REGULATIONS"
    FOOD_SAFETY = "FOOD_SAFETY"
    FOOD_LABELLING = "FOOD_LABELLING"
    PACKAGING_RULES = "PACKAGING_RULES"
    DEMOGRAPHICS = "DEMOGRAPHICS"
    INCOME = "INCOME"
    POPULATION = "POPULATION"
    URBAN_RURAL = "URBAN_RURAL"
    GEOGRAPHY = "GEOGRAPHY"
    CLIMATE = "CLIMATE"
    CONSUMER_BEHAVIOUR = "CONSUMER_BEHAVIOUR"
    MARKET_CONDITIONS = "MARKET_CONDITIONS"
    DISTRIBUTION = "DISTRIBUTION"
    OTHER = "OTHER"

class DocumentProcessingStatus(str, enum.Enum):
    PENDING = "PENDING"
    VALIDATING = "VALIDATING"
    EXTRACTING = "EXTRACTING"
    CHUNKING = "CHUNKING"
    EMBEDDING = "EMBEDDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

_JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class KnowledgeDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A document ingested into a knowledge base."""

    __tablename__ = "knowledge_documents"

    # Inherited primary key 'id' from UUIDPrimaryKeyMixin
    knowledge_base_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    original_filename: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    stored_filename: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    document_type: Mapped[DocumentType] = mapped_column(
        Enum(DocumentType, name="document_type"), nullable=False
    )
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type"), nullable=False
    )
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    publisher: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    author: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[DocumentCategory]] = mapped_column(
        Enum(DocumentCategory, name="document_category"), nullable=True, index=True
    )
    subcategory: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    district: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    product_category: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    publication_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_until: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    document_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    processing_status: Mapped[DocumentProcessingStatus] = mapped_column(
        Enum(DocumentProcessingStatus, name="document_processing_status"),
        default=DocumentProcessingStatus.PENDING,
        nullable=False,
        index=True,
    )
    processing_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", _JSON_TYPE, nullable=True)

    __table_args__ = (
        UniqueConstraint("knowledge_base_id", "document_hash", name="uq_knowledge_documents_kb_hash"),
        Index("ix_knowledge_documents_kb_status", "knowledge_base_id", "processing_status"),
    )

    # Relationships
    knowledge_base: Mapped["KnowledgeBase"] = relationship(
        "KnowledgeBase", back_populates="documents"
    )
    chunks: Mapped[List["KnowledgeChunk"]] = relationship(
        "KnowledgeChunk",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    versions: Mapped[List["KnowledgeDocumentVersion"]] = relationship(
        "KnowledgeDocumentVersion",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    ingestion_jobs: Mapped[List["KnowledgeIngestionJob"]] = relationship(
        "KnowledgeIngestionJob",
        back_populates="document",
    )
    citations: Mapped[List["KnowledgeCitation"]] = relationship(
        "KnowledgeCitation",
        back_populates="document",
    )

    def __repr__(self) -> str:
        return f"<KnowledgeDocument id={self.id!r} title={self.title!r}>"
