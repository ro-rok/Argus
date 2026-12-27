"""Runs are background tasks in the API process, and never end silently."""

from __future__ import annotations

import asyncio

from app.repositories.incidents import InMemoryIncidentRepository
from app.repositories.investigation_events import InMemoryInvestigationEventRepository
from app.services.investigation import InvestigationService
from app.services.jobs import InProcessInvestigationQueue


class SlowService(InvestigationService):
    async def run_investigation(self, incident_id: str):
        await self.repository.update(incident_id, {"status": "investigating"})
        await asyncio.sleep(30)


async def _start(timeout_seconds: float):
    repository = InMemoryIncidentRepository()
    events = InMemoryInvestigationEventRepository()
    await repository.create(alert_text="x", service="checkout-service", symptoms=[], incident_id="INC-SLOW")
    queue = InProcessInvestigationQueue(lambda: SlowService(repository, events), timeout_seconds)
    await queue.enqueue_investigation("INC-SLOW")
    await asyncio.sleep(0.02)
    return repository, queue


def test_shutdown_records_a_running_investigation_as_failed():
    async def scenario():
        repository, queue = await _start(timeout_seconds=30)
        await queue.close()
        return await repository.get_by_id("INC-SLOW")

    record = asyncio.run(scenario())
    assert record.status == "failed"
    assert record.execution_result["reason"] == "investigation_interrupted"


def test_a_run_past_its_time_limit_is_recorded_as_failed():
    async def scenario():
        repository, queue = await _start(timeout_seconds=0.05)
        await asyncio.sleep(0.2)
        record = await repository.get_by_id("INC-SLOW")
        await queue.close()
        return record

    record = asyncio.run(scenario())
    assert record.status == "failed"
    assert record.execution_result["reason"] == "investigation_timed_out"
