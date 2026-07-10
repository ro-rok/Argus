"""End-to-end M10.0 emission tests: drives the REAL compiled investigation
graph (through InvestigationService, exactly like production) with the
conftest.py-faked LLM client and asserts the actual durable event log
produced at real execution boundaries -- not a mocked graph.invoke() like
test_api_incidents.py's service-layer tests use. Relies on the autouse
`reset_state` fixture in conftest.py for the faked llm_client.
"""

import asyncio

import pytest

from app.repositories.incidents import InMemoryIncidentRepository
from app.repositories.investigation_events import InMemoryInvestigationEventRepository
from app.services.investigation import InvestigationService


def _alert_payload(incident_id):
    return dict(
        alert_text="PagerDuty: checkout-service 5xx rate above threshold (12% over last 10 min)",
        service="checkout-service",
        symptoms=[
            "5xx error rate on POST /checkout jumped from ~0.3% to ~12%",
            "Errors concentrated on requests containing a promo_code field",
            "Started after the checkout-service v2.14.0 deploy",
        ],
        incident_id=incident_id,
    )


def _run_to_pending_approval(incident_id):
    incident_repo = InMemoryIncidentRepository()
    event_repo = InMemoryInvestigationEventRepository()
    service = InvestigationService(incident_repo, event_repo)

    async def run():
        record = await service.create_queued_investigation(**_alert_payload(incident_id))
        result = await service.run_investigation(record.incident_id)
        return result

    record = asyncio.run(run())
    return service, incident_repo, event_repo, record


def test_full_investigation_emits_events_in_strictly_increasing_order_up_to_pending_approval():
    _service, _incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-1")
    assert record.status == "pending_approval"

    events = asyncio.run(event_repo.list_events(record.incident_id))
    sequences = [e.sequence for e in events]
    assert sequences == sorted(sequences)
    assert len(sequences) == len(set(sequences)), "sequences must be unique per incident"
    assert sequences[0] == 1

    event_ids = [e.event_id for e in events]
    assert len(event_ids) == len(set(event_ids))
    assert all(e.startswith(f"incident:{record.incident_id}:event:") for e in event_ids)


def test_investigation_started_emitted_exactly_once_with_worker_producer():
    _service, _incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-2")
    events = asyncio.run(event_repo.list_events(record.incident_id))
    started = [e for e in events if e.event_type == "investigation.started"]
    assert len(started) == 1
    assert started[0].producer == "worker"
    assert started[0].sequence == 1


def test_every_node_up_to_human_approval_emits_started_then_completed_in_order():
    _service, _incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-3")
    events = asyncio.run(event_repo.list_events(record.incident_id))

    expected_nodes_in_order = [
        "triage",
        "retrieve_context",
        "plan_investigation",
        "gather_evidence",
        "hypothesis_generator",
        "evidence_validator",
        "confidence_scorer",
        "propose_action",
        "define_recovery_criteria",
    ]
    node_events = [(e.node_name, e.event_type) for e in events if e.event_type.startswith("node.")]
    for node_name in expected_nodes_in_order:
        assert (node_name, "node.started") in node_events
        assert (node_name, "node.completed") in node_events
        started_idx = node_events.index((node_name, "node.started"))
        completed_idx = node_events.index((node_name, "node.completed"))
        assert started_idx < completed_idx

    # human_approval: interrupted mid-node -- started fires, but no
    # completed/failed for this first (paused) attempt.
    human_approval_events = [event_type for name, event_type in node_events if name == "human_approval"]
    assert human_approval_events == ["node.started"]

    # No node ever reports node.failed in this happy-path run, and
    # GraphInterrupt is never misreported as a failure.
    assert not any(e.event_type == "node.failed" for e in events)


