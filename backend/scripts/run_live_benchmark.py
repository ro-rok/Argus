"""M7.3 live benchmark orchestrator.

Runs the full 25-incident frozen manifest through the real, unmodified
production investigation graph (see `evaluations.live_runner` for the
execution-boundary and retrieval-isolation mechanics), persisting one
immutable per-incident record as each incident completes so the run is safely
resumable. Once every manifest incident has a terminal record, computes the
M7.2 metric engine's summary and -- for `run_mode=live_baseline` -- freezes
the immutable `ARGUS_E2E_BASELINE_V1` artifact bundle via
`evaluations.artifacts.finalize_and_write_evaluation_run()`.

This script is NOT part of the default test suite (`pytest backend/tests`) --
it makes real Groq/OpenAI/MongoDB Atlas calls and costs real time/quota.

Usage:
    .venv\\Scripts\\python.exe backend/scripts/run_live_benchmark.py
    .venv\\Scripts\\python.exe backend/scripts/run_live_benchmark.py --retry-failed
    .venv\\Scripts\\python.exe backend/scripts/run_live_benchmark.py --evaluation-run-id my-debug-run --evaluator-version ARGUS_E2E_DEBUG_V1 --run-mode live_nonbaseline

Safe to Ctrl-C and re-invoke with the same --evaluation-run-id: already
terminal (completed or explicitly failed) incidents are never re-run or
overwritten.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations import live_runner
from evaluations.artifacts import (
    DEFAULT_RUNS_DIR,
    EvaluationExecutionMetadata,
    EvaluationRunAlreadyExistsError,
    build_run_metadata,
    finalize_and_write_evaluation_run,
)
from evaluations.boundary import BoundaryValidationError, validate_boundary_audit_for_terminal_record
from evaluations.corpus import CorpusSnapshotMismatchError, compute_static_corpus_identity
from evaluations.engine import evaluate_records
from evaluations.manifest import load_manifest
from evaluations.source_manifest import DirtyTreeError, SourceManifestMismatchError, UntrackedFileError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--evaluation-run-id", default="argus-e2e-baseline-v1-live-run-1")
    parser.add_argument("--evaluator-version", default="ARGUS_E2E_BASELINE_V1")
    parser.add_argument("--run-mode", default="live_baseline", choices=["live_baseline", "live_nonbaseline"])
    parser.add_argument("--retry-failed", action="store_true", help="re-attempt only incidents with a persisted evaluation_errors entry")
    parser.add_argument(
        "--enforce-frozen-source", action="store_true",
        help="M7 final integrity closure, Fix 1: require a clean, fully-tracked git tree for every load-bearing "
        "file and freeze a source manifest before the first incident executes (never applied retroactively).",
    )
    args = parser.parse_args()

    manifest = load_manifest()

    print(f"=== M7.3 live benchmark: evaluation_run_id={args.evaluation_run_id!r} evaluator_version={args.evaluator_version!r} run_mode={args.run_mode!r} ===")
    print(f"Manifest: version={manifest.manifest_version} dataset_version={manifest.dataset_version} incident_count={manifest.incident_count}")

    try:
        progress_dir = live_runner.run_benchmark(
            evaluation_run_id=args.evaluation_run_id,
            evaluator_version=args.evaluator_version,
            retry_failed=args.retry_failed,
            enforce_frozen_source=args.enforce_frozen_source,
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
        print("ARGUS_E2E_BASELINE_V1 NOT created -- rerun this same command to resume.")
        return 1

    scored = [r for r in records if not r.evaluation_errors]
    errored = [r for r in records if r.evaluation_errors]
    print(f"\nAll {len(records)} manifest incidents have terminal records: {len(scored)} scored, {len(errored)} evaluation/provider failures.")
    if errored:
        print("Failed incidents:")
        for r in errored:
            print(f"  - {r.incident_id}: {r.evaluation_errors[0]}")

    # Fix 3: the comprehensive per-incident gate -- a fatal stop reason
    # (runner_safety_cap/unexpected_graph_end/forbidden_node_reached), a
    # missing/malformed audit, an incident/thread-ID mismatch, or a
    # "successful-looking" record paired with a non-success stop reason must
    # all block finalization outright, never be silently converted into an
    # ordinary scored/failed record.
    audits = live_runner.load_boundary_audits(args.evaluation_run_id, manifest)
    if audits is None:
        print("\nBLOCKED: boundary audit sidecars are missing for one or more incidents; refusing to finalize.")
        return 1
    thread_ids = live_runner.load_attempt_thread_ids(args.evaluation_run_id, manifest)
    audits_by_incident = {a.incident_id: a for a in audits}
    try:
        for record in records:
            validate_boundary_audit_for_terminal_record(
                record, audits_by_incident.get(record.incident_id),
                expected_thread_id=thread_ids.get(record.incident_id),
            )
    except BoundaryValidationError as error:
        print(f"\nBLOCKED: {error}")
        print("ARGUS_E2E_BASELINE_V1 NOT created -- a boundary-outcome invariant was violated.")
        return 1

    # Fix 2: the run's canonical corpus snapshot must still hold at the very
    # end, across every invocation/retry that happened in between.
    from app.core.config import get_settings as _get_settings_for_corpus_check
    from pymongo import MongoClient as _MongoClient

    _settings_for_corpus_check = _get_settings_for_corpus_check()
    _client_for_corpus_check = _MongoClient(_settings_for_corpus_check.mongodb_uri)
    _database_for_corpus_check = _client_for_corpus_check[_settings_for_corpus_check.mongodb_database]
    try:
        live_runner.verify_final_corpus_against_canonical(args.evaluation_run_id, _database_for_corpus_check)
    except CorpusSnapshotMismatchError as error:
        print(f"\nBLOCKED (final corpus check): {error}")
        print("ARGUS_E2E_BASELINE_V1 NOT created -- the corpus drifted since this run's canonical snapshot was established.")
        return 1

    identity = compute_static_corpus_identity()
    result = evaluate_records(
        records,
        evaluator_version=args.evaluator_version,
        evaluation_run_id=args.evaluation_run_id,
        dataset_version=manifest.dataset_version,
        corpus_identifier=identity.corpus_id,
        timestamp=live_runner.utc_now(),
        run_mode=args.run_mode,
    )
    summary = result.summary
    print(f"\nRoot-cause Hit@1: {summary.root_cause_hit_at_1} (scored_incident_count={summary.scored_incident_count}, evaluation_error_count={summary.evaluation_error_count})")
    print(f"Retrieval Hit@2: {summary.retrieval_hit_at_2}")
    print(f"Brier score: {summary.brier_score}  ECE: {summary.expected_calibration_error}")

    from app.core.config import get_settings

    settings = get_settings()
    execution_metadata = EvaluationExecutionMetadata(
        run_mode=args.run_mode,
        live_graph_executed=True,
        external_services_exercised=list(live_runner.EXTERNAL_SERVICES_EXERCISED),
        retrieval_mode="live_atlas_static",
        artifact_kind=args.run_mode,
    )
    metadata = build_run_metadata(
        evaluation_run_id=args.evaluation_run_id,
        timestamp=summary.timestamp,
        evaluator_version=args.evaluator_version,
        dataset_version=manifest.dataset_version,
        manifest_version=manifest.manifest_version,
        corpus_identifier=identity.corpus_id,
        model_provider_identifier=f"groq:{settings.groq_primary_model}|{settings.groq_fallback_model};embeddings:{settings.embedding_model}",
        retrieval_index_names={"vector_index": "knowledge_vector_index_v2", "text_index": "knowledge_text_index"},
        execution=execution_metadata,
    )

    try:
        paths = finalize_and_write_evaluation_run(
            DEFAULT_RUNS_DIR,
            run_mode=args.run_mode,
            records=result.scored_records,
            summary=summary,
            metadata=metadata,
        )
    except EvaluationRunAlreadyExistsError as error:
        print(f"\nBaseline artifact already exists for this evaluation_run_id: {error}")
        print("Choose a new --evaluation-run-id to record a new run; existing runs are never overwritten.")
        return 1

    print(f"\nFrozen artifact written: {paths['records']}")
    print(f"Baseline created: {summary.is_baseline}  Baseline locked: {'(see summary.json)' if args.run_mode == 'live_baseline' else 'N/A'}")
    print("M7.3 live benchmark COMPLETE.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
