"""M7.4 structured causal comparison benchmark orchestrator.

Runs the full 25-incident frozen manifest through the real, unmodified
production investigation graph -- now carrying the additive
`StructuredCausalHypothesis` (see `app.agent.investigation.causal_schemas`)
alongside the existing free-text hypothesis -- and computes BOTH:

  1. The historical V1-compatible metrics (unchanged
     `evaluations.normalization`/`evaluations.engine` scorer), and
  2. The new structured-causal-adapter metrics
     (`evaluations.causal_adapter`/`evaluations.comparison_engine`),

reporting them side by side, plus a paired per-incident classification, in an
immutable `evaluations/comparisons/<run_id>/` bundle
(`evaluations.comparisons.write_comparison_run`).

**This is explicitly NOT a replacement baseline, NOT a corrected V1 baseline,
NOT the new official baseline, and NOT an unbiased holdout evaluation** -- it
is a paired structured-output comparison against the same 25 incidents
`ARGUS_E2E_BASELINE_V1` already scored. `run_mode` is always
`"live_nonbaseline"`; `evaluations.schemas.EvaluationRunSummary` refuses
`is_baseline`/`baseline_locked=True` for any evaluator_version other than the
reserved `ARGUS_E2E_BASELINE_V1`, and `evaluations.comparisons` independently
refuses to persist either flag as `True` regardless.

This script is NOT part of the default test suite (`pytest backend/tests`) --
it makes real Groq/OpenAI/MongoDB Atlas calls and costs real time/quota.

Usage:
    .venv\\Scripts\\python.exe backend/scripts/run_causal_comparison_benchmark.py
    .venv\\Scripts\\python.exe backend/scripts/run_causal_comparison_benchmark.py --retry-failed

Safe to Ctrl-C and re-invoke with the same --evaluation-run-id: already
terminal incidents are never re-run or overwritten (see `evaluations.attempts`).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations import live_runner
from evaluations.boundary import BoundaryValidationError, validate_boundary_audit_for_terminal_record
from evaluations.causal_adapter import ADAPTER_RULES_VERSION, adapter_rules_sha256
from evaluations.comparison_engine import compute_comparison
from evaluations.comparison_report import render_comparison_report
from evaluations.comparisons import DEFAULT_COMPARISONS_DIR, ComparisonRunAlreadyExistsError, write_comparison_run
from evaluations.confidence_diagnostics import (
    confidence_separation,
    confidence_variance,
    modal_confidence_percentage,
    per_component_missing_rate,
    per_component_variance,
    unique_confidence_values,
)
from evaluations.corpus import CorpusSnapshotMismatchError, compute_static_corpus_identity
from evaluations.engine import evaluate_records
from evaluations.manifest import load_manifest
from evaluations.source_manifest import DirtyTreeError, SourceManifestMismatchError, UntrackedFileError

DEFAULT_RUN_ID = "argus-e2e-causal-comparison-v1-live-run-1"
DEFAULT_EVALUATOR_VERSION = "ARGUS_E2E_CAUSAL_COMPARISON_V1"
BASELINE_RUN_ID = "argus-e2e-baseline-v1-live-run-1"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--evaluation-run-id", default=DEFAULT_RUN_ID)
    parser.add_argument("--evaluator-version", default=DEFAULT_EVALUATOR_VERSION)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument(
        "--no-enforce-frozen-source", action="store_true",
        help="Skip the clean-tree/source-manifest requirement (Fix 1) -- never use for a real comparison run.",
    )
    args = parser.parse_args()

    if args.evaluator_version == "ARGUS_E2E_BASELINE_V1":
        print("BLOCKED: this script must never use the reserved ARGUS_E2E_BASELINE_V1 evaluator_version.")
        return 1

    manifest = load_manifest()
    print(f"=== M7.4 structured causal comparison benchmark: evaluation_run_id={args.evaluation_run_id!r} evaluator_version={args.evaluator_version!r} ===")
    print("NOT a replacement baseline. NOT a corrected V1 baseline. NOT an unbiased holdout.")
    print(f"Manifest: version={manifest.manifest_version} dataset_version={manifest.dataset_version} incident_count={manifest.incident_count}")
    print(f"Adapter rules version: {ADAPTER_RULES_VERSION}  hash: {adapter_rules_sha256()}")

    try:
        progress_dir = live_runner.run_benchmark(
            evaluation_run_id=args.evaluation_run_id,
            evaluator_version=args.evaluator_version,
            retry_failed=args.retry_failed,
            enforce_frozen_source=not args.no_enforce_frozen_source,
        )
    except (DirtyTreeError, UntrackedFileError, SourceManifestMismatchError) as error:
        print(f"\nBLOCKED (source manifest): {error}")
        return 1
    except CorpusSnapshotMismatchError as error:
        print(f"\nBLOCKED (corpus drift): {error}")
        return 1
    print(f"\nProgress directory: {progress_dir}")

    records = live_runner.load_terminal_records(args.evaluation_run_id, manifest)
    if records is None:
        from evaluations import attempts as attempts_module

        incidents_dir = progress_dir / "incidents"
        done = {i.incident_id for i in manifest.incidents if attempts_module.has_current_attempt(incidents_dir, i.incident_id)}
        missing = [i.incident_id for i in manifest.incidents if i.incident_id not in done]
        print(f"\nRun PARTIAL: {len(done)}/{manifest.incident_count} incidents have terminal records. Missing: {missing}")
        print("Comparison bundle NOT created -- rerun this same command to resume.")
        return 1

    audits = live_runner.load_boundary_audits(args.evaluation_run_id, manifest)
    if audits is None:
        print("\nBLOCKED: boundary audit sidecars are missing for one or more incidents; refusing to finalize.")
        return 1
    thread_ids = live_runner.load_attempt_thread_ids(args.evaluation_run_id, manifest)
    audits_by_incident = {a.incident_id: a for a in audits}
    try:
        for record in records:
            validate_boundary_audit_for_terminal_record(
                record, audits_by_incident.get(record.incident_id), expected_thread_id=thread_ids.get(record.incident_id),
            )
    except BoundaryValidationError as error:
        print(f"\nBLOCKED: {error}")
        return 1

    from app.core.config import get_settings
    from pymongo import MongoClient

    settings = get_settings()
    client = MongoClient(settings.mongodb_uri)
    database = client[settings.mongodb_database]
    try:
        live_runner.verify_final_corpus_against_canonical(args.evaluation_run_id, database)
    except CorpusSnapshotMismatchError as error:
        print(f"\nBLOCKED (final corpus check): {error}")
        return 1

    identity = compute_static_corpus_identity()
    result = evaluate_records(
        records, evaluator_version=args.evaluator_version, evaluation_run_id=args.evaluation_run_id,
        dataset_version=manifest.dataset_version, corpus_identifier=identity.corpus_id,
        timestamp=live_runner.utc_now(), run_mode="live_nonbaseline",
    )
    v1_summary = result.summary
    print(f"\nV1 free-text Root-cause Hit@1: {v1_summary.root_cause_hit_at_1}")

    comparison = compute_comparison(result.scored_records)
    print(f"Structured causal Root-cause Hit@1: {comparison.structured_metrics.root_cause_hit_at_1}")
    print(f"Paired category counts: {comparison.paired_category_counts}")

    diagnostics = {
        "unique_confidence_values": unique_confidence_values(result.scored_records),
        "modal_confidence_percentage": modal_confidence_percentage(result.scored_records),
        "confidence_variance": confidence_variance(result.scored_records),
        "per_component_variance": per_component_variance(result.scored_records),
        "per_component_missing_rate": per_component_missing_rate(result.scored_records),
        "correct_vs_incorrect_separation": confidence_separation(result.scored_records, group_fn=lambda r: r.root_cause_correct),
        "grounded_vs_ungrounded_separation": confidence_separation(
            result.scored_records, group_fn=lambda r: (r.structured_causal_status == "ok") if r.structured_causal_status else None
        ),
    }

    report_markdown = render_comparison_report(
        run_id=args.evaluation_run_id, evaluator_version=args.evaluator_version, baseline_run_id=BASELINE_RUN_ID,
        v1_summary=v1_summary, comparison_result=comparison, confidence_diagnostics=diagnostics,
        adapter_rules_version=ADAPTER_RULES_VERSION, adapter_rules_hash=adapter_rules_sha256(),
    )

    records_payload = [r.model_dump(mode="json") for r in result.scored_records]
    v1_summary_payload = {"metadata": {"evaluation_run_id": args.evaluation_run_id, "timestamp": v1_summary.timestamp}, "summary": v1_summary.model_dump(mode="json")}
    structured_summary_payload = {
        "scored_incident_count": comparison.structured_metrics.scored_incident_count,
        "root_cause_hit_at_1": comparison.structured_metrics.root_cause_hit_at_1,
        "unresolved_count": comparison.structured_metrics.unresolved_count,
        "ambiguous_count": comparison.structured_metrics.ambiguous_count,
        "invalid_or_degraded_count": comparison.structured_metrics.invalid_or_degraded_count,
        "field_completeness_rate": comparison.structured_metrics.field_completeness_rate,
        "grounding_valid_rate": comparison.structured_metrics.grounding_valid_rate,
        "per_field_availability": comparison.structured_metrics.per_field_availability,
        "adapter_rules_version": ADAPTER_RULES_VERSION,
        "adapter_rules_sha256": adapter_rules_sha256(),
        "confidence_diagnostics": {k: v for k, v in diagnostics.items()},
    }
    paired_analysis_payload = {
        "category_counts": comparison.paired_category_counts,
        "per_incident": [
            {
                "incident_id": pc.incident_id, "v1_state": pc.v1_state, "structured_state": pc.structured_state,
                "category": pc.category, "structured_predicted_root_cause_label": pc.adapter_result.predicted_root_cause_label,
                "structured_provenance": pc.adapter_result.provenance, "grounding_valid": pc.adapter_result.grounding_valid,
            }
            for pc in comparison.per_incident
        ],
    }

    try:
        paths = write_comparison_run(
            DEFAULT_COMPARISONS_DIR, run_id=args.evaluation_run_id, records_payload=records_payload,
            v1_summary_payload=v1_summary_payload, structured_summary_payload=structured_summary_payload,
            paired_analysis_payload=paired_analysis_payload, report_markdown=report_markdown,
        )
    except ComparisonRunAlreadyExistsError as error:
        print(f"\nComparison bundle already exists for this run id: {error}")
        return 1

    print(f"\nComparison bundle written: {paths['comparison_report']}")
    print("M7.4 structured causal comparison benchmark COMPLETE.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
