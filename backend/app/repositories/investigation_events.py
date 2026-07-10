"""M10.0: durable per-incident investigation-event log. See
`app/domain/events.py` for the `ARGUS_INVESTIGATION_EVENT_V1` envelope
contract this repository persists, and `app/api/routes/events.py` for the
read-only SSE projection built on top of it.

Why this repository is sync-native (not `AsyncMongoClient`, unlike
`repositories/incidents.py`)
---------------------------------------------------------------------------
`IncidentRepository` is only ever called from `async def` contexts (FastAPI
route handlers, `InvestigationService`'s own async methods) -- the ONE
synchronous boundary in the whole system is `graph.invoke()` itself, which
`InvestigationService` runs via `asyncio.to_thread(graph.invoke, ...)`.
That means every LangGraph node function -- and therefore every node/tool/
evidence event this milestone emits at real execution boundaries -- executes
inside a plain OS thread with NO running asyncio event loop. An `async def
append_event()` built on `AsyncMongoClient` cannot be awaited from there
without re-entering the event loop from a foreign thread (`asyncio.run()`
per call, or `run_coroutine_threadsafe` cross-thread coordination) for
every single node/tool event -- expensive and needlessly fragile compared to
just using a synchronous driver for the one thing that already runs
synchronously.

So: `MongoInvestigationEventRepository` uses `pymongo.MongoClient` (sync)
as its ONE underlying driver for both reads and writes. `append_event_sync()`
is the primitive, callable directly from the graph-execution thread with no
asyncio involved at all. The `async def` methods required by the
`InvestigationEventRepository` Protocol (for call sites that ARE already
async -- the SSE endpoint's reads, and `InvestigationService`'s own
`investigation.*`/`approval.*` emission, which runs in the event loop, not
inside the `asyncio.to_thread` graph call) are thin `asyncio.to_thread()`
wrappers around the same sync core. One implementation, two entry points,
no duplicated logic, no cross-loop coordination.

Atomic sequence allocation (Law 4)
------------------------------------
A dedicated `investigation_event_sequences` collection holds one document
per incident (`_id=incident_id`, `seq=<int>`). Allocation is a single atomic
`find_one_and_update({_id: incident_id}, {$inc: {seq: 1}}, upsert=True)` --
this is the only place a sequence number is ever produced; there is no
`read-latest -> increment -> write` race window. Allocation and event
insertion are still two separate durable operations, though: if the process
crashes after the counter increment commits but before the event document
insert commits, that sequence number is permanently unused -- a real,
accepted gap (see `app/domain/events.py`'s module docstring). This
repository does NOT wrap allocation+insert in a MongoDB multi-document
transaction; `append_event`/`append_event_sync` must never be described as
atomic across those two steps, only as gap-tolerant and duplicate-safe.

In-memory parity
-------------------
`InMemoryInvestigationEventRepository` reproduces the same invariants
(strictly increasing unique-per-incident sequence, insertion order) using a
plain `threading.Lock` (not `asyncio.Lock` -- this repository, like the Mongo
one, must be safely callable from a raw OS thread with no running event
loop) guarding a per-incident list and counter.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any, Protocol

from pymongo import ASCENDING, MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.domain.events import EVENT_TYPES, EventProducer, InvestigationEvent, InvestigationEventType, build_event_id, utc_now


class InvestigationEventRepository(Protocol):
    def append_event_sync(
        self,
        *,
        incident_id: str,
        event_type: InvestigationEventType,
        producer: EventProducer,
        node_name: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> InvestigationEvent: ...

    async def append_event(
        self,
        *,
        incident_id: str,
        event_type: InvestigationEventType,
        producer: EventProducer,
        node_name: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> InvestigationEvent: ...

    async def list_events(self, incident_id: str, *, after_sequence: int | None = None, limit: int | None = None) -> list[InvestigationEvent]: ...

    async def get_latest_sequence(self, incident_id: str) -> int | None: ...


class InMemoryInvestigationEventRepository:
    def __init__(self):
        self._lock = threading.Lock()
        self._events: dict[str, list[InvestigationEvent]] = {}
        self._sequences: dict[str, int] = {}

    def append_event_sync(
        self,
        *,
        incident_id: str,
        event_type: InvestigationEventType,
        producer: EventProducer,
        node_name: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> InvestigationEvent:
        with self._lock:
            sequence = self._sequences.get(incident_id, 0) + 1
            self._sequences[incident_id] = sequence
            event = InvestigationEvent(
                event_id=build_event_id(incident_id, sequence),
                incident_id=incident_id,
                sequence=sequence,
                event_type=event_type,
                occurred_at=utc_now(),
                producer=producer,
                node_name=node_name,
                payload=payload or {},
            )
            self._events.setdefault(incident_id, []).append(event)
            return event

    async def append_event(
        self,
        *,
        incident_id: str,
        event_type: InvestigationEventType,
        producer: EventProducer,
        node_name: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> InvestigationEvent:
        return await asyncio.to_thread(
            self.append_event_sync,
            incident_id=incident_id,
            event_type=event_type,
            producer=producer,
            node_name=node_name,
            payload=payload,
        )

    async def list_events(self, incident_id: str, *, after_sequence: int | None = None, limit: int | None = None) -> list[InvestigationEvent]:
        with self._lock:
            events = list(self._events.get(incident_id, []))
        if after_sequence is not None:
            events = [event for event in events if event.sequence > after_sequence]
        if limit is not None:
            events = events[:limit]
        return events

    async def get_latest_sequence(self, incident_id: str) -> int | None:
        with self._lock:
            return self._sequences.get(incident_id)


def _event_to_document(event: InvestigationEvent) -> dict[str, Any]:
    document = event.model_dump(mode="json")
    document["_id"] = event.event_id
    return document


def _event_from_document(document: dict[str, Any]) -> InvestigationEvent:
    data = dict(document)
    data.pop("_id", None)
    return InvestigationEvent.model_validate(data)


class MongoInvestigationEventRepository:
    """Sync-native (see module docstring) -- `database` must be a
    `pymongo.database.Database` obtained from a synchronous `MongoClient`,
    never an `AsyncMongoClient` database."""

    def __init__(self, database):
        self.events_collection = database["investigation_events"]
        self.sequences_collection = database["investigation_event_sequences"]

    def ensure_indexes_sync(self):
        self.events_collection.create_index([("incident_id", ASCENDING), ("sequence", ASCENDING)], unique=True)
        self.events_collection.create_index([("event_id", ASCENDING)], unique=True)

    async def ensure_indexes(self):
        await asyncio.to_thread(self.ensure_indexes_sync)

    def append_event_sync(
        self,
        *,
        incident_id: str,
        event_type: InvestigationEventType,
        producer: EventProducer,
        node_name: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> InvestigationEvent:
        if event_type not in EVENT_TYPES:
            raise ValueError(f"Unsupported investigation event_type: {event_type!r}")

        # Atomic allocation: the ONLY place a sequence number is produced.
        # See this module's docstring for the honest crash-window disclosure
        # between this increment committing and the insert_one() below
        # committing -- that window is the accepted source of sequence gaps.
        sequence_document = self.sequences_collection.find_one_and_update(
            {"_id": incident_id},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        sequence = sequence_document["seq"]

        event = InvestigationEvent(
            event_id=build_event_id(incident_id, sequence),
            incident_id=incident_id,
            sequence=sequence,
            event_type=event_type,
            occurred_at=utc_now(),
            producer=producer,
            node_name=node_name,
            payload=payload or {},
        )
        try:
            self.events_collection.insert_one(_event_to_document(event))
        except DuplicateKeyError:
            # The compound (incident_id, sequence) unique index makes this
            # practically unreachable given atomic allocation above, but a
            # duplicate write must never be silently swallowed.
            raise
        return event

    async def append_event(
        self,
        *,
        incident_id: str,
        event_type: InvestigationEventType,
        producer: EventProducer,
        node_name: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> InvestigationEvent:
        return await asyncio.to_thread(
            self.append_event_sync,
            incident_id=incident_id,
            event_type=event_type,
            producer=producer,
            node_name=node_name,
            payload=payload,
        )

    def list_events_sync(self, incident_id: str, *, after_sequence: int | None = None, limit: int | None = None) -> list[InvestigationEvent]:
        query: dict[str, Any] = {"incident_id": incident_id}
        if after_sequence is not None:
            query["sequence"] = {"$gt": after_sequence}
        cursor = self.events_collection.find(query).sort("sequence", ASCENDING)
        if limit is not None:
            cursor = cursor.limit(limit)
        return [_event_from_document(document) for document in cursor]

    async def list_events(self, incident_id: str, *, after_sequence: int | None = None, limit: int | None = None) -> list[InvestigationEvent]:
        return await asyncio.to_thread(self.list_events_sync, incident_id, after_sequence=after_sequence, limit=limit)

    def get_latest_sequence_sync(self, incident_id: str) -> int | None:
        document = self.sequences_collection.find_one({"_id": incident_id})
        return document["seq"] if document else None

    async def get_latest_sequence(self, incident_id: str) -> int | None:
        return await asyncio.to_thread(self.get_latest_sequence_sync, incident_id)


def build_mongo_investigation_event_repository(mongodb_uri: str, database_name: str) -> MongoInvestigationEventRepository:
    """Constructs its own synchronous `MongoClient` (deliberately separate
    from the `AsyncMongoClient` `app.state.mongo_client`/worker `ctx[
    "mongo_client"]` used by `IncidentRepository` -- see this module's
    docstring for why this repository needs a sync driver)."""
    client = MongoClient(mongodb_uri)
    return MongoInvestigationEventRepository(client[database_name])
