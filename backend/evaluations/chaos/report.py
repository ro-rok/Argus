"""M8.6: aggregate summary computation, Markdown rendering, and artifact
persistence for the general chaos real-incident evaluator.

Writes ONLY into this package's own `backend/evaluations/chaos/runs/
<evaluation_run_id>/` directory -- never back into `backend/chaos/
artifacts/...` (every M8.1/M8.4/M8.5 source artifact this evaluator reads is
untouched). Staged then atomically renamed into place, mirroring
`evaluations.artifacts`'s stage-validate-commit pattern at a scope
appropriate to this smaller, single-package evaluator: an existing run
directory is never overwritten, appended to, or partially updated.
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from evaluations.chaos.schemas import ChaosCausalContractComparisonRecord, ChaosEvaluationRecord, ChaosEvaluationRunSummary

DEFAULT_RUNS_DIR = Path(__file__).resolve().parent / "runs"
DEFAULT_CAUSAL_CONTRACT_COMPARISONS_DIR = Path(__file__).resolve().parent / "causal_contract_comparisons"

_EXPECTED_ARTIFACT_NAMES = {"records.json", "summary.json", "report.md"}
_EXPECTED_COMPARISON_ARTIFACT_NAMES = {"comparison.json", "report.md"}


class ChaosEvaluationRunAlreadyExistsError(Exception):
    """Raised when a final run directory for this `evaluation_run_id`
    already exists -- never compare-and-overwrite, append, or delete."""


def build_summary(
    *, evaluation_run_id: str, records: list[ChaosEvaluationRecord], timestamp: str | None = None
) -> ChaosEvaluationRunSummary:
    timestamp = timestamp or datetime.now(timezone.utc).isoformat()
    return ChaosEvaluationRunSummary(
        evaluation_run_id=evaluation_run_id,
        timestamp=timestamp,
        record_count=len(records),
        live_accepted_count=sum(1 for r in records if r.live_validation_status == "live_accepted"),
        blocked_count=sum(1 for r in records if r.live_validation_status == "blocked_not_live_validated"),
        overall_pass_count=sum(1 for r in records if r.overall_real_incident_pass),
        infrastructure_valid_count=sum(1 for r in records if r.infrastructure_valid),
        evidence_pipeline_valid_count=sum(1 for r in records if r.evidence_pipeline_valid),
        causal_diagnosis_valid_count=sum(1 for r in records if r.causal_diagnosis_valid),
        scenario_ids=[r.scenario_id for r in records],
    )


def _bool_label(value: bool | None) -> str:
    if value is None:
        return "not assessed"
    return "PASSED" if value else "DID NOT PASS"


def render_report(summary: ChaosEvaluationRunSummary, records: list[ChaosEvaluationRecord]) -> str:
    lines: list[str] = []
    lines.append("# ARGUS M8.6 Chaos Real-Incident Evaluation Report")
    lines.append("")
    lines.append(f"- **Evaluation run ID:** {summary.evaluation_run_id}")
    lines.append(f"- **Timestamp:** {summary.timestamp}")
    lines.append(f"- **Record count:** {summary.record_count}")
    lines.append(f"- **Live-accepted count:** {summary.live_accepted_count}")
    lines.append(f"- **Blocked / not-live-validated count:** {summary.blocked_count}")
    lines.append(f"- **Overall real-incident pass count:** {summary.overall_pass_count}")
    lines.append("")
    lines.append(
        "This report is produced by the general, reusable M8.6 chaos evaluator "
        "(`backend/evaluations/chaos/`) -- separate from the frozen M7 "
        "`ARGUS_E2E_BASELINE_V1` / `ARGUS_E2E_CAUSAL_COMPARISON_V1` benchmark and from "
        "M8.5's narrow, pre-registered `chaos.real_incident.chaos_match` chaos-001-only "
        "comparison. Neither is modified by this evaluator, and no source artifact under "
        "`backend/chaos/artifacts/...` is mutated by generating this report."
    )
    lines.append("")

    for record in records:
        lines.append(f"## {record.scenario_id} -- {record.real_incident_run_id or 'no live incident run'}")
        lines.append("")
        lines.append(f"- **Live validation status:** {record.live_validation_status}")
        lines.append(f"- **Infrastructure:** {_bool_label(record.infrastructure_valid)}")
        lines.append(f"- **Evidence pipeline / real telemetry path:** {_bool_label(record.evidence_pipeline_valid)}")
        lines.append(f"- **Causal diagnosis:** {_bool_label(record.causal_diagnosis_valid)}")
        lines.append(f"- **Overall real-incident pass:** {record.overall_real_incident_pass}")
        lines.append("")
        lines.append("**Dimension scores:**")
        for field_name, value in record.dimension_scores.model_dump().items():
            lines.append(f"  - `{field_name}`: {value}")
        lines.append("")
        if record.failure_taxonomy:
            lines.append(f"**Failure taxonomy:** {', '.join(record.failure_taxonomy)}")
            lines.append("")
        if record.notes:
            lines.append("**Notes:**")
            for note in record.notes:
                lines.append(f"  - {note}")
            lines.append("")

    chaos_001_live_records = [r for r in records if r.scenario_id == "chaos-001" and r.real_incident_run_id]
    if chaos_001_live_records:
        lines.append("## M8.5 chaos-001 finding summary")
        lines.append("")
        lines.append("- M8.5 infrastructure passed.")
        lines.append("- M8.5 real telemetry path passed.")
        lines.append("- M8.5 diagnosis did not pass.")
        lines.append(
            "- The agent confused the symptom service with the failed dependency/component "
            "(named checkout-service as the affected component instead of payment-service)."
        )
        lines.append(
            "- The agent described a timeout rather than chaos-001's actual mechanism: immediate "
            "payment-service unavailability (connection-refused/reset from a killed process)."
        )
        lines.append(
            "- This should guide future agent improvements; no prompt tuning was performed in M8.6."
        )
        lines.append("")

    return "\n".join(lines) + "\n"


def persist_run(
    *,
    evaluation_run_id: str,
    records: list[ChaosEvaluationRecord],
    summary: ChaosEvaluationRunSummary,
    runs_dir: Path = DEFAULT_RUNS_DIR,
) -> dict[str, Path]:
    final_dir = runs_dir / evaluation_run_id
    if final_dir.exists():
        raise ChaosEvaluationRunAlreadyExistsError(f"chaos evaluation run {evaluation_run_id!r} already exists at {final_dir}")

    runs_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = runs_dir / f".{evaluation_run_id}.staging-{uuid.uuid4().hex}"
    staging_dir.mkdir(parents=True, exist_ok=False)

    try:
        records_payload = [r.model_dump(mode="json") for r in records]
        summary_payload = summary.model_dump(mode="json")
        report_markdown = render_report(summary, records)

        (staging_dir / "records.json").write_text(json.dumps(records_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (staging_dir / "summary.json").write_text(json.dumps(summary_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (staging_dir / "report.md").write_text(report_markdown, encoding="utf-8")

        actual_names = {p.name for p in staging_dir.iterdir()}
        if actual_names != _EXPECTED_ARTIFACT_NAMES:
            raise ValueError(f"staged chaos evaluation run directory has unexpected contents: {sorted(actual_names)}")
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    try:
        os.rename(staging_dir, final_dir)
    except FileExistsError as error:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise ChaosEvaluationRunAlreadyExistsError(f"chaos evaluation run {evaluation_run_id!r} already exists at {final_dir}") from error
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    return {
        "records": final_dir / "records.json",
        "summary": final_dir / "summary.json",
        "report": final_dir / "report.md",
    }


# ---------------------------------------------------------------------------
# M8.9: additive V2/V3 causal-contract comparison report. Nothing above this
# comment (build_summary/render_report/persist_run, the M8.6 evaluation-
# record report path) is modified by this addition.
# ---------------------------------------------------------------------------


def render_causal_contract_comparison_report(record: ChaosCausalContractComparisonRecord) -> str:
    lines: list[str] = []
    lines.append("# ARGUS M8.9 Causal Contract V2/V3 Comparison Report")
    lines.append("")
    lines.append(f"- **Evaluation run ID:** {record.evaluation_run_id}")
    lines.append(f"- **Incident:** {record.incident_id} / scenario {record.scenario_id}")
    lines.append(f"- **Real incident run artifact:** {record.real_incident_run_id}")
    lines.append(f"- **Chaos execution:** {record.chaos_execution_id}")
    lines.append("")
    lines.append(
        "This report scores the SAME real-incident run under both the frozen M8.6 V2 evaluator "
        "(`evaluations.chaos.scorer`, unmodified) and the additive M8.9 V3 evaluator "
        "(`evaluations.chaos.scorer_v3`), side by side. Neither evaluator's frozen M8.6 output for "
        "any prior run is retroactively changed by generating this report."
    )
    lines.append("")
    lines.append(
        "**Methodology note:** M8.8 added a real per-node LLM-call-count increase in "
        "`hypothesis_generator_node` -- every investigation now makes an additional structured-output "
        "call for the V3 hypothesis, alongside (never instead of) the existing V2 call. Both are "
        "generated from materially the same incident state/evidence, but they are separate structured-"
        "output calls and therefore independent model samples. This comparison is a **paired same-state, "
        "independent-generation comparison** -- not a controlled same-generation field ablation."
    )
    lines.append("")

    lines.append("## Shared dimensions (hypothesis-version-agnostic)")
    lines.append("")
    lines.append(f"- **Infrastructure:** {_bool_label(record.infrastructure_valid)}")
    lines.append(f"- **Evidence pipeline / real telemetry path:** {_bool_label(record.evidence_pipeline_valid)}")
    lines.append(f"- **Alert contamination absent:** {_bool_label(record.alert_contamination_absent)}")
    if record.evidence_id_summary is not None:
        lines.append(f"- **Evidence-ID validity:** {record.evidence_id_summary.all_valid} ({record.evidence_id_summary.valid_count}/{record.evidence_id_summary.total_evidence_ids} valid)")
    if record.provider_evidence_summary is not None:
        lines.append(f"- **Real provider evidence (not mock):** {record.provider_evidence_summary.all_real_no_mock}")
    lines.append("")

    lines.append("## V2 (`affected_component`)")
    lines.append("")
    for field_name, value in record.v2_dimension_scores.model_dump().items():
        lines.append(f"  - `{field_name}`: {value}")
    lines.append(f"- **V2 grounding valid:** {_bool_label(record.v2_grounding_valid)}")
    lines.append(f"- **V2 causal diagnosis valid:** {_bool_label(record.v2_causal_diagnosis_valid)}")
    lines.append(f"- **V2 overall pass:** {record.v2_overall_pass}")
    lines.append("")

    lines.append("## V3 (`symptom_component` / `root_cause_component`)")
    lines.append("")
    lines.append(f"- **V3 available (status == 'ok'):** {record.v3_available}")
    lines.append(f"- **symptom_component observed:** {record.symptom_component_observed!r}")
    lines.append(f"- **root_cause_component observed:** {record.root_cause_component_observed!r}")
    for field_name, value in record.v3_dimension_scores.model_dump().items():
        lines.append(f"  - `{field_name}`: {value}")
    lines.append(f"- **V3 grounding valid:** {_bool_label(record.v3_grounding_valid)}")
    lines.append(f"- **V3 causal diagnosis valid:** {_bool_label(record.v3_causal_diagnosis_valid)}")
    lines.append(f"- **V3 overall pass:** {record.v3_overall_pass}")
    lines.append("")

    lines.append("## Selection rule (single `primary` verdict, if one caller wants only one)")
    lines.append("")
    lines.append(f"- **causal_contract_scored:** {record.causal_contract_scored}")
    lines.append(f"- **component_scoring_field:** {record.component_scoring_field}")
    if record.scoring_fallback_reason:
        lines.append(f"- **scoring_fallback_reason:** {record.scoring_fallback_reason}")
    lines.append("")

    if record.failure_taxonomy_v3:
        lines.append(f"**V3 failure taxonomy:** {', '.join(record.failure_taxonomy_v3)}")
        lines.append("")
    if record.notes:
        lines.append("**Notes:**")
        for note in record.notes:
            lines.append(f"  - {note}")
        lines.append("")

    return "\n".join(lines) + "\n"


class ChaosCausalContractComparisonAlreadyExistsError(Exception):
    """Raised when a final comparison directory for this `evaluation_run_id`
    already exists -- never compare-and-overwrite, append, or delete."""


def persist_causal_contract_comparison(
    *,
    evaluation_run_id: str,
    record: ChaosCausalContractComparisonRecord,
    comparisons_dir: Path = DEFAULT_CAUSAL_CONTRACT_COMPARISONS_DIR,
) -> dict[str, Path]:
    final_dir = comparisons_dir / evaluation_run_id
    if final_dir.exists():
        raise ChaosCausalContractComparisonAlreadyExistsError(f"causal contract comparison {evaluation_run_id!r} already exists at {final_dir}")

    comparisons_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = comparisons_dir / f".{evaluation_run_id}.staging-{uuid.uuid4().hex}"
    staging_dir.mkdir(parents=True, exist_ok=False)

    try:
        comparison_payload = record.model_dump(mode="json")
        report_markdown = render_causal_contract_comparison_report(record)

        (staging_dir / "comparison.json").write_text(json.dumps(comparison_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (staging_dir / "report.md").write_text(report_markdown, encoding="utf-8")

        actual_names = {p.name for p in staging_dir.iterdir()}
        if actual_names != _EXPECTED_COMPARISON_ARTIFACT_NAMES:
            raise ValueError(f"staged causal contract comparison directory has unexpected contents: {sorted(actual_names)}")
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    try:
        os.rename(staging_dir, final_dir)
    except FileExistsError as error:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise ChaosCausalContractComparisonAlreadyExistsError(f"causal contract comparison {evaluation_run_id!r} already exists at {final_dir}") from error
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    return {
        "comparison": final_dir / "comparison.json",
        "report": final_dir / "report.md",
    }
