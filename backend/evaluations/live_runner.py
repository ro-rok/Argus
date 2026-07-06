"""M7.3 live benchmark runner.

Drives the real, unmodified compiled LangGraph investigation graph
(`app.agent.investigation.graph.graph`) through its public
`.stream(state, config, stream_mode="updates")` generator API for each frozen
manifest incident, stopping consumption at the frozen M7 execution boundary
(ARGUS_E2E_EVALUATION_V1.md Section 5) -- before `execute_report`,
`verify_recovery`, `draft_postmortem`, or `update_knowledge_base` ever run, on
either path:

* Action-required path: the existing `interrupt()` in `human_approval_gate_node`
  already pauses the stream (LangGraph yields an `"__interrupt__"` chunk). We
  score the persisted pre-approval state and never call `approve()`.
* No-action / baseline-capture-failed path: we stop consuming the stream
  immediately after the `propose_action` chunk if `action_required` is
  `False`, or immediately after `define_recovery_criteria` if
  `recovery_criteria.baseline_capture_failed` is `True` -- both read directly
  off state already yielded, before `next()` is called again.

No node is invoked directly and no graph routing, prompt, tool, or confidence
logic is modified, forked, or bypassed -- this is ordinary Python generator
semantics (`break`) applied to the existing compiled `graph` object.

Retrieval isolation: swaps `app.agent.investigation.retrieval`'s module-level
`knowledge_repository` singleton for the eval-only, source-type-restricted
live Atlas repository (`evaluations.live_retrieval.build_live_static_knowledge_repository`)
for the duration of the run. This is the same monkeypatch pattern
`backend/tests/conftest.py` already uses for other module-level singletons
(e.g. `nodes.llm_client`) -- `retrieval.py` binds `knowledge_repository` by
value at import time, so the swap must happen on the *consuming* module's
name, not `app.repositories.knowledge`'s.

Thread isolation: every incident (and every retry attempt) gets a brand-new,
never-reused LangGraph thread_id (`eval-<run_id>-<incident_id>-<random>`), so
no incident's checkpoint state can ever be resumed into another's, and a
retried incident always starts from a clean `initial_state()` rather than
whatever a previous crashed attempt left in the checkpointer. The compiled
`graph` object's checkpointer is whichever the process already built at import
time (Redis-backed when `REDIS_URL` is configured, matching every other live
use of this graph) -- this benchmark does not need Redis for its own
execution-boundary logic, but reuses the real singleton graph object as
instructed, and the unique thread-id namespace means benchmark checkpoint
writes can never be read back by production incident approval flows.

Persistence: one atomically-written JSON file per terminal incident record
under `backend/evaluations/runs/.<evaluation_run_id>.progress/incidents/`, so
an interrupted process can resume without re-running, re-scoring, or
overwriting already-completed incidents. This progress directory is
deliberately outside `backend/evaluations/runs/<evaluation_run_id>/` itself,
which `evaluations.artifacts` reserves exclusively for the final, atomically
committed, three-file immutable bundle -- the two must never collide (the
artifact layer raises `EvaluationRunAlreadyExistsError` if its target
directory exists at all).
"""

import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from evaluations.corpus import compute_static_corpus_identity
from evaluations.live_retrieval import build_live_static_knowledge_repository, record_retrieval_mode_metadata
from evaluations.manifest import EvaluationManifest, ManifestIncident, load_manifest
from evaluations.normalization import load_category_rules, load_root_cause_rules
from evaluations.schemas import IncidentEvaluationRecord
from evaluations.scoring import score_hypothesis

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_INCIDENTS_PATH = REPO_ROOT / "data" / "synthetic" / "incidents.json"
PROGRESS_ROOT = Path(__file__).resolve().parent / "runs"

MAX_STREAM_STEPS = 40  # generous safety cap; the graph's structural max is ~19 node-chunks on any path

# Never persist a raw exception message verbatim -- these are the actual
# configured secret values in this process's environment (never their names),
# scrubbed out of any error text before it is classified/truncated/written.
_SECRET_ENV_VARS = ("GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3", "OPENAI_API_KEY", "MONGODB_URI", "REDIS_URL", "JWT_SECRET")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _redact_secrets(text: str) -> str:
    for var in _SECRET_ENV_VARS:
        value = os.getenv(var, "")
        if value and value in text:
            text = text.replace(value, f"[REDACTED:{var}]")
    return text


def _classify_error(error: Exception) -> str:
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
    """Phase 4 precondition: the live `knowledge_chunks` collection's static
    (runbook/architecture) documents must be exactly the frozen static corpus
    -- same doc_id set, no extra documents of the eligible source types, and
    (defense in depth) no untrusted document among them. Raises RuntimeError
    with an explicit diagnostic if the corpus differs; never silently
    proceeds. Does not check for absence of trusted_postmortem documents in
    the live collection -- their *presence* is expected and fine, since the
    restricted-source-type repository mode excludes them from candidacy
    regardless (see `evaluations.live_retrieval`)."""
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


def _atomic_write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def progress_directory(evaluation_run_id: str) -> Path:
    return PROGRESS_ROOT / f".{evaluation_run_id}.progress"


