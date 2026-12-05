"""Add product_assets table and additive product confirmation + pipeline strategy columns.

Revision ID: 20261204_0008
Revises: 20261203_0007
Create Date: 2026-12-04 10:25:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261204_0008"
down_revision = "20261203_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("products", sa.Column("brand_name", sa.String(length=255), nullable=True))
    op.add_column(
        "products",
        sa.Column("profile_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
    )
    op.add_column("products", sa.Column("confirmed_profile", sa.JSON(), nullable=True))
    op.add_column("products", sa.Column("profile_confirmed_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("pipeline_jobs", sa.Column("expansion_strategy", sa.String(length=48), nullable=True))
    op.add_column("pipeline_jobs", sa.Column("selected_locations", sa.JSON(), nullable=True))

    op.create_table(
        "product_assets",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "asset_kind",
            sa.Enum("IMAGE", "DOCUMENT", name="product_asset_kind"),
            nullable=False,
        ),
        sa.Column("role_or_category", sa.String(length=64), nullable=False, server_default="reference"),
        sa.Column("original_filename", sa.String(length=512), nullable=False),
        sa.Column("stored_filename", sa.String(length=128), nullable=False),
        sa.Column("mime_type", sa.String(length=150), nullable=False),
        sa.Column("file_extension", sa.String(length=24), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("extracted_fields", sa.JSON(), nullable=True),
        sa.Column(
            "extraction_status",
            sa.Enum(
                "PENDING",
                "EXTRACTED",
                "UNSUPPORTED_VISION",
                "FAILED",
                name="product_extraction_status",
            ),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("extraction_error", sa.Text(), nullable=True),
        sa.Column("vision_used", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_product_assets_product_id", "product_assets", ["product_id"], unique=False)
    op.create_index("ix_product_assets_owner_id", "product_assets", ["owner_id"], unique=False)
    op.create_index("ix_product_assets_asset_kind", "product_assets", ["asset_kind"], unique=False)
    op.create_index("ix_product_assets_sha256_hash", "product_assets", ["sha256_hash"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_product_assets_sha256_hash", table_name="product_assets")
    op.drop_index("ix_product_assets_asset_kind", table_name="product_assets")
    op.drop_index("ix_product_assets_owner_id", table_name="product_assets")
    op.drop_index("ix_product_assets_product_id", table_name="product_assets")
    op.drop_table("product_assets")
    sa.Enum(name="product_extraction_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="product_asset_kind").drop(op.get_bind(), checkfirst=True)

    op.drop_column("pipeline_jobs", "selected_locations")
    op.drop_column("pipeline_jobs", "expansion_strategy")

    op.drop_column("products", "profile_confirmed_at")
    op.drop_column("products", "confirmed_profile")
    op.drop_column("products", "profile_status")
    op.drop_column("products", "brand_name")
