"""M7.3 live benchmark runner, hardened by the M7 post-baseline integrity pass.

Drives the real, unmodified compiled LangGraph investigation graph
(`app.agent.investigation.graph.graph`) through its public
`.stream(state, config, stream_mode="updates")` generator API for each frozen
manifest incident, stopping consumption at the frozen M7 execution boundary
(ARGUS_E2E_EVALUATION_V1.md Section 5) -- before `execute_report`,
`verify_recovery`, `draft_postmortem`, or `update_knowledge_base` ever run, on
either path. The actual stop/forbidden-node logic now lives in
`evaluations.boundary.consume_bounded_stream()` (machine-verifiable, unit
tested against synthetic fake streams with zero graph/provider dependency) --
this module only supplies the real `graph.stream(...)` iterable and persists
the result.

**Everything in this module post-dates, and never touches, the already-frozen
`ARGUS_E2E_BASELINE_V1` artifact** at
`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/`. It hardens
*future* runs only:

* Part 5 -- full-content corpus snapshotting (`evaluations.corpus`) replaces
  the M7.3-era doc_id/trust-only check for future runs, with pre/post
  drift-blocking before finalization.
* Part 6 -- every incident gets a persisted `ExecutionBoundaryAudit` sidecar
  (`evaluations.boundary`), independent of the frozen `IncidentEvaluationRecord`
  schema.
* Part 7 -- every failed incident additionally gets a typed
  `EvaluationExecutionError` sidecar (`evaluations.error_classification`) for
  diagnosis, without changing the frozen record's `evaluation_errors` string
  format.
* Part 8 -- resumable runs now preserve their original `started_at` across
  invocations, append (never replace) an `invocations` history, preserve
  per-incident retry lineage, and are protected by an exclusive run lock.

Retrieval isolation: swaps `app.agent.investigation.retrieval`'s module-level
`knowledge_repository` singleton for the eval-only, source-type-restricted
live Atlas repository (`evaluations.live_retrieval.build_live_static_knowledge_repository`)
for the duration of the run -- the same monkeypatch pattern
`backend/tests/conftest.py` already uses for other module-level singletons.

Thread isolation: every incident (and every retry attempt) gets a brand-new,
never-reused LangGraph thread_id (`eval-<run_id>-<incident_id>-<random>`).
"""

import json
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from evaluations import attempts
from evaluations.boundary import (
    EvaluationBoundaryViolation,
    ExecutionBoundaryAudit,
    consume_bounded_stream,
    validate_boundary_audit_for_terminal_record,
)
from evaluations.corpus import (
    CorpusSnapshotMismatchError,
    FullCorpusSnapshot,
    assert_snapshots_match,
    compute_expected_static_content_sha256,
    compute_full_corpus_snapshot,
    compute_static_corpus_identity,
    require_canonical_corpus_snapshot,
)
from evaluations.error_classification import EvaluationExecutionError, classify_execution_error
from evaluations.live_retrieval import (
    build_live_static_knowledge_repository,
    fetch_all_knowledge_documents_for_snapshot,
    record_retrieval_mode_metadata,
)
from evaluations.manifest import EvaluationManifest, ManifestIncident, load_manifest
from evaluations.normalization import load_category_rules, load_root_cause_rules
from evaluations.schemas import IncidentEvaluationRecord
from evaluations.scoring import score_hypothesis
from evaluations.source_manifest import capture_and_require_frozen_source

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_INCIDENTS_PATH = REPO_ROOT / "data" / "synthetic" / "incidents.json"
PROGRESS_ROOT = Path(__file__).resolve().parent / "runs"