def test_gather_evidence_emits_tool_and_evidence_events_for_each_real_tool_call():
    _service, _incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-4")
    events = asyncio.run(event_repo.list_events(record.incident_id))

    tool_started = [e for e in events if e.event_type == "tool.call.started"]
    tool_completed = [e for e in events if e.event_type == "tool.call.completed"]
    evidence_recorded = [e for e in events if e.event_type == "evidence.recorded"]

    # conftest.py's fake_invoke_with_tools always proposes exactly 3 distinct
    # tool calls (list_recent_deploys, search_logs, query_metrics), and the
    # fake evidence validator marks the hypothesis sufficient after round 0,
    # so gather_evidence only runs once with no duplicate-call skips.
    assert {e.payload["tool_name"] for e in tool_started} == {"list_recent_deploys", "search_logs", "query_metrics"}
    assert len(tool_completed) == 3
    assert all(e.producer == "tool-runtime" for e in tool_started + tool_completed)
    assert all(e.node_name == "gather_evidence" for e in tool_started + tool_completed)

    tool_evidence = [e for e in evidence_recorded if e.payload["evidence_kind"] == "tool"]
    assert len(tool_evidence) == 3
    assert all(e.payload["status"] == "ok" for e in tool_evidence)

    # tool.call.completed bounded_result_projection must never carry the raw
    # provider dict unbounded -- spot check it is JSON-safe and present.
    for event in tool_completed:
        assert "bounded_result_projection" in event.payload
        assert isinstance(event.payload["bounded_result_projection"], (dict, list, str, int, float, type(None)))


def test_retrieve_context_emits_retrieval_evidence_recorded():
    _service, _incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-5")
    events = asyncio.run(event_repo.list_events(record.incident_id))
    retrieval_evidence = [e for e in events if e.event_type == "evidence.recorded" and e.payload["evidence_kind"] == "retrieval"]
    assert len(retrieval_evidence) >= 1
    assert all(e.node_name == "retrieve_context" for e in retrieval_evidence)
    assert all(e.payload["evidence_id"].startswith("retrieval:") for e in retrieval_evidence)


def test_approval_required_emitted_with_bounded_payload_before_resume():
    _service, _incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-6")
    events = asyncio.run(event_repo.list_events(record.incident_id))
    approval_required = [e for e in events if e.event_type == "approval.required"]
    assert len(approval_required) == 1
    payload = approval_required[0].payload
    assert "hypothesis_excerpt" in payload
    assert "proposed_action" in payload
    assert "recovery_criteria" in payload
    assert approval_required[0].producer == "worker"
    # Last event before pending_approval is reached.
    assert events[-1].event_type == "approval.required"


def test_approve_resumes_and_completes_stream_with_continuous_sequence():
    service, incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-7")
    pre_events = asyncio.run(event_repo.list_events(record.incident_id))
    max_sequence_before_resume = pre_events[-1].sequence

    final_record = asyncio.run(service.approve(record.incident_id, decision="approved", reason="looks right"))
    assert final_record.status in ("completed", "escalated")

    all_events = asyncio.run(event_repo.list_events(record.incident_id))
    sequences = [e.sequence for e in all_events]
    assert sequences == sorted(sequences)
    assert len(sequences) == len(set(sequences))
    assert sequences[-1] > max_sequence_before_resume, "resume must continue the SAME incident sequence, not restart it"

    approval_resolved = [e for e in all_events if e.event_type == "approval.resolved"]
    assert len(approval_resolved) == 1
    assert approval_resolved[0].producer == "api"
    assert approval_resolved[0].payload["decision"] == "approved"

    terminal = [e for e in all_events if e.event_type in ("investigation.completed", "investigation.escalated", "investigation.failed")]
    assert len(terminal) == 1
    assert terminal[0].producer == "api"
    assert all_events[-1] is terminal[0], "terminal event must be the last event in the stream"

    # human_approval resumed: a second node.started (the resumed attempt)
    # immediately followed by exactly one node.completed this time.
    human_approval_node_events = [(e.node_name, e.event_type) for e in all_events if e.node_name == "human_approval"]
    assert human_approval_node_events == [
        ("human_approval", "node.started"),
        ("human_approval", "node.started"),
        ("human_approval", "node.completed"),
    ]


