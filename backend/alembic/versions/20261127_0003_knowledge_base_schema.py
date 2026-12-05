"""Create knowledge‑base tables for Phase 3.

Revision ID: 20261127_0003
Revises: 20261127_0002
Create Date: 2026-11-27 10:55:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20261127_0003"
down_revision = "20261127_0002"
branch_labels = None
depends_on = None

# Helper to create the UUID column with the same default behaviour as the ORM mix‑in.
def uuid_column(name: str, primary_key: bool = False, nullable: bool = True):
    col = sa.Column(name, sa.Uuid(as_uuid=True), nullable=nullable)
    if primary_key:
        col.primary_key = True
    return col

def upgrade() -> None:
    # --- knowledge_bases ---------------------------------------------------
    op.create_table(
        "knowledge_bases",
        uuid_column("id", primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False, unique=True, index=True),
        sa.Column("display_name", sa.String(length=256), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "knowledge_type",
            sa.Enum("KB_A", "KB_B", name="knowledge_base_type"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("configuration", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )

    # --- knowledge_documents ----------------------------------------------
    op.create_table(
        "knowledge_documents",
        uuid_column("id", primary_key=True, nullable=False),
        uuid_column("knowledge_base_id", nullable=False),
        sa.ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_bases.id"], ondelete="CASCADE"),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("original_filename", sa.String(length=512), nullable=True),
        sa.Column("stored_filename", sa.String(length=512), nullable=True),
        sa.Column(
            "document_type",
            sa.Enum(
                "PDF",
                "DOCX",
                "TXT",
                "MARKDOWN",
                "CSV",
                "JSON",
                "STRUCTURED",
                name="document_type",
            ),
            nullable=False,
        ),
        sa.Column(
            "source_type",
            sa.Enum("FILE_UPLOAD", "URL_FETCH", "STRUCTURED_RECORD", name="source_type"),
            nullable=False,
        ),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("source_name", sa.String(length=256), nullable=True),
        sa.Column("publisher", sa.String(length=256), nullable=True),
        sa.Column("author", sa.String(length=256), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "category",
            sa.Enum(
                "CULTURE",
                "TRADITIONS",
                "FESTIVALS",
                "FOOD_HABITS",
                "DIETARY_PREFERENCES",
                "LANGUAGE",
                "CULTURAL_SENSITIVITY",
                "REGULATIONS",
                "FOOD_SAFETY",
                "FOOD_LABELLING",
                "PACKAGING_RULES",
                "DEMOGRAPHICS",
                "INCOME",
                "POPULATION",
                "URBAN_RURAL",
                "GEOGRAPHY",
                "CLIMATE",
                "CONSUMER_BEHAVIOUR",
                "MARKET_CONDITIONS",
                "DISTRIBUTION",
                "OTHER",
                name="document_category",
            ),
            nullable=True,
            index=True,
        ),
        sa.Column("subcategory", sa.String(length=128), nullable=True),
        sa.Column("country", sa.String(length=64), nullable=True),
        sa.Column("state", sa.String(length=64), nullable=True, index=True),
        sa.Column("district", sa.String(length=64), nullable=True),
        sa.Column("city", sa.String(length=64), nullable=True),
        sa.Column("product_category", sa.String(length=128), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_until", sa.Date(), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("document_hash", sa.String(length=64), nullable=True, index=True),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "processing_status",
            sa.Enum(
                "PENDING",
                "VALIDATING",
                "EXTRACTING",
                "CHUNKING",
                "EMBEDDING",
                "COMPLETED",
                "FAILED",
                name="document_processing_status",
            ),
            nullable=False,
            server_default=sa.text("'PENDING'"),
            index=True,
        ),
        sa.Column("processing_error", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("metadata", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("knowledge_base_id", "document_hash", name="uq_knowledge_documents_kb_hash"),
        sa.Index("ix_knowledge_documents_kb_status", "knowledge_base_id", "processing_status"),
    )

    # --- knowledge_document_versions ---------------------------------------
    op.create_table(
        "knowledge_document_versions",
        uuid_column("id", primary_key=True, nullable=False),
        uuid_column("document_id", nullable=True),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"], ondelete="CASCADE"),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("document_hash", sa.String(length=64), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("extracted_text_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "processing_status",
            sa.Enum(
                "PENDING",
                "EXTRACTING",
                "CHUNKING",
                "EMBEDDING",
                "COMPLETED",
                "FAILED",
                name="version_processing_status",
            ),
            nullable=False,
            server_default=sa.text("'PENDING'"),
        ),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "version_number", name="uq_knowledge_document_versions_doc_ver"),
    )

    # --- knowledge_chunks -------------------------------------------------
    op.create_table(
        "knowledge_chunks",
        uuid_column("id", primary_key=True, nullable=False),
        uuid_column("document_id", nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"], ondelete="CASCADE"),
        uuid_column("knowledge_base_id", nullable=False),
        sa.ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_bases.id"], ondelete="CASCADE"),
        uuid_column("document_version_id", nullable=True),
        sa.ForeignKeyConstraint(["document_version_id"], ["knowledge_document_versions.id"], ondelete="SET NULL"),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False, index=True),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section_title", sa.String(length=512), nullable=True),
        sa.Column(
            "chunk_type",
            sa.Enum("TEXT", "TABLE", "HEADING", "LIST", name="chunk_type"),
            nullable=False,
            server_default=sa.text("'TEXT'"),
        ),
        sa.Column("metadata", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
        sa.Column(
            "embedding_status",
            sa.Enum("PENDING", "GENERATING", "COMPLETED", "FAILED", name="chunk_embedding_status"),
            nullable=False,
            server_default=sa.text("'PENDING'"),
            index=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_knowledge_chunks_doc_idx"),
        sa.Index("ix_knowledge_chunks_kb_embedding", "knowledge_base_id", "embedding_status"),
    )

    # --- embedding_records ------------------------------------------------
    op.create_table(
        "embedding_records",
        uuid_column("id", primary_key=True, nullable=False),
        uuid_column("chunk_id", nullable=False),
        sa.ForeignKeyConstraint(["chunk_id"], ["knowledge_chunks.id"], ondelete="CASCADE"),
        sa.Column("embedding_provider", sa.String(length=64), nullable=False),
        sa.Column("embedding_model", sa.String(length=128), nullable=False),
        sa.Column("embedding_dimension", sa.Integer(), nullable=False),
        sa.Column("embedding_version", sa.String(length=32), nullable=False, server_default="v1"),
        sa.Column(
            "embedding_status",
            sa.Enum("PENDING", "COMPLETED", "FAILED", name="embedding_status"),
            nullable=False,
            server_default=sa.text("'PENDING'"),
        ),
        sa.Column("vector_data", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
        sa.Column("embedding_metadata", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "chunk_id",
            "embedding_provider",
            "embedding_model",
            "embedding_version",
            name="uq_embedding_records_chunk_provider_model_ver",
        ),
    )

    # --- knowledge_ingestion_jobs ----------------------------------------
    op.create_table(
        "knowledge_ingestion_jobs",
        uuid_column("id", primary_key=True, nullable=False),
        uuid_column("document_id", nullable=True),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"], ondelete="SET NULL"),
        uuid_column("knowledge_base_id", nullable=False),
        sa.ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_bases.id"], ondelete="CASCADE"),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "RUNNING",
                "COMPLETED",
                "FAILED",
                "CANCELLED",
                name="ingestion_job_status",
            ),
            nullable=False,
            server_default=sa.text("'PENDING'"),
            index=True,
        ),
        sa.Column("current_stage", sa.String(length=64), nullable=True),
        sa.Column("total_chunks", sa.Integer(), nullable=True),
        sa.Column("processed_chunks", sa.Integer(), nullable=True),
        sa.Column("failed_chunks", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("processing_metadata", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )

    # --- knowledge_citations ---------------------------------------------
    op.create_table(
        "knowledge_citations",
        uuid_column("id", primary_key=True, nullable=False),
        uuid_column("document_id", nullable=True),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"], ondelete="SET NULL"),
        uuid_column("document_version_id", nullable=True),
        sa.ForeignKeyConstraint(["document_version_id"], ["knowledge_document_versions.id"], ondelete="SET NULL"),
        uuid_column("chunk_id", nullable=True),
        sa.ForeignKeyConstraint(["chunk_id"], ["knowledge_chunks.id"], ondelete="SET NULL"),
        sa.Column("citation_key", sa.String(length=256), nullable=False, unique=True, index=True),
        sa.Column("source_title", sa.String(length=512), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("publisher", sa.String(length=256), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section_title", sa.String(length=512), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "source_type",
            sa.Enum(
                "OFFICIAL_GOVERNMENT",
                "OFFICIAL_REGULATORY",
                "OFFICIAL_RESEARCH",
                "PEER_REVIEWED",
                "REPUTABLE_INDUSTRY_REPORT",
                "REPUTABLE_NEWS",
                "COMPANY_PRIMARY_SOURCE",
                "SECONDARY_SOURCE",
                "USER_PROVIDED_UNVERIFIED",
                "UNKNOWN",
                name="citation_source_type",
            ),
            nullable=False,
            server_default=sa.text("'UNKNOWN'"),
        ),
        sa.Column("citation_metadata", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )

def downgrade() -> None:
    op.drop_table("knowledge_citations")
    op.drop_table("knowledge_ingestion_jobs")
    op.drop_table("embedding_records")
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_document_versions")
    op.drop_table("knowledge_documents")
    op.drop_table("knowledge_bases")