# M7 final integrity closure, Fix 1 (future-run requirement): every file whose
# content genuinely affects what a live run produces or how it is scored.
# Passed to `evaluations.source_manifest.capture_and_require_frozen_source()`
# when `run_benchmark(enforce_frozen_source=True)` -- never applies
# retroactively to `ARGUS_E2E_BASELINE_V1`, only to future immutable runs that
# opt in (e.g. the M7.4 comparison benchmark).
LOAD_BEARING_SOURCE_PATHS = [
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "graph.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "nodes.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "state.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "schemas.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "routing.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "retrieval.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "tools.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "causal_schemas.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "causal_grounding.py",
    REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "evidence_identity.py",
    REPO_ROOT / "backend" / "app" / "domain" / "confidence.py",
    REPO_ROOT / "backend" / "evaluations" / "live_runner.py",
    REPO_ROOT / "backend" / "evaluations" / "boundary.py",
    REPO_ROOT / "backend" / "evaluations" / "corpus.py",
    REPO_ROOT / "backend" / "evaluations" / "attempts.py",
    REPO_ROOT / "backend" / "evaluations" / "error_classification.py",
    REPO_ROOT / "backend" / "evaluations" / "manifest.py",
    REPO_ROOT / "backend" / "evaluations" / "normalization.py",
    REPO_ROOT / "backend" / "evaluations" / "scoring.py",
    REPO_ROOT / "backend" / "evaluations" / "engine.py",
    REPO_ROOT / "backend" / "evaluations" / "metrics.py",
    REPO_ROOT / "backend" / "evaluations" / "calibration.py",
    REPO_ROOT / "backend" / "evaluations" / "calibration_metrics.py",
    REPO_ROOT / "backend" / "evaluations" / "provenance.py",
    REPO_ROOT / "backend" / "evaluations" / "failure_taxonomy.py",
    REPO_ROOT / "backend" / "evaluations" / "thresholds.py",
    REPO_ROOT / "backend" / "evaluations" / "causal_adapter.py",
    REPO_ROOT / "backend" / "evaluations" / "causal_adapter_v1_contract.py",
    REPO_ROOT / "backend" / "evaluations" / "causal_adapter_v2.py",
    REPO_ROOT / "backend" / "evaluations" / "schemas.py",
    REPO_ROOT / "backend" / "evaluations" / "metric_schemas.py",
    REPO_ROOT / "backend" / "evaluations" / "artifacts.py",
    REPO_ROOT / "backend" / "evaluations" / "report.py",
    REPO_ROOT / "backend" / "evaluations" / "comparison_engine.py",
    REPO_ROOT / "backend" / "evaluations" / "comparisons.py",
    REPO_ROOT / "backend" / "evaluations" / "comparison_report.py",
    REPO_ROOT / "backend" / "evaluations" / "manifests" / "argus_e2e_manifest_v1.json",
    REPO_ROOT / "backend" / "evaluations" / "root_cause_normalization_rules_v1.json",
    REPO_ROOT / "backend" / "evaluations" / "category_normalization_rules_v1.json",
    REPO_ROOT / "backend" / "evaluations" / "root_cause_label_map_v1.json",
    REPO_ROOT / "data" / "synthetic" / "incidents.json",
    REPO_ROOT / "data" / "synthetic" / "runbooks.json",
    REPO_ROOT / "requirements.txt",
]

MAX_STREAM_STEPS = 40  # generous safety cap; the graph's structural max is ~19 node-chunks on any path

# Never persist a raw exception message verbatim -- these are the actual
# configured secret values in this process's environment (never their names),
# scrubbed out of any error text before it is classified/truncated/written.
_SECRET_ENV_VARS = ("GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3", "OPENAI_API_KEY", "MONGODB_URI", "REDIS_URL", "JWT_SECRET")

