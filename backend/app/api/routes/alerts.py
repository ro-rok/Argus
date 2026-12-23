import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, StringConstraints

from app.api.access import limit_submissions, require_operator
from app.api.dependencies import get_incident_repository, get_investigation_event_repository, get_investigation_queue
from app.repositories.incidents import DuplicateIncidentError, IncidentRepository
from app.repositories.investigation_events import InvestigationEventRepository
from app.services.investigation import InvestigationService
from app.services.jobs import InvestigationQueue

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=[Depends(require_operator)])


class AlertIngestRequest(BaseModel):
    # Bounded: every field ends up in a model prompt. No ':' in an id, because
    # evidence identifiers are namespaced by it.
    alert_text: str = Field(max_length=2000)
    service: str = Field(max_length=100)
    symptoms: list[Annotated[str, StringConstraints(max_length=300)]] = Field(default_factory=list, max_length=20)
    incident_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._-]{1,80}$")


@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest_alert(
    request: AlertIngestRequest,
    repository: IncidentRepository = Depends(get_incident_repository),
    investigation_queue: InvestigationQueue = Depends(get_investigation_queue),
    event_repository: InvestigationEventRepository = Depends(get_investigation_event_repository),
):
    await limit_submissions(repository)
    service = InvestigationService(repository, event_repository)
    try:
        record = await service.create_queued_investigation(
            alert_text=request.alert_text,
            service=request.service,
            symptoms=request.symptoms,
            incident_id=request.incident_id,
        )
    except DuplicateIncidentError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    try:
        await investigation_queue.enqueue_investigation(record.incident_id)
    except Exception as exc:
        logger.exception("Investigation enqueue failed", extra={"incident_id": record.incident_id})
        await service.mark_failed(record, "investigation_enqueue_failed", producer="api")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to enqueue investigation",
        ) from exc

    return {"incident_id": record.incident_id, "status": record.status}
