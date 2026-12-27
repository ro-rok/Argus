from fastapi import Request

from app.repositories.incidents import IncidentRepository
from app.repositories.investigation_events import InvestigationEventRepository
from app.services.jobs import InvestigationQueue


def get_incident_repository(request: Request) -> IncidentRepository:
    return request.app.state.incident_repository


def get_investigation_event_repository(request: Request) -> InvestigationEventRepository:
    return request.app.state.investigation_event_repository


def get_investigation_queue(request: Request) -> InvestigationQueue:
    return request.app.state.investigation_queue