def _run_and_score_one_incident(
    *,
    incident: ManifestIncident,
    raw_incident: dict,
    evaluation_run_id: str,
    evaluator_version: str,
    root_cause_rules: dict,
    category_rules: dict,
) -> IncidentEvaluationRecord:
    from app.agent.investigation.graph import graph
    from app.agent.investigation.state import initial_state

    thread_id = f"eval-{evaluation_run_id}-{incident.incident_id}-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    state_in = initial_state(
        raw_incident["alert_text"], raw_incident["service"], raw_incident["symptoms"], incident_id=incident.incident_id
    )

    accumulated: dict = dict(state_in)
    reached_nodes: set[str] = set()
    decision_status = "not_reached"
    evaluation_errors: list[str] = []

    start = time.monotonic()
    try:
        for step, chunk in enumerate(graph.stream(state_in, config, stream_mode="updates")):
            if step >= MAX_STREAM_STEPS:
                evaluation_errors.append(
                    "runner_safety_cap_exceeded: exceeded max stream steps without reaching the execution boundary"
                )
                break
            if "__interrupt__" in chunk:
                decision_status = "action_proposed_pending_approval"
                break
            stop = False
            for node_name, node_output in chunk.items():
                reached_nodes.add(node_name)
                if node_output:
                    accumulated.update(node_output)
                if node_name == "propose_action" and not accumulated.get("action_required"):
                    decision_status = "escalated_insufficient_evidence" if accumulated.get("escalation_reason") else "no_action_reported"
                    stop = True
                elif node_name == "define_recovery_criteria" and accumulated.get("recovery_criteria", {}).get("baseline_capture_failed"):
                    decision_status = "baseline_capture_failed"
                    stop = True
            if stop:
                break
    except Exception as error:  # noqa: BLE001 -- any provider/graph failure must become a terminal, classified record, not a crashed run
        evaluation_errors.append(_classify_error(error))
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
    )
    return IncidentEvaluationRecord(**fields)


def run_benchmark(
    *,
    evaluation_run_id: str,
    evaluator_version: str,
    retry_failed: bool = False,
) -> Path:
    """Executes every not-yet-terminal manifest incident (in manifest/incident-ID
    order) through the real graph, persisting one atomic JSON record per
    incident as it completes. Safe to interrupt and re-invoke with the same
    `evaluation_run_id`: already-terminal incidents are skipped (unless
    `retry_failed` is set, in which case only records with a non-empty
    `evaluation_errors` are re-attempted -- successful records are never
    touched). Returns the progress directory."""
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

    progress_dir = progress_directory(evaluation_run_id)
    incidents_dir = progress_dir / "incidents"
    incidents_dir.mkdir(parents=True, exist_ok=True)

    identity = compute_static_corpus_identity()
    metadata_payload = {
        "evaluation_run_id": evaluation_run_id,
        "evaluator_version": evaluator_version,
        "dataset_version": manifest.dataset_version,
        "manifest_version": manifest.manifest_version,
        "corpus_identifier": identity.corpus_id,
        "corpus_check": corpus_check,
        "retrieval_mode_metadata": record_retrieval_mode_metadata("live_atlas_static"),
        "model_provider_identifier": f"groq:{settings.groq_primary_model}|{settings.groq_fallback_model};embeddings:{settings.embedding_model}",
        "started_at": utc_now(),
    }
    _atomic_write_json(progress_dir / "metadata.json", metadata_payload)

    original_repo, _eval_repo = install_eval_retrieval_repository(database)
    try:
        for incident in manifest.incidents:
            record_path = incidents_dir / f"{incident.incident_id}.json"
            if record_path.exists():
                existing = json.loads(record_path.read_text(encoding="utf-8"))
                if not (retry_failed and existing.get("evaluation_errors")):
                    continue
            raw_incident = raw_incidents[incident.incident_id]
            record = _run_and_score_one_incident(
                incident=incident,
                raw_incident=raw_incident,
                evaluation_run_id=evaluation_run_id,
                evaluator_version=evaluator_version,
                root_cause_rules=root_cause_rules,
                category_rules=category_rules,
            )
            _atomic_write_json(record_path, record.model_dump(mode="json"))
            status = "OK" if not record.evaluation_errors else f"FAILED ({record.evaluation_errors[0][:80]})"
            print(f"[{incident.incident_id}] decision={record.decision_status} root_cause_correct={record.root_cause_correct} {status}")
    finally:
        restore_retrieval_repository(original_repo)

    _atomic_write_json(progress_dir / "metadata.json", {**metadata_payload, "finished_at": utc_now()})
    return progress_dir


def load_terminal_records(evaluation_run_id: str, manifest: EvaluationManifest) -> list[IncidentEvaluationRecord] | None:
    """Returns the full list of 25 terminal records in manifest order, or
    `None` if any manifest incident does not yet have a persisted terminal
    record (the run is not complete)."""
    incidents_dir = progress_directory(evaluation_run_id) / "incidents"
    records = []
    for incident in manifest.incidents:
        path = incidents_dir / f"{incident.incident_id}.json"
        if not path.exists():
            return None
        records.append(IncidentEvaluationRecord(**json.loads(path.read_text(encoding="utf-8"))))
    return records
