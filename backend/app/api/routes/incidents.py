from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.repositories.incidents import incident_repository
from app.services.investigation import InvestigationService, incident_to_dict

router = APIRouter(prefix="/incidents", tags=["incidents"])


class ApprovalRequest(BaseModel):
    decision: str = "approved"
    reason: str = ""


@router.get("")
def list_incidents():
    return [incident_to_dict(record) for record in incident_repository.list()]


@router.get("/{incident_id}")
def get_incident(incident_id: str):
    record = incident_repository.get(incident_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident_to_dict(record)


@router.post("/{incident_id}/approve")
def approve_incident(incident_id: str, request: ApprovalRequest):
    if request.decision not in ("approved", "rejected"):
        raise HTTPException(status_code=422, detail="decision must be 'approved' or 'rejected'")
    service = InvestigationService(incident_repository)
    record = service.approve(incident_id, decision=request.decision, reason=request.reason)
    if record is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident_to_dict(record)
