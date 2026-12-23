"""Converts the five recorded investigations into experiment bundles.

Those runs predate telemetry export: the log excerpts carry no timestamps and
the only metric readings are the controller's polling observations. Nothing is
reconstructed. The bundles hold what was recorded, say what is missing, and are
marked as not replayable.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from argus_lab.audit import audit_hypothesis
from argus_lab.bundle import format_time, write_bundle

REPO_ROOT = Path(__file__).resolve().parents[2]
LEGACY_INCIDENTS = tuple(f"REAL-INC-00{n}" for n in range(1, 6))

MISSING = {
    "logs": {"available": False, "reason": "Only untimestamped excerpts were recorded; they are in events.json."},
    "metrics": {"available": False, "reason": "Only the controller's polling observations were recorded; they are in events.json."},
    "traces": {"available": False, "reason": "The testbed emits no distributed traces."},
    "model_usage": {"available": False, "reason": "Token counts and cost were not captured."},
}


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _time(value: str) -> str:
    return format_time(datetime.fromisoformat(value))


def _parsed(text):
    try:
        return json.loads(text)
    except (TypeError, json.JSONDecodeError):
        return None


def _status(summary: str) -> str:
    if summary.startswith("status="):
        return summary.split("=", 1)[1].split(",", 1)[0]
    return "ok"


def _evidence(entries: list[dict]) -> tuple[list[dict], list[dict]]:
    tools, retrieved = [], []
    for entry in entries:
        if entry["kind"] == "retrieved_context":
            retrieved.append({"evidence_id": entry["evidence_id"], "text": entry.get("detail"), "summary": entry.get("summary")})
            continue
        result = _parsed(entry.get("detail"))
        tools.append({
            "evidence_id": entry["evidence_id"],
            "tool": entry.get("tool_name"),
            "args": entry.get("tool_args_scrubbed"),
            "status": _status(entry.get("summary", "")),
            "result": result if isinstance(result, dict) else {"recorded_text": entry.get("detail")},
        })
    return tools, retrieved


def convert(incident_id: str, out_root: Path, *, repo_root: Path = REPO_ROOT) -> Path:
    artifacts = repo_root / "backend" / "chaos" / "artifacts"
    showcase = repo_root / "showcase" / "incidents" / incident_id
    run_path = sorted((artifacts / "real-incidents" / incident_id).glob("run-*/run.json"))[-1]
    run = _load(run_path)
    execution = _load(artifacts / run["chaos_execution_id"] / "execution.json")
    summary, replay = _load(showcase / "summary.json"), _load(showcase / "replay.json")
    tool_evidence, retrieved = _evidence(_load(showcase / "evidence.json")["entries"])
    hypothesis = run.get("structured_causal_hypothesis_v3") or run.get("structured_causal_hypothesis")

    experiment_id = f"legacy-{incident_id.lower()}"
    observed = _time(execution.get("alert_ready_at") or run["completed_at"])
    payload = run["alert_payload_sent"]
    signals = [
        {"at": _time(o["observed_at"]), "type": f"{phase}_observation", "service": o["service"],
         "metric": o["metric_semantic"], "value": o["observed_value"], "unit": o["observed_unit"], "satisfied": o["satisfied"]}
        for phase, key in (("baseline", "baseline_signal_summary"), ("fault", "fault_signal_summary"), ("recovery", "recovery_signal_summary"))
        for o in (execution.get(key) or {}).get("observations", [])
    ]
    faults = [{
        "type": execution["fault_type"],
        "injected_at": _time(execution["fault_injected_at"]),
        "removed_at": _time(execution["fault_removed_at"]) if execution.get("fault_removed_at") else None,
    }]
    events = [{"at": faults[0]["injected_at"], "type": "fault_injected"}]
    if faults[0]["removed_at"]:
        events.append({"at": faults[0]["removed_at"], "type": "fault_removed"})
    events += signals
    events += [{"type": "log_excerpt", "service": item["service"], "lines": item["lines"]} for item in execution.get("log_excerpts", [])]

    target = out_root / experiment_id
    write_bundle(
        target,
        manifest={
            "experiment_id": experiment_id,
            "origin": "recorded_real_legacy",
            "title": summary.get("title"),
            "replayable": False,
            "scenario": {"id": execution["scenario_id"], "contract_version": execution["scenario_contract_version"]},
            "captured_at": execution["started_at"],
            "faults": faults,
            "outcome": {
                "recovery_observed": not (execution.get("recovery_signal_summary") or {}).get("timed_out", True),
                "chaos_run_status": execution["final_status"],
                "chaos_run_errors": execution.get("safe_error_classifications", []),
            },
            "telemetry": MISSING,
            "source_artifacts": [run_path.relative_to(repo_root).as_posix()],
        },
        alert={
            "incident_id": incident_id,
            "service": payload["service"],
            "alert_text": payload["alert_text"],
            "symptoms": payload["symptoms"],
            "fired_at": observed,
            "observed_until": observed,
        },
        logs=[],
        metrics={"step_seconds": None, "timestamps": [], "series": []},
        deploys=[],
        events=events,
        ground_truth={
            "expected_root_cause_component": execution["target_service"],
            "expected_symptom_component": execution["observed_alert_service"],
            "mechanism_summary": execution["ground_truth_causal_dimensions"]["failure_mechanism"],
            "causal_dimensions": execution["ground_truth_causal_dimensions"],
            "injection_spec": execution["injection_spec_summary"],
        },
    )

    folder = target / "diagnoses" / "recorded"
    folder.mkdir(parents=True, exist_ok=True)
    contamination = _load(repo_root / "backend" / "evaluations" / "annotations" / "contamination_v1.json")
    documents = {
        "trace.json": {
            "diagnosis_id": "recorded",
            "experiment_id": experiment_id,
            "model": {"note": "As recorded; see source_artifacts."},
            "prompt_trace": run.get("causal_prompt_trace"),
            "replay_timeline": replay["timeline_events"],
        },
        "hypothesis.json": {"hypothesis": hypothesis, "incident_status": run.get("argus_incident_final_status")},
        "evidence.json": {"tool_evidence": tool_evidence, "retrieved": retrieved},
        "audit.json": {**audit_hypothesis(hypothesis, tool_evidence, retrieved), "computed": "after_the_run"},
        "evaluation.json": {
            "recorded_dimension_matches": summary.get("dimension_matches"),
            "recorded_overall_pass": summary.get("overall_pass"),
            "contamination": contamination["incidents"].get(incident_id),
        },
    }
    for name, value in documents.items():
        (folder / name).write_text(json.dumps(value, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return target


def convert_all(out_root: Path, *, repo_root: Path = REPO_ROOT) -> list[Path]:
    return [convert(incident_id, out_root, repo_root=repo_root) for incident_id in LEGACY_INCIDENTS]
