from fastapi import Request

from app.repositories.incidents import IncidentRepository
from app.repositories.investigation_events import InvestigationEventRepository
from app.services.jobs import InvestigationQueue, NoopInvestigationQueue


class InvestigationQueueUnavailable(RuntimeError):
    """Raised when async ingest would silently discard work via a noop queue."""


def get_incident_repository(request: Request) -> IncidentRepository:
    return request.app.state.incident_repository


def get_investigation_event_repository(request: Request) -> InvestigationEventRepository:
    return request.app.state.investigation_event_repository


def get_investigation_queue(request: Request) -> InvestigationQueue:
    queue = request.app.state.investigation_queue
    if isinstance(queue, NoopInvestigationQueue):
        raise InvestigationQueueUnavailable(
            "Async alert ingest requires a real Redis/ARQ investigation queue "
            "(configure REDIS_URL). NoopInvestigationQueue is only permitted "
            "when tests override get_investigation_queue."
        )
    return queue
