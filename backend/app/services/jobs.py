from dataclasses import dataclass
import inspect
from typing import Protocol


class InvestigationQueue(Protocol):
    async def enqueue_investigation(self, incident_id: str) -> str: ...
    async def close(self) -> None: ...


@dataclass
class QueuedJob:
    job_id: str


class NoopInvestigationQueue:
    async def enqueue_investigation(self, incident_id: str) -> str:
        return f"investigation:{incident_id}"

    async def close(self) -> None:
        return None


class ArqInvestigationQueue:
    def __init__(self, redis_pool):
        self.redis_pool = redis_pool

    async def enqueue_investigation(self, incident_id: str) -> str:
        job_id = f"investigation:{incident_id}"
        await self.redis_pool.enqueue_job("run_investigation_job", incident_id, _job_id=job_id)
        return job_id

    async def close(self) -> None:
        close = getattr(self.redis_pool, "close", None)
        if close is not None:
            result = close()
            if inspect.isawaitable(result):
                await result
        wait_closed = getattr(self.redis_pool, "wait_closed", None)
        if wait_closed is not None:
            await wait_closed()
