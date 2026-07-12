import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol
from uuid import uuid4

from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError


class DuplicateIncidentError(Exception):
    def __init__(self, incident_id: str):
        super().__init__(f"Incident '{incident_id}' already exists")
        self.incident_id = incident_id


GRAPH_STATE_FIELDS = [
    "severity",
    "hypothesis",
    "confidence",
    "confidence_components",
    "supported_claims",
    "contradicted_claims",
    "missing_evidence",
    "evidence",
    "evidence_rounds",
    "proposed_action",
    "escalation_reason",
    "recovery_criteria",
    "approval_decision",
    "execution_result",
    "recovery_check_result",
    "resolution_status",
    "trust_level",
    "postmortem",
    "kb_doc_id",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class IncidentRecord:
    incident_id: str
    alert_text: str
    service: str
    symptoms: list[str]
    thread_id: str
    status: str = "queued"
    state: dict[str, Any] = field(default_factory=dict)
    interrupt: dict[str, Any] | None = None
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    severity: str = ""
    hypothesis: str = ""
    confidence: float = 0.0
    confidence_components: dict[str, Any] = field(default_factory=dict)
    supported_claims: list[str] = field(default_factory=list)
    contradicted_claims: list[str] = field(default_factory=list)
    missing_evidence: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    evidence_rounds: int = 0
    proposed_action: dict[str, Any] = field(default_factory=dict)
    escalation_reason: str = ""
    recovery_criteria: dict[str, Any] = field(default_factory=dict)
    approval_decision: str = ""
    execution_result: dict[str, Any] = field(default_factory=dict)
    recovery_check_result: dict[str, Any] = field(default_factory=dict)
    resolution_status: str = "unresolved"
    trust_level: str = "untrusted"
    postmortem: str = ""
    kb_doc_id: str = ""


class IncidentRepository(Protocol):
    async def create(self, *, alert_text: str, service: str, symptoms: list[str], incident_id: str | None = None, status: str = "queued") -> IncidentRecord: ...
    async def get_by_id(self, incident_id: str) -> IncidentRecord | None: ...
    async def list(self) -> list[IncidentRecord]: ...
    async def update(self, incident_id: str, fields: dict[str, Any]) -> IncidentRecord | None: ...
    async def save(self, record: IncidentRecord) -> IncidentRecord: ...
    async def claim_pending_approval(self, incident_id: str) -> IncidentRecord | None: ...


def incident_to_document(record: IncidentRecord) -> dict[str, Any]:
    return {
        "incident_id": record.incident_id,
        "thread_id": record.thread_id,
        "alert_text": record.alert_text,
        "service": record.service,
        "symptoms": record.symptoms,
        "status": record.status,
        "state": record.state,
        "interrupt": record.interrupt,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
        **{field_name: getattr(record, field_name) for field_name in GRAPH_STATE_FIELDS},
    }


def incident_from_document(document: dict[str, Any]) -> IncidentRecord:
    data = dict(document)
    data.pop("_id", None)
    allowed = IncidentRecord.__dataclass_fields__.keys()
    return IncidentRecord(**{key: value for key, value in data.items() if key in allowed})


class InMemoryIncidentRepository:
    def __init__(self):
        self._records: dict[str, IncidentRecord] = {}
        # Guards `claim_pending_approval()`'s read-check-write below. Not
        # strictly required for correctness under a single-threaded asyncio
        # event loop with no `await` between the read and the write (that
        # already makes the section atomic), but it documents the invariant
        # explicitly and keeps this repository correct if it is ever called
        # from more than one loop or thread.
        self._approval_claim_lock = asyncio.Lock()

    async def create(self, *, alert_text: str, service: str, symptoms: list[str], incident_id: str | None = None, status: str = "queued") -> IncidentRecord:
        record_id = incident_id or f"inc-{uuid4().hex[:12]}"
        if record_id in self._records:
            raise DuplicateIncidentError(record_id)
        record = IncidentRecord(
            incident_id=record_id,
            alert_text=alert_text,
            service=service,
            symptoms=symptoms,
            thread_id=f"incident-{record_id}",
            status=status,
        )
        self._records[record_id] = record
        return record

    async def get_by_id(self, incident_id: str) -> IncidentRecord | None:
        return self._records.get(incident_id)

    async def list(self) -> list[IncidentRecord]:
        return sorted(self._records.values(), key=lambda record: record.created_at)

    async def update(self, incident_id: str, fields: dict[str, Any]) -> IncidentRecord | None:
        record = self._records.get(incident_id)
        if record is None:
            return None
        for key, value in fields.items():
            if hasattr(record, key):
                setattr(record, key, value)
        record.updated_at = utc_now()
        self._records[incident_id] = record
        return record

    async def save(self, record: IncidentRecord) -> IncidentRecord:
        record.updated_at = utc_now()
        self._records[record.incident_id] = record
        return record

    async def claim_pending_approval(self, incident_id: str) -> IncidentRecord | None:
        # Atomically transitions "pending_approval" -> "approval_resolving".
        # Exactly one concurrent caller can observe a non-None return for a
        # given open approval gate; every other caller, whatever the arrival
        # order, gets None and must treat that as "someone else already
        # claimed this" rather than proceeding to resume the graph.
        async with self._approval_claim_lock:
            record = self._records.get(incident_id)
            if record is None or record.status != "pending_approval":
                return None
            record.status = "approval_resolving"
            record.updated_at = utc_now()
            return record


class MongoIncidentRepository:
    def __init__(self, database):
        self.collection = database["incidents"]

    async def ensure_indexes(self):
        await self.collection.create_index([("incident_id", ASCENDING)], unique=True)
        await self.collection.create_index([("created_at", ASCENDING)])
        await self.collection.create_index([("status", ASCENDING)])
        await self.collection.create_index([("service", ASCENDING)])

    async def create(self, *, alert_text: str, service: str, symptoms: list[str], incident_id: str | None = None, status: str = "queued") -> IncidentRecord:
        record_id = incident_id or f"inc-{uuid4().hex[:12]}"
        record = IncidentRecord(
            incident_id=record_id,
            alert_text=alert_text,
            service=service,
            symptoms=symptoms,
            thread_id=f"incident-{record_id}",
            status=status,
        )
        try:
            await self.collection.insert_one(incident_to_document(record))
        except DuplicateKeyError as exc:
            raise DuplicateIncidentError(record_id) from exc
        return record

    async def get_by_id(self, incident_id: str) -> IncidentRecord | None:
        document = await self.collection.find_one({"incident_id": incident_id})
        return incident_from_document(document) if document else None

    async def list(self) -> list[IncidentRecord]:
        cursor = self.collection.find({}).sort("created_at", ASCENDING)
        return [incident_from_document(document) async for document in cursor]

    async def update(self, incident_id: str, fields: dict[str, Any]) -> IncidentRecord | None:
        fields = dict(fields)
        fields["updated_at"] = utc_now()
        document = await self.collection.find_one_and_update(
            {"incident_id": incident_id},
            {"$set": fields},
            return_document=ReturnDocument.AFTER,
        )
        return incident_from_document(document) if document else None

    async def save(self, record: IncidentRecord) -> IncidentRecord:
        record.updated_at = utc_now()
        await self.collection.replace_one(
            {"incident_id": record.incident_id},
            incident_to_document(record),
            upsert=True,
        )
        return record

    async def claim_pending_approval(self, incident_id: str) -> IncidentRecord | None:
        # A single conditional `find_one_and_update`: the filter requires
        # `status == "pending_approval"` in the SAME operation that sets it
        # to "approval_resolving", so there is no separate read followed by
        # a write for a second caller to race into the gap of. MongoDB only
        # matches and updates a document that satisfies every filter field,
        # so a caller that loses the race (because a concurrent claim
        # already flipped the status) gets no matching document back, never
        # a stale copy of the pre-claim record.
        document = await self.collection.find_one_and_update(
            {"incident_id": incident_id, "status": "pending_approval"},
            {"$set": {"status": "approval_resolving", "updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
        )
        return incident_from_document(document) if document else None


incident_repository = InMemoryIncidentRepository()
