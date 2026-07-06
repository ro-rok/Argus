"""M7.2 Phase 7 (+ M7.2 correction pass, Fix 1 + Fix 3, + M7.2 final correction
pass, Fix 1): immutable, whole-run-atomic evaluation-run artifact generation.

M7.2 correction pass, Fix 1 -- whole-run atomicity
-----------------------------------------------------
The original implementation wrote `records.json` / `summary.json` /
`report.md` individually into the final run directory, each file atomic on
its own. That is not enough: it allowed overwriting an existing run ID,
a partially-committed run if a later file failed to write, and a
mixed-version directory if stale files from an earlier attempt remained.

M7.2 final correction pass, Fix 1 -- persisted baseline report consistency
-----------------------------------------------------------------------------
A residual defect in the Fix 3 baseline-locking flow: nothing stopped a caller
from rendering `report.md` off the pre-persistence summary
(`is_baseline=True, baseline_locked=False`) and then handing that stale
string to `finalize_and_write_evaluation_run()`, which persisted a *locked*
copy of the summary alongside it -- an immutable, self-contradictory run
(`summary.json` says `baseline_locked=true`, `report.md` says `Baseline
locked: False`). `finalize_and_write_evaluation_run()` no longer accepts a
pre-rendered report string at all: it builds `summary_to_persist` first, then
renders the report from that exact object via a `report_renderer` callable
(defaulting to `evaluations.report.render_report`), so the two artifacts can
never disagree about the finalized state. `validate_staged_run_directory()`
also now cross-checks the staged report's identity lines (run ID, evaluator
version, `is_baseline`, `baseline_locked`, dataset/corpus identity, and the
three incident counts) against the staged, re-parsed summary -- exact-line
matching, not general Markdown parsing -- as an independent, defense-in-depth
proof that the two files agree.

A completed run is now an immutable THREE-FILE UNIT, written and validated
entirely inside a private staging directory, then made visible with exactly
one atomic directory rename:

  runs_dir/<evaluation_run_id>/                      <- final, immutable
  runs_dir/.<evaluation_run_id>.staging-<random>/    <- private, transient

1. Validate `evaluation_run_id` is a safe path component.
2. If the final directory already exists, raise
   `EvaluationRunAlreadyExistsError` -- never compare-and-overwrite, append,
   partially update, or delete the existing directory. This applies uniformly
   to fixture runs, non-baseline live runs, AND baseline runs: the baseline is
   not "more protected" than other runs, it is IMPOSSIBLE to overwrite, same
   as every other run.
3. Create a unique staging directory as a *sibling* of the final directory
   (never inside it).
4. Write all three artifacts into staging.
5. Re-parse everything just written back through the real Pydantic models
   (`IncidentEvaluationRecord`, `EvaluationRunSummary`, `RunMetadata`) and
   cross-check identity (run ID, evaluator version, record count, scored/error
   count arithmetic) and directory contents (exactly the three expected
   files, nothing else).
6. On any failure at any point before the rename, the staging directory is
   removed and the final directory is never created or touched.
7. Only after every check passes: one atomic `os.rename()` from staging to
   final. Readers can never observe a partially-written run.

M7.2 correction pass, Fix 3 -- baseline lock semantics
-----------------------------------------------------
`finalize_and_write_evaluation_run()` is the only code path that may persist
`baseline_locked=True`. It re-validates the run-mode/evaluator-version
invariant independently of `evaluations.engine.evaluate_records()` (defense in
depth), and for `run_mode == "live_baseline"` only, builds a *locked* copy of
the summary immediately before staging -- so a reader can only ever observe
`baseline_locked=True` on a directory that was already fully validated and
atomically committed. If staging/validation/rename fails for any reason, that
locked copy was never persisted anywhere, so "locked" was never true from any
reader's perspective. A duplicate write attempt against an existing baseline
directory raises `EvaluationRunAlreadyExistsError` exactly like any other run.

No live provider or infrastructure is touched here. `build_run_metadata()`
reads only local, already-available information (git, the current process) --
it never makes a network call.
"""

