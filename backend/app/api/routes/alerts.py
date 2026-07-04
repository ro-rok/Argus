from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_incident_repository, get_investigation_queue
from app.repositories.incidents import IncidentRepository
from app.services.investigation import InvestigationService
from app.services.jobs import InvestigationQueue

router = APIRouter(prefix="/alerts", tags=["alerts"])


class AlertIngestRequest(BaseModel):
    alert_text: str
    service: str
    symptoms: list[str] = Field(default_factory=list)
    incident_id: str | None = None


@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest_alert(
    request: AlertIngestRequest,
    repository: IncidentRepository = Depends(get_incident_repository),
    investigation_queue: InvestigationQueue = Depends(get_investigation_queue),
):
    service = InvestigationService(repository)
    record = await service.create_queued_investigation(
        alert_text=request.alert_text,
        service=request.service,
        symptoms=request.symptoms,
        incident_id=request.incident_id,
    )
    await investigation_queue.enqueue_investigation(record.incident_id)
    return {"incident_id": record.incident_id, "status": record.status}
