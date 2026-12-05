"""API integration tests for health, routes, and /api/jobs endpoints."""

from unittest.mock import patch
from uuid import uuid4

from app.services import job_service
from main import app


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_required_routes_registered_exactly_once():
    expected_routes = [
        ("GET", "/api/health"),
        ("POST", "/api/products/"),
        ("GET", "/api/products/{product_id}"),
        ("POST", "/api/jobs/"),
        ("GET", "/api/jobs/{job_id}/status"),
    ]
    registered = [
        (method, route.path)
        for route in app.routes
        if hasattr(route, "methods")
        for method in route.methods
    ]
    for method, path in expected_routes:
        count = sum(1 for m, p in registered if m == method and p == path)
        assert count == 1, f"Expected {method} {path} once, found {count}"


def test_create_job_and_get_status_success(client):
    product_resp = client.post("/api/products/", json={"name": "Mango Lassi"})
    assert product_resp.status_code == 201
    product_id = product_resp.json()["id"]

    with patch("app.api.jobs.job_service.create_job", wraps=job_service.create_job) as spy_create:
        job_resp = client.post("/api/jobs/", json={"product_id": product_id})

    assert spy_create.call_count == 1
    assert job_resp.status_code == 201
    job_data = job_resp.json()
    assert job_data["product_id"] == product_id
    assert job_data["status"] == "PENDING"
    job_id = job_data["job_id"]

    with patch("app.api.jobs.job_service.get_job", wraps=job_service.get_job) as spy_get:
        status_resp = client.get(f"/api/jobs/{job_id}/status")

    assert spy_get.call_count == 1
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["job_id"] == job_id
    assert status_data["product_id"] == product_id
    assert status_data["status"] == "PENDING"
    assert status_data["finished_at"] is None


def test_create_job_missing_product_and_invalid_uuid(client):
    missing = client.post("/api/jobs/", json={"product_id": str(uuid4())})
    assert missing.status_code == 404

    malformed = client.post("/api/jobs/", json={"product_id": "invalid-uuid"})
    assert malformed.status_code == 422


def test_get_job_status_not_found_and_malformed_uuid(client):
    missing = client.get(f"/api/jobs/{uuid4()}/status")
    assert missing.status_code == 404

    malformed = client.get("/api/jobs/not-a-uuid/status")
    assert malformed.status_code == 422