import json
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Callable

from pydantic import Field, ValidationError

from evaluations.metric_schemas import StrictEvaluationModel
from evaluations.schemas import (
    NOT_AVAILABLE,
    RESERVED_BASELINE_EVALUATOR_VERSION,
    EvaluationRunMode,
    EvaluationRunSummary,
    IncidentEvaluationRecord,
    RunModeViolationError,
)

DEFAULT_RUNS_DIR = Path(__file__).resolve().parent / "runs"

_RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")

_EXPECTED_ARTIFACT_NAMES = {"records.json", "summary.json", "report.md"}

# Never write these keys (or anything resembling them) into an artifact, even
# if a caller's metadata dict happens to include them by mistake. Deliberately
# specific (not e.g. bare "token" or "uri") so legitimate report content --
# "token usage", "during the traffic spike" -- never false-positives.
_FORBIDDEN_METADATA_SUBSTRINGS = (
    "api_key", "apikey", "_secret", "password", "connection_string",
    "mongodb://", "mongodb+srv://", "redis://",
)


class EvaluationRunAlreadyExistsError(Exception):
    """Raised when a final run directory for this `evaluation_run_id` already
    exists. Applies uniformly to fixture/non-baseline/baseline runs -- never
    compare-and-overwrite, append, or delete."""


class EvaluationRunValidationError(Exception):
    """Raised when the staged run fails cross-file/schema validation. The
    staging directory is removed and the final directory is never created."""


class EvaluationExecutionMetadata(StrictEvaluationModel):
    """M7 post-baseline integrity pass, Part 4: explicit, typed description of
    *how* a run was actually executed, so `evaluations.report`'s Limitations
    section can be derived from data instead of a single hardcoded paragraph
    that (as `ARGUS_E2E_BASELINE_V1` proved) silently goes stale the moment an
    offline-fixture-only assumption stops being true.

    Optional on `RunMetadata` (defaults to `None`) -- every caller that
    predates this field (including whatever produced the already-frozen
    `ARGUS_E2E_BASELINE_V1` artifact) is unaffected; `evaluations.report`
    falls back to the original M7.2-era wording when `execution` is absent,
    so an already-persisted report's bytes are never retroactively describable
    differently by this same renderer.
    """

    run_mode: EvaluationRunMode
    live_graph_executed: bool
    external_services_exercised: list[str] = Field(default_factory=list)
    retrieval_mode: str
    artifact_kind: str


class RunMetadata(StrictEvaluationModel):
    evaluation_run_id: str
    timestamp: str
    evaluator_version: str
    dataset_version: str
    manifest_version: str
    corpus_identifier: str
    git_commit_sha: str
    model_provider_identifier: str
    retrieval_index_names: dict
    confidence_policy_identifier: str
    execution: EvaluationExecutionMetadata | None = None


def _git_commit_sha(repo_root: Path) -> str:
    import subprocess

    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(repo_root), capture_output=True, text=True, timeout=5, check=False
        )
        sha = result.stdout.strip()
        return sha if result.returncode == 0 and sha else NOT_AVAILABLE
    except Exception:
        return NOT_AVAILABLE


def build_run_metadata(
    *,
    evaluation_run_id: str,
    timestamp: str,
    evaluator_version: str,
    dataset_version: str,
    manifest_version: str,
    corpus_identifier: str,
    repo_root: Path | None = None,
    model_provider_identifier: str = NOT_AVAILABLE,
    retrieval_index_names: dict | None = None,
    confidence_policy_identifier: str = "deterministic_confidence_v1",
    execution: EvaluationExecutionMetadata | None = None,
) -> RunMetadata:
    repo_root = repo_root if repo_root is not None else Path(__file__).resolve().parents[2]
    return RunMetadata(
        evaluation_run_id=evaluation_run_id,
        timestamp=timestamp,
        evaluator_version=evaluator_version,
        dataset_version=dataset_version,
        manifest_version=manifest_version,
        corpus_identifier=corpus_identifier,
        git_commit_sha=_git_commit_sha(repo_root),
        model_provider_identifier=model_provider_identifier,
        retrieval_index_names=retrieval_index_names or {"vector_index": NOT_AVAILABLE, "text_index": NOT_AVAILABLE},
        confidence_policy_identifier=confidence_policy_identifier,
        execution=execution,
    )


