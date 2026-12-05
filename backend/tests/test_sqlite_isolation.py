"""Regression tests proving SQLite test isolation and FK/cascade enforcement."""

from __future__ import annotations

from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

import app.database as app_database
from app.models import (
    EmbeddingRecord,
    KnowledgeBase,
    KnowledgeChunk,
    KnowledgeCitation,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)


def test_session_uses_sqlite_and_never_initializes_postgres_engine(db_session):
    """Test sessions must use SQLite and never instantiate the production Postgres engine."""
    assert db_session.get_bind().dialect.name == "sqlite"
    assert app_database._engine is None
    assert app_database._SessionLocal is None

    with patch("psycopg2.connect", side_effect=AssertionError("PostgreSQL connection attempted during test!")):
        kb = KnowledgeBase(
            name="Isolation-KB",
            display_name="Isolation Knowledge Base",
            knowledge_type="KB_A",
            is_active=True,
        )
        db_session.add(kb)
        db_session.commit()
        assert db_session.get(KnowledgeBase, kb.id) is not None


def test_sqlite_foreign_keys_pragma_enabled(db_session):
    """PRAGMA foreign_keys must be ON for every SQLite test connection."""
    fk_enabled = db_session.execute(text("PRAGMA foreign_keys")).scalar()
    assert fk_enabled == 1


def test_sqlite_fk_violations_rejected(db_session):
    """Inserting a row with a nonexistent foreign key must raise IntegrityError."""
    bad_doc = KnowledgeDocument(
        knowledge_base_id=uuid4(),
        title="Orphan Document",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(bad_doc)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Session remains usable after rollback
    kb = KnowledgeBase(
        name="Post-FK-Rollback-KB",
        display_name="Post Rollback KB",
        knowledge_type="KB_B",
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()
    assert db_session.get(KnowledgeBase, kb.id) is not None


def test_sqlite_on_delete_cascade_works(db_session):
    """ON DELETE CASCADE must remove child documents, chunks, and embeddings at DB level."""
    kb = KnowledgeBase(
        name="Cascade-Isolation-KB",
        display_name="Cascade Isolation KB",
        knowledge_type="KB_A",
        is_active=True,
    )
    db_session.add(kb)
    db_session.flush()

    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="Cascade Doc",
        document_type="PDF",
        source_type="FILE_UPLOAD",
        processing_status="PENDING",
    )
    db_session.add(doc)
    db_session.flush()

    chunk = KnowledgeChunk(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        chunk_index=0,
        content="Cascade chunk",
        content_hash="cascade_hash_1",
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
    db_session.commit()

    db_session.delete(kb)
    db_session.commit()

    for table in (
        "knowledge_bases",
        "knowledge_documents",
        "knowledge_chunks",
        "embedding_records",
    ):
        assert db_session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() == 0


def test_sqlite_on_delete_set_null_works(db_session):
    """ON DELETE SET NULL must nullify optional FKs without deleting retained records."""
    kb = KnowledgeBase(
        name="SetNull-Isolation-KB",
        display_name="SetNull Isolation KB",
        knowledge_type="KB_B",
        is_active=True,
    )
    db_session.add(kb)
    db_session.flush()

    doc = KnowledgeDocument(
        knowledge_base_id=kb.id,
        title="SetNull Doc",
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
        content="Versioned chunk",
        content_hash="setnull_hash_1",
        chunk_type="TEXT",
        embedding_status="PENDING",
    )
    db_session.add(chunk)
    db_session.flush()

    citation = KnowledgeCitation(
        document_id=doc.id,
        document_version_id=version.id,
        chunk_id=chunk.id,
        citation_key="ISO-CIT-001",
        source_type="OFFICIAL_REGULATORY",
    )
    db_session.add(citation)
    db_session.commit()

    db_session.delete(version)
    db_session.commit()
    db_session.expire_all()

    reloaded_chunk = db_session.get(KnowledgeChunk, chunk.id)
    reloaded_citation = db_session.get(KnowledgeCitation, citation.id)
    assert reloaded_chunk is not None
    assert reloaded_chunk.document_version_id is None
    assert reloaded_citation is not None
    assert reloaded_citation.document_version_id is None
    assert reloaded_citation.document_id == doc.id
    assert reloaded_citation.chunk_id == chunk.id