EXTERNAL_SERVICES_EXERCISED = ["groq", "openai_embeddings", "mongodb_atlas", "redis_checkpointer"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _redact_secrets(text: str) -> str:
    for var in _SECRET_ENV_VARS:
        value = os.getenv(var, "")
        if value and value in text:
            text = text.replace(value, f"[REDACTED:{var}]")
    return text


def _classify_error(error: Exception) -> str:
    """Unchanged since the M7.3 baseline run -- still the function that
    produced INC-002's frozen `evaluation_errors` string. Kept exactly as-is;
    see `evaluations.error_classification.classify_execution_error` for the
    new, additional, typed sidecar classification used for *future* runs'
    provenance detail only."""
    text = _redact_secrets(f"{type(error).__name__}: {error}")[:500]
    lowered = text.lower()
    if "groq" in lowered or "rate limit" in lowered or "rate_limit" in lowered or "429" in lowered:
        return f"groq_provider_error: {text}"
    if "openai" in lowered or "embedding" in lowered:
        return f"openai_provider_error: {text}"
    if "pymongo" in lowered or "mongo" in lowered:
        return f"mongo_error: {text}"
    if "redis" in lowered:
        return f"redis_error: {text}"
    return f"graph_execution_error: {text}"


def install_eval_retrieval_repository(database):
    """Swap the production module-level `knowledge_repository` singleton
    `app.agent.investigation.retrieval` reads at call time for the eval-only,
    static-source-restricted live repository, for the duration of the run.
    Returns `(original_repository, eval_repository)` so the caller can restore
    the original in a `finally` block."""
    from app.agent.investigation import retrieval as retrieval_module

    eval_repo = build_live_static_knowledge_repository(database)
    original = retrieval_module.knowledge_repository
    retrieval_module.knowledge_repository = eval_repo
    return original, eval_repo


def restore_retrieval_repository(original) -> None:
    from app.agent.investigation import retrieval as retrieval_module

    retrieval_module.knowledge_repository = original


def verify_live_corpus_matches_contract(database) -> dict:
    """Partial check (Defect 3): doc_id-set membership plus the `trusted`
    flag only -- does NOT compare `text`/`section`/`service`/`source_type`/
    `metadata`, and is only ever run once, before the benchmark. Kept for
    backward compatibility with the M7.3 baseline run's behavior. For a
    genuinely byte-for-byte, pre/post-verified check, see
    `capture_full_corpus_snapshot()` / `evaluations.corpus.assert_snapshots_match()`
    (Part 5), which `run_benchmark()` now uses for the actual isolation
    guarantee on future runs."""
    from evaluations.corpus import _build_static_chunk_records

    identity = compute_static_corpus_identity()
    expected_records, _, _ = _build_static_chunk_records(RAW_INCIDENTS_PATH.parent / "runbooks.json")
    expected_doc_ids = {r["doc_id"] for r in expected_records}

    collection = database["knowledge_chunks"]
    live_static_docs = list(collection.find({"source_type": {"$in": ["runbook", "architecture"]}}, {"doc_id": 1, "trusted": 1}))
    live_doc_ids = {d["doc_id"] for d in live_static_docs}
    untrusted = [d["doc_id"] for d in live_static_docs if not d.get("trusted", True)]

    if live_doc_ids != expected_doc_ids:
        missing = expected_doc_ids - live_doc_ids
        extra = live_doc_ids - expected_doc_ids
        raise RuntimeError(
            f"Live Atlas static corpus does not match the frozen corpus contract "
            f"({identity.corpus_id}): missing={sorted(missing)} extra={sorted(extra)}. "
            "Refusing to start the benchmark."
        )
    if untrusted:
        raise RuntimeError(f"Live Atlas static corpus contains untrusted documents: {untrusted}. Refusing to start the benchmark.")

    return {
        "corpus_id": identity.corpus_id,
        "static_chunk_count": identity.static_chunk_count,
        "source_document_count": identity.source_document_count,
        "live_static_doc_count": len(live_doc_ids),
    }


def verify_final_corpus_against_canonical(evaluation_run_id: str, database) -> FullCorpusSnapshot:
    """M7 final integrity closure, Fix 2: the last check before finalization
    -- captures one final live corpus snapshot and requires it to equal the
    canonical snapshot already established for this run (by the first
    invocation's `require_canonical_corpus_snapshot()` call), regardless of
    how many invocations/retries happened in between. Raises
    `evaluations.corpus.CorpusSnapshotMismatchError` on any mismatch."""
    progress_dir = progress_directory(evaluation_run_id)
    canonical_path = progress_dir / "canonical_corpus_snapshot.json"
    canonical = FullCorpusSnapshot(**_read_json(canonical_path))
    final_snapshot = capture_full_corpus_snapshot(database)
    assert_snapshots_match(canonical, final_snapshot)
    return final_snapshot


def capture_full_corpus_snapshot(database, *, expected_embedding_dimensions: int = 1536) -> FullCorpusSnapshot:
    """Part 5: the genuine byte-for-byte-capable corpus check -- fetches every
    document (full content, metadata, embedding) from the live
    `knowledge_chunks` collection and computes a `FullCorpusSnapshot`. Callers
    are expected to call this once before the benchmark and once after, and
    pass both to `evaluations.corpus.assert_snapshots_match()` before
    finalizing."""
    documents = fetch_all_knowledge_documents_for_snapshot(database)
    return compute_full_corpus_snapshot(documents, expected_embedding_dimensions=expected_embedding_dimensions)


def verify_full_corpus_matches_contract(snapshot: FullCorpusSnapshot) -> None:
    """Raises `RuntimeError` if the live static corpus's full-content hash
    does not match the frozen source's expected hash, or if any static
    document's embedding fails structural validation. This is the Part 5
    replacement for the doc_id-only contract check -- a same-`doc_id`
    document whose text/section/service/source_type silently differs now
    fails here instead of passing unnoticed."""
    expected_hash = compute_expected_static_content_sha256()
    if snapshot.static_content_sha256 != expected_hash:
        raise RuntimeError(
            f"Live Atlas static corpus content hash ({snapshot.static_content_sha256}) does not match "
            f"the frozen corpus contract's expected content hash ({expected_hash}). Refusing to start the benchmark."
        )
    if snapshot.embedding_validation_errors:
        raise RuntimeError(
            f"Live Atlas static corpus has invalid embeddings: {snapshot.embedding_validation_errors}. "
            "Refusing to start the benchmark."
        )


def _atomic_write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def progress_directory(evaluation_run_id: str) -> Path:
    return PROGRESS_ROOT / f".{evaluation_run_id}.progress"


# ---------------------------------------------------------------------------
# Part 8: exclusive run lock, with explicit, safe stale-lock recovery.
# ---------------------------------------------------------------------------


class ConcurrentRunError(Exception):
    """Raised when another live process already holds the exclusive run lock
    for this evaluation_run_id's progress directory."""


def _default_pid_is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # process exists, just owned by someone else
    except OSError:
        # Windows raises a generic OSError (e.g. WinError 87 "The parameter is
        # incorrect") for a nonexistent pid rather than a more specific
        # subclass -- empirically, a live pid's `os.kill(pid, 0)` succeeds
        # silently on this platform, so any other OSError here means "not
        # alive, or at least not verifiably alive" and it is safer to allow
        # stale-lock recovery than to wedge every future run behind a lock
        # from a process that no longer exists.
        return False
    return True


class RunLock:
    """An exclusive lock file (`progress_dir/.lock`), created with
    `O_CREAT|O_EXCL` so two processes racing to create it can never both
    succeed. If a lock file already exists, its recorded PID's liveness is
    checked (`pid_is_alive`, injectable for deterministic tests): a live PID
    means a genuine concurrent run and raises `ConcurrentRunError`; a dead PID
    means a stale lock from a crashed/killed process, which is safely and
    explicitly removed before retrying acquisition once."""

    def __init__(self, progress_dir: Path, *, pid_is_alive=_default_pid_is_alive):
        self.path = progress_dir / ".lock"
        self._pid_is_alive = pid_is_alive
        self._acquired = False

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._create_exclusive()
            self._acquired = True
            return
        except FileExistsError:
            pass
        self._handle_existing_lock()
        self._create_exclusive()
        self._acquired = True

    def _create_exclusive(self) -> None:
        fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"pid": os.getpid(), "acquired_at": utc_now()}))

    def _handle_existing_lock(self) -> None:
        try:
            existing = _read_json(self.path)
        except Exception:
            existing = {}
        pid = existing.get("pid")
        if pid is not None and self._pid_is_alive(pid):
            raise ConcurrentRunError(
                f"Another process (pid={pid}) already holds the run lock at {self.path}. "
                "Refusing to start a concurrent run against the same evaluation_run_id."
            )
        self.path.unlink(missing_ok=True)

    def release(self) -> None:
        if self._acquired:
            self.path.unlink(missing_ok=True)
            self._acquired = False

    def __enter__(self) -> "RunLock":
        self.acquire()
        return self

    def __exit__(self, *exc_info) -> None:
        self.release()


