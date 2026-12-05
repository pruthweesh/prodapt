"""Phase 13 security, hardening, and deployment-readiness regression tests."""

from __future__ import annotations

import io
import uuid

from app.config.config import settings
from app.models.knowledge_base import KnowledgeBase, KnowledgeBaseType


def test_security_headers_and_health_readiness(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    ready = client.get("/api/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "database": "ok"}


def test_oversized_upload_rejected_before_full_buffering(client, db_session, monkeypatch):
    kb = KnowledgeBase(
        name=f"kb-limit-{uuid.uuid4().hex[:6]}",
        display_name="KB Limit Test",
        knowledge_type=KnowledgeBaseType.KB_A,
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()

    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_BYTES", 64)
    oversized = b"x" * 128
    resp = client.post(
        f"/api/knowledge/bases/{kb.id}/documents/upload",
        files={"file": ("oversized.txt", io.BytesIO(oversized), "text/plain")},
    )
    assert resp.status_code == 413
    assert "exceeds maximum allowed size" in resp.json()["detail"].lower()


def test_path_traversal_upload_filename_rejected(client, db_session):
    kb = KnowledgeBase(
        name=f"kb-trav-{uuid.uuid4().hex[:6]}",
        display_name="KB Traversal Test",
        knowledge_type=KnowledgeBaseType.KB_A,
        is_active=True,
    )
    db_session.add(kb)
    db_session.commit()

    resp = client.post(
        f"/api/knowledge/bases/{kb.id}/documents/upload",
        files={"file": ("../../etc/passwd.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert resp.status_code == 400


def test_pagination_limits_on_list_endpoints(client):
    assert client.get("/api/copilot/conversations?limit=10&offset=0").status_code == 200
    assert client.get("/api/copilot/conversations?limit=0").status_code == 422
    assert client.get("/api/copilot/conversations?limit=201").status_code == 422

    assert client.get("/api/playbooks/?limit=10&offset=0").status_code == 200
    assert client.get("/api/playbooks/?limit=0").status_code == 422
    assert client.get("/api/playbooks/?limit=201").status_code == 422
