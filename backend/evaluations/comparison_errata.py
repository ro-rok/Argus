"""M7.4 final correctness closure, Item 2 + Item 4: a separate, immutable
integrity addendum for the already-frozen `argus-e2e-causal-comparison-v1-live-run-1`
comparison bundle.

Never modifies any of the five frozen comparison artifacts
(`records.json`/`v1_summary.json`/`structured_summary.json`/
`paired_analysis.json`/`comparison_report.md`), the preserved progress/resume
directory, or any V1 baseline file -- everything here only reads what is
already there and hash-binds/re-derives from it, using the same
stage-validate-atomic-rename discipline as `evaluations.artifacts`/
`evaluations.errata`.

`compute_grounded_metrics()` is a pure function over already-loaded frozen
JSON dicts (`records.json` + `paired_analysis.json`'s `per_incident` list) --
it does not call `evaluations.causal_adapter.map_to_v1_label()` or
`app.agent.investigation.causal_grounding.validate_causal_grounding()` again.
That is deliberate: this comparison's `grounding_valid` values were computed
under the historical, now-superseded `ARGUS_CAUSAL_GROUNDING_V1` (weak)
contract at execution time. Re-running today's stricter
`ARGUS_CAUSAL_GROUNDING_V2` validator against these frozen records would
silently re-score them under a rule they were never evaluated against --
exactly the kind of retroactive re-interpretation this addendum must not do.
"""

import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path

from evaluations.metric_schemas import StrictEvaluationModel

DEFAULT_COMPARISON_ERRATA_DIR = Path(__file__).resolve().parent / "comparison_errata"
_EXPECTED_FILES = {"INTEGRITY.md", "integrity-manifest.json", "grounded-metrics.json"}

HISTORICAL_GROUNDING_CONTRACT_DESCRIPTION = (
    "ARGUS_CAUSAL_GROUNDING_V1 (weak, superseded): a populated causal assertion was considered "
    "grounded by any single non-contradicting evidence reference -- a 'context'-only reference was "
    "sufficient on its own to mark the assertion (and, if every populated field passed, the whole "
    "structured hypothesis) grounding-valid. This comparison run's persisted grounding_valid values "
    "were computed under this contract. The current production contract (ARGUS_CAUSAL_GROUNDING_V2) "
    "requires an explicit 'supports' reference for each populated primary assertion and applies to "
    "future runs only -- it is never applied retroactively to these frozen records."
)


class ComparisonErratumAlreadyExistsError(Exception):
    """Raised when a final comparison-errata directory for this run_id
    already exists. Never compare-and-overwrite, append, or delete."""


class ComparisonErratumValidationError(Exception):
    """Raised when the staged addendum fails validation. The staging
    directory is removed and the final directory is never created."""


# ---------------------------------------------------------------------------
# Item 2: grounded-metrics sidecar -- pure derivation from frozen JSON.
# ---------------------------------------------------------------------------


class GroundedMetricsSidecar(StrictEvaluationModel):
    comparison_run_id: str
    semantic_structured_numerator: int
    semantic_structured_denominator: int
    semantic_structured_rate: float
    grounded_structured_numerator: int
    grounded_structured_denominator: int
    grounded_structured_rate: float
    grounding_invalid_incident_ids: list[str]
    generation_failed_incident_ids: list[str]
    generation_degraded_incident_ids: list[str]
    semantic_unresolved_incident_ids: list[str]
    semantic_ambiguous_incident_ids: list[str]
    strict_grounding_contract_version: str
    historical_grounding_contract_description: str
    historical_records_modified: bool


