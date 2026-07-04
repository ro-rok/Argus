from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Protocol
from uuid import uuid4


@dataclass
class IncidentRecord:
    incident_id: str
    alert_text: str
    service: str
    symptoms: list[str]
    thread_id: str
    status: str = "running"
    state: dict = field(default_factory=dict)
    interrupt: dict | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class IncidentRepository(Protocol):
    def create(self, *, alert_text: str, service: str, symptoms: list[str], incident_id: str | None = None) -> IncidentRecord: ...
    def list(self) -> list[IncidentRecord]: ...
    def get(self, incident_id: str) -> IncidentRecord | None: ...
    def save(self, record: IncidentRecord) -> IncidentRecord: ...


class InMemoryIncidentRepository:
    def __init__(self):
        self._records: dict[str, IncidentRecord] = {}

    def create(self, *, alert_text: str, service: str, symptoms: list[str], incident_id: str | None = None) -> IncidentRecord:
        record_id = incident_id or f"inc-{uuid4().hex[:12]}"
        record = IncidentRecord(
            incident_id=record_id,
            alert_text=alert_text,
            service=service,
            symptoms=symptoms,
            thread_id=f"incident-{record_id}",
        )
        self._records[record_id] = record
        return record

    def list(self) -> list[IncidentRecord]:
        return sorted(self._records.values(), key=lambda record: record.created_at)

    def get(self, incident_id: str) -> IncidentRecord | None:
        return self._records.get(incident_id)

    def save(self, record: IncidentRecord) -> IncidentRecord:
        record.updated_at = datetime.now(timezone.utc).isoformat()
        self._records[record.incident_id] = record
        return record


incident_repository = InMemoryIncidentRepository()
