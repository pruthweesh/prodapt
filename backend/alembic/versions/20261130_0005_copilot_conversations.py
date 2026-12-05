"""Create copilot_conversations table and link copilot_messages for Phase 12.

Revision ID: 20261130_0005
Revises: 20261130_0004
Create Date: 2026-11-30 19:35:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261130_0005"
down_revision = "20261130_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "copilot_conversations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False, server_default="New Conversation"),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("active_screen", sa.String(length=100), nullable=True),
        sa.Column("target_location", sa.String(length=120), nullable=True),
        sa.Column(
            "conversation_metadata",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["pipeline_jobs.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "product_id IS NOT NULL OR job_id IS NOT NULL",
            name="ck_copilot_conversations_context_present",
        ),
    )
    op.create_index("ix_copilot_conversations_product_id", "copilot_conversations", ["product_id"], unique=False)
    op.create_index("ix_copilot_conversations_job_id", "copilot_conversations", ["job_id"], unique=False)
    op.create_index("ix_copilot_conversations_is_archived", "copilot_conversations", ["is_archived"], unique=False)

    with op.batch_alter_table("copilot_messages") as batch_op:
        batch_op.add_column(sa.Column("conversation_id", sa.Uuid(as_uuid=True), nullable=True))
        batch_op.add_column(sa.Column("client_request_id", sa.String(length=128), nullable=True))
        batch_op.create_foreign_key(
            "fk_copilot_messages_conversation_id",
            "copilot_conversations",
            ["conversation_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index("ix_copilot_messages_conversation_id", ["conversation_id"], unique=False)
        batch_op.create_index("ix_copilot_messages_client_request_id", ["client_request_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("copilot_messages") as batch_op:
        batch_op.drop_index("ix_copilot_messages_client_request_id")
        batch_op.drop_index("ix_copilot_messages_conversation_id")
        batch_op.drop_constraint("fk_copilot_messages_conversation_id", type_="foreignkey")
        batch_op.drop_column("client_request_id")
        batch_op.drop_column("conversation_id")

    op.drop_index("ix_copilot_conversations_is_archived", table_name="copilot_conversations")
    op.drop_index("ix_copilot_conversations_job_id", table_name="copilot_conversations")
    op.drop_index("ix_copilot_conversations_product_id", table_name="copilot_conversations")
    op.drop_table("copilot_conversations")