def compute_grounded_metrics(
    *, comparison_run_id: str, records_payload: list[dict], paired_per_incident: list[dict], strict_grounding_contract_version: str,
) -> GroundedMetricsSidecar:
    """Pure aggregation over the frozen `records.json` + `paired_analysis.json`
    (`per_incident`) payloads already persisted for this comparison run.
    Reports the same historical `semantic_structured_rate` (9/24) the frozen
    `structured_summary.json` already carries as `root_cause_hit_at_1`, plus
    the new, separately-derived `grounded_structured_rate` -- a
    grounding-invalid record can never count toward the grounded numerator,
    even when it is semantically correct."""
    records_by_id = {r["incident_id"]: r for r in records_payload}
    scored = [p for p in paired_per_incident if p["category"] != "evaluation_error_excluded"]
    denominator = len(scored)

    semantic_correct_ids = sorted(p["incident_id"] for p in scored if p["structured_state"] == "correct")
    grounded_correct_ids = sorted(p["incident_id"] for p in scored if p["structured_state"] == "correct" and p["grounding_valid"])
    grounding_invalid_ids = sorted(
        inc_id for inc_id, r in records_by_id.items() if r.get("structured_causal_status") == "grounding_invalid"
    )
    generation_failed_ids = sorted(
        inc_id for inc_id, r in records_by_id.items() if r.get("structured_causal_status") == "generation_failed"
    )
    # No status distinct from "generation_failed" exists in this evaluator
    # version's structured_causal_status vocabulary -- reported as an
    # explicit, separately-named, verified-empty count rather than folded
    # into generation_failed_incident_ids.
    generation_degraded_ids: list[str] = []
    unresolved_ids = sorted(p["incident_id"] for p in scored if p["structured_provenance"] == "unresolved")
    ambiguous_ids = sorted(p["incident_id"] for p in scored if p["structured_provenance"] == "ambiguous")

    semantic_rate = (len(semantic_correct_ids) / denominator) if denominator else 0.0
    grounded_rate = (len(grounded_correct_ids) / denominator) if denominator else 0.0

    return GroundedMetricsSidecar(
        comparison_run_id=comparison_run_id,
        semantic_structured_numerator=len(semantic_correct_ids),
        semantic_structured_denominator=denominator,
        semantic_structured_rate=semantic_rate,
        grounded_structured_numerator=len(grounded_correct_ids),
        grounded_structured_denominator=denominator,
        grounded_structured_rate=grounded_rate,
        grounding_invalid_incident_ids=grounding_invalid_ids,
        generation_failed_incident_ids=generation_failed_ids,
        generation_degraded_incident_ids=generation_degraded_ids,
        semantic_unresolved_incident_ids=unresolved_ids,
        semantic_ambiguous_incident_ids=ambiguous_ids,
        strict_grounding_contract_version=strict_grounding_contract_version,
        historical_grounding_contract_description=HISTORICAL_GROUNDING_CONTRACT_DESCRIPTION,
        historical_records_modified=False,
    )


# ---------------------------------------------------------------------------
# Item 4: hash-bound integrity manifest.
# ---------------------------------------------------------------------------


class FileHashEntry(StrictEvaluationModel):
    name: str
    sha256: str
    size_bytes: int


class SourceManifestBinding(StrictEvaluationModel):
    source_manifest_file_sha256: str
    source_manifest_aggregate_sha256: str
    git_sha: str
    all_tracked: bool


class CorpusSnapshotBinding(StrictEvaluationModel):
    canonical_snapshot_sha256: str
    final_snapshot_sha256: str
    pre_post_equal: bool
    static_content_sha256: str
    embedding_sha256: str
    static_document_count: int
    total_document_count: int
    trusted_postmortem_count: int


class AdapterRulesBinding(StrictEvaluationModel):
    version: str
    sha256: str


class BoundaryAuditHash(StrictEvaluationModel):
    incident_id: str
    sha256: str


class GitBinding(StrictEvaluationModel):
    recorded_head_sha: str
    current_head_sha: str
    working_tree_clean_at_addendum_time: bool


class RuntimeBinding(StrictEvaluationModel):
    python_version: str
    platform: str
    dependency_lock_sha256: str | None


class ComparisonIntegrityManifest(StrictEvaluationModel):
    comparison_evaluator_version: str
    comparison_run_id: str
    artifact_hashes: list[FileHashEntry]
    source_manifest: SourceManifestBinding | None
    corpus: CorpusSnapshotBinding | None
    adapter_rules: AdapterRulesBinding
    boundary_audit_hashes: list[BoundaryAuditHash]
    aggregate_boundary_audit_digest: str | None
    git: GitBinding
    runtime: RuntimeBinding
    retrospective_chain_of_custody_limitation_acknowledged: bool
    historical_records_modified: bool


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_file(path: Path) -> FileHashEntry:
    data = path.read_bytes()
    return FileHashEntry(name=path.name, sha256=sha256_bytes(data), size_bytes=len(data))


def canonicalize_boundary_audit(payload: dict) -> dict:
    """Deterministic canonical form for one persisted `ExecutionBoundaryAudit`
    payload -- exactly the fields this addendum's aggregate digest is
    required to cover, nothing else."""
    return {
        "incident_id": payload["incident_id"],
        "thread_id": payload["thread_id"],
        "reached_nodes": list(payload["reached_nodes"]),
        "final_observed_node": payload["final_observed_node"],
        "stop_reason": payload["stop_reason"],
        "forbidden_nodes_observed": sorted(payload["forbidden_nodes_observed"]),
        "stream_step_count": payload["stream_step_count"],
        "safety_cap_fired": payload["safety_cap_fired"],
    }


