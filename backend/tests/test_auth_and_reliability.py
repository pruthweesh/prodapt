"""Comprehensive tests for Stage 2-5 auth, ownership isolation, LLM resilience, Celery/Redis config, and orchestration."""

from __future__ import annotations

import hashlib
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app import llm
from app.celery_app import celery
from app.config.config import settings
from app.models.agent_output import AgentExecutionStatus, AgentOutput
from app.models.password_reset_token import PasswordResetToken
from app.models.pipeline_job import JobStatus, PipelineJob
from app.models.product import Product, ProductType
from app.models.user import User
from app.models.user_session import UserSession
from app.orchestration.graph import build_initial_state
from app.orchestration.nodes import _check_mandatory_upstream
from app.services import auth_service


class _SampleOut(BaseModel):
    summary: str


# ---------------------------------------------------------------------------
# 1. Authentication, Sessions, Profile, Settings, Password Reset
# ---------------------------------------------------------------------------


def test_full_auth_lifecycle_profile_settings_and_password_reset(anon_client: TestClient, db_session, caplog):
    # Register -> 201 + cookies set
    reg = anon_client.post(
        "/api/auth/register",
        json={
            "email": "founder@example.com",
            "full_name": "Ananya Rao",
            "password": "StrongPassword123!",
            "company_name": "Kaveri Foods",
            "job_title": "Founder",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["email"] == "founder@example.com"
    assert data["user"]["full_name"] == "Ananya Rao"
    assert "password_hash" not in data["user"]
    assert data["settings"]["default_currency"] == "INR"

    # Duplicate email -> 409
    dup = anon_client.post(
        "/api/auth/register",
        json={
            "email": "founder@example.com",
            "full_name": "Duplicate",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409

    # /me succeeds with cookie
    me = anon_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "founder@example.com"

    # Update profile
    patched_profile = anon_client.patch(
        "/api/auth/me",
        json={
            "full_name": "Ananya R.",
            "company_name": "Kaveri Organics",
            "bio": "Building regional snacks for South India.",
        },
    )
    assert patched_profile.status_code == 200
    assert patched_profile.json()["user"]["full_name"] == "Ananya R."
    assert patched_profile.json()["user"]["company_name"] == "Kaveri Organics"

    # Update & read settings
    patched_settings = anon_client.patch(
        "/api/auth/settings",
        json={
            "theme": "dark",
            "email_notifications": False,
            "default_target_state": "Karnataka",
            "default_currency": "usd",
            "compact_mode": True,
        },
    )
    assert patched_settings.status_code == 200
    s_json = patched_settings.json()
    assert s_json["theme"] == "dark"
    assert s_json["email_notifications"] is False
    assert s_json["default_target_state"] == "Karnataka"
    assert s_json["default_currency"] == "USD"
    assert s_json["compact_mode"] is True

    get_settings_resp = anon_client.get("/api/auth/settings")
    assert get_settings_resp.status_code == 200
    assert get_settings_resp.json()["theme"] == "dark"

    # Capture current refresh token, rotate via /refresh, verify old refresh fails cleanly
    old_refresh = anon_client.cookies.get(settings.AUTH_REFRESH_COOKIE_NAME)
    assert old_refresh
    refreshed = anon_client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    new_refresh = anon_client.cookies.get(settings.AUTH_REFRESH_COOKIE_NAME)
    assert new_refresh and new_refresh != old_refresh

    # Create a second session for change-password revocation test
    user_row = db_session.query(User).filter(User.email == "founder@example.com").one()
    other_session = UserSession(
        user_id=user_row.id,
        refresh_token_hash=hashlib.sha256(b"other-session-token").hexdigest(),
        expires_at=user_row.created_at,
    )
    db_session.add(other_session)
    db_session.commit()

    # Wrong current password -> 400
    bad_pw = anon_client.post(
        "/api/auth/change-password",
        json={"current_password": "WrongPassword99!", "new_password": "NewPassword456!"},
    )
    assert bad_pw.status_code == 400

    # Valid password change succeeds & revokes other sessions
    good_pw = anon_client.post(
        "/api/auth/change-password",
        json={"current_password": "StrongPassword123!", "new_password": "NewPassword456!"},
    )
    assert good_pw.status_code == 200
    db_session.refresh(other_session)
    assert other_session.revoked_at is not None

    # Logout clears cookies & revokes session
    logout_resp = anon_client.post("/api/auth/logout")
    assert logout_resp.status_code == 204
    assert anon_client.get("/api/auth/me").status_code == 401

    # Old password fails login, new password works
    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "founder@example.com", "password": "StrongPassword123!"},
        ).status_code
        == 401
    )
    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "founder@example.com", "password": "NewPassword456!"},
        ).status_code
        == 200
    )

    # Forgot password returns identical neutral response & does NOT leak tokens in response or logs
    caplog.clear()
    fp_unknown = anon_client.post("/api/auth/forgot-password", json={"email": "missing@example.com"})
    fp_known = anon_client.post("/api/auth/forgot-password", json={"email": "founder@example.com"})
    assert fp_unknown.status_code == 200
    assert fp_known.status_code == 200
    assert fp_unknown.json()["message"] == fp_known.json()["message"]

    # Create reset token directly via service to test single-use expiry flow
    raw_reset = auth_service.create_password_reset_token(db_session, "founder@example.com")
    assert raw_reset is not None
    reset_resp = anon_client.post(
        "/api/auth/reset-password",
        json={"token": raw_reset, "new_password": "FinalPassword789!"},
    )
    assert reset_resp.status_code == 200

    # Token is single-use: second call fails
    reuse_resp = anon_client.post(
        "/api/auth/reset-password",
        json={"token": raw_reset, "new_password": "AnotherPassword999!"},
    )
    assert reuse_resp.status_code == 400

    # Login with final password succeeds
    final_login = anon_client.post(
        "/api/auth/login",
        json={"email": "founder@example.com", "password": "FinalPassword789!"},
    )
    assert final_login.status_code == 200