# ---------------------------------------------------------------------------
# Part 8: metadata / invocation-history persistence (started_at preserved).
# ---------------------------------------------------------------------------


def _load_or_init_metadata(progress_dir: Path, *, initial_payload: dict) -> dict:
    """Preserves `started_at` (and every other identity field) across
    resumed invocations -- only ever writes `initial_payload` (including a
    fresh `started_at`/empty `invocations` list) the very first time this
    evaluation_run_id's progress directory is used."""
    metadata_path = progress_dir / "metadata.json"
    if metadata_path.exists():
        return _read_json(metadata_path)
    payload = {**initial_payload, "started_at": utc_now(), "invocations": []}
    _atomic_write_json(metadata_path, payload)
    return payload


def _record_invocation(
    progress_dir: Path, metadata: dict, *, invocation_started_at: str, retry_failed: bool, completed_before: int, completed_after: int,
    invocation_id: str | None = None,
) -> str:
    """Returns the `invocation_id` used, so callers can reuse the exact same
    ID when committing per-incident attempts for this invocation (Fix 4)."""
    invocation_id = invocation_id or uuid.uuid4().hex
    invocation = {
        "invocation_id": invocation_id,
        "started_at": invocation_started_at,
        "finished_at": utc_now(),
        "retry_failed": retry_failed,
        "process_id": os.getpid(),
        "completed_before": completed_before,
        "completed_after": completed_after,
    }
    metadata = dict(metadata)
    metadata["invocations"] = [*metadata.get("invocations", []), invocation]
    metadata["finished_at"] = invocation["finished_at"]
    _atomic_write_json(progress_dir / "metadata.json", metadata)
    return invocation_id


