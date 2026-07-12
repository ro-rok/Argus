import asyncio
import time

import pytest

from app.repositories.incidents import IncidentRecord, InMemoryIncidentRepository, MongoIncidentRepository, incident_to_document
from app.repositories.investigation_events import InMemoryInvestigationEventRepository
from app.services.investigation import InvestigationService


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


def test_alert_ingest_persists_queued_incident_enqueues_once_and_returns_202_without_graph(client, investigation_queue, monkeypatch):
    def graph_should_not_run(*args, **kwargs):
        raise AssertionError("graph must not run in POST /alerts/ingest")

    monkeypatch.setattr("app.services.investigation.graph.invoke", graph_should_not_run)

    response = client.post("/alerts/ingest", json=_alert_payload())

    assert response.status_code == 202
    assert response.json() == {"incident_id": "INC-API-1", "status": "queued"}
    assert investigation_queue.enqueued == ["INC-API-1"]

    fetched = client.get("/incidents/INC-API-1").json()
    assert fetched["incident_id"] == "INC-API-1"
    assert fetched["status"] == "queued"


def test_list_and_get_incidents(client):
    client.post("/alerts/ingest", json=_alert_payload("INC-LIST"))

    listed = client.get("/incidents").json()
    assert [incident["incident_id"] for incident in listed] == ["INC-LIST"]

    fetched = client.get("/incidents/INC-LIST").json()
    assert fetched["incident_id"] == "INC-LIST"


def test_unknown_incident_returns_404(client):
    assert client.get("/incidents/DOES-NOT-EXIST").status_code == 404
    assert client.post("/incidents/DOES-NOT-EXIST/approve", json={"decision": "approved"}).status_code == 404


def test_worker_transitions_queued_to_investigating_and_persists_pending_approval(monkeypatch):
    calls = []

    class Interrupt:
        value = {"proposed_action": {"type": "rollback_deploy"}}

    def fake_invoke(state, config):
        calls.append(config["configurable"]["thread_id"])
        return {
            "__interrupt__": [Interrupt()],
            "severity": "P2",
            "hypothesis": "deploy regression",
            "confidence": 0.86,
            "supported_claims": ["deploy evidence supports rollback"],
            "proposed_action": {"type": "rollback_deploy"},
            "evidence": [{"tool": "search_logs", "status": "ok"}],
            "evidence_rounds": 1,
        }

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-WORKER-PENDING"))
        statuses = []
        original_update = repository.update

        async def tracking_update(incident_id, fields):
            statuses.append(fields["status"])
            return await original_update(incident_id, fields)

        repository.update = tracking_update
        monkeypatch.setattr("app.services.investigation.graph.invoke", fake_invoke)
        result = await InvestigationService(repository).run_investigation(record.incident_id)
        return result, statuses

    result, statuses = asyncio.run(run())

    assert statuses == ["investigating"]
    assert result.status == "pending_approval"
    assert result.thread_id == "incident-INC-WORKER-PENDING"
    assert calls == [result.thread_id]


def test_worker_persists_completed_graph_result(monkeypatch):
    def fake_invoke(state, config):
        return {
            "severity": "P3",
            "hypothesis": "vendor outage",
            "confidence": 0.78,
            "execution_result": {"status": "reported_only"},
            "resolution_status": "unresolved",
            "trust_level": "untrusted",
        }

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-WORKER-COMPLETE"))
        monkeypatch.setattr("app.services.investigation.graph.invoke", fake_invoke)
        return await InvestigationService(repository).run_investigation(record.incident_id)

    result = asyncio.run(run())

    assert result.status == "completed"
    assert result.hypothesis == "vendor outage"
    assert result.execution_result == {"status": "reported_only"}


def test_worker_failure_persists_failed_status(monkeypatch):
    def fake_invoke(state, config):
        raise RuntimeError("secret traceback detail should only be logged")

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-WORKER-FAIL"))
        monkeypatch.setattr("app.services.investigation.graph.invoke", fake_invoke)
        return await InvestigationService(repository).run_investigation(record.incident_id)

    result = asyncio.run(run())

    assert result.status == "failed"
    assert result.execution_result == {"status": "failed", "reason": "investigation_failed"}


