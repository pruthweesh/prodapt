"""Allow general AI Copilot conversations without requiring product_id or job_id.

Revision ID: 20261202_0006
Revises: 20261130_0005
Create Date: 2026-12-02 11:45:00
"""

from __future__ import annotations

from alembic import op

revision = "20261202_0006"
down_revision = "20261130_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name
    if dialect == "postgresql":
        op.drop_constraint(
            "ck_copilot_conversations_context_present",
            "copilot_conversations",
            type_="check",
        )
        op.drop_constraint(
            "ck_copilot_messages_context_present",
            "copilot_messages",
            type_="check",
        )
        op.create_check_constraint(
            "ck_copilot_messages_context_present",
            "copilot_messages",
            "product_id IS NOT NULL OR job_id IS NOT NULL OR conversation_id IS NOT NULL",
        )
    else:
        with op.batch_alter_table("copilot_conversations") as batch_op:
            batch_op.drop_constraint(
                "ck_copilot_conversations_context_present",
                type_="check",
            )
        with op.batch_alter_table("copilot_messages") as batch_op:
            batch_op.drop_constraint(
                "ck_copilot_messages_context_present",
                type_="check",
            )
            batch_op.create_check_constraint(
                "ck_copilot_messages_context_present",
                "product_id IS NOT NULL OR job_id IS NOT NULL OR conversation_id IS NOT NULL",
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.drop_constraint(
            "ck_copilot_messages_context_present",
            "copilot_messages",
            type_="check",
        )
        op.create_check_constraint(
            "ck_copilot_messages_context_present",
            "copilot_messages",
            "product_id IS NOT NULL OR job_id IS NOT NULL",
        )
        op.create_check_constraint(
            "ck_copilot_conversations_context_present",
            "copilot_conversations",
            "product_id IS NOT NULL OR job_id IS NOT NULL",
        )
    else:
        with op.batch_alter_table("copilot_messages") as batch_op:
            batch_op.drop_constraint(
                "ck_copilot_messages_context_present",
                type_="check",
            )
            batch_op.create_check_constraint(
                "ck_copilot_messages_context_present",
                "product_id IS NOT NULL OR job_id IS NOT NULL",
            )
        with op.batch_alter_table("copilot_conversations") as batch_op:
            batch_op.create_check_constraint(
                "ck_copilot_conversations_context_present",
                "product_id IS NOT NULL OR job_id IS NOT NULL",
            )
