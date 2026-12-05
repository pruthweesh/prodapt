"""Integration and API tests for the Phase 3 Checkpoint 2 ingestion pipeline."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.models import (
    EmbeddingRecord,
    KnowledgeBase,
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeIngestionJob,
)
from app.models.embedding_record import EmbeddingStatus
from app.models.knowledge_document import DocumentProcessingStatus
from app.models.knowledge_ingestion_job import IngestionJobStatus
from app.services import knowledge_ingestion_service
from app.services.knowledge_ingestion_service import IngestionConflictError


def _make_pdf_bytes(text_body: str = "Sample PDF content") -> bytes:
    stream_content = (
        f"BT /F1 12 Tf 72 720 Td ({text_body}) Tj ET".encode("latin-1")
        if text_body
        else b""
    )
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_content)} >>\nstream\n".encode("ascii")
            + stream_content
            + b"\nendstream\nendobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


@pytest.fixture()
def kb_a(db_session):
    kb = KnowledgeBase(
        name="kb-a-regional",
        display_name="KB-A Regional Intelligence",
        knowledge_type="KB_A",
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()
    db_session.refresh(kb)
    return kb


@pytest.fixture()
def kb_b(db_session):
    kb = KnowledgeBase(
        name="kb-b-expansion",
        display_name="KB-B Product Success Cases",
        knowledge_type="KB_B",
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()
    db_session.refresh(kb)
    return kb


def test_ingestion_lifecycle_versioning_idempotency_and_rollback(db_session, kb_a, kb_b, tmp_path):
    # 1. Initial upload to KB-A with unconfigured embedding provider -> embedding_pending
    v1_content = b"Tamil Nadu Pongal consumer behaviour.\n\nFSSAI labelling rules apply."
    outcome1 = knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb_a.id,
        filename="tn_guide.txt",
        content=v1_content,
        content_type="text/plain",
        title="Tamil Nadu Guide",
        storage_dir=tmp_path,
        chunk_size=100,
        chunk_overlap=20,
        embedding_provider_name="none",
    )
    assert outcome1.idempotent_duplicate is False
    assert outcome1.document.version_number == 1
    assert outcome1.document.processing_status == DocumentProcessingStatus.COMPLETED
    assert outcome1.version is not None and outcome1.version.version_number == 1
    assert outcome1.job.status == IngestionJobStatus.COMPLETED
    assert outcome1.job.processed_chunks >= 1
    assert outcome1.job.processing_metadata["embedding_state"] == "embedding_pending"

    embeds_v1 = db_session.query(EmbeddingRecord).all()
    assert len(embeds_v1) == outcome1.job.processed_chunks
    assert all(e.embedding_status == EmbeddingStatus.PENDING for e in embeds_v1)

    # 2. Identical checksum upload -> idempotent handling, no duplicate document or version
    outcome_dup = knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb_a.id,
        filename="tn_guide_copy.txt",
        content=v1_content,
        content_type="text/plain",
        storage_dir=tmp_path,
    )
    assert outcome_dup.idempotent_duplicate is True
    assert outcome_dup.document.id == outcome1.document.id
    assert db_session.query(KnowledgeDocument).filter_by(knowledge_base_id=kb_a.id).count() == 1
    assert db_session.query(KnowledgeDocumentVersion).filter_by(document_id=outcome1.document.id).count() == 1

    # 3. Same content in KB-B -> allowed in separate KB domain
    outcome_kb_b = knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb_b.id,
        filename="tn_case.txt",
        content=v1_content,
        content_type="text/plain",
        storage_dir=tmp_path,
        embedding_provider_name="mock",
    )
    assert outcome_kb_b.idempotent_duplicate is False
    assert outcome_kb_b.document.knowledge_base_id == kb_b.id

    # 4. Changed content for existing document -> creates v2, preserves v1 metadata
    v2_content = b"Updated Tamil Nadu FSSAI 2026 packaging rules and festival insights."
    outcome2 = knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb_a.id,
        document_id=outcome1.document.id,
        filename="tn_guide_v2.txt",
        content=v2_content,
        content_type="text/plain",
        change_summary="Added 2026 packaging rules",
        storage_dir=tmp_path,
        embedding_provider_name="mock",
    )
    assert outcome2.document.version_number == 2
    assert outcome2.version is not None and outcome2.version.version_number == 2
    versions = (
        db_session.query(KnowledgeDocumentVersion)
        .filter_by(document_id=outcome1.document.id)
        .order_by(KnowledgeDocumentVersion.version_number.asc())
        .all()
    )
    assert [v.version_number for v in versions] == [1, 2]

    # Active chunks belong to v2
    chunks_v2 = db_session.query(KnowledgeChunk).filter_by(document_id=outcome1.document.id).all()
    assert all(c.document_version_id == outcome2.version.id for c in chunks_v2)

    # 5. Failed v3 update -> rolls back cleanly, preserving v2 document/version/chunks intact!
    scanned_pdf = _make_pdf_bytes("")
    outcome_fail = knowledge_ingestion_service.ingest_uploaded_document(
        db=db_session,
        knowledge_base_id=kb_a.id,
        document_id=outcome1.document.id,
        filename="scanned_v3.pdf",
        content=scanned_pdf,
        content_type="application/pdf",
        storage_dir=tmp_path,
    )
    assert outcome_fail.job.status == IngestionJobStatus.FAILED
    assert "scanned" in (outcome_fail.job.error_message or "").lower()
    db_session.expire_all()
    reloaded_doc = db_session.get(KnowledgeDocument, outcome1.document.id)
    assert reloaded_doc.version_number == 2
    assert reloaded_doc.processing_status == DocumentProcessingStatus.COMPLETED
    assert db_session.query(KnowledgeDocumentVersion).filter_by(document_id=reloaded_doc.id).count() == 2
    assert db_session.query(KnowledgeChunk).filter_by(document_id=reloaded_doc.id).count() == len(chunks_v2)


def test_failed_ingestion_rollback_and_safe_retry(db_session, kb_a, tmp_path):
    # Simulate transient chunking failure on first attempt -> no partial chunks or versions persisted
    with patch(
        "app.services.knowledge_ingestion_service._persist_extracted_chunks_and_embeddings",
        side_effect=RuntimeError("simulated transient failure"),
    ):
        failed = knowledge_ingestion_service.ingest_uploaded_document(
            db=db_session,
            knowledge_base_id=kb_a.id,
            filename="retryable.txt",
            content=b"Valid content for retry test.",
            content_type="text/plain",
            storage_dir=tmp_path,
        )

    assert failed.job.status == IngestionJobStatus.FAILED
    assert failed.document.processing_status == DocumentProcessingStatus.FAILED
    assert db_session.query(KnowledgeDocumentVersion).filter_by(document_id=failed.document.id).count() == 0
    assert db_session.query(KnowledgeChunk).filter_by(document_id=failed.document.id).count() == 0

    # Retry succeeds
    retried = knowledge_ingestion_service.retry_ingestion_job(
        db=db_session,
        job_id=failed.job.id,
        storage_dir=tmp_path,
        embedding_provider_name="mock",
    )
    assert retried.job.status == IngestionJobStatus.COMPLETED
    assert retried.document.processing_status == DocumentProcessingStatus.COMPLETED
    assert retried.version is not None and retried.version.version_number == 1
    assert db_session.query(KnowledgeChunk).filter_by(document_id=failed.document.id).count() >= 1

    # Retrying an already COMPLETED job is rejected
    with pytest.raises(IngestionConflictError):
        knowledge_ingestion_service.retry_ingestion_job(
            db=db_session,
            job_id=retried.job.id,
            storage_dir=tmp_path,
        )


def test_ingestion_api_endpoints_end_to_end(client, db_session, kb_a, tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.config.settings.KNOWLEDGE_STORAGE_DIR", str(tmp_path))

    # 1. Valid upload
    pdf_bytes = _make_pdf_bytes("Kerala FSSAI food packaging guide")
    upload_resp = client.post(
        f"/api/knowledge/bases/{kb_a.id}/documents/upload",
        files={"file": ("kerala_guide.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Kerala Guide", "state": "Kerala", "language": "en"},
    )
    assert upload_resp.status_code == 201
    payload = upload_resp.json()
    doc_id = payload["document_id"]
    assert payload["processing_status"] == "COMPLETED"
    assert payload["version_number"] == 1
    assert payload["idempotent_duplicate"] is False
    # Ensure no internal filesystem paths are leaked
    assert str(tmp_path) not in upload_resp.text
    assert "storage_path" not in upload_resp.text

    # 2. Status lookup
    status_resp = client.get(f"/api/knowledge/documents/{doc_id}/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["chunk_count"] >= 1
    assert status_resp.json()["latest_job"]["status"] == "COMPLETED"

    # 3. Version lookup
    versions_resp = client.get(f"/api/knowledge/documents/{doc_id}/versions")
    assert versions_resp.status_code == 200
    assert versions_resp.json()["current_version"] == 1
    assert len(versions_resp.json()["versions"]) == 1

    # 4. Invalid upload (spoofed signature) -> 400
    bad_resp = client.post(
        f"/api/knowledge/bases/{kb_a.id}/documents/upload",
        files={"file": ("spoofed.pdf", b"plain text", "application/pdf")},
    )
    assert bad_resp.status_code == 400

    # 5. Unknown knowledge base -> 404
    unknown_kb_resp = client.post(
        f"/api/knowledge/bases/{uuid4()}/documents/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert unknown_kb_resp.status_code == 404

    # 6. Retry a COMPLETED job via API -> 409 Conflict
    job_id = payload["ingestion_job"]["id"]
    retry_completed_resp = client.post(f"/api/knowledge/ingestion-jobs/{job_id}/retry")
    assert retry_completed_resp.status_code == 409

    # 7. Upload a retryable failed job (simulated failure), then retry via API -> 200
    with patch(
        "app.services.knowledge_ingestion_service._persist_extracted_chunks_and_embeddings",
        side_effect=RuntimeError("transient api failure"),
    ):
        fail_upload = client.post(
            f"/api/knowledge/bases/{kb_a.id}/documents/upload",
            files={"file": ("api_retry.txt", b"Retryable API content.", "text/plain")},
        )
    assert fail_upload.status_code == 201
    fail_job_id = fail_upload.json()["ingestion_job"]["id"]
    assert fail_upload.json()["ingestion_job"]["status"] == "FAILED"

    retry_ok = client.post(f"/api/knowledge/ingestion-jobs/{fail_job_id}/retry")
    assert retry_ok.status_code == 200
    assert retry_ok.json()["processing_status"] == "COMPLETED"
    assert retry_ok.json()["ingestion_job"]["status"] == "COMPLETED"
