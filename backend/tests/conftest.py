"""Shared pytest fixtures for isolated database and FastAPI TestClient testing."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 - ensure all ORM models are registered on Base.metadata
from app.database import Base, create_engine_for_url, get_db
from main import app


@pytest.fixture(autouse=True)
def _isolate_tests_from_live_llm_apis(monkeypatch):
    """Prevent automated tests from calling live external LLM APIs via backend/.env keys."""
    from app.llm import reset_provider_cooldowns
    from main import reset_rate_limit_buckets

    reset_provider_cooldowns()
    reset_rate_limit_buckets()
    monkeypatch.setenv("LLM_PRIMARY", "offline-test-provider")
    monkeypatch.setenv("LLM_FALLBACK", "offline-test-provider")
    monkeypatch.setenv("LLM_CACHE", "0")
    monkeypatch.setenv("LOCAL_VISION_ENABLED", "0")
    monkeypatch.setenv("LOCAL_VISION_CACHE_ENABLED", "0")
    monkeypatch.setenv("ENABLE_NOMINATIM_REVERSE_GEOCODING", "0")
    monkeypatch.setenv("ENABLE_COPILOT_EXTERNAL_RESEARCH", "0")


@pytest.fixture()
def db_engine():
    engine = create_engine_for_url(
        "sqlite:///:memory:",
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    TestingSessionLocal = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


def _make_test_client(db_engine) -> TestClient:
    TestingSessionLocal = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


@pytest.fixture()
def anon_client(db_engine):
    """Unauthenticated FastAPI TestClient for testing public routes and 401 enforcement."""
    with _make_test_client(db_engine) as test_client:
        try:
            yield test_client
        finally:
            app.dependency_overrides.clear()


@pytest.fixture()
def client(db_engine):
    """Authenticated FastAPI TestClient backed by a registered test user session."""
    with _make_test_client(db_engine) as test_client:
        try:
            reg_resp = test_client.post(
                "/api/auth/register",
                json={
                    "email": f"tester-{uuid.uuid4().hex[:8]}@example.com",
                    "full_name": "Test Operator",
                    "password": "TestPassword123!",
                    "company_name": "Prodapt QA",
                },
            )
            assert reg_resp.status_code == 201
            yield test_client
        finally:
            app.dependency_overrides.clear()


@pytest.fixture()
def second_user_client(db_engine):
    """Second distinct authenticated user client for cross-user authorization tests."""
    with _make_test_client(db_engine) as test_client:
        try:
            reg_resp = test_client.post(
                "/api/auth/register",
                json={
                    "email": f"other-{uuid.uuid4().hex[:8]}@example.com",
                    "full_name": "Other Operator",
                    "password": "OtherPassword123!",
                    "company_name": "External Co",
                },
            )
            assert reg_resp.status_code == 201
            yield test_client
        finally:
            app.dependency_overrides.clear()