def _assert_no_secrets(serialized: str, *, artifact_name: str) -> None:
    lowered = serialized.lower()
    for forbidden in _FORBIDDEN_METADATA_SUBSTRINGS:
        if forbidden in lowered:
            raise ValueError(f"Refusing to write {artifact_name}: serialized content contains forbidden substring {forbidden!r}")


def _atomic_write_text(path: Path, content: str, *, artifact_name: str) -> None:
    """Write-temp-validate-replace *within* the staging directory -- an inner
    layer of defense; the outer, decisive atomicity guarantee is the final
    staging->run_dir rename in `write_evaluation_run()`."""
    _assert_no_secrets(content, artifact_name=artifact_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(content, encoding="utf-8", newline="\n")
    if temp_path.read_text(encoding="utf-8") != content:
        temp_path.unlink(missing_ok=True)
        raise IOError(f"Temp-file validation failed for {artifact_name}; aborting write")
    os.replace(temp_path, path)


def _atomic_write_json(path: Path, data, *, artifact_name: str) -> None:
    serialized = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True)
    json.loads(serialized)  # validate serialization round-trips before writing
    _atomic_write_text(path, serialized + "\n", artifact_name=artifact_name)


def run_directory(evaluation_run_id: str, *, runs_dir: Path = DEFAULT_RUNS_DIR) -> Path:
    return runs_dir / evaluation_run_id


def _validate_run_id(evaluation_run_id: str) -> None:
    if not evaluation_run_id or not _RUN_ID_PATTERN.fullmatch(evaluation_run_id):
        raise EvaluationRunValidationError(
            f"evaluation_run_id {evaluation_run_id!r} is not a safe path component "
            "(must be non-empty, start with an alphanumeric, and contain only "
            "letters/digits/underscore/dot/hyphen)"
        )


def _staging_directory(runs_dir: Path, evaluation_run_id: str) -> Path:
    return runs_dir / f".{evaluation_run_id}.staging-{uuid.uuid4().hex}"


def _expected_report_identity_lines(summary: EvaluationRunSummary) -> list[str]:
    """The exact identity lines `report.py::_identity_section()` renders for
    a given summary. Used both by the renderer and by
    `validate_staged_run_directory()`'s cross-file check (M7.2 final
    correction pass, Fix 1) -- deliberately exact-line matching, never general
    Markdown parsing."""
    return [
        f"- **Evaluation run ID:** {summary.evaluation_run_id}",
        f"- **Evaluator version:** {summary.evaluator_version}",
        f"- **Is baseline:** {summary.is_baseline}",
        f"- **Baseline locked:** {summary.baseline_locked}",
        f"- **Dataset version:** {summary.dataset_version}",
        f"- **Corpus identifier:** {summary.corpus_identifier}",
        f"- **Incident count:** {summary.incident_count}",
        f"- **Scored incident count:** {summary.scored_incident_count}",
        f"- **Evaluation error count:** {summary.evaluation_error_count}",
    ]


