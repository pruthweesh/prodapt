"""API tests for /api/products endpoints."""

from unittest.mock import patch
from uuid import uuid4

from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.models import Product


def test_create_product_success(client):
    resp = client.post(
        "/api/products/",
        json={"name": "Millet Cookies", "description": "Healthy snack"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Millet Cookies"
    assert data["description"] == "Healthy snack"
    assert "id" in data
    assert "created_at" in data
    assert "updated_at" in data


def test_create_product_validation_rejects_missing_empty_and_whitespace(client):
    assert client.post("/api/products/", json={}).status_code == 422
    assert client.post("/api/products/", json={"name": ""}).status_code == 422
    assert client.post("/api/products/", json={"name": "   "}).status_code == 422


def test_create_product_duplicate_returns_409(client):
    first = client.post("/api/products/", json={"name": "Cardamom Tea"})
    assert first.status_code == 201

    second = client.post("/api/products/", json={"name": "Cardamom Tea"})
    assert second.status_code == 409


def test_get_product_success_not_found_and_malformed_uuid(client):
    created = client.post("/api/products/", json={"name": "Turmeric Latte"}).json()
    product_id = created["id"]

    found = client.get(f"/api/products/{product_id}")
    assert found.status_code == 200
    assert found.json()["id"] == product_id

    missing = client.get(f"/api/products/{uuid4()}")
    assert missing.status_code == 404

    malformed = client.get("/api/products/not-a-uuid")
    assert malformed.status_code == 422


def test_create_product_integrity_error_race_rolls_back(client, db_session):
    with patch.object(
        Session,
        "commit",
        side_effect=IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed")),
    ):
        resp = client.post("/api/products/", json={"name": "Race Product"})

    assert resp.status_code == 409
    assert db_session.query(Product).filter(Product.name == "Race Product").first() is None


def test_create_product_unexpected_db_error_rolls_back_and_hides_details(client, db_session):
    with patch.object(
        Session,
        "commit",
        side_effect=OperationalError("INSERT", {}, Exception("internal-secret-dsn-error")),
    ):
        resp = client.post("/api/products/", json={"name": "Rollback Product"})

    assert resp.status_code == 500
    assert "internal-secret-dsn-error" not in resp.text
    assert db_session.query(Product).filter(Product.name == "Rollback Product").first() is None
