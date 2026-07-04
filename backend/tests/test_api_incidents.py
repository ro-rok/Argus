def _alert_payload(incident_id="INC-API-1"):
    return {
        "incident_id": incident_id,
        "alert_text": "PagerDuty: checkout-service 5xx rate above threshold (12% over last 10 min)",
        "service": "checkout-service",
        "symptoms": [
            "5xx error rate on POST /checkout jumped from ~0.3% to ~12%",
            "Errors concentrated on requests containing a promo_code field",
            "Started after the checkout-service v2.14.0 deploy",
        ],
    }


def test_alert_ingest_creates_pending_incident_and_crud_reads(client):
    created = client.post("/alerts/ingest", json=_alert_payload()).json()

    assert created["incident_id"] == "INC-API-1"
    assert created["status"] == "pending_approval"
    assert created["interrupt"]["proposed_action"]["type"] == "rollback_deploy"
    assert created["state"]["action_required"] is True

    listed = client.get("/incidents").json()
    assert [incident["incident_id"] for incident in listed] == ["INC-API-1"]

    fetched = client.get("/incidents/INC-API-1").json()
    assert fetched["incident_id"] == "INC-API-1"
    assert fetched["status"] == "pending_approval"


def test_approval_resumes_same_thread_and_completes(client):
    created = client.post("/alerts/ingest", json=_alert_payload("INC-APPROVE")).json()
    thread_id = created["thread_id"]

    approved = client.post(
        "/incidents/INC-APPROVE/approve",
        json={"decision": "approved", "reason": "Evidence supports rollback."},
    ).json()

    assert approved["thread_id"] == thread_id
    assert approved["status"] == "completed"
    assert approved["interrupt"] is None
    assert approved["state"]["approval_decision"] == "approved"
    assert approved["state"]["execution_result"]["status"] == "executed_pending_verification"
    assert approved["state"]["recovery_check_result"]["outcome"] in {"verified_resolution", "partial_recovery"}