# ---------------------------------------------------------------------------
# Per-incident execution.
# ---------------------------------------------------------------------------


@dataclass
class IncidentRunOutcome:
    record: IncidentEvaluationRecord
    audit: ExecutionBoundaryAudit
    execution_error: EvaluationExecutionError | None


def _run_and_score_one_incident(
    *,
    incident: ManifestIncident,
    raw_incident: dict,
    evaluation_run_id: str,
    evaluator_version: str,
    root_cause_rules: dict,
    category_rules: dict,
) -> IncidentRunOutcome:
    from app.agent.investigation.graph import graph
    from app.agent.investigation.state import initial_state

    thread_id = f"eval-{evaluation_run_id}-{incident.incident_id}-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    state_in = initial_state(
        raw_incident["alert_text"], raw_incident["service"], raw_incident["symptoms"], incident_id=incident.incident_id
    )

    evaluation_errors: list[str] = []
    execution_error: EvaluationExecutionError | None = None
    start = time.monotonic()
    try:
        stream_result = consume_bounded_stream(
            graph.stream(state_in, config, stream_mode="updates"),
            incident_id=incident.incident_id,
            thread_id=thread_id,
            initial_state=state_in,
            max_steps=MAX_STREAM_STEPS,
        )
        accumulated = stream_result.accumulated
        reached_nodes = set(stream_result.audit.reached_nodes)
        decision_status = stream_result.decision_status
        audit = stream_result.audit
    except Exception as error:  # noqa: BLE001 -- any provider/graph/boundary failure must become a terminal, classified record, not a crashed run
        evaluation_errors.append(_classify_error(error))
        execution_error = classify_execution_error(error)
        audit = getattr(error, "boundary_audit_partial", None)
        if audit is None:
            audit = ExecutionBoundaryAudit(
                incident_id=incident.incident_id, thread_id=thread_id, reached_nodes=[], final_observed_node=None,
                stop_reason="graph_execution_error", interrupt_observed=False, stream_step_count=0,
                forbidden_nodes_observed=[], safety_cap_fired=False,
            )
        accumulated = dict(state_in)
        reached_nodes = set(audit.reached_nodes)
        decision_status = "not_reached"
    latency_ms = (time.monotonic() - start) * 1000.0

    raw_hypothesis_text = (accumulated.get("hypothesis") or None) if "hypothesis_generator" in reached_nodes else None
    score = score_hypothesis(
        raw_hypothesis_text or "",
        expected_root_cause_label=incident.expected_root_cause_label,
        expected_category_label=incident.expected_category_label,
        root_cause_rules=root_cause_rules,
        category_rules=category_rules,
    )

    retrieved_chunks = accumulated.get("retrieved_chunks", []) if "retrieve_context" in reached_nodes else []
    retrieved_sections = [c.get("section", "") for c in retrieved_chunks]
    retrieval_hit_at_2 = (incident.relevant_runbook_section in retrieved_sections[:2]) if "retrieve_context" in reached_nodes else None

    evidence = accumulated.get("evidence", []) if "gather_evidence" in reached_nodes else []
    tools_executed = sorted({e["tool"] for e in evidence})
    tool_success_count = sum(1 for e in evidence if e.get("status") != "failed")
    tool_failure_count = sum(1 for e in evidence if e.get("status") == "failed")

    confidence_scored = "confidence_scorer" in reached_nodes
    evidence_validated = "evidence_validator" in reached_nodes
    escalation_status = decision_status == "escalated_insufficient_evidence"

    hypothesis_reached = "hypothesis_generator" in reached_nodes
    evidence_ids = sorted({c.get("evidence_id", "") for c in retrieved_chunks if c.get("evidence_id")} | {e.get("evidence_id", "") for e in evidence if e.get("evidence_id")})

    fields = dict(
        evaluator_version=evaluator_version,
        evaluation_run_id=evaluation_run_id,
        incident_id=incident.incident_id,
        service=incident.service,
        category=incident.category,
        expected_root_cause_label=incident.expected_root_cause_label,
        predicted_root_cause_label=score.predicted_root_cause_label,
        root_cause_normalization_provenance=score.root_cause_normalization_provenance,
        root_cause_normalization_candidates=score.root_cause_normalization_candidates,
        root_cause_correct=(None if evaluation_errors else score.root_cause_correct),
        expected_category_label=incident.expected_category_label,
        predicted_category_label=score.predicted_category_label,
        category_normalization_provenance=score.category_normalization_provenance,
        category_normalization_candidates=score.category_normalization_candidates,
        category_correct=(None if evaluation_errors else score.category_correct),
        deterministic_confidence=(accumulated.get("confidence") if confidence_scored else None),
        confidence_components=(accumulated.get("confidence_components") if confidence_scored else None),
        decision_status=decision_status,
        escalation_status=escalation_status,
        evidence_rounds=accumulated.get("evidence_rounds", 0),
        evidence_sufficient=(accumulated.get("verification_sufficient") if evidence_validated else None),
        supported_evidence_count=(len(accumulated.get("supported_claims", [])) if evidence_validated else 0),
        contradicted_evidence_count=(len(accumulated.get("contradicted_claims", [])) if evidence_validated else 0),
        missing_evidence_count=(len(accumulated.get("missing_evidence", [])) if evidence_validated else 0),
        tools_planned=None,
        tools_executed=tools_executed,
        tool_success_count=tool_success_count,
        tool_failure_count=tool_failure_count,
        retrieved_chunk_ids=[c.get("doc_id", "") for c in retrieved_chunks],
        retrieved_sections=retrieved_sections,
        retrieval_hit_at_2=retrieval_hit_at_2,
        investigation_latency_ms=latency_ms,
        raw_hypothesis_text=raw_hypothesis_text,
        evaluation_errors=evaluation_errors,
        structured_causal_hypothesis=(accumulated.get("structured_causal_hypothesis") if hypothesis_reached else None),
        structured_causal_status=(accumulated.get("structured_causal_status") if hypothesis_reached else None),
        evidence_ids=evidence_ids,
        structured_causal_contract_metadata=(accumulated.get("structured_causal_contract_metadata") if hypothesis_reached else None),
    )
    record = IncidentEvaluationRecord(**fields)
    return IncidentRunOutcome(record=record, audit=audit, execution_error=execution_error)


