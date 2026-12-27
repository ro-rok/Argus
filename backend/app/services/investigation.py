import asyncio
import logging
from typing import Any

from fastapi.encoders import jsonable_encoder
from langgraph.types import Command

from app.agent.investigation.event_payloads import bound_json_value, bound_text
from app.agent.investigation.graph import graph
from app.agent.investigation.budget import use_budget
from app.agent.investigation.state import initial_state
from app.core.config import get_settings
from app.repositories.incidents import GRAPH_STATE_FIELDS, IncidentRecord, IncidentRepository
from app.repositories.investigation_events import InvestigationEventRepository

logger = logging.getLogger(__name__)

# M10.10 LIVE-E2E-002: a fixed, obscure sentinel that must appear verbatim in
# `alert_text` to trigger the test-only failure injection below. Deliberately
# not a short/common word, so an ordinary alert can never contain it by
# accident.
E2E_FORCED_FAILURE_SENTINEL = "ARGUS_E2E_FORCE_FAILURE_V1"

# M10.10 correction pass: the environment gate below is an explicit
# allowlist, not a "not production" denylist. An unknown, missing,
# malformed, or production-like value (a typo, "Production", "PRODUCTION",
# "prod", an unset variable) must fail closed rather than pass by default;
# only these three exact, lowercase values are ever eligible.
E2E_FAILURE_INJECTION_ALLOWED_ENVIRONMENTS = frozenset({"development", "test", "staging"})


