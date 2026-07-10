import asyncio
import json

import pytest

from app.repositories.investigation_events import InMemoryInvestigationEventRepository


def _sse_lines(raw_text: str) -> list[str]:
    return [line for line in raw_text.split("\n\n") if line.strip()]


def _parse_sse_block(block: str) -> dict:
    parsed = {}
    for line in block.split("\n"):
        if line.startswith("id: "):
            parsed["id"] = line[len("id: "):]
        elif line.startswith("event: "):
            parsed["event"] = line[len("event: "):]
        elif line.startswith("data: "):
            parsed["data"] = json.loads(line[len("data: "):])
    return parsed


def test_unknown_incident_returns_404(client):
    response = client.get("/incidents/DOES-NOT-EXIST/events")
    assert response.status_code == 404


def test_content_type_is_event_stream(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-CT", "alert_text": "alert", "service": "checkout-service", "symptoms": []},
    )
    # Terminal with no events so the generator returns immediately instead
    # of blocking this synchronous TestClient read on the poll loop.
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-CT", {"status": "failed"}))

    with client.stream("GET", "/incidents/INC-SSE-CT/events") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        response.read()


def test_stream_replays_existing_events_in_ascending_order(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-1", "alert_text": "alert", "service": "checkout-service", "symptoms": []},
    )
    event_repository = client.app.state.investigation_event_repository
    asyncio.run(event_repository.append_event(incident_id="INC-SSE-1", event_type="investigation.started", producer="worker", payload={"service": "checkout-service"}))
    asyncio.run(event_repository.append_event(incident_id="INC-SSE-1", event_type="node.started", producer="graph", node_name="triage"))
    asyncio.run(event_repository.append_event(incident_id="INC-SSE-1", event_type="investigation.completed", producer="worker", payload={"final_status": "completed"}))
    # Mark the incident terminal so the stream closes on its own instead of
    # polling for MAX_STREAM_SECONDS.
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-1", {"status": "completed"}))

    with client.stream("GET", "/incidents/INC-SSE-1/events") as response:
        raw = response.read().decode("utf-8")

    blocks = [_parse_sse_block(b) for b in _sse_lines(raw) if not b.startswith(":")]
    assert [b["id"] for b in blocks] == ["1", "2", "3"]
    assert [b["event"] for b in blocks] == ["investigation.started", "node.started", "investigation.completed"]
    assert blocks[0]["data"]["incident_id"] == "INC-SSE-1"
    assert blocks[0]["data"]["schema_version"] == "ARGUS_INVESTIGATION_EVENT_V1"


def test_stream_closes_cleanly_on_terminal_incident_with_no_events(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-EMPTY", "alert_text": "alert", "service": "checkout-service", "symptoms": []},
    )
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-EMPTY", {"status": "failed"}))

    with client.stream("GET", "/incidents/INC-SSE-EMPTY/events") as response:
        raw = response.read().decode("utf-8")

    assert raw.strip() == "" or all(line.startswith(":") for line in _sse_lines(raw))


def test_resume_via_after_sequence_query_param(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-RESUME-1", "alert_text": "alert", "service": "checkout-service", "symptoms": []},
    )
    event_repository = client.app.state.investigation_event_repository
    for event_type in ("investigation.started", "node.started", "node.completed"):
        asyncio.run(event_repository.append_event(incident_id="INC-SSE-RESUME-1", event_type=event_type, producer="worker"))
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-RESUME-1", {"status": "completed"}))
    asyncio.run(event_repository.append_event(incident_id="INC-SSE-RESUME-1", event_type="investigation.completed", producer="worker"))

    with client.stream("GET", "/incidents/INC-SSE-RESUME-1/events?after_sequence=2") as response:
        raw = response.read().decode("utf-8")

    blocks = [_parse_sse_block(b) for b in _sse_lines(raw) if not b.startswith(":")]
    assert [b["id"] for b in blocks] == ["3", "4"]


