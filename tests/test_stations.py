"""Tests for /api/stations endpoints."""
import pytest


@pytest.fixture
def with_token(client):
    client.put("/api/settings/token", json={"token": "test-token"})
    return client


def test_list_observed_empty(client):
    r = client.get("/api/stations/observed")
    assert r.status_code == 200
    assert r.json()["station_ids"] == []
    assert r.json()["stations"] == []


def test_add_observed_requires_token(client):
    r = client.post("/api/stations/observed", json={"station_id": 123})
    assert r.status_code == 400


def test_clear_all_observed(client):
    from app import db
    db.set_setting("token", "x")
    db.set_setting("observed_station_ids", "[67]")
    db.set_setting("observed_station_names", '{"67": "Home"}')
    r = client.delete("/api/stations/observed")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert r.json()["station_ids"] == []
    r2 = client.get("/api/stations/observed")
    assert r2.json()["station_ids"] == []


def test_remove_last_station_rejected(client):
    from app import db
    db.set_setting("token", "x")
    db.set_setting("observed_station_ids", "[67]")
    db.set_setting("observed_station_names", '{"67": "Home"}')
    r = client.delete("/api/stations/observed/67")
    assert r.status_code == 400
