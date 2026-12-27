from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.access import require_operator
from app.api.dependencies import get_incident_repository, get_investigation_event_repository
from app.repositories.incidents import IncidentRepository
from app.repositories.investigation_events import InvestigationEventRepository
from app.services.investigation import InvestigationService, incident_to_dict

router = APIRouter(prefix="/incidents", tags=["incidents"], dependencies=[Depends(require_operator)])


class ApprovalRequest(BaseModel):
    decision: str = "approved"
    reason: str = Field(default="", max_length=1000)


@router.get("")
async def list_incidents(repository: IncidentRepository = Depends(get_incident_repository)):
    return [incident_to_dict(record) for record in await repository.list()]


@router.get("/{incident_id}")
async def get_incident(incident_id: str, repository: IncidentRepository = Depends(get_incident_repository)):
    record = await repository.get_by_id(incident_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident_to_dict(record)


@router.post("/{incident_id}/approve")
async def approve_incident(
    incident_id: str,
    request: ApprovalRequest,
    repository: IncidentRepository = Depends(get_incident_repository),
    event_repository: InvestigationEventRepository = Depends(get_investigation_event_repository),
):
    if request.decision not in ("approved", "rejected"):
        raise HTTPException(status_code=422, detail="decision must be 'approved' or 'rejected'")
    service = InvestigationService(repository, event_repository)
    record = await service.approve(incident_id, decision=request.decision, reason=request.reason)
    if record is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident_to_dict(record)
