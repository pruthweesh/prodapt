"""Create expansion_playbooks table for Phase 11.

Revision ID: 20261130_0004
Revises: 20261127_0003
Create Date: 2026-11-30 11:36:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261130_0004"
down_revision = "20261127_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "expansion_playbooks",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("target_location", sa.String(length=120), nullable=True),
        sa.Column("completion_status", sa.String(length=32), nullable=False, server_default="PARTIAL"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "playbook_data",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "missing_sections",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=True,
        ),
        sa.Column("pdf_filename", sa.String(length=255), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["job_id"], ["pipeline_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("job_id", name="uq_expansion_playbooks_job_id"),
    )
    op.create_index("ix_expansion_playbooks_job_id", "expansion_playbooks", ["job_id"], unique=True)
    op.create_index("ix_expansion_playbooks_product_id", "expansion_playbooks", ["product_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_expansion_playbooks_product_id", table_name="expansion_playbooks")
    op.drop_index("ix_expansion_playbooks_job_id", table_name="expansion_playbooks")
    op.drop_table("expansion_playbooks")