def test_approval_resumes_same_thread_id(monkeypatch):
    seen = []

    def fake_invoke(command, config):
        seen.append((command, config["configurable"]["thread_id"]))
        return {
            "approval_decision": "approved",
            "execution_result": {"status": "executed_pending_verification"},
            "resolution_status": "verified_resolution",
            "trust_level": "high",
        }

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-APPROVE"))
        record.status = "pending_approval"
        await repository.save(record)
        monkeypatch.setattr("app.services.investigation.graph.invoke", fake_invoke)
        return record.thread_id, await InvestigationService(repository).approve(record.incident_id, decision="approved", reason="ok")

    thread_id, approved = asyncio.run(run())

    assert approved.thread_id == thread_id
    assert seen[0][1] == thread_id
    assert approved.status == "completed"
    assert approved.approval_decision == "approved"


def test_repeated_approve_after_resolution_is_a_safe_no_op(monkeypatch):
    invoke_count = 0

    def fake_invoke(command, config):
        nonlocal invoke_count
        invoke_count += 1
        return {
            "approval_decision": "approved",
            "execution_result": {"status": "executed_pending_verification"},
            "resolution_status": "verified_resolution",
            "trust_level": "high",
        }

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-APPROVE-TWICE"))
        record.status = "pending_approval"
        await repository.save(record)
        monkeypatch.setattr("app.services.investigation.graph.invoke", fake_invoke)
        service = InvestigationService(repository)
        first = await service.approve(record.incident_id, decision="approved", reason="ok")
        second = await service.approve(record.incident_id, decision="approved", reason="ok again")
        return first, second

    first, second = asyncio.run(run())

    assert invoke_count == 1
    assert first.status == "completed"
    assert second.status == "completed"
    assert second.approval_decision == "approved"


def test_approve_when_not_pending_approval_never_invokes_the_graph(monkeypatch):
    def graph_should_not_run(*args, **kwargs):
        raise AssertionError("a repeated or out-of-window approve() call must never re-invoke the graph")

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-APPROVE-NOT-PENDING"))
        # Still "queued": this incident never reached the approval gate.
        monkeypatch.setattr("app.services.investigation.graph.invoke", graph_should_not_run)
        return await InvestigationService(repository).approve(record.incident_id, decision="approved", reason="")

    result = asyncio.run(run())

    assert result.status == "queued"


def test_mongo_repository_crud_with_fake_mongo_boundary():
    class FakeCursor:
        def __init__(self, documents):
            self.documents = documents

        def sort(self, *args):
            return self

        def __aiter__(self):
            self._iter = iter(self.documents)
            return self

        async def __anext__(self):
            try:
                return next(self._iter)
            except StopIteration:
                raise StopAsyncIteration

    class FakeCollection:
        def __init__(self):
            self.documents = {}
            self.indexes = []

        async def create_index(self, spec, unique=False):
            self.indexes.append((spec, unique))

        async def insert_one(self, document):
            self.documents[document["incident_id"]] = dict(document)

        async def find_one(self, query):
            return self.documents.get(query["incident_id"])

        def find(self, query):
            return FakeCursor(list(self.documents.values()))

        async def find_one_and_update(self, query, update, return_document):
            document = self.documents.get(query["incident_id"])
            if document:
                document.update(update["$set"])
            return document

        async def replace_one(self, query, document, upsert=False):
            self.documents[query["incident_id"]] = dict(document)

    class FakeDatabase:
        def __init__(self):
            self.collection = FakeCollection()

        def __getitem__(self, name):
            assert name == "incidents"
            return self.collection

    async def run():
        database = FakeDatabase()
        repository = MongoIncidentRepository(database)
        await repository.ensure_indexes()
        created = await repository.create(alert_text="alert", service="checkout-service", symptoms=["symptom"], incident_id="INC-MONGO")
        fetched = await repository.get_by_id("INC-MONGO")
        updated = await repository.update("INC-MONGO", {"status": "investigating", "hypothesis": "h"})
        listed = await repository.list()
        return database.collection.indexes, created, fetched, updated, listed

    indexes, created, fetched, updated, listed = asyncio.run(run())

    assert created.incident_id == "INC-MONGO"
    assert fetched.thread_id == "incident-INC-MONGO"
    assert updated.status == "investigating"
    assert updated.hypothesis == "h"
    assert [record.incident_id for record in listed] == ["INC-MONGO"]
    assert ([("incident_id", 1)], True) in indexes