def validate_staged_run_directory(
    staging_dir: Path,
    *,
    expected_run_id: str,
    expected_evaluator_version: str,
) -> None:
    """Re-parses every staged artifact through the real Pydantic models and
    cross-checks identity. Raises `EvaluationRunValidationError` on any
    mismatch. Called by `write_evaluation_run()` before the commit rename, and
    directly by tests to exercise each failure mode against a hand-built
    staging directory."""
    actual_names = {p.name for p in staging_dir.iterdir()}
    if actual_names != _EXPECTED_ARTIFACT_NAMES:
        raise EvaluationRunValidationError(
            f"staging directory contains {sorted(actual_names)}, expected exactly {sorted(_EXPECTED_ARTIFACT_NAMES)}"
        )

    records_path = staging_dir / "records.json"
    summary_path = staging_dir / "summary.json"
    report_path = staging_dir / "report.md"

    try:
        raw_records = json.loads(records_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise EvaluationRunValidationError(f"records.json is not valid JSON: {error}") from error
    try:
        parsed_records = [IncidentEvaluationRecord(**entry) for entry in raw_records]
    except ValidationError as error:
        raise EvaluationRunValidationError(f"records.json failed IncidentEvaluationRecord validation: {error}") from error

    try:
        raw_summary_doc = json.loads(summary_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise EvaluationRunValidationError(f"summary.json is not valid JSON: {error}") from error
    if "metadata" not in raw_summary_doc or "summary" not in raw_summary_doc:
        raise EvaluationRunValidationError("summary.json must contain top-level 'metadata' and 'summary' keys")
    try:
        parsed_metadata = RunMetadata(**raw_summary_doc["metadata"])
    except ValidationError as error:
        raise EvaluationRunValidationError(f"summary.json 'metadata' failed RunMetadata validation: {error}") from error
    try:
        parsed_summary = EvaluationRunSummary(**raw_summary_doc["summary"])
    except ValidationError as error:
        raise EvaluationRunValidationError(f"summary.json 'summary' failed EvaluationRunSummary validation: {error}") from error

    report_text = report_path.read_text(encoding="utf-8")
    if not report_text.strip():
        raise EvaluationRunValidationError("report.md must be non-empty text")

    # M7.2 final correction pass, Fix 1: the report must describe the same
    # finalized state as the parsed summary -- exact-line checks only, never
    # general Markdown parsing.
    report_lines = set(report_text.splitlines())
    for expected_line in _expected_report_identity_lines(parsed_summary):
        if expected_line not in report_lines:
            raise EvaluationRunValidationError(
                f"report.md is missing or disagrees with an expected identity line: {expected_line!r}"
            )

    run_ids = {expected_run_id, parsed_summary.evaluation_run_id, parsed_metadata.evaluation_run_id}
    run_ids.update(r.evaluation_run_id for r in parsed_records)
    if len(run_ids) > 1:
        raise EvaluationRunValidationError(f"evaluation_run_id mismatch across path/metadata/summary/records: {sorted(run_ids)}")

    evaluator_versions = {expected_evaluator_version, parsed_summary.evaluator_version, parsed_metadata.evaluator_version}
    evaluator_versions.update(r.evaluator_version for r in parsed_records)
    if len(evaluator_versions) > 1:
        raise EvaluationRunValidationError(f"evaluator_version mismatch across metadata/summary/records: {sorted(evaluator_versions)}")

    if len(parsed_records) != parsed_summary.incident_count:
        raise EvaluationRunValidationError(
            f"record count ({len(parsed_records)}) does not equal summary.incident_count ({parsed_summary.incident_count})"
        )

    if parsed_summary.scored_incident_count + parsed_summary.evaluation_error_count != parsed_summary.incident_count:
        raise EvaluationRunValidationError(
            "summary.scored_incident_count + summary.evaluation_error_count must equal summary.incident_count"
        )
    actual_error_count = sum(1 for r in parsed_records if r.evaluation_errors)
    if actual_error_count != parsed_summary.evaluation_error_count:
        raise EvaluationRunValidationError(
            f"summary.evaluation_error_count ({parsed_summary.evaluation_error_count}) does not match the number of "
            f"records with a non-empty evaluation_errors list ({actual_error_count})"
        )


def write_evaluation_run(
    runs_dir: Path,
    *,
    records: list[IncidentEvaluationRecord],
    summary: EvaluationRunSummary,
    metadata: RunMetadata,
    report_markdown: str,
) -> dict[str, Path]:
    """Stage, validate, and atomically commit one complete evaluation run.

    Accepts only the real typed models -- never arbitrary dictionaries -- as
    the primary API (M7.2 correction pass, Fix 1). `summary.evaluation_run_id`
    is the run's identity; it must already match `metadata.evaluation_run_id`
    and every `records[i].evaluation_run_id` (checked during staging
    validation, not assumed).

    Raises `EvaluationRunAlreadyExistsError` if the final directory already
    exists (never overwritten, appended to, or partially updated) and
    `EvaluationRunValidationError` if staged content fails cross-file
    validation (the staging directory is removed in both failure cases).

    M7.2 correction pass, Fix 3: this is the general, "mutable-looking" public
    entry point, and it deliberately refuses `summary.baseline_locked=True` --
    that value may only ever be produced by
    `finalize_and_write_evaluation_run()`, immediately before staging, via the
    internal `_stage_and_commit()`. This closes the gap where a caller could
    otherwise hand-construct an already-locked summary and persist it through
    this general path without going through the one narrow finalize function.
    """
    if summary.baseline_locked:
        raise RunModeViolationError(
            "write_evaluation_run() refuses summary.baseline_locked=True -- baseline locking may only be "
            "produced by evaluations.artifacts.finalize_and_write_evaluation_run()"
        )
    return _stage_and_commit(runs_dir, records=records, summary=summary, metadata=metadata, report_markdown=report_markdown)


def _stage_and_commit(
    runs_dir: Path,
    *,
    records: list[IncidentEvaluationRecord],
    summary: EvaluationRunSummary,
    metadata: RunMetadata,
    report_markdown: str,
) -> dict[str, Path]:
    """The actual stage-validate-commit implementation, shared by
    `write_evaluation_run()` and `finalize_and_write_evaluation_run()`. Not
    part of the public API -- callers must go through one of those two
    entry points, which enforce the baseline-lock invariants above."""
    evaluation_run_id = summary.evaluation_run_id
    _validate_run_id(evaluation_run_id)

    final_dir = runs_dir / evaluation_run_id
    if final_dir.exists():
        raise EvaluationRunAlreadyExistsError(f"evaluation run {evaluation_run_id!r} already exists at {final_dir}")

    runs_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = _staging_directory(runs_dir, evaluation_run_id)
    staging_dir.mkdir(parents=True, exist_ok=False)

    try:
        records_payload = [r.model_dump(mode="json") for r in records]
        summary_payload = summary.model_dump(mode="json")
        metadata_payload = metadata.model_dump(mode="json")

        _atomic_write_json(staging_dir / "records.json", records_payload, artifact_name="records.json")
        _atomic_write_json(
            staging_dir / "summary.json",
            {"metadata": metadata_payload, "summary": summary_payload},
            artifact_name="summary.json",
        )
        _atomic_write_text(staging_dir / "report.md", report_markdown, artifact_name="report.md")

        validate_staged_run_directory(
            staging_dir, expected_run_id=evaluation_run_id, expected_evaluator_version=summary.evaluator_version
        )
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    try:
        os.rename(staging_dir, final_dir)
    except FileExistsError as error:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise EvaluationRunAlreadyExistsError(f"evaluation run {evaluation_run_id!r} already exists at {final_dir}") from error
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    return {
        "records": final_dir / "records.json",
        "summary": final_dir / "summary.json",
        "report": final_dir / "report.md",
    }


def _enforce_run_mode_invariant(run_mode: EvaluationRunMode, evaluator_version: str) -> None:
    """Independent (defense-in-depth) re-check of the same invariant
    `evaluations.engine.evaluate_records()` enforces -- see the module
    docstring's Fix 3 section."""
    if run_mode == "offline_fixture" and evaluator_version == RESERVED_BASELINE_EVALUATOR_VERSION:
        raise RunModeViolationError(
            f"run_mode='offline_fixture' may never use the reserved evaluator_version {RESERVED_BASELINE_EVALUATOR_VERSION!r}"
        )
    if run_mode == "live_baseline" and evaluator_version != RESERVED_BASELINE_EVALUATOR_VERSION:
        raise RunModeViolationError(
            f"run_mode='live_baseline' requires evaluator_version == {RESERVED_BASELINE_EVALUATOR_VERSION!r}, got {evaluator_version!r}"
        )
    if run_mode == "live_nonbaseline" and evaluator_version == RESERVED_BASELINE_EVALUATOR_VERSION:
        raise RunModeViolationError(
            f"run_mode='live_nonbaseline' may never use the reserved evaluator_version {RESERVED_BASELINE_EVALUATOR_VERSION!r}"
        )


ReportRenderer = Callable[[EvaluationRunSummary, RunMetadata, list[IncidentEvaluationRecord]], str]


def finalize_and_write_evaluation_run(
    runs_dir: Path,
    *,
    run_mode: EvaluationRunMode,
    records: list[IncidentEvaluationRecord],
    summary: EvaluationRunSummary,
    metadata: RunMetadata,
    report_renderer: ReportRenderer | None = None,
) -> dict[str, Path]:
    """The only code path allowed to persist `baseline_locked=True`.

    M7.2 final correction pass, Fix 1: this function no longer accepts a
    pre-rendered `report_markdown` string. The original defect: a caller could
    render `report.md` from the pre-persistence summary
    (`is_baseline=True, baseline_locked=False`) and then have this function
    persist a *locked* copy of that same summary alongside that stale report
    -- producing an immutable, contradictory run
    (`summary.json: baseline_locked=true` next to `report.md: Baseline
    locked: False`). Rendering must happen from the exact object being
    persisted, not from whatever the caller rendered earlier.

    `summary` must already be the pre-persistence summary
    `evaluations.engine.evaluate_records(..., run_mode=run_mode)` produced
    (`is_baseline` set correctly for `run_mode`, `baseline_locked` always
    `False`). This function re-validates the run-mode/evaluator-version
    invariant independently, builds `summary_to_persist` (for
    `run_mode == "live_baseline"`, a locked copy), and only then renders the
    report from `summary_to_persist` -- via `report_renderer` if supplied
    (defaults to `evaluations.report.render_report`, imported lazily here to
    avoid a circular import with that module). If staging/validation/the
    commit rename fails for any reason, neither the locked summary nor the
    report rendered from it was ever persisted anywhere -- `baseline_locked=True`
    is only ever true, and only ever paired with a report that agrees, on an
    immutably-committed directory (`validate_staged_run_directory()` also
    cross-checks the staged report's identity lines against the staged
    summary independently, as defense in depth).
    """
    _enforce_run_mode_invariant(run_mode, summary.evaluator_version)

    if run_mode == "live_baseline":
        if summary.is_baseline is not True:
            raise RunModeViolationError("run_mode='live_baseline' requires summary.is_baseline=True")
        if summary.baseline_locked is not False:
            raise RunModeViolationError(
                "summary.baseline_locked must be False prior to finalization -- "
                "locking is this function's job, not the caller's"
            )
        summary_to_persist = EvaluationRunSummary.model_validate(
            {**summary.model_dump(mode="python"), "is_baseline": True, "baseline_locked": True}
        )
    else:
        if summary.is_baseline or summary.baseline_locked:
            raise RunModeViolationError(f"run_mode={run_mode!r} must not carry is_baseline/baseline_locked=True")
        summary_to_persist = summary

    if report_renderer is None:
        from evaluations.report import render_report as report_renderer  # local import: breaks the artifacts<->report cycle

    report_markdown = report_renderer(summary_to_persist, metadata, records)

    return _stage_and_commit(
        runs_dir, records=records, summary=summary_to_persist, metadata=metadata, report_markdown=report_markdown
    )
