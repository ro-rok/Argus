from fastapi.encoders import jsonable_encoder
from langgraph.types import Command

from app.agent.investigation.graph import graph
from app.agent.investigation.state import initial_state
from app.repositories.incidents import IncidentRecord, IncidentRepository


class InvestigationService:
    def __init__(self, repository: IncidentRepository):
        self.repository = repository

    def ingest_alert(self, *, alert_text: str, service: str, symptoms: list[str], incident_id: str | None = None) -> IncidentRecord:
        record = self.repository.create(alert_text=alert_text, service=service, symptoms=symptoms, incident_id=incident_id)
        result = graph.invoke(initial_state(alert_text, service, symptoms), self._config(record))
        self._apply_graph_result(record, result)
        return self.repository.save(record)

    def approve(self, incident_id: str, *, decision: str, reason: str = "") -> IncidentRecord | None:
        record = self.repository.get(incident_id)
        if record is None:
            return None
        result = graph.invoke(Command(resume={"decision": decision, "reason": reason}), self._config(record))
        self._apply_graph_result(record, result)
        return self.repository.save(record)

    def _config(self, record: IncidentRecord) -> dict:
        return {"configurable": {"thread_id": record.thread_id}}

    def _apply_graph_result(self, record: IncidentRecord, result: dict):
        interrupt = result.get("__interrupt__")
        if interrupt:
            record.status = "pending_approval"
            record.interrupt = jsonable_encoder(interrupt[0].value)
            record.state = self._sanitize_state({k: v for k, v in result.items() if k != "__interrupt__"})
            return
        record.interrupt = None
        record.state = self._sanitize_state(result)
        record.status = "completed"

    def _sanitize_state(self, state: dict) -> dict:
        sanitized = dict(state)
        sanitized.pop("messages", None)
        return jsonable_encoder(sanitized)


def incident_to_dict(record: IncidentRecord) -> dict:
    return {
        "incident_id": record.incident_id,
        "alert_text": record.alert_text,
        "service": record.service,
        "symptoms": record.symptoms,
        "thread_id": record.thread_id,
        "status": record.status,
        "state": record.state,
        "interrupt": record.interrupt,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }
