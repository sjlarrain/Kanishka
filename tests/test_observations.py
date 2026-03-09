"""Tests for /api/observations endpoints."""
import pytest


@pytest.fixture
def with_observations(client):
    from app import db
    db.set_setting("token", "x")
    db.set_setting("observed_station_ids", "[67]")
    payload = '{"timestamp": 1700000000, "air_temperature": 20.5}'
    db.insert_observation(67, 1700000000, payload)
    db.insert_observation(67, 1700003600, payload)
    return client


def test_list_observations_empty(client):
    r = client.get("/api/observations")
    assert r.status_code == 200
    assert r.json()["count"] == 0
    assert r.json()["observations"] == []


def test_list_observations_with_data(with_observations):
    r = with_observations.get("/api/observations")
    assert r.status_code == 200
    assert r.json()["count"] == 2
    obs = r.json()["observations"]
    assert obs[0]["observed_at_utc"] >= obs[1]["observed_at_utc"]


def test_export_excel_with_date_filter(with_observations):
    # date_from and date_to filter by observed_at_utc (we have 1700000000 = 2023-11-15-ish)
    r = with_observations.get(
        "/api/observations/excel",
        params={"station_ids": "67", "date_from": "2023-11-14", "date_to": "2023-11-16"},
    )
    assert r.status_code == 200
    assert "application/vnd.openxmlformats" in r.headers["content-type"]


def test_export_excel_no_station_filter(with_observations):
    r = with_observations.get("/api/observations/excel")
    assert r.status_code == 200
    assert len(r.content) > 100