# ===========================================================================
# Approval concurrency (M10.8 correction pass)
# ===========================================================================


def test_concurrent_approval_requests_exactly_one_wins_the_claim_and_resumes_once(monkeypatch):
    invoke_calls: list[str] = []

    def fake_invoke(command, config):
        # Widens the real race window: both requests' atomic claim attempts
        # must already be resolved before either reaches this point, so any
        # accidental second invocation would show up as a second entry here,
        # not be hidden by both calls finishing before the other starts.
        time.sleep(0.05)
        invoke_calls.append(command.resume["decision"])
        return {
            "approval_decision": command.resume["decision"],
            "execution_result": {"status": "executed_pending_verification"},
            "resolution_status": "verified_resolution",
            "trust_level": "high",
        }

    async def run():
        repository = InMemoryIncidentRepository()
        event_repository = InMemoryInvestigationEventRepository()
        record = await repository.create(**_alert_payload("INC-RACE-1"))
        record.status = "pending_approval"
        await repository.save(record)
        monkeypatch.setattr("app.services.investigation.graph.invoke", fake_invoke)
        service = InvestigationService(repository, event_repository)

        results = await asyncio.gather(
            service.approve(record.incident_id, decision="approved", reason="request-a"),
            service.approve(record.incident_id, decision="rejected", reason="request-b"),
        )
        events = await event_repository.list_events(record.incident_id)
        final = await repository.get_by_id(record.incident_id)
        return results, events, final

    results, events, final = asyncio.run(run())

    # Exactly one graph resume happened, no matter which request won.
    assert len(invoke_calls) == 1
    winner_decision = invoke_calls[0]

    # Exactly one approval.resolved event, matching the winner's decision.
    resolved_events = [e for e in events if e.event_type == "approval.resolved"]
    assert len(resolved_events) == 1
    assert resolved_events[0].payload["decision"] == winner_decision

    # Terminal state is not corrupted: it reflects the single winner, and
    # both callers (the winner and the loser) observe the same, honest
    # durable outcome, never a mix of the two competing decisions.
    assert final.status == "completed"
    assert final.approval_decision == winner_decision
    assert all(result is not None for result in results)
    assert all(result.status == "completed" for result in results)
    assert all(result.approval_decision == winner_decision for result in results)


def test_concurrent_approval_against_an_already_completed_incident_is_a_safe_no_op(monkeypatch):
    def graph_should_not_run(*args, **kwargs):
        raise AssertionError("an already-completed incident must never resume the graph again")

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-RACE-2"))
        record.status = "completed"
        record.approval_decision = "approved"
        await repository.save(record)
        monkeypatch.setattr("app.services.investigation.graph.invoke", graph_should_not_run)
        service = InvestigationService(repository)

        results = await asyncio.gather(
            service.approve(record.incident_id, decision="approved", reason="stale-a"),
            service.approve(record.incident_id, decision="rejected", reason="stale-b"),
        )
        return results

    results = asyncio.run(run())

    assert all(result.status == "completed" for result in results)
    # A stale concurrent retry can never flip an already-completed incident
    # to a different decision.
    assert all(result.approval_decision == "approved" for result in results)