def compute_aggregate_boundary_digest(audits_by_incident_id: dict[str, dict]) -> str:
    """Sorts by incident ID, canonicalizes each audit, serializes
    deterministically, and hashes the whole list once."""
    canonical_list = [canonicalize_boundary_audit(audits_by_incident_id[incident_id]) for incident_id in sorted(audits_by_incident_id)]
    serialized = json.dumps(canonical_list, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return sha256_bytes(serialized)


def compute_source_manifest_aggregate_sha256(file_hashes: list[dict]) -> str:
    """A content hash purely of the load-bearing file-hash list itself
    (path+sha256 pairs, sorted), independent of the wrapping JSON's own
    formatting or `git_sha` -- deliberately a different computation from
    `source_manifest_file_sha256` (the raw persisted file's own hash)."""
    canonical = sorted(({"path": h["path"], "sha256": h["sha256"]} for h in file_hashes), key=lambda h: h["path"])
    serialized = json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return sha256_bytes(serialized)


# ---------------------------------------------------------------------------
# Item 5: latency disclosure -- derived ratios only, no causal attribution.
# ---------------------------------------------------------------------------


class LatencyComparison(StrictEvaluationModel):
    baseline_p50_ms: float
    baseline_p95_ms: float
    comparison_p50_ms: float
    comparison_p95_ms: float
    p50_ratio: float
    p95_ratio: float
    baseline_average_evidence_rounds: float
    comparison_average_evidence_rounds: float


def compute_latency_comparison(
    *, baseline_p50_ms: float, baseline_p95_ms: float, comparison_p50_ms: float, comparison_p95_ms: float,
    baseline_average_evidence_rounds: float, comparison_average_evidence_rounds: float,
) -> LatencyComparison:
    """Deterministic ratios only -- computed directly from the two frozen
    record sets' own `investigation_latency_ms`/`evidence_rounds` fields
    (via the project's existing `evaluations.metrics.latency_percentiles()`/
    `evidence_round_stats()`), never re-measured or re-run."""
    return LatencyComparison(
        baseline_p50_ms=baseline_p50_ms, baseline_p95_ms=baseline_p95_ms,
        comparison_p50_ms=comparison_p50_ms, comparison_p95_ms=comparison_p95_ms,
        p50_ratio=comparison_p50_ms / baseline_p50_ms, p95_ratio=comparison_p95_ms / baseline_p95_ms,
        baseline_average_evidence_rounds=baseline_average_evidence_rounds,
        comparison_average_evidence_rounds=comparison_average_evidence_rounds,
    )


def render_latency_section(latency: LatencyComparison) -> list[str]:
    """Renders the Item-5-required disclosure wording -- states the observed
    regression and the evidence-round change, explicitly refuses to assign
    single-factor causation, and points decomposition at a later milestone."""
    lines = [
        "## Latency disclosure",
        "",
        "### Historical V1 baseline",
        "",
        f"- P50 ≈ {latency.baseline_p50_ms:,.1f} ms",
        f"- P95 ≈ {latency.baseline_p95_ms:,.1f} ms",
        "",
        "### Structured comparison",
        "",
        f"- P50 ≈ {latency.comparison_p50_ms:,.1f} ms",
        f"- P95 ≈ {latency.comparison_p95_ms:,.1f} ms",
        "",
        "### Ratios (calculated directly from the two frozen record sets above)",
        "",
        f"- P50 ratio ≈ {latency.p50_ratio:.2f}×",
        f"- P95 ratio ≈ {latency.p95_ratio:.2f}×",
        "",
        f"**The structured comparison exhibited an approximately threefold end-to-end latency increase "
        f"relative to the historical V1 baseline.**",
        "",
        "**This comparison does not establish that structured causal generation alone caused the increase. "
        f"Average evidence rounds also increased materially, from approximately {latency.baseline_average_evidence_rounds:.2f} "
        f"in the historical baseline to approximately {latency.comparison_average_evidence_rounds:.2f} in the structured "
        "comparison. Provider latency, retry behavior, evidence-loop depth, and the additional structured-generation "
        "call must be decomposed separately.**",
        "",
        "Observed end-to-end performance regression requiring decomposition in M8 or a later dedicated performance milestone. "
        "The structured schema alone is not claimed to have caused the regression; the extra LLM call is not claimed to "
        "account for the entire regression; this comparison does not prove production latency will always triple.",
        "",
    ]
    return lines


# ---------------------------------------------------------------------------
# Atomic staging writer -- same discipline as evaluations.errata/.artifacts.
# ---------------------------------------------------------------------------


def _validate_run_id(run_id: str) -> None:
    import re

    if not run_id or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", run_id):
        raise ComparisonErratumValidationError(f"run_id {run_id!r} is not a safe path component")


def write_comparison_erratum(
    comparison_errata_dir: Path,
    *,
    run_id: str,
    integrity_markdown: str,
    manifest: ComparisonIntegrityManifest,
    grounded_metrics: GroundedMetricsSidecar,
) -> dict[str, Path]:
    """Stages `INTEGRITY.md`/`integrity-manifest.json`/`grounded-metrics.json`
    in a private sibling directory, validates them (both JSON files re-parse
    through their real Pydantic models; exactly the three expected files are
    present; the manifest/sidecar both agree this run's historical records
    were not modified), and only then atomically renames the staging
    directory into `comparison_errata_dir/run_id`. Raises
    `ComparisonErratumAlreadyExistsError` if that directory already exists --
    never overwritten, appended to, or partially updated."""
    _validate_run_id(run_id)

    final_dir = comparison_errata_dir / run_id
    if final_dir.exists():
        raise ComparisonErratumAlreadyExistsError(f"comparison erratum for {run_id!r} already exists at {final_dir}")

    comparison_errata_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = comparison_errata_dir / f".{run_id}.staging-{uuid.uuid4().hex}"
    staging_dir.mkdir(parents=True, exist_ok=False)

    try:
        (staging_dir / "INTEGRITY.md").write_text(integrity_markdown, encoding="utf-8", newline="\n")

        manifest_json = json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        json.loads(manifest_json)  # validate round-trip before writing
        (staging_dir / "integrity-manifest.json").write_text(manifest_json, encoding="utf-8", newline="\n")

        grounded_json = json.dumps(grounded_metrics.model_dump(mode="json"), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        json.loads(grounded_json)
        (staging_dir / "grounded-metrics.json").write_text(grounded_json, encoding="utf-8", newline="\n")

        _validate_staged(staging_dir, expected_run_id=run_id)
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    try:
        os.rename(staging_dir, final_dir)
    except FileExistsError as error:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise ComparisonErratumAlreadyExistsError(f"comparison erratum for {run_id!r} already exists at {final_dir}") from error
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    return {
        "integrity": final_dir / "INTEGRITY.md",
        "manifest": final_dir / "integrity-manifest.json",
        "grounded_metrics": final_dir / "grounded-metrics.json",
    }


def _validate_staged(staging_dir: Path, *, expected_run_id: str) -> None:
    from pydantic import ValidationError

    actual = {p.name for p in staging_dir.iterdir()}
    if actual != _EXPECTED_FILES:
        raise ComparisonErratumValidationError(f"staging directory contains {sorted(actual)}, expected exactly {sorted(_EXPECTED_FILES)}")

    if not (staging_dir / "INTEGRITY.md").read_text(encoding="utf-8").strip():
        raise ComparisonErratumValidationError("INTEGRITY.md must be non-empty text")

    try:
        raw_manifest = json.loads((staging_dir / "integrity-manifest.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ComparisonErratumValidationError(f"integrity-manifest.json is not valid JSON: {error}") from error
    try:
        parsed_manifest = ComparisonIntegrityManifest(**raw_manifest)
    except ValidationError as error:
        raise ComparisonErratumValidationError(f"integrity-manifest.json failed schema validation: {error}") from error

    try:
        raw_grounded = json.loads((staging_dir / "grounded-metrics.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ComparisonErratumValidationError(f"grounded-metrics.json is not valid JSON: {error}") from error
    try:
        parsed_grounded = GroundedMetricsSidecar(**raw_grounded)
    except ValidationError as error:
        raise ComparisonErratumValidationError(f"grounded-metrics.json failed schema validation: {error}") from error

    if parsed_manifest.comparison_run_id != expected_run_id:
        raise ComparisonErratumValidationError("integrity-manifest.json comparison_run_id does not match the expected run id")
    if parsed_grounded.comparison_run_id != expected_run_id:
        raise ComparisonErratumValidationError("grounded-metrics.json comparison_run_id does not match the expected run id")
    if parsed_manifest.historical_records_modified or parsed_grounded.historical_records_modified:
        raise ComparisonErratumValidationError("this addendum must never claim historical_records_modified=True")
