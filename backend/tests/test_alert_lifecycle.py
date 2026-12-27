import json

import time

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.incidents import InMemoryIncidentRepository


def _alert_payload(incident_id):
    return {
        "incident_id": incident_id,
        "alert_text": "PagerDuty: checkout-service 5xx rate above threshold (12% over last 10 min)",
        "service": "checkout-service",
        "symptoms": ["5xx error rate on POST /checkout jumped from ~0.3% to ~12%"],
    }


def test_enqueue_failure_marks_incident_failed_with_safe_reason_only(client, investigation_queue):
    async def boom(incident_id):
        raise ConnectionError("redis pool exhausted: internal host 10.0.0.5 unreachable")

    investigation_queue.enqueue_investigation = boom

    response = client.post("/alerts/ingest", json=_alert_payload("INC-ENQUEUE-FAIL"))

    assert response.status_code == 503

    fetched = client.get("/incidents/INC-ENQUEUE-FAIL").json()
    assert fetched["execution_result"] == {"status": "failed", "reason": "investigation_enqueue_failed"}

    serialized = json.dumps(fetched)
    assert "redis pool exhausted" not in serialized
    assert "10.0.0.5" not in serialized


def test_enqueue_failure_does_not_leave_status_queued(client, investigation_queue):
    async def boom(incident_id):
        raise ConnectionError("connection refused")

    investigation_queue.enqueue_investigation = boom

    client.post("/alerts/ingest", json=_alert_payload("INC-ENQUEUE-FAIL-STATUS"))

    fetched = client.get("/incidents/INC-ENQUEUE-FAIL-STATUS").json()
    assert fetched["status"] == "failed"
    assert fetched["status"] != "queued"


def test_an_ingested_alert_is_investigated_without_an_external_queue():
    with TestClient(app, headers={"Authorization": "Bearer test-operator-token"}) as test_client:
        test_client.app.state.incident_repository = InMemoryIncidentRepository()

        response = test_client.post("/alerts/ingest", json=_alert_payload("INC-IN-PROCESS"))
        assert response.status_code == 202

        deadline = time.monotonic() + 30
        status = "queued"
        while status in ("queued", "investigating") and time.monotonic() < deadline:
            time.sleep(0.05)
            status = test_client.get("/incidents/INC-IN-PROCESS").json()["status"]

    assert status not in ("queued", "investigating")


def test_duplicate_incident_id_returns_409(client, investigation_queue):
    first = client.post("/alerts/ingest", json=_alert_payload("INC-DUP"))
    assert first.status_code == 202

    second = client.post("/alerts/ingest", json=_alert_payload("INC-DUP"))
    assert second.status_code == 409

    assert investigation_queue.enqueued == ["INC-DUP"]
    listed = client.get("/incidents").json()
    assert [incident["incident_id"] for incident in listed].count("INC-DUP") == 1