def test_node_skipped_emitted_when_action_not_required(monkeypatch):
    from app.agent.investigation import nodes
    from app.agent.investigation.schemas import EvidenceValidationResult

    # Reuse conftest's existing fake for every other schema by monkeypatching
    # only EvidenceValidationResult's branch via a thin wrapper around the
    # already-installed fake.
    existing_fake = nodes.llm_client.invoke_structured

    def patched(schema, messages):
        if schema is EvidenceValidationResult:
            return EvidenceValidationResult(
                grounded=False, sufficient=False, supported_claims=[], contradicted_claims=[], missing_evidence=["still missing"], feedback="insufficient"
            )
        return existing_fake(schema, messages)

    monkeypatch.setattr(nodes.llm_client, "invoke_structured", patched)

    _service, _incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-SKIP-1")
    assert record.status == "escalated"

    events = asyncio.run(event_repo.list_events(record.incident_id))
    skipped = [e for e in events if e.event_type == "node.skipped"]
    assert len(skipped) == 1
    assert skipped[0].node_name == "define_recovery_criteria"
    assert skipped[0].payload["reason_code"] == "action_not_required"
    # human_approval never entered at all -- no event of any kind for it.
    assert not any(e.node_name == "human_approval" for e in events)


def test_node_skipped_emitted_when_recovery_baseline_capture_fails(monkeypatch):
    from app.agent.investigation import nodes

    original_invoke = nodes.TOOLS_BY_NAME["query_metrics"].invoke
    call_count = {"n": 0}

    def flaky_invoke(args):
        call_count["n"] += 1
        # Let gather_evidence's own query_metrics call (round 0) succeed
        # normally; fail only the recovery-baseline capture call inside
        # define_recovery_criteria_node.
        if call_count["n"] >= 2:
            raise RuntimeError("metrics backend unavailable")
        return original_invoke(args)

    class _FlakyTool:
        invoke = staticmethod(flaky_invoke)

    monkeypatch.setitem(nodes.TOOLS_BY_NAME, "query_metrics", _FlakyTool())

    # Recovery baseline capture failing routes straight to execute_report,
    # skipping human_approval entirely -- the graph reaches a terminal state
    # in this single run_investigation() call, never pausing for approval.
    _service, _incident_repo, event_repo, record = _run_to_pending_approval("INC-EVENTS-SKIP-2")
    assert record.status == "completed"

    events = asyncio.run(event_repo.list_events(record.incident_id))
    skipped = [e for e in events if e.event_type == "node.skipped"]
    assert len(skipped) == 1
    assert skipped[0].node_name == "human_approval"
    assert skipped[0].payload["reason_code"] == "recovery_baseline_capture_failed"
    assert not any(e.node_name == "human_approval" and e.event_type == "node.started" for e in events)


def test_worker_failure_emits_investigation_failed_and_never_leaks_traceback(monkeypatch):
    from app.agent.investigation import graph as graph_module

    def boom(*args, **kwargs):
        raise RuntimeError("secret internal traceback detail")

    monkeypatch.setattr(graph_module.graph, "invoke", boom)

    incident_repo = InMemoryIncidentRepository()
    event_repo = InMemoryInvestigationEventRepository()
    service = InvestigationService(incident_repo, event_repo)

    async def run():
        record = await service.create_queued_investigation(**_alert_payload("INC-EVENTS-FAIL-1"))
        return await service.run_investigation(record.incident_id)

    result = asyncio.run(run())
    assert result.status == "failed"

    events = asyncio.run(event_repo.list_events(result.incident_id))
    failed = [e for e in events if e.event_type == "investigation.failed"]
    assert len(failed) == 1
    assert failed[0].producer == "worker"
    assert "secret internal traceback detail" not in str(failed[0].payload)
    assert failed[0].payload["safe_failure_reason"] == "investigation_failed"


def test_event_repository_none_is_fully_backward_compatible():
    incident_repo = InMemoryIncidentRepository()
    service = InvestigationService(incident_repo)  # no event_repository at all

    async def run():
        record = await service.create_queued_investigation(**_alert_payload("INC-EVENTS-NOEVT"))
        return await service.run_investigation(record.incident_id)

    result = asyncio.run(run())
    assert result.status == "pending_approval"