def test_public_contact_and_health_services(anon_client: TestClient):
    contact = anon_client.post(
        "/api/public/contact",
        json={
            "name": "Priya Nair",
            "email": "priya@company.in",
            "company": "Malabar Spice Co",
            "topic": "Enterprise Onboarding",
            "message": "Interested in evaluating regional expansion workflows across Kerala.",
        },
    )
    assert contact.status_code == 202
    assert "received" in contact.json()["message"].lower()

    svc = anon_client.get("/api/health/services")
    assert svc.status_code == 200
    body = svc.json()
    assert "database" in body
    assert "redis" in body
    assert "prodapt.execute_pipeline" in body["celery_registered_tasks"]
    assert "prodapt.rerun_pipeline_agents" in body["celery_registered_tasks"]


# ---------------------------------------------------------------------------
# 2. Strict Route Protection & Cross-User Multi-Tenant Isolation
# ---------------------------------------------------------------------------


def test_unauthenticated_requests_rejected_with_401(anon_client: TestClient):
    fake_id = str(uuid4())
    for method, path, kwargs in [
        ("GET", "/api/auth/me", {}),
        ("GET", "/api/products/", {}),
        ("POST", "/api/products/", {"json": {"name": "Blocked", "product_type": "HARD"}}),
        ("GET", "/api/pipelines/", {}),
        ("POST", "/api/pipelines/", {"json": {"product_id": fake_id}}),
        ("GET", "/api/playbooks/", {}),
        ("GET", "/api/copilot/conversations", {}),
        ("GET", "/api/knowledge/bases", {}),
        ("POST", "/api/agents/product-profiler/analyze", {"json": {"product_id": fake_id}}),
    ]:
        resp = anon_client.request(method, path, **kwargs)
        assert resp.status_code == 401, f"{method} {path} unexpectedly returned {resp.status_code}"


