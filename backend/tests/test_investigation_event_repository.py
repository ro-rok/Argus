import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.repositories.investigation_events import InMemoryInvestigationEventRepository, MongoInvestigationEventRepository


# ---------------------------------------------------------------------------
# In-memory repository
# ---------------------------------------------------------------------------


def test_in_memory_append_allocates_unique_increasing_sequence():
    repo = InMemoryInvestigationEventRepository()
    first = repo.append_event_sync(incident_id="INC-1", event_type="investigation.started", producer="worker")
    second = repo.append_event_sync(incident_id="INC-1", event_type="node.started", producer="graph", node_name="triage")
    assert first.sequence == 1
    assert second.sequence == 2
    assert first.event_id == "incident:INC-1:event:1"
    assert second.event_id == "incident:INC-1:event:2"


def test_in_memory_sequence_is_per_incident():
    repo = InMemoryInvestigationEventRepository()
    a1 = repo.append_event_sync(incident_id="INC-A", event_type="investigation.started", producer="worker")
    b1 = repo.append_event_sync(incident_id="INC-B", event_type="investigation.started", producer="worker")
    a2 = repo.append_event_sync(incident_id="INC-A", event_type="investigation.completed", producer="worker")
    assert (a1.sequence, a2.sequence) == (1, 2)
    assert b1.sequence == 1


def test_in_memory_concurrent_append_never_duplicates_sequence():
    repo = InMemoryInvestigationEventRepository()
    n_threads = 32

    def _append(_):
        return repo.append_event_sync(incident_id="INC-CONCURRENT", event_type="node.started", producer="graph", node_name="triage")

    with ThreadPoolExecutor(max_workers=n_threads) as pool:
        results = list(pool.map(_append, range(n_threads)))

    sequences = sorted(event.sequence for event in results)
    assert sequences == list(range(1, n_threads + 1)), "concurrent append must never allocate a duplicate/skipped sequence"
    event_ids = {event.event_id for event in results}
    assert len(event_ids) == n_threads


def test_in_memory_list_events_sorted_ascending_and_after_sequence_filter():
    repo = InMemoryInvestigationEventRepository()
    for event_type in ("investigation.started", "node.started", "node.completed", "investigation.completed"):
        repo.append_event_sync(incident_id="INC-1", event_type=event_type, producer="worker")

    async def run():
        all_events = await repo.list_events("INC-1")
        after_2 = await repo.list_events("INC-1", after_sequence=2)
        limited = await repo.list_events("INC-1", limit=2)
        return all_events, after_2, limited

    all_events, after_2, limited = asyncio.run(run())
    assert [e.sequence for e in all_events] == [1, 2, 3, 4]
    assert [e.sequence for e in after_2] == [3, 4]
    assert [e.sequence for e in limited] == [1, 2]


def test_in_memory_unknown_incident_returns_empty_list_and_no_latest_sequence():
    repo = InMemoryInvestigationEventRepository()

    async def run():
        events = await repo.list_events("DOES-NOT-EXIST")
        latest = await repo.get_latest_sequence("DOES-NOT-EXIST")
        return events, latest

    events, latest = asyncio.run(run())
    assert events == []
    assert latest is None


def test_in_memory_async_append_matches_sync_append_semantics():
    repo = InMemoryInvestigationEventRepository()

    async def run():
        return await repo.append_event(incident_id="INC-ASYNC", event_type="investigation.started", producer="worker", payload={"service": "x"})

    event = asyncio.run(run())
    assert event.sequence == 1
    assert event.payload == {"service": "x"}


def test_in_memory_gap_is_representable_and_tolerated():
    # A gap is produced whenever a sequence is allocated but no event is ever
    # inserted for it (e.g. a producer crash between allocation and insert --
    # see app/repositories/investigation_events.py's module docstring). The
    # in-memory repository allocates+inserts as one atomic step, so a gap is
    # simulated directly here by manipulating the counter, purely to prove
    # list_events()/consumers never choke on non-contiguous sequences.
    repo = InMemoryInvestigationEventRepository()
    repo.append_event_sync(incident_id="INC-GAP", event_type="investigation.started", producer="worker")
    with repo._lock:
        repo._sequences["INC-GAP"] = 2  # simulate sequence 2 allocated, never inserted
    repo.append_event_sync(incident_id="INC-GAP", event_type="investigation.completed", producer="worker")

    async def run():
        return await repo.list_events("INC-GAP")

    events = asyncio.run(run())
    assert [e.sequence for e in events] == [1, 3]


# ---------------------------------------------------------------------------
# Mongo repository against a fake sync pymongo boundary (mirrors
# test_api_incidents.py::test_mongo_repository_crud_with_fake_mongo_boundary,
# but synchronous -- see investigation_events.py's module docstring for why
# this repository is sync-native).
# ---------------------------------------------------------------------------


class FakeSyncCursor:
    def __init__(self, documents):
        self._documents = documents

    def sort(self, key, direction):
        self._documents = sorted(self._documents, key=lambda d: d[key])
        return self

    def limit(self, n):
        self._documents = self._documents[:n]
        return self

    def __iter__(self):
        return iter(self._documents)