def test_stale_approve_after_completion_cannot_turn_completed_into_failed(monkeypatch):
    invoke_count = 0

    def fake_invoke(command, config):
        nonlocal invoke_count
        invoke_count += 1
        if invoke_count > 1:
            raise AssertionError("a stale retry after resolution must never re-invoke the graph")
        return {
            "approval_decision": "approved",
            "execution_result": {"status": "executed_pending_verification"},
            "resolution_status": "verified_resolution",
            "trust_level": "high",
        }

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-RACE-3"))
        record.status = "pending_approval"
        await repository.save(record)
        monkeypatch.setattr("app.services.investigation.graph.invoke", fake_invoke)
        service = InvestigationService(repository)
        first = await service.approve(record.incident_id, decision="approved", reason="ok")
        second = await service.approve(record.incident_id, decision="rejected", reason="stale retry")
        return first, second

    first, second = asyncio.run(run())

    assert invoke_count == 1
    assert first.status == "completed"
    assert second.status == "completed"
    assert second.approval_decision == "approved"


def test_approval_resume_failure_after_a_successful_claim_marks_failed_not_stuck(monkeypatch):
    def fake_invoke(command, config):
        raise RuntimeError("simulated resume failure, must never surface to the caller")

    async def run():
        repository = InMemoryIncidentRepository()
        record = await repository.create(**_alert_payload("INC-RACE-4"))
        record.status = "pending_approval"
        await repository.save(record)
        monkeypatch.setattr("app.services.investigation.graph.invoke", fake_invoke)
        return record.incident_id, await InvestigationService(repository).approve(record.incident_id, decision="approved", reason="")

    incident_id, result = asyncio.run(run())

    # The claim succeeded (status left "pending_approval" would mean the
    # claim was never attempted); the failed resume must land on the
    # existing honest failure path, not leave the incident stuck in an
    # internal "approval_resolving" state with no explanation.
    assert result.status == "failed"
    assert result.execution_result == {"status": "failed", "reason": "approval_resume_failed"}
    assert incident_id == result.incident_id


def test_mongo_claim_pending_approval_is_a_single_conditional_atomic_operation():
    class FakeCollection:
        def __init__(self):
            self.documents: dict[str, dict] = {}
            self.find_one_and_update_calls = 0

        async def insert_one(self, document):
            self.documents[document["incident_id"]] = dict(document)

        async def find_one(self, query):
            return self.documents.get(query["incident_id"])

        async def find_one_and_update(self, query, update, return_document):
            self.find_one_and_update_calls += 1
            document = self.documents.get(query["incident_id"])
            if document is None:
                return None
            # Real MongoDB only matches (and updates) a document that
            # satisfies EVERY field in the filter, not just incident_id;
            # this fake enforces that so the test actually proves the claim
            # is a single conditional atomic operation, not a read-then-
            # write race disguised as one.
            for key, value in query.items():
                if document.get(key) != value:
                    return None
            document.update(update["$set"])
            return dict(document)

    class FakeDatabase:
        def __init__(self):
            self.collection = FakeCollection()

        def __getitem__(self, name):
            assert name == "incidents"
            return self.collection

    async def run():
        database = FakeDatabase()
        repository = MongoIncidentRepository(database)
        seed = IncidentRecord(
            incident_id="INC-MONGO-CLAIM",
            alert_text="alert",
            service="checkout-service",
            symptoms=["symptom"],
            thread_id="incident-INC-MONGO-CLAIM",
            status="pending_approval",
        )
        await database.collection.insert_one(incident_to_document(seed))

        first = await repository.claim_pending_approval("INC-MONGO-CLAIM")
        second = await repository.claim_pending_approval("INC-MONGO-CLAIM")
        return first, second, database.collection.find_one_and_update_calls

    first, second, call_count = asyncio.run(run())

    assert first is not None
    assert first.status == "approval_resolving"
    # The second, losing caller gets an honest None, not a stale copy of
    # the pre-claim record, because the conditional update's filter no
    # longer matches once the first caller has already won.
    assert second is None
    assert call_count == 2
