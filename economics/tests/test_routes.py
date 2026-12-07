from __future__ import annotations

import pytest

from economics import register_economics


@pytest.fixture()
def client(app):
    register_economics(app)
    return app.test_client()


def test_catalog_endpoint_lists_products(client, session):
    from economics.catalog import seed_catalog

    seed_catalog(session)
    response = client.get("/api/economics/catalog")

    assert response.status_code == 200
    payload = response.get_json()
    skus = {item["sku"] for item in payload["items"]}
    assert "upload-pass-1" in skus
    assert "ithree-account" in skus
    assert all(item["availability"] in {"available", "coming_soon"} for item in payload["items"])


def test_admin_endpoint_rejects_anonymous_session(client):
    response = client.post("/api/economics/admin/catalog/seed")
    assert response.status_code == 403
    assert response.get_json()["code"] == "admin_required"


def test_admin_token_allows_seed(client, monkeypatch):
    monkeypatch.setenv("ECONOMICS_ADMIN_TOKEN", "test-token")
    response = client.post(
        "/api/economics/admin/catalog/seed",
        headers={"X-Economics-Admin-Token": "test-token"},
    )

    assert response.status_code == 200
    assert response.get_json()["summary"]["created"]


def test_admin_token_is_checked_when_configured(client, monkeypatch):
    monkeypatch.setenv("ECONOMICS_ADMIN_TOKEN", "test-token")
    response = client.post(
        "/api/economics/admin/catalog/seed",
        headers={"X-Economics-Admin-Token": "wrong"},
    )
    assert response.status_code == 403
