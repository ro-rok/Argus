from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.repositories.incidents import incident_repository
from app.services.investigation import InvestigationService, incident_to_dict

router = APIRouter(prefix="/alerts", tags=["alerts"])


class AlertIngestRequest(BaseModel):
    alert_text: str
    service: str
    symptoms: list[str] = Field(default_factory=list)
    incident_id: str | None = None


@router.post("/ingest")
def ingest_alert(request: AlertIngestRequest):
    service = InvestigationService(incident_repository)
    record = service.ingest_alert(
        alert_text=request.alert_text,
        service=request.service,
        symptoms=request.symptoms,
        incident_id=request.incident_id,
    )
    return incident_to_dict(record)
