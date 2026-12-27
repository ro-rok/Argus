"""Where a submitted investigation runs: a background task in the API process.

There is one API process and one operator, so no broker or separate worker is
needed. A run ends with the process: on shutdown the ones still going are
recorded as failed, never left looking as if they were still running.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Callable, Protocol

if TYPE_CHECKING:
    from app.services.investigation import InvestigationService

logger = logging.getLogger(__name__)

RUN_TIMEOUT_SECONDS = 600


class InvestigationQueue(Protocol):
    async def enqueue_investigation(self, incident_id: str) -> str: ...
    async def close(self) -> None: ...


class InProcessInvestigationQueue:
    def __init__(self, service_factory: Callable[[], InvestigationService], timeout_seconds: float = RUN_TIMEOUT_SECONDS):
        self._service_factory = service_factory
        self._timeout_seconds = timeout_seconds
        self._tasks: dict[str, asyncio.Task] = {}

    async def enqueue_investigation(self, incident_id: str) -> str:
        job_id = f"investigation:{incident_id}"
        if job_id not in self._tasks:
            task = asyncio.create_task(self._run(incident_id), name=job_id)
            self._tasks[job_id] = task
            task.add_done_callback(lambda _done: self._tasks.pop(job_id, None))
        return job_id

    async def _run(self, incident_id: str) -> None:
        service = self._service_factory()
        try:
            await asyncio.wait_for(service.run_investigation(incident_id), self._timeout_seconds)
        except asyncio.CancelledError:
            await self._fail(service, incident_id, "investigation_interrupted")
            raise
        except TimeoutError:
            await self._fail(service, incident_id, "investigation_timed_out")
        except Exception:
            logger.exception("Investigation task failed", extra={"incident_id": incident_id})
            await self._fail(service, incident_id, "investigation_failed")

    async def _fail(self, service: InvestigationService, incident_id: str, reason: str) -> None:
        try:
            record = await service.repository.get_by_id(incident_id)
            if record is not None:
                await service.mark_failed(record, reason, producer="worker")
        except Exception:
            logger.exception("Could not record a failed investigation", extra={"incident_id": incident_id})

    async def close(self) -> None:
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