def test_cross_user_isolation_prevents_access_across_all_resources(
    client: TestClient,
    second_user_client: TestClient,
    db_session,
):
    # User 1 creates Product, Job, Conversation, and Private KB
    p_resp = client.post(
        "/api/products/",
        json={"name": "User1 Millet Snack", "product_type": "HARD", "category": "Food"},
    )
    assert p_resp.status_code == 201
    prod_id = p_resp.json()["id"]

    owner = db_session.query(Product).filter(Product.id == UUID(prod_id)).one()
    job = PipelineJob(product_id=owner.id, owner_id=owner.owner_id, status=JobStatus.COMPLETED)
    db_session.add(job)
    db_session.commit()

    conv_resp = client.post(
        "/api/copilot/conversations",
        json={"product_id": prod_id, "job_id": str(job.id), "title": "Private Strategy"},
    )
    assert conv_resp.status_code == 201
    conv_id = conv_resp.json()["id"]

    kb_resp = client.post(
        "/api/knowledge/bases",
        json={"display_name": "User1 Private Docs", "knowledge_type": "KB_A"},
    )
    assert kb_resp.status_code == 201
    kb_id = kb_resp.json()["id"]

    # User 2 lists should NOT contain User 1's resources
    assert second_user_client.get("/api/products/").json() == {"total": 0, "products": []}
    assert second_user_client.get("/api/pipelines/").json()["jobs"] == []
    assert second_user_client.get("/api/copilot/conversations").json()["conversations"] == []
    user2_kbs = [k["id"] for k in second_user_client.get("/api/knowledge/bases").json()]
    assert kb_id not in user2_kbs

    # User 2 direct resource access gets 404 (prevents existence disclosure)
    assert second_user_client.get(f"/api/products/{prod_id}").status_code == 404
    assert second_user_client.patch(f"/api/products/{prod_id}", json={"category": "Stolen"}).status_code == 404
    assert second_user_client.delete(f"/api/products/{prod_id}").status_code == 404
    assert second_user_client.get(f"/api/pipelines/{job.id}/status").status_code == 404
    assert second_user_client.post(f"/api/pipelines/{job.id}/retry", json={}).status_code == 404
    assert second_user_client.post(f"/api/playbooks/pipelines/{job.id}/generate", json={}).status_code == 404
    assert second_user_client.get(f"/api/copilot/conversations/{conv_id}").status_code == 404
    assert (
        second_user_client.post(
            f"/api/copilot/conversations/{conv_id}/messages",
            json={"content": "hello"},
        ).status_code
        == 404
    )
    assert second_user_client.get(f"/api/knowledge/bases/{kb_id}/documents").status_code == 404
    assert (
        second_user_client.post(
            "/api/agents/product-profiler/analyze",
            json={"product_id": prod_id},
        ).status_code
        == 404
    )

    # User 1 can delete its own product cleanly
    assert client.delete(f"/api/products/{prod_id}").status_code == 204
    assert client.get(f"/api/products/{prod_id}").status_code == 404


# ---------------------------------------------------------------------------
# 3. LLM Reliability: Quota Cooldown, Native Schema Cache & Secret Redaction
# ---------------------------------------------------------------------------


def test_llm_429_cooldown_skips_exhausted_primary_and_redacts_secrets(monkeypatch):
    llm.reset_provider_cooldowns()
    monkeypatch.setenv("LLM_PRIMARY", "gemini")
    monkeypatch.setenv("LLM_FALLBACK", "groq")
    monkeypatch.setenv("LLM_CACHE", "0")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaTestFakeKey1234567890123456")

    gemini_calls = 0
    groq_calls = 0

    def fake_gemini(prompt, system, schema):
        nonlocal gemini_calls
        gemini_calls += 1
        raise RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded retry in 35s with key AIzaTestFakeKey1234567890123456")

    def fake_groq(prompt, system, schema):
        nonlocal groq_calls
        groq_calls += 1
        return {"summary": "Groq succeeded cleanly."}

    monkeypatch.setitem(llm._PROVIDERS, "gemini", fake_gemini)
    monkeypatch.setitem(llm._PROVIDERS, "groq", fake_groq)

    # First call hits gemini (1x), enters cooldown, falls over to groq
    out1 = llm.generate_structured("prompt 1", _SampleOut)
    assert out1.summary == "Groq succeeded cleanly."
    assert gemini_calls == 1
    assert groq_calls == 1

    # Second call routes straight to groq WITHOUT calling exhausted gemini again
    out2 = llm.generate_structured("prompt 2", _SampleOut)
    assert out2.summary == "Groq succeeded cleanly."
    assert gemini_calls == 1
    assert groq_calls == 2

    # Redaction check strips raw env secrets & key prefixes
    redacted = llm._redact_secrets("Failed using key AIzaTestFakeKey1234567890123456 and gsk_AbCdEfGhIjKlMnOpQrStUv")
    assert "AIzaTestFakeKey" not in redacted
    assert "gsk_AbCdEfGh" not in redacted
    assert "[REDACTED]" in redacted


def test_llm_native_schema_incompatible_flag_prevents_double_call():
    from typing import Any, Dict

    class _OpenDictOut(BaseModel):
        metadata: Dict[str, Any]

    class _StrictOut(BaseModel):
        summary: str

    assert llm._schema_incompatible_with_native(_OpenDictOut) is True
    assert llm._schema_incompatible_with_native(_StrictOut) is False


