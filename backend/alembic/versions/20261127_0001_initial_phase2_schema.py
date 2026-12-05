"""Initial Phase 2 database schema.

Revision ID: 20261127_0001
Revises:
Create Date: 2026-11-27 10:45:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261127_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "product_type",
            sa.Enum("HARD", "SOFT", "IDEA", name="product_type"),
            nullable=False,
        ),
        sa.Column("category", sa.String(length=120), nullable=True),
        sa.Column("subcategory", sa.String(length=120), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("base_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("ingredients_or_materials", _JSON_TYPE, nullable=True),
        sa.Column("current_markets", _JSON_TYPE, nullable=True),
        sa.Column("type_details", _JSON_TYPE, nullable=True),
        sa.Column("image_urls", _JSON_TYPE, nullable=True),
        sa.Column("brand_asset_urls", _JSON_TYPE, nullable=True),
        sa.Column("product_metadata", _JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "base_price IS NULL OR base_price >= 0",
            name="ck_products_base_price_non_negative",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_products_category"), "products", ["category"], unique=False)
    op.create_index(op.f("ix_products_name"), "products", ["name"], unique=True)
    op.create_index(op.f("ix_products_product_type"), "products", ["product_type"], unique=False)

    op.create_table(
        "locations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("country", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("postal_code", sa.String(length=20), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("geo_metadata", _JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)",
            name="ck_locations_latitude_range",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)",
            name="ck_locations_longitude_range",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_locations_country"), "locations", ["country"], unique=False)
    op.create_index(
        "ix_locations_country_state_district_city",
        "locations",
        ["country", "state", "district", "city"],
        unique=False,
    )
    op.create_index(op.f("ix_locations_district"), "locations", ["district"], unique=False)
    op.create_index(op.f("ix_locations_state"), "locations", ["state"], unique=False)

    op.create_table(
        "pipeline_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.Enum("PENDING", "RUNNING", "COMPLETED", "FAILED", "CANCELLED", name="job_status"),
            nullable=False,
        ),
        sa.Column("current_stage", sa.String(length=100), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("pipeline_metadata", _JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_pipeline_jobs_product_id"), "pipeline_jobs", ["product_id"], unique=False)
    op.create_index(op.f("ix_pipeline_jobs_status"), "pipeline_jobs", ["status"], unique=False)

    op.create_table(
        "product_variants",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("location_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("variant_number", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("attributes", _JSON_TYPE, nullable=True),
        sa.Column("localization_metadata", _JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "variant_number IS NULL OR variant_number >= 1",
            name="ck_product_variants_number_positive",
        ),
        sa.ForeignKeyConstraint(["job_id"], ["pipeline_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_product_variants_job_id"), "product_variants", ["job_id"], unique=False)
    op.create_index(op.f("ix_product_variants_location_id"), "product_variants", ["location_id"], unique=False)
    op.create_index(op.f("ix_product_variants_product_id"), "product_variants", ["product_id"], unique=False)

    op.create_table(
        "agent_outputs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(length=100), nullable=False),
        sa.Column(
            "status",
            sa.Enum("PENDING", "RUNNING", "COMPLETED", "FAILED", name="agent_execution_status"),
            nullable=False,
        ),
        sa.Column("output_data", _JSON_TYPE, nullable=True),
        sa.Column("confidence", sa.String(length=20), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("execution_metadata", _JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["pipeline_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_agent_outputs_agent_name"), "agent_outputs", ["agent_name"], unique=False)
    op.create_index(op.f("ix_agent_outputs_job_id"), "agent_outputs", ["job_id"], unique=False)
    op.create_index("ix_agent_outputs_job_id_agent_name", "agent_outputs", ["job_id", "agent_name"], unique=False)

    op.create_table(
        "copilot_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "role",
            sa.Enum("USER", "ASSISTANT", "SYSTEM", name="copilot_role"),
            nullable=False,
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("context_metadata", _JSON_TYPE, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["pipeline_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_copilot_messages_job_id"), "copilot_messages", ["job_id"], unique=False)
    op.create_index(op.f("ix_copilot_messages_product_id"), "copilot_messages", ["product_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_copilot_messages_product_id"), table_name="copilot_messages")
    op.drop_index(op.f("ix_copilot_messages_job_id"), table_name="copilot_messages")
    op.drop_table("copilot_messages")

    op.drop_index("ix_agent_outputs_job_id_agent_name", table_name="agent_outputs")
    op.drop_index(op.f("ix_agent_outputs_job_id"), table_name="agent_outputs")
    op.drop_index(op.f("ix_agent_outputs_agent_name"), table_name="agent_outputs")
    op.drop_table("agent_outputs")

    op.drop_index(op.f("ix_product_variants_product_id"), table_name="product_variants")
    op.drop_index(op.f("ix_product_variants_location_id"), table_name="product_variants")
    op.drop_index(op.f("ix_product_variants_job_id"), table_name="product_variants")
    op.drop_table("product_variants")

    op.drop_index(op.f("ix_pipeline_jobs_status"), table_name="pipeline_jobs")
    op.drop_index(op.f("ix_pipeline_jobs_product_id"), table_name="pipeline_jobs")
    op.drop_table("pipeline_jobs")

    op.drop_index(op.f("ix_locations_state"), table_name="locations")
    op.drop_index(op.f("ix_locations_district"), table_name="locations")
    op.drop_index("ix_locations_country_state_district_city", table_name="locations")
    op.drop_index(op.f("ix_locations_country"), table_name="locations")
    op.drop_table("locations")

    op.drop_index(op.f("ix_products_product_type"), table_name="products")
    op.drop_index(op.f("ix_products_name"), table_name="products")
    op.drop_index(op.f("ix_products_category"), table_name="products")
    op.drop_table("products")

    bind = op.get_bind()
    for enum_name in ("copilot_role", "agent_execution_status", "job_status", "product_type"):
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)
