"""Runs the investigation graph against a stored experiment.

Writes `diagnoses/<id>/{trace,hypothesis,evidence,audit,evaluation}.json`
inside the bundle, and `chain.json` for a gated run. Ground truth is loaded only
after the graph has finished.
"""

from __future__ import annotations

import json
import re
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path

from app.agent.investigation.budget import use_budget
from app.agent.investigation.nodes import INVESTIGATION_GUIDANCE_VERSION, MAX_TOOL_CALLS_PER_ROUND
from app.agent.investigation.run_context import use_run_context
from app.providers.llm.routing import record_calls, usage_summary
from app.repositories.investigation_events import InMemoryInvestigationEventRepository
from argus_lab.audit import audit_hypothesis
from argus_lab.bundle import BundleError, load_agent_view, load_ground_truth, load_manifest
from argus_lab.evaluate import evaluate
from argus_lab.replay import run_context_for

DIAGNOSIS_ID = re.compile(r"^[a-z0-9][a-z0-9.-]{2,63}$")


def _write(folder: Path, name: str, value) -> None:
    (folder / name).write_text(json.dumps(value, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")


def diagnose(root: Path, diagnosis_id: str, *, model_info: dict, graph=None, mode: str = "baseline") -> dict:
    """`model_info` describes what answered: it is recorded, not used."""
    from app.agent.investigation.state import initial_state

    if graph is None:
        from app.agent.investigation.graph import graph

    if not DIAGNOSIS_ID.fullmatch(diagnosis_id):
        raise BundleError(f"unsafe diagnosis id: {diagnosis_id!r}")
    root = Path(root)
    manifest = load_manifest(root)
    folder = root / "diagnoses" / diagnosis_id
    if folder.exists():
        raise BundleError(f"diagnosis {diagnosis_id} already exists; recorded runs are not overwritten")
    view = load_agent_view(root)
    alert = view.alert
    incident_id = alert["incident_id"]
    events = InMemoryInvestigationEventRepository()
    config = {"configurable": {
        "thread_id": f"{manifest['experiment_id']}-{diagnosis_id}",
        "incident_id": incident_id,
        "event_repository": events,
    }}
    started = datetime.now(timezone.utc)
    start_state = initial_state(
        alert["alert_text"], alert["service"], alert["symptoms"], incident_id=incident_id, investigation_mode=mode
    )
    # The budget belongs to the gated investigation. The baseline never had one,
    # and imposing it would change what it is being compared as.
    limits = use_budget() if mode == "gated" else nullcontext()
    with use_run_context(run_context_for(view)), record_calls() as calls, limits as budget:
        state = graph.invoke(start_state, config)
    finished = datetime.now(timezone.utc)

    recorded = events._events.get(incident_id, [])
    hypothesis = state.get("structured_causal_hypothesis_v3")
    audit = audit_hypothesis(hypothesis, state.get("evidence", []), state.get("retrieved_chunks", []))
    truth = load_ground_truth(root)

    trace = {
        "diagnosis_id": diagnosis_id,
        "experiment_id": manifest["experiment_id"],
        "investigation_mode": mode,
        "budget": budget.snapshot() if mode == "gated" else None,
        "model": model_info,
        "prompt_trace": state.get("causal_prompt_trace"),
        "started_at": started.isoformat(),
        "duration_seconds": round((finished - started).total_seconds(), 3),
        "events": [event.model_dump(mode="json") for event in recorded],
        "investigation_guidance_version": INVESTIGATION_GUIDANCE_VERSION,
        "max_tool_calls_per_round": MAX_TOOL_CALLS_PER_ROUND,
        "model_calls": calls,
        "usage": usage_summary(calls),
    }
    summary = {
        "structured_status": state.get("structured_causal_status_v3"),
        "grounding_errors": state.get("structured_causal_grounding_errors_v3", []),
        "hypothesis": hypothesis,
        "narrative": state.get("hypothesis"),
        "confidence": state.get("confidence"),
        "action_required": state.get("action_required"),
        "proposed_action": state.get("proposed_action"),
        "escalation_reason": state.get("escalation_reason"),
        "investigation_mode": mode,
        "outcome": state.get("diagnosis_outcome"),
    }
    folder.mkdir(parents=True)
    _write(folder, "trace.json", trace)
    _write(folder, "hypothesis.json", summary)
    _write(folder, "evidence.json", {"tool_evidence": state.get("evidence", []), "retrieved": state.get("retrieved_chunks", [])})
    _write(folder, "audit.json", audit)
    if state.get("causal_chain"):
        _write(folder, "chain.json", state["causal_chain"])
    if truth is not None:
        _write(folder, "evaluation.json", evaluate(hypothesis, truth))
    return {"trace": trace, "hypothesis": summary, "audit": audit}