# ---------------------------------------------------------------------------
# Full-run orchestration.
# ---------------------------------------------------------------------------


def run_benchmark(
    *,
    evaluation_run_id: str,
    evaluator_version: str,
    retry_failed: bool = False,
    enforce_frozen_source: bool = False,
) -> Path:
    """Executes every not-yet-terminal manifest incident (in manifest/incident-ID
    order) through the real graph, persisting one atomic JSON record -- plus an
    `ExecutionBoundaryAudit` sidecar, and (on failure) a typed error-detail
    sidecar -- per incident as it completes, via `evaluations.attempts`'s
    whole-attempt-atomic commit protocol (Fix 4).

    Safe to interrupt and re-invoke with the same `evaluation_run_id`:
    already-terminal incidents are skipped (unless `retry_failed` is set, in
    which case only incidents whose current attempt has a non-empty
    `evaluation_errors` are re-attempted, with full retry lineage preserved --
    successful records are never touched). Protected by an exclusive
    `RunLock`: a second concurrent invocation against the same
    `evaluation_run_id` fails immediately rather than racing to write the
    same incident files.

    `enforce_frozen_source=True` (Fix 1 future-run requirement -- never
    applied retroactively to `ARGUS_E2E_BASELINE_V1`) requires a clean,
    fully-tracked git working tree for every `LOAD_BEARING_SOURCE_PATHS`
    entry and persists a source manifest once per `evaluation_run_id`; every
    subsequent resumed invocation must reproduce it exactly.

    Every invocation (Fix 2), including the first, is checked against one
    canonical corpus snapshot for the whole run
    (`evaluations.corpus.require_canonical_corpus_snapshot`) -- not just its
    own pre/post pair -- raising `evaluations.corpus.CorpusSnapshotMismatchError`
    if the live static corpus disagrees with the canonical snapshot already
    established for this run, either before this invocation's incidents run
    or after they finish.
    """
    from app.core.config import get_settings

    manifest = load_manifest()
    raw_incidents = {i["incident_id"]: i for i in json.loads(RAW_INCIDENTS_PATH.read_text(encoding="utf-8"))}
    root_cause_rules = load_root_cause_rules()
    category_rules = load_category_rules()

    settings = get_settings()
    if not settings.mongodb_uri:
        raise RuntimeError("MONGODB_URI is required for the M7.3 live benchmark (live_atlas_static retrieval mode).")

    from pymongo import MongoClient

    client = MongoClient(settings.mongodb_uri)
    database = client[settings.mongodb_database]

    corpus_check = verify_live_corpus_matches_contract(database)
    pre_run_snapshot = capture_full_corpus_snapshot(database)
    verify_full_corpus_matches_contract(pre_run_snapshot)

    progress_dir = progress_directory(evaluation_run_id)
    incidents_dir = progress_dir / "incidents"
    incidents_dir.mkdir(parents=True, exist_ok=True)

    lock = RunLock(progress_dir)
    lock.acquire()
    try:
        if enforce_frozen_source:
            capture_and_require_frozen_source(progress_dir, load_bearing_paths=LOAD_BEARING_SOURCE_PATHS, repo_root=REPO_ROOT)

        canonical_snapshot = require_canonical_corpus_snapshot(progress_dir, pre_run_snapshot)

        identity = compute_static_corpus_identity()
        initial_payload = {
            "evaluation_run_id": evaluation_run_id,
            "evaluator_version": evaluator_version,
            "dataset_version": manifest.dataset_version,
            "manifest_version": manifest.manifest_version,
            "corpus_identifier": identity.corpus_id,
            "corpus_check": corpus_check,
            "pre_run_corpus_snapshot": pre_run_snapshot.as_dict(),
            "retrieval_mode_metadata": record_retrieval_mode_metadata("live_atlas_static"),
            "model_provider_identifier": f"groq:{settings.groq_primary_model}|{settings.groq_fallback_model};embeddings:{settings.embedding_model}",
            "external_services_exercised": EXTERNAL_SERVICES_EXERCISED,
        }
        metadata = _load_or_init_metadata(progress_dir, initial_payload=initial_payload)

        completed_before = sum(1 for i in manifest.incidents if attempts.has_current_attempt(incidents_dir, i.incident_id))
        invocation_started_at = utc_now()
        invocation_id = uuid.uuid4().hex

        original_repo, _eval_repo = install_eval_retrieval_repository(database)
        try:
            for incident in manifest.incidents:
                existing = attempts.load_current_record_payload(incidents_dir, incident.incident_id)
                attempt_number = 1
                retry_reason = "initial attempt"
                if existing is not None:
                    if not (retry_failed and existing.get("evaluation_errors")):
                        continue
                    attempt_number = attempts.next_attempt_number(incidents_dir, incident.incident_id)
                    retry_reason = "retry_failed flag set; prior current attempt had a non-empty evaluation_errors list"

                raw_incident = raw_incidents[incident.incident_id]
                outcome = _run_and_score_one_incident(
                    incident=incident,
                    raw_incident=raw_incident,
                    evaluation_run_id=evaluation_run_id,
                    evaluator_version=evaluator_version,
                    root_cause_rules=root_cause_rules,
                    category_rules=category_rules,
                )
                record_payload = outcome.record.model_dump(mode="json")
                audit_payload = outcome.audit.model_dump(mode="json")
                error_detail_payload = outcome.execution_error.model_dump(mode="json") if outcome.execution_error is not None else None

                attempts.commit_attempt(
                    incidents_dir, incident.incident_id,
                    attempt_number=attempt_number, record_payload=record_payload, audit_payload=audit_payload,
                    error_detail_payload=error_detail_payload, retry_reason=retry_reason,
                    invocation_id=invocation_id, timestamp=utc_now(),
                )

                status = "OK" if not outcome.record.evaluation_errors else f"FAILED ({outcome.record.evaluation_errors[0][:80]})"
                print(f"[{incident.incident_id}] decision={outcome.record.decision_status} root_cause_correct={outcome.record.root_cause_correct} boundary_stop={outcome.audit.stop_reason} {status}")
        finally:
            restore_retrieval_repository(original_repo)

        completed_after = sum(1 for i in manifest.incidents if attempts.has_current_attempt(incidents_dir, i.incident_id))
        _record_invocation(
            progress_dir, metadata, invocation_started_at=invocation_started_at, retry_failed=retry_failed,
            completed_before=completed_before, completed_after=completed_after, invocation_id=invocation_id,
        )

        post_run_snapshot = capture_full_corpus_snapshot(database)
        _atomic_write_json(progress_dir / "post_run_corpus_snapshot.json", post_run_snapshot.as_dict())
        assert_snapshots_match(canonical_snapshot, post_run_snapshot)
    finally:
        lock.release()

    return progress_dir


