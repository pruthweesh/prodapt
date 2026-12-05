"""Phase 2 tests for centralized Base, ORM models, relationships, constraints, and Alembic migrations."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError

from app.database import Base as DatabaseBase
from app.models import (
    AgentExecutionStatus,
    AgentOutput,
    Base as ModelsBase,
    CopilotMessage,
    CopilotRole,
    JobStatus,
    Location,
    PipelineJob,
    Product,
    ProductType,
    ProductVariant,
)


def test_centralized_base_and_table_registration():
    assert DatabaseBase is ModelsBase
    expected_tables = {
        "products",
        "locations",
        "pipeline_jobs",
        "product_variants",
        "agent_outputs",
        "copilot_messages",
    }
    assert expected_tables.issubset(set(ModelsBase.metadata.tables.keys()))


def test_product_types_json_fields_and_timestamps(db_session):
    product = Product(
        name="Ragi Millet Biscuit",
        product_type=ProductType.HARD,
        category="FMCG",
        subcategory="Biscuits",
        description="Healthy finger millet biscuit",
        base_price=Decimal("10.00"),
        currency="INR",
        ingredients_or_materials=["ragi", "jaggery", "wheat"],
        current_markets=["Tamil Nadu"],
        type_details={"pack_size": "50g"},
        image_urls={"front": "https://example.com/front.png"},
        brand_asset_urls=["https://example.com/logo.png"],
        product_metadata={"origin": "Chennai"},
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    assert product.id is not None
    assert product.product_type == ProductType.HARD
    assert product.ingredients_or_materials == ["ragi", "jaggery", "wheat"]
    assert product.type_details == {"pack_size": "50g"}
    assert isinstance(product.created_at, datetime)
    assert isinstance(product.updated_at, datetime)

    soft = Product(name="Prodapt SaaS", product_type=ProductType.SOFT, category="SaaS")
    idea = Product(name="Future Beverage", product_type=ProductType.IDEA, category="F&B")
    db_session.add_all([soft, idea])
    db_session.commit()
    assert soft.product_type == ProductType.SOFT
    assert idea.product_type == ProductType.IDEA


def test_relationships_and_cascades(db_session):
    product = Product(name="Spiced Coconut Water", product_type=ProductType.HARD, category="F&B")
    location = Location(
        country="India",
        state="Karnataka",
        district="Bengaluru Urban",
        city="Bengaluru",
        latitude=12.9716,
        longitude=77.5946,
    )
    db_session.add_all([product, location])
    db_session.commit()

    job = PipelineJob(
        product_id=product.id,
        status=JobStatus.RUNNING,
        current_stage="cultural_analyst",
        started_at=datetime.now(timezone.utc),
    )
    db_session.add(job)
    db_session.commit()

    variants = [
        ProductVariant(
            product_id=product.id,
            job_id=job.id,
            location_id=location.id,
            variant_number=i,
            name=f"Karnataka Variant {i}",
            attributes={"pack_size": f"{i * 100}ml"},
        )
        for i in range(1, 4)
    ]
    output = AgentOutput(
        job_id=job.id,
        agent_name="cultural_analyst",
        status=AgentExecutionStatus.COMPLETED,
        output_data={"festivals": ["Dasara", "Ugadi"]},
        confidence="high",
        rationale="Grounded in Karnataka retail data",
    )
    copilot_msg = CopilotMessage(
        product_id=product.id,
        job_id=job.id,
        role=CopilotRole.USER,
        content="Why Karnataka?",
        context_metadata={"section": "locations"},
    )
    db_session.add_all([*variants, output, copilot_msg])
    db_session.commit()

    db_session.refresh(product)
    db_session.refresh(job)
    assert len(product.variants) == 3
    assert len(product.jobs) == 1
    assert len(job.outputs) == 1
    assert len(job.copilot_messages) == 1

    # Deleting location sets variant.location_id to NULL without deleting variants
    db_session.delete(location)
    db_session.commit()
    db_session.expire_all()
    remaining_variants = db_session.query(ProductVariant).filter_by(product_id=product.id).all()
    assert len(remaining_variants) == 3
    assert all(v.location_id is None for v in remaining_variants)

    # Deleting product cascades to jobs, variants, outputs, and copilot messages
    db_session.delete(product)
    db_session.commit()
    assert db_session.query(PipelineJob).count() == 0
    assert db_session.query(ProductVariant).count() == 0
    assert db_session.query(AgentOutput).count() == 0
    assert db_session.query(CopilotMessage).count() == 0


def test_foreign_key_and_check_constraints_enforced(db_session):
    # Nonexistent product FK rejected
    orphan_job = PipelineJob(product_id=uuid4(), status=JobStatus.PENDING)
    db_session.add(orphan_job)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Negative base_price rejected
    bad_price = Product(name="Bad Price Product", base_price=Decimal("-1.00"))
    db_session.add(bad_price)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Out-of-range latitude rejected
    bad_location = Location(country="India", state="Kerala", latitude=95.0, longitude=76.0)
    db_session.add(bad_location)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Session remains usable after rollback
    valid = Product(name="Post-Rollback Valid Product")
    db_session.add(valid)
    db_session.commit()
    assert db_session.query(Product).filter_by(name="Post-Rollback Valid Product").first() is not None


def test_product_api_invalid_product_type_rejected(client):
    resp = client.post(
        "/api/products/",
        json={"name": "Invalid Type", "product_type": "UNKNOWN"},
    )
    assert resp.status_code == 422


def test_variant_uniqueness_copilot_context_and_job_deletion(db_session):
    product = Product(name="Turmeric Immunity Shot", product_type=ProductType.HARD, category="F&B")
    location = Location(country="India", state="Kerala", city="Kochi")
    db_session.add_all([product, location])
    db_session.commit()

    job = PipelineJob(product_id=product.id, status=JobStatus.RUNNING)
    db_session.add(job)
    db_session.commit()

    # Draft variants with NULL job_id/location_id are allowed without uniqueness collision
    draft1 = ProductVariant(product_id=product.id, name="Draft A", variant_number=1)
    draft2 = ProductVariant(product_id=product.id, name="Draft B", variant_number=1)
    db_session.add_all([draft1, draft2])
    db_session.commit()

    # Duplicate variant_number for the same (product, job, location) is rejected
    v1 = ProductVariant(
        product_id=product.id,
        job_id=job.id,
        location_id=location.id,
        variant_number=1,
        name="Kerala Variant 1",
    )
    v1_dup = ProductVariant(
        product_id=product.id,
        job_id=job.id,
        location_id=location.id,
        variant_number=1,
        name="Kerala Variant 1 Duplicate",
    )
    db_session.add(v1)
    db_session.commit()
    db_session.add(v1_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # CopilotMessage requires at least product_id or job_id
    orphan_msg = CopilotMessage(role=CopilotRole.USER, content="No context")
    db_session.add(orphan_msg)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # CopilotMessage with job_id only or product_id only succeeds
    job_msg = CopilotMessage(job_id=job.id, role=CopilotRole.ASSISTANT, content="Job insight")
    prod_msg = CopilotMessage(product_id=product.id, role=CopilotRole.USER, content="Product question")
    output = AgentOutput(job_id=job.id, agent_name="geo_intelligence", status=AgentExecutionStatus.COMPLETED)
    db_session.add_all([job_msg, prod_msg, output])
    db_session.commit()

    # Deleting job deletes its outputs and job-linked copilot messages, sets variant.job_id=NULL, keeps product
    db_session.delete(job)
    db_session.commit()
    db_session.expire_all()
    assert db_session.query(Product).filter_by(id=product.id).first() is not None
    assert db_session.query(AgentOutput).filter_by(job_id=job.id).count() == 0
    assert db_session.query(CopilotMessage).filter_by(job_id=job.id).count() == 0
    assert db_session.query(CopilotMessage).filter_by(product_id=product.id).count() == 1
    refreshed_v1 = db_session.query(ProductVariant).filter_by(id=v1.id).first()
    assert refreshed_v1 is not None and refreshed_v1.job_id is None


def test_product_variant_nullable_uniqueness_all_six_cases(db_session):
    p1 = Product(name="Variant Scope Product 1")
    p2 = Product(name="Variant Scope Product 2")
    loc = Location(country="India", state="Tamil Nadu", city="Chennai")
    db_session.add_all([p1, p2, loc])
    db_session.commit()

    job = PipelineJob(product_id=p1.id, status=JobStatus.PENDING)
    db_session.add(job)
    db_session.commit()

    # 1. Same product, NULL job_id, NULL location_id, same variant_number -> PERMITTED (drafts)
    db_session.add_all([
        ProductVariant(product_id=p1.id, job_id=None, location_id=None, variant_number=1, name="Draft 1A"),
        ProductVariant(product_id=p1.id, job_id=None, location_id=None, variant_number=1, name="Draft 1B"),
    ])
    db_session.commit()

    # 2. Same product, populated job_id, NULL location_id, same variant_number -> PERMITTED
    db_session.add_all([
        ProductVariant(product_id=p1.id, job_id=job.id, location_id=None, variant_number=1, name="Job Draft 1A"),
        ProductVariant(product_id=p1.id, job_id=job.id, location_id=None, variant_number=1, name="Job Draft 1B"),
    ])
    db_session.commit()

    # 3. Same product, NULL job_id, populated location_id, same variant_number -> PERMITTED
    db_session.add_all([
        ProductVariant(product_id=p1.id, job_id=None, location_id=loc.id, variant_number=1, name="Loc Draft 1A"),
        ProductVariant(product_id=p1.id, job_id=None, location_id=loc.id, variant_number=1, name="Loc Draft 1B"),
    ])
    db_session.commit()

    # 4. Same product, populated job_id, populated location_id, same variant_number -> REJECTED
    db_session.add(
        ProductVariant(product_id=p1.id, job_id=job.id, location_id=loc.id, variant_number=1, name="Scoped 1")
    )
    db_session.commit()
    db_session.add(
        ProductVariant(product_id=p1.id, job_id=job.id, location_id=loc.id, variant_number=1, name="Scoped 1 Dup")
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # 5. Same product and scope, different variant_number -> PERMITTED
    db_session.add(
        ProductVariant(product_id=p1.id, job_id=job.id, location_id=loc.id, variant_number=2, name="Scoped 2")
    )
    db_session.commit()

    # 6. Different products, otherwise identical scope and variant_number -> PERMITTED
    db_session.add(
        ProductVariant(product_id=p2.id, job_id=job.id, location_id=loc.id, variant_number=1, name="P2 Scoped 1")
    )
    db_session.commit()


def test_alembic_config_offline_sql_and_sqlite_upgrade_downgrade(tmp_path, capsys):
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_ini = backend_dir / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1
    revisions = {rev.revision for rev in script.walk_revisions()}
    assert "20261127_0002" in revisions

    # Offline SQL generation targeting PostgreSQL
    with patch("app.config.settings.DATABASE_URL", "postgresql+psycopg2://user:pass@localhost:5432/prodapt"):
        command.upgrade(cfg, "head", sql=True)
    captured = capsys.readouterr()
    for table_name in (
        "products",
        "locations",
        "pipeline_jobs",
        "product_variants",
        "agent_outputs",
        "copilot_messages",
    ):
        assert f"CREATE TABLE {table_name}" in captured.out

    # Online upgrade + downgrade against isolated temporary SQLite file
    db_file = tmp_path / "alembic_test.db"
    sqlite_url = f"sqlite:///{db_file.as_posix()}"
    with patch("app.config.settings.DATABASE_URL", sqlite_url):
        command.upgrade(cfg, "head")
        engine = create_engine(sqlite_url, future=True)
        tables_after_up = set(inspect(engine).get_table_names())
        assert {
            "alembic_version",
            "products",
            "locations",
            "pipeline_jobs",
            "product_variants",
            "agent_outputs",
            "copilot_messages",
        }.issubset(tables_after_up)
        engine.dispose()

        command.downgrade(cfg, "base")
        engine = create_engine(sqlite_url, future=True)
        tables_after_down = set(inspect(engine).get_table_names())
        assert tables_after_down == {"alembic_version"}
        engine.dispose()
