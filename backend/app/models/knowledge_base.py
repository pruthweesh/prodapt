"""Knowledge base ORM model (Phase 3)."""

import enum
from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
import uuid
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from app.models.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.knowledge_ingestion_job import KnowledgeIngestionJob

class KnowledgeBaseType(str, enum.Enum):
    KB_A = "KB_A"  # Regional Intelligence
    KB_B = "KB_B"  # Product Success Cases

_JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")

class KnowledgeBase(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Represents a named knowledge base (KB-A or KB-B)."""

    __tablename__ = "knowledge_bases"

    # Inherited primary key 'id' from UUIDPrimaryKeyMixin (uuid.UUID)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    display_name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    knowledge_type: Mapped[KnowledgeBaseType] = mapped_column(
        Enum(KnowledgeBaseType, name="knowledge_base_type"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    configuration: Mapped[Optional[dict]] = mapped_column(_JSON_TYPE, nullable=True)

    # Relationships – cascade delete-orphan for dependent objects
    documents: Mapped[List["KnowledgeDocument"]] = relationship(
        "KnowledgeDocument",
        back_populates="knowledge_base",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    ingestion_jobs: Mapped[List["KnowledgeIngestionJob"]] = relationship(
        "KnowledgeIngestionJob",
        back_populates="knowledge_base",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<KnowledgeBase id={self.id!r} name={self.name!r}>"