def load_terminal_records(evaluation_run_id: str, manifest: EvaluationManifest) -> list[IncidentEvaluationRecord] | None:
    """Returns the full list of 25 terminal records in manifest order, or
    `None` if any manifest incident does not yet have a persisted terminal
    (current) record (the run is not complete)."""
    incidents_dir = progress_directory(evaluation_run_id) / "incidents"
    records = []
    for incident in manifest.incidents:
        payload = attempts.load_current_record_payload(incidents_dir, incident.incident_id)
        if payload is None:
            return None
        records.append(IncidentEvaluationRecord(**payload))
    return records


def load_boundary_audits(evaluation_run_id: str, manifest: EvaluationManifest) -> list[ExecutionBoundaryAudit] | None:
    """Returns every persisted `ExecutionBoundaryAudit` sidecar (the current
    attempt's) in manifest order, or `None` if any is missing. Callers must
    run `evaluations.boundary.validate_boundary_audit_for_terminal_record()`
    per incident before finalizing -- `assert_no_boundary_violations()` below
    is kept only for narrow forbidden-node-only checks and is not sufficient
    on its own (Fix 3)."""
    incidents_dir = progress_directory(evaluation_run_id) / "incidents"
    audits = []
    for incident in manifest.incidents:
        payload = attempts.load_current_audit_payload(incidents_dir, incident.incident_id)
        if payload is None:
            return None
        audits.append(ExecutionBoundaryAudit(**payload))
    return audits


