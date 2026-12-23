import pytest
from fastapi.testclient import TestClient

from app.api import access
from app.main import app

ROUTES = [
    ("post", "/alerts/ingest"),
    ("get", "/incidents"),
    ("get", "/incidents/INC-1"),
    ("post", "/incidents/INC-1/approve"),
    ("get", "/incidents/INC-1/events"),
]
PAYLOAD = {"alert_text": "checkout errors", "service": "checkout-service", "symptoms": ["5xx"]}


def _call(client, method, path, **kwargs):
    if method == "post":
        kwargs["json"] = PAYLOAD if path.endswith("ingest") else {"decision": "approved"}
    return getattr(client, method)(path, **kwargs)


@pytest.mark.parametrize("method,path", ROUTES)
def test_closed_unless_enabled(client, monkeypatch, method, path):
    monkeypatch.delenv("ARGUS_LIVE_API_ENABLED")
    assert _call(client, method, path).status_code == 403


@pytest.mark.parametrize("method,path", ROUTES)
def test_needs_the_operator_token(client, method, path):
    for header in ("", "Bearer wrong", "test-operator-token"):
        assert _call(client, method, path, headers={"Authorization": header}).status_code == 401


def test_health_stays_public(monkeypatch):
    monkeypatch.delenv("ARGUS_LIVE_API_ENABLED")
    with TestClient(app) as anonymous:
        assert anonymous.get("/health").status_code == 200


def test_without_a_token_only_local_development_is_accepted(client, monkeypatch):
    monkeypatch.delenv("ARGUS_OPERATOR_TOKEN")
    monkeypatch.delenv("ARGUS_ENV", raising=False)
    assert client.get("/incidents").status_code == 401
    with TestClient(app, client=("127.0.0.1", 5000)) as local:
        local.app.state.incident_repository = client.app.state.incident_repository
        assert local.get("/incidents").status_code == 200
        monkeypatch.setenv("ARGUS_ENV", "production")
        assert local.get("/incidents").status_code == 401


def test_submissions_are_limited(client, investigation_queue, monkeypatch):
    monkeypatch.setenv("ARGUS_INGEST_PER_HOUR", "2")
    assert [client.post("/alerts/ingest", json=PAYLOAD).status_code for _ in range(3)] == [202, 202, 429]
    access.reset_submission_limit()
    monkeypatch.setenv("ARGUS_MAX_ACTIVE_INVESTIGATIONS", "2")
    assert client.post("/alerts/ingest", json=PAYLOAD).status_code == 429
    assert len(investigation_queue.enqueued) == 2


@pytest.mark.parametrize("bad", [
    {"alert_text": "x" * 2001}, {"incident_id": "a:b"}, {"incident_id": "../x"}, {"symptoms": ["x"] * 21},
])
def test_oversized_or_unsafe_input_is_refused(client, bad):
    assert client.post("/alerts/ingest", json={**PAYLOAD, **bad}).status_code == 422
