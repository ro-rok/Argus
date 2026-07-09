"""M9.3: runs the model-validation showcase study (Suite A: REAL-INC-001/
002/003 diagnostic comparison; Suite B: 5 golden-incident shadow
validation) across the production/gpt-oss/frontier/llama-secondary model
rows, using the frozen MODEL_VALIDATION_INPUT_V1 records.

LIVE PROVIDER CALLS. Only run after the pre-live gate has passed (see
docs/progress-notes.md / M9 execution plan). Every result is labeled
"Model validation shadow result -- not a new M7 baseline." Skipped/errored
providers are recorded cleanly, never crash the run.

Run with:
    python backend/scripts/run_model_validation.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.model_validation.build_inputs import build_all_frozen_inputs  # noqa: E402
from evaluations.model_validation.input_schema import render_prompt  # noqa: E402
from evaluations.model_validation.providers import (  # noqa: E402
    call_frontier_model,
    call_gpt_oss_model,
    call_llama_secondary,
    call_production_model,
)
from evaluations.model_validation.scoring import score_diagnosis  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = REPO_ROOT / "backend" / "evaluations" / "model_validation"
RESULTS_PATH = OUTPUT_DIR / "model_validation_results.json"
SUMMARY_PATH = OUTPUT_DIR / "model_validation_summary.json"
COMPARISON_BY_INCIDENT_PATH = OUTPUT_DIR / "model_comparison_by_incident.json"
REPORT_PATH = OUTPUT_DIR / "model_validation_report.md"

SHADOW_LABEL = "Model validation shadow result -- not a new M7 baseline."

MODEL_CALLERS = {
    "production": call_production_model,
    "gpt_oss": call_gpt_oss_model,
    "frontier": call_frontier_model,
    "llama_secondary": call_llama_secondary,
}


def run_all() -> list[dict]:
    inputs = build_all_frozen_inputs()
    records = []
    for model_input in inputs:
        prompt = render_prompt(model_input)
        print(f"\n=== case {model_input.case_id} ({model_input.suite}) ===")
        for role, caller in MODEL_CALLERS.items():
            print(f"  calling {role} ...", end=" ", flush=True)
            result = caller(prompt)
            score = score_diagnosis(result.diagnosis, model_input)
            print(f"status={result.status} model_id={result.row.model_id}")
            records.append(
                {
                    "shadow_label": SHADOW_LABEL,
                    "case_id": model_input.case_id,
                    "source_incident_id": model_input.source_incident_id,
                    "suite": model_input.suite,
                    "input_sha256": model_input.input_sha256,
                    "provider": result.row.provider,
                    "model_id": result.row.model_id,
                    "model_family": result.row.model_family,
                    "requested_role": result.row.requested_role,
                    "availability_status": result.row.availability_status,
                    "skip_reason": result.row.skip_reason,
                    "status": result.status,
                    "latency_ms": result.latency_ms,
                    "token_usage": result.token_usage,
                    "error_summary": result.error_summary,
                    "diagnosis": result.diagnosis.model_dump(mode="json") if result.diagnosis else None,
                    "score": score.model_dump(mode="json"),
                }
            )
    return records


def build_summary(records: list[dict]) -> dict:
    by_role: dict[str, list[dict]] = {}
    for record in records:
        by_role.setdefault(record["requested_role"], []).append(record)

    role_summaries = []
    for role, role_records in by_role.items():
        ok_records = [r for r in role_records if r["status"] == "ok"]
        row_meta = role_records[0]
        role_summaries.append(
            {
                "requested_role": role,
                "provider": row_meta["provider"],
                "model_id": row_meta["model_id"],
                "model_family": row_meta["model_family"],
                "cases_total": len(role_records),
                "cases_available": len(ok_records),
                "cases_skipped": sum(1 for r in role_records if r["status"] == "skipped"),
                "cases_error": sum(1 for r in role_records if r["status"] == "error"),
                "mean_latency_ms": (sum(r["latency_ms"] for r in ok_records if r["latency_ms"]) / len(ok_records)) if ok_records else None,
                "mean_field_completeness": (sum(r["score"]["structural"]["field_completeness"] for r in ok_records) / len(ok_records)) if ok_records else None,
                "evidence_reference_valid_rate": (sum(1 for r in ok_records if r["score"]["structural"]["evidence_reference_valid"]) / len(ok_records)) if ok_records else None,
                "suite_a_all_dimensions_correct_rate": _suite_a_rate(ok_records),
            }
        )
    return {
        "shadow_label": SHADOW_LABEL,
        "contract_version": "ARGUS_MODEL_VALIDATION_SUMMARY_V1",
        "total_cases_per_model": 8,
        "role_summaries": role_summaries,
    }


def _suite_a_rate(ok_records: list[dict]) -> float | None:
    suite_a = [r for r in ok_records if r["suite"] == "suite_a_real_incident" and r["score"]["all_dimensions_correct"] is not None]
    if not suite_a:
        return None
    return sum(1 for r in suite_a if r["score"]["all_dimensions_correct"]) / len(suite_a)


def build_comparison_by_incident(records: list[dict]) -> dict:
    by_incident: dict[str, list[dict]] = {}
    for record in records:
        if record["suite"] != "suite_a_real_incident":
            continue
        by_incident.setdefault(record["source_incident_id"], []).append(record)

    comparisons = {}
    for incident_id, incident_records in by_incident.items():
        rows = []
        for record in incident_records:
            diagnosis = record["diagnosis"] or {}
            rows.append(
                {
                    "requested_role": record["requested_role"],
                    "provider": record["provider"],
                    "model_id": record["model_id"],
                    "availability_status": record["availability_status"],
                    "skip_reason": record["skip_reason"],
                    "status": record["status"],
                    "latency_ms": record["latency_ms"],
                    "root_cause_component": diagnosis.get("root_cause_component"),
                    "failure_mechanism": diagnosis.get("failure_mechanism"),
                    "evidence_ids_used": diagnosis.get("evidence_ids_used"),
                    "all_dimensions_correct": record["score"]["all_dimensions_correct"],
                }
            )
        comparisons[incident_id] = rows
    return {"shadow_label": SHADOW_LABEL, "contract_version": "ARGUS_MODEL_COMPARISON_BY_INCIDENT_V1", "comparisons": comparisons}


def render_report(records: list[dict], summary: dict) -> str:
    lines = [
        "# ARGUS M9.3 Model Validation Report",
        "",
        f"**{SHADOW_LABEL}**",
        "",
        "Bounded showcase study over 8 frozen cases (REAL-INC-001/002/003 + 5 representative M7 golden incidents), "
        "comparing the production model path against an OpenAI frontier model and gpt-oss-120b (via the "
        "already-configured Groq provider path). Every model received byte-identical evidence for a given case "
        "(see MODEL_VALIDATION_INPUT_V1 input_sha256 binding).",
        "",
        "## Model rows",
        "",
        "| Role | Provider | Model ID | Family | Available | Skipped | Error | Mean latency (ms) | Mean field completeness | Evidence-ref valid rate | Suite A all-dims-correct rate |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in summary["role_summaries"]:
        latency_str = f"{row['mean_latency_ms']:.0f}" if row["mean_latency_ms"] is not None else "n/a"
        completeness_str = f"{row['mean_field_completeness']:.2f}" if row["mean_field_completeness"] is not None else "n/a"
        evidence_valid_str = f"{row['evidence_reference_valid_rate']:.2f}" if row["evidence_reference_valid_rate"] is not None else "n/a"
        suite_a_str = f"{row['suite_a_all_dimensions_correct_rate']:.2f}" if row["suite_a_all_dimensions_correct_rate"] is not None else "n/a"
        lines.append(
            f"| {row['requested_role']} | {row['provider']} | {row['model_id']} | {row['model_family']} | "
            f"{row['cases_available']}/{row['cases_total']} | {row['cases_skipped']} | {row['cases_error']} | "
            f"{latency_str} | {completeness_str} | {evidence_valid_str} | {suite_a_str} |"
        )
    lines.append("")
    lines.append("## Skipped / errored rows (with reasons)")
    lines.append("")
    for record in records:
        if record["status"] != "ok":
            lines.append(f"- `{record['case_id']}` / `{record['requested_role']}`: status={record['status']}, reason={record['skip_reason']}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    records = run_all()
    summary = build_summary(records)
    comparison_by_incident = build_comparison_by_incident(records)

    RESULTS_PATH.write_text(json.dumps({"shadow_label": SHADOW_LABEL, "records": records}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    COMPARISON_BY_INCIDENT_PATH.write_text(json.dumps(comparison_by_incident, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    REPORT_PATH.write_text(render_report(records, summary) + "\n", encoding="utf-8")

    print(f"\nWrote {RESULTS_PATH}")
    print(f"Wrote {SUMMARY_PATH}")
    print(f"Wrote {COMPARISON_BY_INCIDENT_PATH}")
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
