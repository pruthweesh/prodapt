"""Model package initializer."""

# Phase 1 / Phase 2 models
from .agent_output import AgentExecutionStatus, AgentOutput  # noqa: F401
from .base import Base, UUIDPrimaryKeyMixin, TimestampMixin  # noqa: F401
from .copilot_message import CopilotMessage, CopilotRole  # noqa: F401
from .location import Location  # noqa: F401
from .pipeline_job import JobStatus, PipelineJob  # noqa: F401
from .product import Product, ProductType  # noqa: F401
from .product_asset import AssetKind, ExtractionStatus, ProductAsset  # noqa: F401
from .product_variant import ProductVariant  # noqa: F401

# Phase 3 Knowledge‑Base models
from .knowledge_base import KnowledgeBase  # noqa: F401
from .knowledge_document import KnowledgeDocument  # noqa: F401
from .knowledge_document_version import KnowledgeDocumentVersion  # noqa: F401
from .knowledge_chunk import KnowledgeChunk  # noqa: F401
from .embedding_record import EmbeddingRecord  # noqa: F401
from .knowledge_ingestion_job import KnowledgeIngestionJob  # noqa: F401
from .knowledge_citation import KnowledgeCitation  # noqa: F401

# Phase 11 Expansion Playbook model
from .expansion_playbook import ExpansionPlaybook  # noqa: F401

# Phase 12 AI Copilot conversation model
from .copilot_conversation import CopilotConversation  # noqa: F401

# Authentication & Account models
from .password_reset_token import PasswordResetToken  # noqa: F401
from .user import User  # noqa: F401
from .user_session import UserSession  # noqa: F401
from .user_settings import UserSettings  # noqa: F401

__all__ = [
    "Base",
    "UUIDPrimaryKeyMixin",
    "TimestampMixin",
    "Product",
    "ProductAsset",
    "AssetKind",
    "ExtractionStatus",
    "ProductType",
    "ProductVariant",
    "Location",
    "PipelineJob",
    "JobStatus",
    "AgentOutput",
    "AgentExecutionStatus",
    "CopilotConversation",
    "CopilotMessage",
    "CopilotRole",
    "KnowledgeBase",
    "KnowledgeDocument",
    "KnowledgeDocumentVersion",
    "KnowledgeChunk",
    "EmbeddingRecord",
    "KnowledgeIngestionJob",
    "KnowledgeCitation",
    "ExpansionPlaybook",
    "User",
    "UserSession",
    "PasswordResetToken",
    "UserSettings",
]
