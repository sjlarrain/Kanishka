"""Tests for db module (with isolated temp DB)."""
import json
import os
import tempfile

import pytest


@pytest.fixture
def db_path():
    path = os.path.join(tempfile.gettempdir(), f"tempest_db_test_{os.getpid()}.db")
    yield path
    try:
        os.unlink(path)
    except OSError:
        pass


@pytest.fixture
def db(db_path, monkeypatch):
    monkeypatch.setattr("app.config.SQLITE_PATH", db_path)
    monkeypatch.setattr("app.db.SQLITE_PATH", db_path)
    from app import db as db_module
    db_module.init_db()
    return db_module


def test_settings_roundtrip(db):
    db.set_setting("foo", "bar")
    assert db.get_setting("foo") == "bar"


def test_token_roundtrip(db):
    db.set_token("secret")
    assert db.get_token() == "secret"


def test_poll_interval_default(db):
    assert db.get_poll_interval_minutes() == 15


def test_poll_interval_roundtrip(db):
    db.set_poll_interval_minutes(30)
    assert db.get_poll_interval_minutes() == 30


def test_observed_stations_roundtrip(db):
    db.set_observed_station_ids([67, 89])
    assert db.get_observed_station_ids() == [67, 89]


def test_insert_observation(db):
    ok = db.insert_observation(67, 1700000000, '{"temp": 20}')
    assert ok is True
    rows = db.get_all_observations(limit=10)
    assert len(rows) == 1
    assert rows[0]["station_id"] == 67
    assert rows[0]["observed_at_utc"] == 1700000000


def test_insert_duplicate_ignored(db):
    db.insert_observation(67, 1700000000, '{"a": 1}')
    ok2 = db.insert_observation(67, 1700000000, '{"b": 2}')
    assert ok2 is False
    rows = db.get_all_observations(limit=10)
    assert len(rows) == 1


def test_get_observations_date_filter(db):
    db.insert_observation(67, 1700000000, '{}')   # 2023-11-15
    db.insert_observation(67, 1700086400, '{}')   # 2023-11-16
    db.insert_observation(67, 1700172800, '{}')   # 2023-11-17
    # 1700000000 = Nov 15 2023 02:13:20 UTC, 1700086400 = Nov 16 02:13:20 UTC
    start = 1700000000
    end = 1700086400 + 3600
    rows = db.get_all_observations(limit=10, time_start_utc=start, time_end_utc=end)
    assert len(rows) >= 1
    for r in rows:
        assert start <= r["observed_at_utc"] <= end


def test_reset_database(db):
    db.set_token("x")
    db.set_observed_station_ids([67])
    db.insert_observation(67, 1700000000, '{}')
    db.reset_database()
    assert db.get_token() is None
    assert db.get_observed_station_ids() == []
    assert db.get_all_observations(limit=10) == []
