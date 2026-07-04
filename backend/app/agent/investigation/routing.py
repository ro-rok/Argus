from app.agent.investigation.state import IncidentState


def route_after_confidence(state: IncidentState) -> str:
    if state["verification_sufficient"]:
        return "propose_action"
    if state["evidence_rounds"] >= 3:
        return "propose_action"
    if not state.get("evidence_progress_possible", True):
        return "propose_action"
    return "gather_evidence"


def route_after_action_proposal(state: IncidentState) -> str:
    return "define_recovery_criteria" if state["action_required"] else "execute_report"


def route_after_recovery_criteria(state: IncidentState) -> str:
    return "execute_report" if state["recovery_criteria"].get("baseline_capture_failed") else "human_approval"
