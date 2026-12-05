"""Phase 3 database tests for knowledge base models, constraints, and migrations.

These tests verify the seven Phase 3 ORM models use UUIDPrimaryKeyMixin and
TimestampMixin, enforce all foreign keys, unique constraints, indexes,
CASCADE / SET NULL delete behaviors, shared regional knowledge ownership,
and Alembic migration upgrade/downgrade reversibility.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.models import (
    Base,
    EmbeddingRecord,
    KnowledgeBase,
    KnowledgeChunk,
    KnowledgeCitation,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeIngestionJob,
    PipelineJob,
    Product,
    ProductType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


@pytest.fixture()
def kb(db_session):
    """Persist a shared KB-A (Regional Intelligence) knowledge base."""
    knowledge_base = KnowledgeBase(
        name="KB_A",
        display_name="Knowledge Base A",
        knowledge_type="KB_A",
        is_active=True,
    )
    db_session.add(knowledge_base)
    db_session.commit()
    db_session.refresh(knowledge_base)
    return knowledge_base


def test_uuid_type_and_timestamp(kb):
    assert isinstance(kb.id, uuid.UUID)
    assert isinstance(kb.created_at, datetime)
    assert isinstance(kb.updated_at, datetime)


def test_kb_a_and_kb_b_distinct_domains(db_session):
    """KB-A (Regional Intelligence) and KB-B (Product Success) coexist cleanly."""
    kb_a = KnowledgeBase(
        name="regional-india-tn",
        display_name="Tamil Nadu Regional Intelligence",
        knowledge_type="KB_A",
        is_active=True,
    )
    kb_b = KnowledgeBase(
        name="expansion-fmcg-cases",
        display_name="FMCG Expansion Success Cases",
        knowledge_type="KB_B",
        is_active=True,
    )
    db_session.add_all([kb_a, kb_b])
    db_session.commit()
    kb_a_id, kb_b_id = kb_a.id, kb_b.id

    db_session.expunge_all()
    loaded_a = db_session.get(KnowledgeBase, kb_a_id)
    loaded_b = db_session.get(KnowledgeBase, kb_b_id)
    assert loaded_a is not None and loaded_a.knowledge_type.value == "KB_A"
    assert loaded_b is not None and loaded_b.knowledge_type.value == "KB_B"


def test_knowledge_document_fk_and_constraints(kb, db_session):
    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="Test Doc",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)

    assert isinstance(doc.knowledge_base_id, uuid.UUID)
    assert doc.document_hash is None
    assert doc.knowledge_base.id == kb.id


def test_cascade_delete_product(kb, db_session):
    """Deleting a Product must NOT destroy shared regional KnowledgeBase data or citations."""
    product = Product(name="Shared KB Product", product_type=ProductType.HARD, category="F&B")
    db_session.add(product)
    db_session.flush()

    pipeline_job = PipelineJob(product_id=product.id)
    db_session.add(pipeline_job)

    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="Tamil Nadu FSSAI Rules",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(doc)
    db_session.flush()

    version = KnowledgeDocumentVersion(document_id=doc.id, version_number=1)
    db_session.add(version)
    db_session.flush()

    chunk = KnowledgeChunk(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        document_version_id=version.id,
        chunk_index=0,
        content="FSSAI labelling requirements",
        content_hash="hash_fssai",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk)
    db_session.flush()

    embed = EmbeddingRecord(
        chunk_id=chunk.id,
        embedding_provider="mock",
        embedding_model="mock-model",
        embedding_dimension=3,
        embedding_status="PENDING",
        vector_data=[0.1, 0.2, 0.3],
    )
    db_session.add(embed)

    citation = KnowledgeCitation(
        document_id=doc.id,
        document_version_id=version.id,
        chunk_id=chunk.id,
        citation_key="CIT-SHARED-001",
        source_type="OFFICIAL_REGULATORY",
    )
    db_session.add(citation)

    ingestion_job = KnowledgeIngestionJob(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        status="PENDING",
    )
    db_session.add(ingestion_job)
    db_session.commit()

    # Delete the Product: product-owned pipeline job cascades, shared knowledge remains intact
    db_session.delete(product)
    db_session.commit()

    assert db_session.execute(text("SELECT COUNT(*) FROM products")).scalar() == 0
    assert db_session.execute(text("SELECT COUNT(*) FROM pipeline_jobs")).scalar() == 0
    for table in (
        "knowledge_bases",
        "knowledge_documents",
        "knowledge_document_versions",
        "knowledge_chunks",
        "embedding_records",
        "knowledge_citations",
        "knowledge_ingestion_jobs",
    ):
        assert db_session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() == 1


def test_set_null_on_document_version_delete(kb, db_session):
    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="Version Null Test",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(doc)
    db_session.flush()

    version = KnowledgeDocumentVersion(document_id=doc.id, version_number=1)
    db_session.add(version)
    db_session.flush()

    chunk = KnowledgeChunk(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        document_version_id=version.id,
        chunk_index=0,
        content="test",
        content_hash="hash",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk)
    db_session.commit()

    db_session.delete(version)
    db_session.commit()
    db_session.refresh(chunk)
    assert chunk.document_version_id is None


def test_timestamp_mixin_all_seven_models(db_session):
    """All seven Phase 3 models persist valid UUIDs and non-null datetime timestamps on reload."""
    kb = KnowledgeBase(
        name="TS-KB",
        display_name="Timestamp Test KB",
        knowledge_type="KB_A",
        is_active=True,
    )
    db_session.add(kb)
    db_session.flush()

    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="TS Doc",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(doc)
    db_session.flush()

    version = KnowledgeDocumentVersion(document_id=doc.id, version_number=1)
    db_session.add(version)
    db_session.flush()

    chunk = KnowledgeChunk(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        document_version_id=version.id,
        chunk_index=0,
        content="chunk ts",
        content_hash="hash_ts",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk)
    db_session.flush()

    embed = EmbeddingRecord(
        chunk_id=chunk.id,
        embedding_provider="test",
        embedding_model="test-model",
        embedding_dimension=3,
        embedding_status="PENDING",
    )
    db_session.add(embed)
    db_session.flush()

    job = KnowledgeIngestionJob(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        status="PENDING",
    )
    db_session.add(job)
    db_session.flush()

    citation = KnowledgeCitation(
        document_id=doc.id,
        document_version_id=version.id,
        chunk_id=chunk.id,
        citation_key="TS-CIT",
        source_type="UNKNOWN",
    )
    db_session.add(citation)
    db_session.commit()

    saved_ids = {
        KnowledgeBase: kb.id,
        KnowledgeDocument: doc.id,
        KnowledgeDocumentVersion: version.id,
        KnowledgeChunk: chunk.id,
        EmbeddingRecord: embed.id,
        KnowledgeIngestionJob: job.id,
        KnowledgeCitation: citation.id,
    }

    db_session.expunge_all()

    for model_cls, saved_id in saved_ids.items():
        loaded = db_session.get(model_cls, saved_id)
        assert loaded is not None
        assert isinstance(loaded.id, uuid.UUID)
        assert loaded.created_at is not None
        assert loaded.updated_at is not None
        assert isinstance(loaded.created_at, datetime)
        assert isinstance(loaded.updated_at, datetime)
        assert isinstance(loaded, UUIDPrimaryKeyMixin)
        assert isinstance(loaded, TimestampMixin)


def test_all_models_registered_and_uuid_pk(db_session):
    """All seven Phase 3 models must be registered on Base.metadata and use UUID PKs."""
    models = [
        KnowledgeBase,
        KnowledgeDocument,
        KnowledgeDocumentVersion,
        KnowledgeChunk,
        EmbeddingRecord,
        KnowledgeIngestionJob,
        KnowledgeCitation,
    ]
    for model in models:
        assert model.__tablename__ in Base.metadata.tables
        pk_col = model.__table__.primary_key.columns.values()[0]
        assert isinstance(pk_col.type, sa.Uuid) or pk_col.type.__class__.__name__ == "Uuid"

    kb = KnowledgeBase(
        name="UUID-PK-KB",
        display_name="UUID PK KB",
        knowledge_type="KB_B",
        is_active=True,
    )
    db_session.add(kb)
    db_session.flush()

    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="UUID PK Doc",
        document_type="TXT",
        source_type="STRUCTURED_RECORD",
        processing_status="PENDING",
    )
    db_session.add(doc)
    db_session.flush()

    version = KnowledgeDocumentVersion(document_id=doc.id, version_number=1)
    db_session.add(version)
    db_session.flush()

    chunk = KnowledgeChunk(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        document_version_id=version.id,
        chunk_index=0,
        content="UUID PK chunk",
        content_hash="uuid_pk_hash",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk)
    db_session.flush()

    embed = EmbeddingRecord(
        chunk_id=chunk.id,
        embedding_provider="mock",
        embedding_model="mock-v1",
        embedding_dimension=3,
        embedding_status="PENDING",
    )
    db_session.add(embed)

    job = KnowledgeIngestionJob(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        status="PENDING",
    )
    db_session.add(job)

    citation = KnowledgeCitation(
        document_id=doc.id,
        document_version_id=version.id,
        chunk_id=chunk.id,
        citation_key="UUID-PK-CIT",
        source_type="UNKNOWN",
    )
    db_session.add(citation)
    db_session.commit()

    for instance in (kb, doc, version, chunk, embed, job, citation):
        assert isinstance(instance.id, uuid.UUID)


def test_foreign_key_python_types(db_session, kb):
    """All FK fields must return uuid.UUID instances when populated."""
    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="Doc FK Test",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(doc)
    db_session.flush()
    assert isinstance(doc.knowledge_base_id, uuid.UUID)

    version = KnowledgeDocumentVersion(document_id=doc.id, version_number=1)
    db_session.add(version)
    db_session.flush()
    assert isinstance(version.document_id, uuid.UUID)

    chunk = KnowledgeChunk(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        document_version_id=version.id,
        chunk_index=0,
        content="test",
        content_hash="hash",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk)
    db_session.flush()
    assert isinstance(chunk.document_id, uuid.UUID)
    assert isinstance(chunk.knowledge_base_id, uuid.UUID)
    assert isinstance(chunk.document_version_id, uuid.UUID)

    embed = EmbeddingRecord(
        chunk_id=chunk.id,
        embedding_provider="mock",
        embedding_model="m",
        embedding_dimension=3,
        embedding_status="PENDING",
    )
    db_session.add(embed)
    db_session.flush()
    assert isinstance(embed.chunk_id, uuid.UUID)

    citation = KnowledgeCitation(
        document_id=doc.id,
        document_version_id=version.id,
        chunk_id=chunk.id,
        citation_key="CIT-XYZ",
        source_type="UNKNOWN",
    )
    db_session.add(citation)
    db_session.flush()
    assert isinstance(citation.document_id, uuid.UUID)
    assert isinstance(citation.document_version_id, uuid.UUID)
    assert isinstance(citation.chunk_id, uuid.UUID)

    job = KnowledgeIngestionJob(document_id=doc.id, knowledge_base_id=kb.id, status="PENDING")
    db_session.add(job)
    db_session.flush()
    assert isinstance(job.document_id, uuid.UUID)
    assert isinstance(job.knowledge_base_id, uuid.UUID)


def test_relationship_cascade_and_set_null_behaviors(db_session, kb):
    """Validate CASCADE and SET NULL delete actions across all Phase 3 relationships."""
    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="Cascade Test",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(doc)
    db_session.flush()
    version = KnowledgeDocumentVersion(document_id=doc.id, version_number=1)
    db_session.add(version)
    db_session.flush()
    chunk = KnowledgeChunk(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        document_version_id=version.id,
        chunk_index=0,
        content="c",
        content_hash="hashc",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk)
    db_session.flush()
    embed = EmbeddingRecord(
        chunk_id=chunk.id,
        embedding_provider="mock",
        embedding_model="m",
        embedding_dimension=3,
        embedding_status="PENDING",
    )
    db_session.add(embed)
    citation = KnowledgeCitation(
        document_id=doc.id,
        document_version_id=version.id,
        chunk_id=chunk.id,
        citation_key="CIT-001",
        source_type="UNKNOWN",
    )
    db_session.add(citation)
    job = KnowledgeIngestionJob(document_id=doc.id, knowledge_base_id=kb.id, status="PENDING")
    db_session.add(job)
    db_session.commit()
    citation_id = citation.id

    # Delete KnowledgeBase -> cascades documents, versions, chunks, embeddings, ingestion jobs;
    # KnowledgeCitation FKs become NULL via ON DELETE SET NULL without orphaning invalid FKs.
    db_session.delete(kb)
    db_session.commit()
    db_session.expire_all()

    for tbl in (
        "knowledge_bases",
        "knowledge_documents",
        "knowledge_document_versions",
        "knowledge_chunks",
        "embedding_records",
        "knowledge_ingestion_jobs",
    ):
        assert db_session.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar() == 0

    retained_citation = db_session.get(KnowledgeCitation, citation_id)
    assert retained_citation is not None
    assert retained_citation.document_id is None
    assert retained_citation.document_version_id is None
    assert retained_citation.chunk_id is None

    # Recreate graph for KnowledgeDocumentVersion, KnowledgeChunk, and KnowledgeDocument delete checks
    kb2 = KnowledgeBase(name="KB2", display_name="KB2", knowledge_type="KB_A", is_active=True)
    db_session.add(kb2)
    db_session.flush()
    doc2 = KnowledgeDocument(
        knowledge_base_id=kb2.id,
        title="Doc2",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(doc2)
    db_session.flush()
    version2 = KnowledgeDocumentVersion(document_id=doc2.id, version_number=1)
    db_session.add(version2)
    db_session.flush()
    chunk2 = KnowledgeChunk(
        document_id=doc2.id,
        knowledge_base_id=kb2.id,
        document_version_id=version2.id,
        chunk_index=0,
        content="c2",
        content_hash="hashc2",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk2)
    db_session.flush()
    embed2 = EmbeddingRecord(
        chunk_id=chunk2.id,
        embedding_provider="mock",
        embedding_model="m2",
        embedding_dimension=3,
        embedding_status="PENDING",
    )
    db_session.add(embed2)
    cit2 = KnowledgeCitation(
        document_id=doc2.id,
        document_version_id=version2.id,
        chunk_id=chunk2.id,
        citation_key="CIT-002",
        source_type="OFFICIAL_RESEARCH",
    )
    db_session.add(cit2)
    db_session.commit()

    # Delete version -> chunk2.document_version_id and cit2.document_version_id become NULL
    db_session.delete(version2)
    db_session.commit()
    db_session.expire_all()
    assert db_session.get(KnowledgeChunk, chunk2.id).document_version_id is None
    assert db_session.get(KnowledgeCitation, cit2.id).document_version_id is None

    # Delete chunk -> embed2 cascades, cit2.chunk_id becomes NULL
    db_session.delete(chunk2)
    db_session.commit()
    db_session.expire_all()
    assert db_session.execute(text("SELECT COUNT(*) FROM embedding_records")).scalar() == 0
    assert db_session.get(KnowledgeCitation, cit2.id).chunk_id is None

    # Delete document -> ingestion job.document_id becomes NULL (SET NULL), chunks cascade
    job2 = KnowledgeIngestionJob(document_id=doc2.id, knowledge_base_id=kb2.id, status="PENDING")
    db_session.add(job2)
    db_session.commit()

    db_session.delete(doc2)
    db_session.commit()
    db_session.expire_all()
    assert db_session.execute(text("SELECT COUNT(*) FROM knowledge_chunks")).scalar() == 0
    reloaded_job2 = db_session.get(KnowledgeIngestionJob, job2.id)
    assert reloaded_job2 is not None and reloaded_job2.document_id is None
    assert db_session.get(KnowledgeCitation, cit2.id).document_id is None

    # Delete KnowledgeBase -> cascades remaining ingestion job
    db_session.delete(kb2)
    db_session.commit()
    assert db_session.execute(text("SELECT COUNT(*) FROM knowledge_ingestion_jobs")).scalar() == 0


def test_all_unique_constraints_raise(db_session, kb):
    """Each declared UNIQUE constraint must enforce uniqueness at DB level."""
    # Duplicate KnowledgeBase.name
    kb_dup = KnowledgeBase(
        name=kb.name,
        display_name="Duplicate KB",
        knowledge_type="KB_A",
        is_active=True,
    )
    db_session.add(kb_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    doc1 = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="Uniq1",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
        document_hash="HASH123",
    )
    db_session.add(doc1)
    db_session.commit()

    doc2 = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="Uniq2",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
        document_hash="HASH123",
    )
    db_session.add(doc2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    version1 = KnowledgeDocumentVersion(document_id=doc1.id, version_number=1)
    db_session.add(version1)
    db_session.commit()
    version_dup = KnowledgeDocumentVersion(document_id=doc1.id, version_number=1)
    db_session.add(version_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    chunk1 = KnowledgeChunk(
        document_id=doc1.id,
        knowledge_base_id=kb.id,
        chunk_index=0,
        content="c",
        content_hash="hashc",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk1)
    db_session.commit()
    chunk_dup = KnowledgeChunk(
        document_id=doc1.id,
        knowledge_base_id=kb.id,
        chunk_index=0,
        content="c2",
        content_hash="hashc2",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    embed1 = EmbeddingRecord(
        chunk_id=chunk1.id,
        embedding_provider="p",
        embedding_model="m",
        embedding_dimension=3,
        embedding_status="PENDING",
    )
    db_session.add(embed1)
    db_session.commit()
    embed_dup = EmbeddingRecord(
        chunk_id=chunk1.id,
        embedding_provider="p",
        embedding_model="m",
        embedding_dimension=3,
        embedding_status="PENDING",
    )
    db_session.add(embed_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    citation1 = KnowledgeCitation(
        document_id=doc1.id,
        citation_key="CIT-UNIQ",
        source_type="UNKNOWN",
    )
    db_session.add(citation1)
    db_session.commit()
    citation_dup = KnowledgeCitation(
        document_id=doc1.id,
        citation_key="CIT-UNIQ",
        source_type="UNKNOWN",
    )
    db_session.add(citation_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_migration_upgrade_and_downgrade(tmp_path, capsys):
    """Verify single head, PostgreSQL offline SQL, and SQLite upgrade/downgrade/re-upgrade."""
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_ini = backend_dir / "alembic.ini"
    alembic_cfg = Config(str(alembic_ini))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    script = ScriptDirectory.from_config(alembic_cfg)
    assert script.get_heads() == ["20261204_0008"]

    # Offline PostgreSQL SQL generation
    pg_cfg = Config(str(alembic_ini))
    pg_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    pg_cfg.set_main_option("sqlalchemy.url", "postgresql+psycopg2://user:pass@localhost:5432/prodapt")
    command.upgrade(pg_cfg, "head", sql=True)
    captured = capsys.readouterr()

    expected_tables = (
        "knowledge_bases",
        "knowledge_documents",
        "knowledge_document_versions",
        "knowledge_chunks",
        "embedding_records",
        "knowledge_ingestion_jobs",
        "knowledge_citations",
    )
    for tbl in expected_tables:
        assert f"CREATE TABLE {tbl}" in captured.out

    # Online SQLite upgrade/downgrade/re-upgrade using explicit Alembic URL
    db_file = tmp_path / "test_phase3_migrations.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url, future=True)
    try:
        insp = inspect(engine)
        table_names = set(insp.get_table_names())
        for tbl in expected_tables:
            assert tbl in table_names
        assert any(fk["referred_table"] == "knowledge_bases" for fk in insp.get_foreign_keys("knowledge_documents"))
        assert any(idx["name"] == "ix_knowledge_documents_kb_status" for idx in insp.get_indexes("knowledge_documents"))
        assert any(idx["name"] == "ix_knowledge_chunks_kb_embedding" for idx in insp.get_indexes("knowledge_chunks"))
    finally:
        engine.dispose()

    # Head is 20261204_0008; first -1 reverts to 20261203_0007 (removes product_assets),
    # next -1 reverts 20261203_0007 (removes users), next removes 20261202_0006, etc.
    command.downgrade(alembic_cfg, "-1")
    engine = create_engine(db_url, future=True)
    try:
        table_names_pre_assets = set(inspect(engine).get_table_names())
        assert "product_assets" not in table_names_pre_assets
        assert "users" in table_names_pre_assets
    finally:
        engine.dispose()

    command.downgrade(alembic_cfg, "-1")
    engine = create_engine(db_url, future=True)
    try:
        table_names_pre_auth = set(inspect(engine).get_table_names())
        assert "users" not in table_names_pre_auth
        assert "copilot_conversations" in table_names_pre_auth
    finally:
        engine.dispose()

    command.downgrade(alembic_cfg, "-1")
    engine = create_engine(db_url, future=True)
    try:
        table_names_pre_p12 = set(inspect(engine).get_table_names())
        assert "copilot_conversations" in table_names_pre_p12
    finally:
        engine.dispose()

    command.downgrade(alembic_cfg, "-1")
    engine = create_engine(db_url, future=True)
    try:
        table_names_down0 = set(inspect(engine).get_table_names())
        assert "copilot_conversations" not in table_names_down0, (
            "copilot_conversations should be removed after downgrading 20261130_0005"
        )
        assert "expansion_playbooks" in table_names_down0
    finally:
        engine.dispose()

    # Next -1 removes expansion_playbooks (20261130_0004 → 20261127_0003), leaving Phase 3 KB tables intact
    command.downgrade(alembic_cfg, "-1")
    engine = create_engine(db_url, future=True)
    try:
        table_names_down1 = set(inspect(engine).get_table_names())
        assert "expansion_playbooks" not in table_names_down1, (
            "expansion_playbooks should be removed after second -1 downgrade"
        )
        for tbl in expected_tables:
            assert tbl in table_names_down1, (
                f"{tbl} should still be present after removing only Phase 11 & 12 migrations"
            )
    finally:
        engine.dispose()

    # Third -1 removes the Phase 3 KB migration (20261127_0003 → 20261127_0002)
    command.downgrade(alembic_cfg, "-1")
    engine = create_engine(db_url, future=True)
    try:
        table_names_down2 = set(inspect(engine).get_table_names())
        for tbl in expected_tables:
            assert tbl not in table_names_down2, (
                f"{tbl} should be removed after Phase 3 downgrade"
            )
        assert "products" in table_names_down2
    finally:
        engine.dispose()

    # Re-upgrade after downgrade succeeds
    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url, future=True)
    try:
        table_names_reup = set(inspect(engine).get_table_names())
        for tbl in expected_tables:
            assert tbl in table_names_reup
    finally:
        engine.dispose()