class FakeSyncCollection:
    def __init__(self):
        self.documents: dict[str, dict] = {}
        self.indexes = []
        self._lock = threading.Lock()

    def create_index(self, spec, unique=False):
        self.indexes.append((spec, unique))

    def insert_one(self, document):
        with self._lock:
            key = document["_id"]
            if key in self.documents:
                raise DuplicateKeyError(f"duplicate _id {key!r}")
            self.documents[key] = dict(document)

    def find_one_and_update(self, query, update, upsert=False, return_document=None):
        with self._lock:
            key = query["_id"]
            doc = self.documents.get(key)
            if doc is None:
                if not upsert:
                    return None
                doc = {"_id": key, "seq": 0}
            for field, delta in update.get("$inc", {}).items():
                doc[field] = doc.get(field, 0) + delta
            self.documents[key] = doc
            return dict(doc)

    def find_one(self, query):
        return self.documents.get(query.get("_id"))

    def find(self, query):
        incident_id = query.get("incident_id")
        docs = [dict(d) for d in self.documents.values() if d.get("incident_id") == incident_id]
        sequence_filter = query.get("sequence")
        if isinstance(sequence_filter, dict) and "$gt" in sequence_filter:
            threshold = sequence_filter["$gt"]
            docs = [d for d in docs if d["sequence"] > threshold]
        return FakeSyncCursor(docs)


class FakeSyncDatabase:
    def __init__(self):
        self._collections: dict[str, FakeSyncCollection] = {}

    def __getitem__(self, name):
        return self._collections.setdefault(name, FakeSyncCollection())


def test_mongo_repository_append_allocates_atomically_via_counter_collection():
    repo = MongoInvestigationEventRepository(FakeSyncDatabase())
    repo.ensure_indexes_sync()
    first = repo.append_event_sync(incident_id="INC-1", event_type="investigation.started", producer="worker")
    second = repo.append_event_sync(incident_id="INC-1", event_type="node.started", producer="graph", node_name="triage")
    assert (first.sequence, second.sequence) == (1, 2)
    assert repo.sequences_collection.documents["INC-1"]["seq"] == 2
    assert set(repo.events_collection.documents.keys()) == {"incident:INC-1:event:1", "incident:INC-1:event:2"}


def test_mongo_repository_concurrent_append_never_duplicates_sequence():
    repo = MongoInvestigationEventRepository(FakeSyncDatabase())
    n_threads = 24

    def _append(_):
        return repo.append_event_sync(incident_id="INC-CONCURRENT", event_type="node.started", producer="graph", node_name="triage")

    with ThreadPoolExecutor(max_workers=n_threads) as pool:
        results = list(pool.map(_append, range(n_threads)))

    sequences = sorted(event.sequence for event in results)
    assert sequences == list(range(1, n_threads + 1))


def test_mongo_repository_list_events_sorted_ascending_and_after_sequence_filter():
    repo = MongoInvestigationEventRepository(FakeSyncDatabase())
    for event_type in ("investigation.started", "node.started", "node.completed", "investigation.completed"):
        repo.append_event_sync(incident_id="INC-1", event_type=event_type, producer="worker")

    all_events = repo.list_events_sync("INC-1")
    after_2 = repo.list_events_sync("INC-1", after_sequence=2)
    limited = repo.list_events_sync("INC-1", limit=2)

    assert [e.sequence for e in all_events] == [1, 2, 3, 4]
    assert [e.sequence for e in after_2] == [3, 4]
    assert [e.sequence for e in limited] == [1, 2]


def test_mongo_repository_gap_is_representable_and_tolerated():
    repo = MongoInvestigationEventRepository(FakeSyncDatabase())
    repo.append_event_sync(incident_id="INC-GAP", event_type="investigation.started", producer="worker")
    # Simulate a crash between allocation and insert: allocate sequence 2 on
    # the counter collection directly, but never insert an event document
    # for it.
    repo.sequences_collection.find_one_and_update({"_id": "INC-GAP"}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    repo.append_event_sync(incident_id="INC-GAP", event_type="investigation.completed", producer="worker")

    events = repo.list_events_sync("INC-GAP")
    assert [e.sequence for e in events] == [1, 3]


def test_mongo_repository_async_methods_delegate_to_sync_core():
    repo = MongoInvestigationEventRepository(FakeSyncDatabase())

    async def run():
        await repo.append_event(incident_id="INC-ASYNC", event_type="investigation.started", producer="worker")
        events = await repo.list_events("INC-ASYNC")
        latest = await repo.get_latest_sequence("INC-ASYNC")
        return events, latest

    events, latest = asyncio.run(run())
    assert [e.sequence for e in events] == [1]
    assert latest == 1


def test_mongo_repository_rejects_unsupported_event_type():
    repo = MongoInvestigationEventRepository(FakeSyncDatabase())
    with pytest.raises(ValueError):
        repo.append_event_sync(incident_id="INC-1", event_type="investigation.vibes_shifted", producer="worker")


def test_mongo_repository_indexes_declared_unique():
    repo = MongoInvestigationEventRepository(FakeSyncDatabase())
    repo.ensure_indexes_sync()
    assert ([("incident_id", 1), ("sequence", 1)], True) in repo.events_collection.indexes
    assert ([("event_id", 1)], True) in repo.events_collection.indexes
