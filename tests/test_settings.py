"""Tests for /api/settings endpoints."""
import pytest


def test_get_settings_empty(client):
    r = client.get("/api/settings")
    assert r.status_code == 200
    data = r.json()
    assert "token_set" in data
    assert data["token_set"] is False
    assert data["poll_interval_minutes"] == 15


def test_put_token(client):
    r = client.put("/api/settings/token", json={"token": "test-token-123"})
    assert r.status_code == 200
    assert r.json()["ok"] is True
    r2 = client.get("/api/settings")
    assert r2.json()["token_set"] is True


def test_put_token_empty_rejected(client):
    r = client.put("/api/settings/token", json={"token": ""})
    assert r.status_code == 200
    assert r.json()["ok"] is False


def test_put_poll_interval(client):
    r = client.put("/api/settings/poll_interval", json={"poll_interval_minutes": 30})
    assert r.status_code == 200
    assert r.json()["ok"] is True
    r2 = client.get("/api/settings")
    assert r2.json()["poll_interval_minutes"] == 30


def test_put_poll_interval_invalid(client):
    r = client.put("/api/settings/poll_interval", json={"poll_interval_minutes": 0})
    assert r.json()["ok"] is False
    r = client.put("/api/settings/poll_interval", json={"poll_interval_minutes": 2000})
    assert r.json()["ok"] is False


def test_reset_database(client):
    client.put("/api/settings/token", json={"token": "x"})
    r = client.post("/api/settings/reset-database", json={})
    assert r.status_code == 200
    assert r.json()["ok"] is True
    r2 = client.get("/api/settings")
    assert r2.json()["token_set"] is False