def test_resume_via_last_event_id_header(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-RESUME-2", "alert_text": "alert", "service": "checkout-service", "symptoms": []},
    )
    event_repository = client.app.state.investigation_event_repository
    for event_type in ("investigation.started", "node.started", "node.completed"):
        asyncio.run(event_repository.append_event(incident_id="INC-SSE-RESUME-2", event_type=event_type, producer="worker"))
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-RESUME-2", {"status": "completed"}))

    with client.stream("GET", "/incidents/INC-SSE-RESUME-2/events", headers={"Last-Event-ID": "2"}) as response:
        raw = response.read().decode("utf-8")

    blocks = [_parse_sse_block(b) for b in _sse_lines(raw) if not b.startswith(":")]
    assert [b["id"] for b in blocks] == ["3"]


def test_after_sequence_query_param_takes_precedence_over_last_event_id(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-RESUME-3", "alert_text": "alert", "service": "checkout-service", "symptoms": []},
    )
    event_repository = client.app.state.investigation_event_repository
    for event_type in ("investigation.started", "node.started", "node.completed"):
        asyncio.run(event_repository.append_event(incident_id="INC-SSE-RESUME-3", event_type=event_type, producer="worker"))
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-RESUME-3", {"status": "completed"}))

    with client.stream(
        "GET", "/incidents/INC-SSE-RESUME-3/events?after_sequence=0", headers={"Last-Event-ID": "2"}
    ) as response:
        raw = response.read().decode("utf-8")

    blocks = [_parse_sse_block(b) for b in _sse_lines(raw) if not b.startswith(":")]
    # after_sequence=0 wins over Last-Event-ID=2 -- full replay from the start.
    assert [b["id"] for b in blocks] == ["1", "2", "3"]


def test_duplicate_safe_identifiers_are_stable_across_replays(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-DEDUPE", "alert_text": "alert", "service": "checkout-service", "symptoms": []},
    )
    event_repository = client.app.state.investigation_event_repository
    asyncio.run(event_repository.append_event(incident_id="INC-SSE-DEDUPE", event_type="investigation.started", producer="worker"))
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-DEDUPE", {"status": "completed"}))

    with client.stream("GET", "/incidents/INC-SSE-DEDUPE/events") as first:
        first_raw = first.read().decode("utf-8")
    with client.stream("GET", "/incidents/INC-SSE-DEDUPE/events") as second:
        second_raw = second.read().decode("utf-8")

    first_block = _parse_sse_block(_sse_lines(first_raw)[0])
    second_block = _parse_sse_block(_sse_lines(second_raw)[0])
    assert first_block["data"]["event_id"] == second_block["data"]["event_id"]
    assert first_block["id"] == second_block["id"]


def test_reading_the_stream_never_appends_events(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-READONLY", "alert_text": "alert", "service": "checkout-service", "symptoms": []},
    )
    event_repository = client.app.state.investigation_event_repository
    asyncio.run(event_repository.append_event(incident_id="INC-SSE-READONLY", event_type="investigation.started", producer="worker"))
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-READONLY", {"status": "completed"}))

    before = asyncio.run(event_repository.list_events("INC-SSE-READONLY"))
    with client.stream("GET", "/incidents/INC-SSE-READONLY/events") as response:
        response.read()
    with client.stream("GET", "/incidents/INC-SSE-READONLY/events") as response:
        response.read()
    after = asyncio.run(event_repository.list_events("INC-SSE-READONLY"))

    assert [e.event_id for e in before] == [e.event_id for e in after]
    assert len(after) == 1


def test_stream_never_dumps_full_incident_state_or_messages(client):
    client.post(
        "/alerts/ingest",
        json={"incident_id": "INC-SSE-BOUNDS", "alert_text": "secret raw alert body", "service": "checkout-service", "symptoms": []},
    )
    event_repository = client.app.state.investigation_event_repository
    asyncio.run(
        event_repository.append_event(
            incident_id="INC-SSE-BOUNDS",
            event_type="node.completed",
            producer="graph",
            node_name="plan_investigation",
            payload={"plan_excerpt": "bounded excerpt only"},
        )
    )
    incident_repository = client.app.state.incident_repository
    asyncio.run(incident_repository.update("INC-SSE-BOUNDS", {"status": "completed"}))

    with client.stream("GET", "/incidents/INC-SSE-BOUNDS/events") as response:
        raw = response.read().decode("utf-8")

    assert '"messages"' not in raw
    assert '"full_state"' not in raw
