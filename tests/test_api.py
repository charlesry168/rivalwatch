import pytest
from fastapi.testclient import TestClient

from app.db import init_db
from app.main import app

import tempfile
import os
from pathlib import Path


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    import app.db as db_module
    monkeypatch.setattr(db_module, "DB_PATH", db_path)
    import app.scheduler as sched_module
    monkeypatch.setattr(sched_module, "DB_PATH", db_path, raising=False)
    yield


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "test-key")
    monkeypatch.setenv("RIVALWATCH_NO_SCHEDULER", "1")
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c


def _register(client, email="test@example.com"):
    r = client.post("/users/register", json={"email": email})
    assert r.status_code == 201
    return r.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_user(client):
    user = _register(client)
    assert user["email"] == "test@example.com"
    assert user["plan"] == "free"


def test_register_duplicate_email(client):
    _register(client)
    r = client.post("/users/register", json={"email": "test@example.com"})
    assert r.status_code == 409


def test_create_monitor(client):
    user = _register(client)
    r = client.post("/monitors", json={
        "user_id": user["id"],
        "name": "Competitor pricing",
        "url": "https://example.com/pricing",
    })
    assert r.status_code == 201
    data = r.json()
    assert data["name"] == "Competitor pricing"
    assert data["active"] == 1


def test_free_plan_limit(client):
    user = _register(client)
    for i in range(3):
        r = client.post("/monitors", json={
            "user_id": user["id"],
            "name": f"Monitor {i}",
            "url": f"https://example{i}.com",
        })
        assert r.status_code == 201

    r = client.post("/monitors", json={
        "user_id": user["id"],
        "name": "One too many",
        "url": "https://example99.com",
    })
    assert r.status_code == 403
    assert "limit" in r.json()["detail"].lower()


def test_list_monitors(client):
    user = _register(client)
    client.post("/monitors", json={
        "user_id": user["id"],
        "name": "Test",
        "url": "https://example.com",
    })
    r = client.get(f"/monitors/{user['id']}")
    assert r.status_code == 200
    assert len(r.json()) == 1


def test_delete_monitor(client):
    user = _register(client)
    r = client.post("/monitors", json={
        "user_id": user["id"],
        "name": "Test",
        "url": "https://example.com",
    })
    monitor_id = r.json()["id"]
    client.delete(f"/monitors/{monitor_id}")
    r = client.get(f"/monitors/{user['id']}")
    assert r.json() == []


def test_list_changes_empty(client):
    user = _register(client)
    r = client.get(f"/changes/{user['id']}")
    assert r.status_code == 200
    assert r.json() == []
