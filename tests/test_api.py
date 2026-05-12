"""
API tests using mocked Supabase and auth dependencies.
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch


def make_supabase_mock(plan="free", monitor_count=0, monitors=None, changes=None):
    """Build a supabase client mock that handles chained calls."""
    monitors = monitors or []
    changes = changes or []

    db = MagicMock()

    # Helper: fluent chain ending in .execute() returning a result
    def chain(data=None, count=None, error=None):
        m = MagicMock()
        result = MagicMock()
        result.data = data if data is not None else []
        result.count = count
        result.error = error
        m.execute.return_value = result
        # Support full chaining: .select().eq().eq().order().limit().execute()
        for attr in ("select", "eq", "neq", "order", "limit", "single", "insert", "update", "delete"):
            setattr(m, attr, lambda *a, **kw: chain(data=data, count=count))
        return m

    def table_handler(name):
        if name == "profiles":
            profile_data = {"id": "user-123", "plan": plan, "stripe_customer_id": None}
            return chain(data=profile_data)
        if name == "monitors":
            m = MagicMock()
            # select chain
            sel = chain(data=monitors, count=monitor_count)
            m.select.return_value = sel
            m.insert.return_value = chain(data=[{"id": 99, "name": "x", "url": "https://x.com", "active": True, "check_interval_hours": 24, "webhook_url": None, "user_id": "user-123", "created_at": "2026-01-01"}])
            m.update.return_value = chain(data=[])
            return m
        if name == "changes":
            return chain(data=changes)
        return chain()

    db.table.side_effect = table_handler
    return db


def make_auth_mock(user_id="user-123", email="test@example.com"):
    def override():
        return {"id": user_id, "email": email}
    return override


@pytest.fixture
def client():
    from app.main import app
    from app.auth import get_current_user

    with patch("app.main.get_supabase") as mock_db, \
         patch("app.stripe_webhooks.get_supabase") as mock_db2:

        mock_db.return_value = make_supabase_mock()
        mock_db2.return_value = make_supabase_mock()
        app.dependency_overrides[get_current_user] = make_auth_mock()

        with TestClient(app, raise_server_exceptions=True) as c:
            yield c, mock_db

    app.dependency_overrides.clear()


def test_health(client):
    c, _ = client
    assert c.get("/health").json() == {"status": "ok"}


def test_get_me(client):
    c, mock_db = client
    mock_db.return_value = make_supabase_mock(plan="starter")
    r = c.get("/me")
    assert r.status_code == 200
    data = r.json()
    assert data["email"] == "test@example.com"


def test_create_monitor(client):
    c, mock_db = client
    mock_db.return_value = make_supabase_mock(plan="free", monitor_count=0)
    r = c.post("/monitors", json={"name": "Competitor pricing", "url": "https://example.com/pricing"})
    assert r.status_code == 201


def test_free_plan_limit_enforced(client):
    c, mock_db = client
    mock_db.return_value = make_supabase_mock(plan="free", monitor_count=3)
    r = c.post("/monitors", json={"name": "One too many", "url": "https://example.com"})
    assert r.status_code == 403
    assert "limit" in r.json()["detail"].lower()


def test_starter_plan_higher_limit(client):
    c, mock_db = client
    mock_db.return_value = make_supabase_mock(plan="starter", monitor_count=9)
    r = c.post("/monitors", json={"name": "Monitor 10", "url": "https://example.com"})
    assert r.status_code == 201


def test_list_monitors(client):
    c, mock_db = client
    monitors = [{"id": 1, "name": "Test", "url": "https://x.com", "active": True, "check_interval_hours": 24, "webhook_url": None, "user_id": "user-123", "created_at": "2026-01-01"}]
    mock_db.return_value = make_supabase_mock(monitors=monitors)
    r = c.get("/monitors")
    assert r.status_code == 200


def test_delete_monitor(client):
    c, _ = client
    r = c.delete("/monitors/1")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_list_changes_empty(client):
    c, _ = client
    r = c.get("/changes")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
