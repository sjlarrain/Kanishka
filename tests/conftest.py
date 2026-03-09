"""Pytest fixtures: temp DB and FastAPI test client."""
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

# Use a temp DB path so tests don't touch real data (file is created by init_db)
@pytest.fixture(scope="function")
def temp_db():
    path = os.path.join(tempfile.gettempdir(), f"tempest_test_{os.getpid()}_{id(object())}.db")
    yield path
    try:
        os.unlink(path)
    except OSError:
        pass


@pytest.fixture
def client(temp_db, monkeypatch):
    monkeypatch.setattr("app.db.SQLITE_PATH", temp_db)
    from app.main import app
    with TestClient(app) as c:
        yield c
