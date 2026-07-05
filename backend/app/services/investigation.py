import asyncio
import logging
from typing import Any

from fastapi.encoders import jsonable_encoder
from langgraph.types import Command

from app.agent.investigation.graph import graph
from app.agent.investigation.state import initial_state
from app.repositories.incidents import GRAPH_STATE_FIELDS, IncidentRecord, IncidentRepository

logger = logging.getLogger(__name__)


class InvestigationService:
    def __init__(self, repository: IncidentRepository):
        self.repository = repository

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
        try:
            result = await asyncio.to_thread(
                graph.invoke,
                initial_state(record.alert_text, record.service, record.symptoms, incident_id=record.incident_id),
                self._config(record),
            )
            self._apply_graph_result(record, result)
            return await self.repository.save(record)
        except Exception:
            logger.exception("Investigation failed", extra={"incident_id": incident_id})
            return await self.mark_failed(record, "investigation_failed")

    async def approve(self, incident_id: str, *, decision: str, reason: str = "") -> IncidentRecord | None:
        record = await self.repository.get_by_id(incident_id)
        if record is None:
            return None
        try:
            result = await asyncio.to_thread(
                graph.invoke,
                Command(resume={"decision": decision, "reason": reason}),
                self._config(record),
            )
            self._apply_graph_result(record, result)
            return await self.repository.save(record)
        except Exception:
            logger.exception("Approval resume failed", extra={"incident_id": incident_id})
            return await self.mark_failed(record, "approval_resume_failed")

    def _config(self, record: IncidentRecord) -> dict[str, Any]:
        return {"configurable": {"thread_id": record.thread_id}}

    def _apply_graph_result(self, record: IncidentRecord, result: dict[str, Any]):
        interrupt = result.get("__interrupt__")
        if interrupt:
            record.status = "pending_approval"
            record.interrupt = jsonable_encoder(interrupt[0].value)
            record.state = self._sanitize_state({key: value for key, value in result.items() if key != "__interrupt__"})
            self._sync_top_level_fields(record)
            return
        record.interrupt = None
        record.state = self._sanitize_state(result)
        self._sync_top_level_fields(record)
        record.status = self._terminal_status(record)

    def _sync_top_level_fields(self, record: IncidentRecord):
        for field_name in GRAPH_STATE_FIELDS:
            if field_name in record.state:
                setattr(record, field_name, record.state[field_name])

    def _terminal_status(self, record: IncidentRecord) -> str:
        execution_status = str(record.execution_result.get("status", ""))
        if execution_status.startswith("escalated") or record.escalation_reason:
            return "escalated"
        return "completed"

    async def mark_failed(self, record: IncidentRecord, reason: str) -> IncidentRecord:
        record.status = "failed"
        record.interrupt = None
        record.execution_result = {"status": "failed", "reason": reason}
        record.state = {
            **record.state,
            "execution_result": record.execution_result,
            "resolution_status": record.resolution_status,
            "trust_level": record.trust_level,
        }
        return await self.repository.save(record)

    def _sanitize_state(self, state: dict[str, Any]) -> dict[str, Any]:
        sanitized = dict(state)
        sanitized.pop("messages", None)
        return jsonable_encoder(sanitized)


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