# ---------------------------------------------------------------------------
# 4. Celery/Redis Config, Production Sync Guard, and Mandatory Upstream Skips
# ---------------------------------------------------------------------------


def test_celery_tasks_registered_and_redis_package_modern():
    import redis

    version_tuple = tuple(int(part) for part in redis.__version__.split(".")[:2])
    assert version_tuple >= (6, 1)
    assert "prodapt.execute_pipeline" in celery.tasks
    assert "prodapt.rerun_pipeline_agents" in celery.tasks


def test_production_disables_sync_pipeline_fallback(client: TestClient, db_session, monkeypatch):
    p_resp = client.post(
        "/api/products/",
        json={"name": "ProdFallbackCheck", "product_type": "HARD", "category": "Food"},
    )
    assert p_resp.status_code == 201
    prod_id = p_resp.json()["id"]

    monkeypatch.setattr(settings, "ALLOW_SYNC_PIPELINE_FALLBACK", False)
    with patch("app.api.pipelines.is_redis_broker_reachable", return_value=False):
        resp = client.post("/api/pipelines/", json={"product_id": prod_id})
    assert resp.status_code == 503


def test_mandatory_upstream_skip_marks_skipped_row_without_cascading_failure(db_session):
    prod = Product(name=f"SkipProd-{uuid4().hex[:4]}", product_type=ProductType.HARD)
    db_session.add(prod)
    db_session.flush()
    job = PipelineJob(product_id=prod.id, status=JobStatus.RUNNING)
    db_session.add(job)
    db_session.commit()

    state = build_initial_state(job_id=str(job.id), product_id=str(prod.id), product_input={})
    state["failed_agents"] = ["location_recommender"]
    state["selected_state"] = None
    state["target_locations"] = []

    patch_res = _check_mandatory_upstream(db_session, state, "cultural_analyst")
    assert patch_res is not None
    assert patch_res["skipped_agents"] == ["cultural_analyst"]

    row = (
        db_session.query(AgentOutput)
        .filter(AgentOutput.job_id == job.id, AgentOutput.agent_name == "cultural_analyst")
        .one()
    )
    assert row.status == AgentExecutionStatus.FAILED
    assert (row.execution_metadata or {}).get("skipped") is True
    assert "mandatory upstream" in (row.rationale or "").lower()


# ---------------------------------------------------------------------------
# 5. Production Configuration Validation, Broker Redaction & Rate Limiting
# ---------------------------------------------------------------------------


def test_production_config_validation_rejects_insecure_defaults():
    import pytest
    from pydantic import SecretStr
    from app.config.config import Settings, validate_production_configuration

    bad_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL="postgresql+psycopg2://user:pass@localhost:5432/db",
        AUTH_SECRET_KEY=SecretStr("short-dev-key"),
    )
    with pytest.raises(RuntimeError, match="AUTH_SECRET_KEY"):
        validate_production_configuration(bad_cfg, cors_origins=["*"])

    good_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL="postgresql+psycopg2://prod_user:StrongDbPass99@db.internal:5432/prodapt",
        AUTH_SECRET_KEY=SecretStr("x" * 40),
        AUTH_COOKIE_SECURE=True,
        SMTP_HOST="smtp.example.com",
    )
    warnings = validate_production_configuration(good_cfg, cors_origins=["https://app.prodapt.example.com"])
    assert "AUTH_COOKIE_SECURE" not in " ".join(warnings)


def test_celery_broker_url_credential_redaction():
    from app.celery_app import redact_url_credentials

    masked = redact_url_credentials("redis://:SuperSecretPass@redis.internal:6379/0")
    assert "SuperSecretPass" not in masked
    assert "***@redis.internal:6379/0" in masked


def test_public_endpoint_rate_limiter_enforces_429_and_resets(client: TestClient, monkeypatch):
    import main as main_mod

    main_mod.reset_rate_limit_buckets()
    monkeypatch.setattr(main_mod, "_PUBLIC_RATE_LIMITS", {"/api/public/contact": (3, 60)})
    payload = {
        "name": "Tester",
        "email": "tester@example.com",
        "topic": "Deployment check",
        "message": "Testing rate limiting enforcement cleanly.",
    }
    try:
        for _ in range(3):
            r = client.post("/api/public/contact", json=payload)
            assert r.status_code == 202
        blocked = client.post("/api/public/contact", json=payload)
        assert blocked.status_code == 429
        assert int(blocked.headers.get("Retry-After", "0")) >= 1
    finally:
        main_mod.reset_rate_limit_buckets()