def load_attempt_thread_ids(evaluation_run_id: str, manifest: EvaluationManifest) -> dict[str, str]:
    """The actual (never reconstructed) thread ID of each incident's current
    attempt, keyed by incident_id -- used as `expected_thread_id` for
    `validate_boundary_audit_for_terminal_record()` at finalization time."""
    incidents_dir = progress_directory(evaluation_run_id) / "incidents"
    result = {}
    for incident in manifest.incidents:
        history = attempts.load_attempt_metadata_history(incidents_dir, incident.incident_id)
        if history:
            result[incident.incident_id] = history[-1].thread_id
    return result


def assert_no_boundary_violations(audits: list[ExecutionBoundaryAudit]) -> None:
    """Raises `EvaluationBoundaryViolation` (never silently converts to an
    ordinary pass) if any persisted audit observed a forbidden node. Kept for
    backward compatibility -- superseded by the comprehensive
    `evaluations.boundary.validate_boundary_audit_for_terminal_record()`,
    which callers must use instead (this alone does not check
    safety-cap/unexpected-end/successful-stop-reason invariants -- Fix 3)."""
    offenders = [a for a in audits if a.forbidden_nodes_observed]
    if offenders:
        details = {a.incident_id: a.forbidden_nodes_observed for a in offenders}
        raise EvaluationBoundaryViolation(
            f"Refusing to finalize: forbidden execution-boundary nodes were observed for incident(s) {details}."
        )