class InvestigationService:
    """M10.0: `event_repository` is optional (default `None`) so every
    pre-M10.0 caller/test that constructs `InvestigationService(repository)`
    with one positional argument keeps byte-identical behavior -- zero event
    emission, zero new I/O -- unless a caller explicitly wires one in (see
    `app/main.py`'s lifespan and `app/worker.py`'s startup for the real
    wiring). Emits the service-layer event types this milestone assigns to
    the service boundary (Phase G/I/J of the M10.0 spec):
    investigation.started/completed/failed/escalated, approval.required,
    approval.resolved. Node/tool/evidence events are emitted deeper inside
    graph execution itself -- see app/agent/investigation/{graph,nodes}.py.
    """

    def __init__(self, repository: IncidentRepository, event_repository: InvestigationEventRepository | None = None):
        self.repository = repository
        self.event_repository = event_repository

    async def create_queued_investigation(self, *, alert_text: str, service: str, symptoms: list[str], incident_id: str | None = None) -> IncidentRecord:
        return await self.repository.create(
            alert_text=alert_text,
            service=service,
            symptoms=symptoms,
            incident_id=incident_id,
            status="queued",
        )

    async def run_investigation(self, incident_id: str) -> IncidentRecord | None:
        record = await self.repository.get_by_id(incident_id)
        if record is None:
            return None
        await self.repository.update(incident_id, {"status": "investigating"})
        await self._emit(incident_id, "investigation.started", "worker", payload={"service": record.service})
        if self._should_inject_e2e_failure(record):
            return await self.mark_failed(record, "e2e_forced_failure", producer="worker")
        try:
            state = initial_state(
                record.alert_text, record.service, record.symptoms, incident_id=record.incident_id,
                investigation_mode=get_settings().investigation_mode,
            )
            with use_budget():
                result = await asyncio.to_thread(graph.invoke, state, self._config(record))
            await self._apply_graph_result(record, result, producer="worker")
            return await self.repository.save(record)
        except Exception:
            logger.exception("Investigation failed", extra={"incident_id": incident_id})
            return await self.mark_failed(record, "investigation_failed", producer="worker")

    async def approve(self, incident_id: str, *, decision: str, reason: str = "") -> IncidentRecord | None:
        record = await self.repository.get_by_id(incident_id)
        if record is None:
            return None
        if record.status != "pending_approval":
            # Idempotency guard: this incident is not sitting at an open
            # approval gate right now (a prior approve() call already
            # resolved it, or it never reached one). Returning the durable
            # record unchanged is a safe no-op; re-invoking the graph here
            # would send Command(resume=...) against a thread with no
            # pending interrupt, which raises inside LangGraph and would
            # otherwise be caught below and mark an already-completed
            # investigation as failed. A repeated control request (double
            # click, retried request, stale tab) must never do that.
            return record
        # Concurrency-safe claim: an atomic repository operation, not a
        # read-then-write, transitions this open approval gate from
        # "pending_approval" to "approval_resolving". Exactly one concurrent
        # caller (two tabs, two HTTP clients, a network retry racing the
        # original request, multiple API replicas) can win this; every
        # other caller gets None back here and must never proceed to resume
        # the graph. A loser returns the durable record as it stands right
        # now, honestly: either still "approval_resolving" (the winner has
        # not finished yet) or already terminal (the winner has).
        claimed = await self.repository.claim_pending_approval(incident_id)
        if claimed is None:
            return await self.repository.get_by_id(incident_id)
        record = claimed
        # The human decision is resolved the moment this claim is won,
        # independent of whatever the subsequent graph resume does: exactly
        # one approval.resolved per successfully claimed approval gate,
        # never one per arriving request.
        await self._emit(incident_id, "approval.resolved", "api", payload={"decision": decision, "has_reason": bool(reason)})
        try:
            result = await asyncio.to_thread(
                graph.invoke,
                Command(resume={"decision": decision, "reason": reason}),
                self._config(record),
            )
            await self._apply_graph_result(record, result, producer="api")
            return await self.repository.save(record)
        except Exception:
            # The claim succeeded but the resume itself failed: this incident
            # must not be left stuck in "approval_resolving" with no further
            # explanation. Route through the same honest failure path a
            # worker-side investigation failure uses, rather than silently
            # reverting to "pending_approval" (which would invite a second,
            # equally unsafe resume attempt against a thread whose interrupt
            # state is no longer trustworthy).
            logger.exception("Approval resume failed", extra={"incident_id": incident_id})
            return await self.mark_failed(record, "approval_resume_failed", producer="api")

    def _config(self, record: IncidentRecord) -> dict[str, Any]:
        configurable: dict[str, Any] = {"thread_id": record.thread_id, "incident_id": record.incident_id}
        if self.event_repository is not None:
            configurable["event_repository"] = self.event_repository
        return {"configurable": configurable}

    async def _apply_graph_result(self, record: IncidentRecord, result: dict[str, Any], *, producer: str):
        interrupt = result.get("__interrupt__")
        if interrupt:
            record.status = "pending_approval"
            record.interrupt = jsonable_encoder(interrupt[0].value)
            record.state = self._sanitize_state({key: value for key, value in result.items() if key != "__interrupt__"})
            self._sync_top_level_fields(record)
            await self._emit(record.incident_id, "approval.required", producer, payload=self._approval_required_payload(record))
            return
        record.interrupt = None
        record.state = self._sanitize_state(result)
        self._sync_top_level_fields(record)
        record.status = self._terminal_status(record)
        await self._emit_terminal_event(record, producer)

    def _approval_required_payload(self, record: IncidentRecord) -> dict[str, Any]:
        interrupt = record.interrupt or {}
        return {
            "hypothesis_excerpt": bound_text(interrupt.get("hypothesis", "")),
            "confidence": interrupt.get("confidence"),
            "proposed_action": bound_json_value(interrupt.get("proposed_action", {})),
            "recovery_criteria": bound_json_value(interrupt.get("recovery_criteria", {})),
        }

    async def _emit_terminal_event(self, record: IncidentRecord, producer: str):
        if record.status == "escalated":
            reason = record.escalation_reason or str((record.execution_result or {}).get("detail", ""))
            await self._emit(record.incident_id, "investigation.escalated", producer, payload={"reason": bound_text(reason)})
        else:
            await self._emit(
                record.incident_id,
                "investigation.completed",
                producer,
                payload={"final_status": record.status, "resolution_status": record.resolution_status, "trust_level": record.trust_level},
            )

    def _sync_top_level_fields(self, record: IncidentRecord):
        for field_name in GRAPH_STATE_FIELDS:
            if field_name in record.state:
                setattr(record, field_name, record.state[field_name])

    def _terminal_status(self, record: IncidentRecord) -> str:
        execution_status = str(record.execution_result.get("status", ""))
        if execution_status.startswith("escalated") or record.escalation_reason:
            return "escalated"
        return "completed"

    def _should_inject_e2e_failure(self, record: IncidentRecord) -> bool:
        """M10.10 LIVE-E2E-002: deterministic, test-only failure injection
        for release-candidate validation against real infrastructure. Fires
        only when ALL of the following hold, so it is structurally
        unreachable in normal operation and impossible to trigger by
        accident: the operator has explicitly set
        ARGUS_E2E_FAILURE_INJECTION_ENABLED=true, ARGUS_ENV was explicitly
        configured (`environment_explicitly_configured`, so a missing or
        empty ARGUS_ENV can never ride the "development" default into
        eligibility), the resulting environment is explicitly one of
        E2E_FAILURE_INJECTION_ALLOWED_ENVIRONMENTS (an allowlist, not a
        "not production" denylist, so an unknown, malformed, or
        production-like environment value fails closed rather than passing
        by default), and the submitted alert_text contains the fixed
        E2E_FORCED_FAILURE_SENTINEL string verbatim."""
        settings = get_settings()
        if not settings.e2e_failure_injection_enabled:
            return False
        if not settings.environment_explicitly_configured:
            return False
        if settings.environment not in E2E_FAILURE_INJECTION_ALLOWED_ENVIRONMENTS:
            return False
        return E2E_FORCED_FAILURE_SENTINEL in record.alert_text

    async def mark_failed(self, record: IncidentRecord, reason: str, *, producer: str = "worker") -> IncidentRecord:
        record.status = "failed"
        record.interrupt = None
        record.execution_result = {"status": "failed", "reason": reason}
        record.state = {
            **record.state,
            "execution_result": record.execution_result,
            "resolution_status": record.resolution_status,
            "trust_level": record.trust_level,
        }
        saved = await self.repository.save(record)
        await self._emit(record.incident_id, "investigation.failed", producer, payload={"safe_failure_reason": bound_text(reason, 200)})
        return saved

    def _sanitize_state(self, state: dict[str, Any]) -> dict[str, Any]:
        sanitized = dict(state)
        sanitized.pop("messages", None)
        return jsonable_encoder(sanitized)

    async def _emit(self, incident_id: str, event_type: str, producer: str, *, payload: dict[str, Any] | None = None):
        if self.event_repository is None:
            return
        await self.event_repository.append_event(incident_id=incident_id, event_type=event_type, producer=producer, payload=payload or {})


def incident_to_dict(record: IncidentRecord) -> dict[str, Any]:
    return {
        "incident_id": record.incident_id,
        "alert_text": record.alert_text,
        "service": record.service,
        "symptoms": record.symptoms,
        "thread_id": record.thread_id,
        "status": record.status,
        "severity": record.severity,
        "hypothesis": record.hypothesis,
        "confidence": record.confidence,
        "confidence_components": record.confidence_components,
        "supported_claims": record.supported_claims,
        "contradicted_claims": record.contradicted_claims,
        "missing_evidence": record.missing_evidence,
        "evidence": record.evidence,
        "evidence_rounds": record.evidence_rounds,
        "proposed_action": record.proposed_action,
        "recovery_criteria": record.recovery_criteria,
        "approval_decision": record.approval_decision,
        "execution_result": record.execution_result,
        "recovery_check_result": record.recovery_check_result,
        "resolution_status": record.resolution_status,
        "trust_level": record.trust_level,
        "postmortem": record.postmortem,
        "kb_doc_id": record.kb_doc_id,
        "state": record.state,
        "interrupt": record.interrupt,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }
