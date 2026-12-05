"""Add variant scope uniqueness and copilot message context check constraint.

Revision ID: 20261127_0002
Revises: 20261127_0001
Create Date: 2026-11-27 10:52:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "20261127_0002"
down_revision: Union[str, Sequence[str], None] = "20261127_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("product_variants") as batch_op:
        batch_op.create_unique_constraint(
            "uq_product_variants_scope_number",
            ["product_id", "job_id", "location_id", "variant_number"],
        )

    with op.batch_alter_table("copilot_messages") as batch_op:
        batch_op.create_check_constraint(
            "ck_copilot_messages_context_present",
            "product_id IS NOT NULL OR job_id IS NOT NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("copilot_messages") as batch_op:
        batch_op.drop_constraint("ck_copilot_messages_context_present", type_="check")

    with op.batch_alter_table("product_variants") as batch_op:
        batch_op.drop_constraint("uq_product_variants_scope_number", type_="unique")
