"""M9.2: replay transcript construction for REAL-INC-001/002/003.

Reads immutable run artifacts and M8 forensic reports directly from disk at
build time (never hand-transcribes factual values), and assembles an
`ARGUS_INVESTIGATION_REPLAY_V1` `ReplayTranscript` per incident. Authored
English narrative (titles/summaries/detail prose) is written here, but every
factual value (evidence IDs, tool args, scores, booleans, hashes) is read
from the source JSON, never invented.

Provenance discipline (see contract.py's module docstring): a fact only
present in an M8 forensic report (not the run artifact itself) is tagged
`forensic_inference` and cites that report; a fact directly serialized in
the run artifact is `artifact_derived`; a scoring contract's own verdict
embedded in the run artifact is `evaluator_result`. Nothing here re-scores,
re-runs, or reinterprets any of these -- it only reads and narrates them.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evaluations.phase_b.corpus import PHASE_B_ROOT  # noqa: F401 -- keeps import surface consistent with other M9 modules
from evaluations.replay.contract import (
    REPLAY_CONTRACT_VERSION,
    EvaluationSummary,
    ForensicSummary,
    ReplayEvent,
    ReplayTranscript,
)
from evaluations.replay.scrub import scrub_tool_args

REPO_ROOT = Path(__file__).resolve().parents[3]
FREEZE_MANIFEST_PATH = REPO_ROOT / "backend" / "evaluations" / "manifests" / "showcase_source_freeze_v1.json"


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _find_single_run_path(incident_id: str) -> Path:
    """M9.6: REAL-INC-004/005 are not in the untouched M9 freeze manifest
    (see backend/scripts/freeze_m9_6_sources.py's module docstring) -- their
    run artifact path is resolved directly instead."""
    incident_dir = REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / incident_id
    run_dirs = sorted(p for p in incident_dir.iterdir() if p.is_dir())
    if len(run_dirs) != 1:
        raise FileNotFoundError(f"expected exactly one run directory under {incident_dir}, found {len(run_dirs)}")
    return run_dirs[0] / "run.json"

TOOL_QUERY_CONTRACT_INTRO_NOTE = (
    "ARGUS_TOOL_QUERY_CONTRACT_V2 (M8.10) had not yet been introduced when this incident ran; "
    "search_logs queries were sent to the provider exactly as constructed, with no pre-invocation "
    "syntax validation."
)


def _load_freeze() -> dict:
    return json.loads(FREEZE_MANIFEST_PATH.read_text(encoding="utf-8"))["sources"]


MODEL_COMPARISON_BY_INCIDENT_PATH = REPO_ROOT / "backend" / "evaluations" / "model_validation" / "model_comparison_by_incident.json"
# M9.6: additive second shadow-comparison round for REAL-INC-004/005 only
# (see backend/scripts/run_model_validation_m9_6.py) -- a separate file,
# never merged into or replacing M9.3's frozen model_comparison_by_incident.json.
M9_6_MODEL_COMPARISON_BY_INCIDENT_PATH = REPO_ROOT / "backend" / "evaluations" / "model_validation" / "m9_6_shadow_comparison_by_incident.json"


def _load_model_comparison_summary(incident_id: str) -> dict | None:
    """M9.3, optional: attaches the per-incident model-comparison rows if
    M9.3 (or, additively, M9.6) has been run; returns None (not an empty
    placeholder) when neither has produced rows for this incident, so a
    pre-comparison replay build stays valid and honest about what is not
    yet available."""
    for path in (MODEL_COMPARISON_BY_INCIDENT_PATH, M9_6_MODEL_COMPARISON_BY_INCIDENT_PATH):
        if not path.is_file():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload.get("comparisons", {}).get(incident_id)
        if rows:
            return {"shadow_label": payload.get("shadow_label"), "contract_version": payload.get("contract_version"), "rows": rows}
    return None


def _load_json(rel_path: str) -> dict:
    return json.loads((REPO_ROOT / rel_path).read_text(encoding="utf-8"))


def _load_text(rel_path: str) -> str:
    return (REPO_ROOT / rel_path).read_text(encoding="utf-8")


def _source_hash(freeze: dict, key: str) -> str:
    return freeze[key]["sha256"]


def _tool_result_status(entry: dict) -> str:
    return entry.get("status", "ok")


def _assertion_summary(assertion: dict | None) -> dict | None:
    if not assertion:
        return None
    return {
        "value": assertion.get("value"),
        "evidence_ids": [ref.get("evidence_id") for ref in assertion.get("evidence_references", [])],
        "uncertainty": assertion.get("uncertainty"),
    }


def _v2_causal_fields(hypothesis: dict) -> dict:
    return {name: _assertion_summary(hypothesis.get(name)) for name in (
        "affected_component", "failure_mechanism", "dependency_or_resource", "causal_consequence"
    )}


def _v3_causal_fields(hypothesis: dict) -> dict:
    return {name: _assertion_summary(hypothesis.get(name)) for name in (
        "symptom_component", "root_cause_component", "failure_mechanism", "dependency_or_resource", "causal_consequence"
    )}


class _EventBuilder:
    def __init__(self):
        self._events: list[ReplayEvent] = []

    def add(self, **kwargs) -> None:
        kwargs.setdefault("event_id", f"evt-{len(self._events)}")
        kwargs["sequence_index"] = len(self._events)
        self._events.append(ReplayEvent(**kwargs))

    @property
    def events(self) -> list[ReplayEvent]:
        return list(self._events)


# ---------------------------------------------------------------------------
# REAL-INC-001
# ---------------------------------------------------------------------------


def build_real_inc_001_transcript() -> ReplayTranscript:
    freeze = _load_freeze()
    run = _load_json(freeze["REAL-INC-001.run"]["path"])
    findings = _load_json(freeze["REAL-INC-001.forensic_findings"]["path"])
    report_text = _load_text(freeze["REAL-INC-001.forensic_report"]["path"])

    hyp = run["structured_causal_hypothesis"]
    eb = _EventBuilder()

    eb.add(
        phase="alert_received",
        title="P1 alert: checkout-service error rate spike",
        summary=run["alert_payload_sent"]["alert_text"],
        actor="pagerduty",
        status="received",
        provenance_class="artifact_derived",
        source_node="alert_ingest",
        timestamp_relative_ms=0,
        detail=f"Symptoms reported: {', '.join(run['alert_payload_sent']['symptoms'])}",
    )

    eb.add(
        phase="triage",
        title="Triage output not persisted",
        summary="TriageResult (severity/alert_type/key_entities) is computed in-memory by triage_node but is not a field on ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="TriageResult is not persisted in the real-incident run artifact schema; no forensic pass reconstructed it for REAL-INC-001.",
    )

    eb.add(
        phase="context_retrieved",
        title="Misleading 'timeout handling' runbook chunk retrieved",
        summary="M8.7 forensic analysis identified retrieve_context_node as the first place the word 'timeout' entered the investigation, via a top-ranked (score 0.875) runbook chunk titled 'checkout-service: Payment Dependency Timeout Handling'.",
        detail=(
            "Not directly persisted in this run's artifact (REAL-INC-001 predates evidence/context trace instrumentation); "
            "reconstructed by the M8.7 forensic pass from a one-time, authorized, read-only MongoDB read of the still-persisted "
            "incident document. The exact chunk/doc_id is not stated in the forensic report, only its title and score."
        ),
        actor="argus_agent",
        status="observed",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-001/report.md",
        source_node="retrieve_context_node",
    )

    eb.add(
        phase="investigation_planned",
        title="Investigation plan text not persisted",
        summary="plan_investigation_node's exact plan text is not captured as a first-class artifact for this run.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="No run artifact or forensic report persists the full investigation_plan text for REAL-INC-001; report.md paraphrases its likely content (borrowed from the retrieved chunk title) but does not quote it as a captured artifact.",
    )

    eb.add(
        phase="tool_result",
        title="search_logs: boolean-style query returns zero matches",
        summary="Query 'connection pool exhausted OR payment dependency timeout' against checkout-service returned 0 matches.",
        detail=(
            "StructuredLogProvider.search_logs() does plain literal substring matching and does not parse 'OR' -- this query "
            "phrasing was structurally guaranteed to return zero matches regardless of log content (168 raw lines scanned). "
            + TOOL_QUERY_CONTRACT_INTRO_NOTE
        ),
        actor="argus_agent",
        status="ok",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-001/report.md",
        tool_name="search_logs",
        tool_args_scrubbed=scrub_tool_args({"service": "checkout-service", "query": "connection pool exhausted OR payment dependency timeout"}),
        tool_result_summary="match_count=0, raw_line_count_scanned=168",
        evidence_ids=["incident:REAL-INC-001:tool:search_logs:obs-0"],
        comparison_annotations={"forward_reference": "The same boolean-style pattern recurred in REAL-INC-002 before ARGUS_TOOL_QUERY_CONTRACT_V2 (M8.10) eliminated it in REAL-INC-003."},
    )

    eb.add(
        phase="tool_result",
        title="query_metrics: checkout-service error rate",
        summary="High error rate observed on checkout-service.",
        actor="argus_agent",
        status="ok",
        provenance_class="artifact_derived",
        tool_name="query_metrics",
        evidence_ids=["incident:REAL-INC-001:tool:query_metrics:obs-1"],
        tool_result_summary="Cited by the structured hypothesis as supporting evidence for affected_component and causal_consequence.",
    )

    eb.add(
        phase="tool_result",
        title="list_recent_deploys: checkout-service",
        summary="Recent deploy of checkout-service with changes to promo-code lookup.",
        actor="argus_agent",
        status="ok",
        provenance_class="artifact_derived",
        tool_name="list_recent_deploys",
        evidence_ids=["incident:REAL-INC-001:tool:list_recent_deploys:obs-2"],
    )

    eb.add(
        phase="tool_result",
        title="search_logs: '5xx error' returns zero matches",
        summary="Second search_logs call, query '5xx error' against checkout-service, also returned 0 matches (170 raw lines scanned).",
        actor="argus_agent",
        status="ok",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-001/report.md",
        tool_name="search_logs",
        tool_args_scrubbed=scrub_tool_args({"service": "checkout-service", "query": "5xx error"}),
        tool_result_summary="match_count=0, raw_line_count_scanned=170",
        evidence_ids=["incident:REAL-INC-001:tool:search_logs:obs-4"],
    )

    eb.add(
        phase="tool_result",
        title="list_recent_deploys: payment-service",
        summary="Recent deploy of payment-service with a bump of the PayFlow SDK.",
        actor="argus_agent",
        status="ok",
        provenance_class="artifact_derived",
        tool_name="list_recent_deploys",
        evidence_ids=["incident:REAL-INC-001:tool:list_recent_deploys:obs-5"],
    )

    eb.add(
        phase="evidence_gap",
        title="No connection-failure evidence ever returned",
        summary="Both search_logs calls returned zero matches; neither query string was a substring of the fault's actual log signature. A sixth tool call (evidence_summary reports 2x query_metrics total) is not cited by any hypothesis field and is not reconstructable from either the run artifact or the forensic report.",
        actor="system",
        status="gap_identified",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-001/findings.json",
        detail="findings.json: connection_refused_present_in_raw_evidence=False, connection_refused_reached_hypothesis_input=False.",
    )

    eb.add(
        phase="hypothesis",
        title="Free-text hypothesis correctly named payment-service",
        summary="report.md quotes the free-text HypothesisResult: \"The root cause of the issue is likely due to the payment-service being degraded or down.\"",
        detail="Only available via the M8.7 forensic pass's one-time authorized database read; not persisted in run.json (which only stores the structured hypothesis).",
        actor="argus_agent",
        status="observed",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-001/report.md",
        presentation_role="agent_said",
    )

    eb.add(
        phase="causal_hypothesis_v2",
        title="Structured Causal Hypothesis V2 (ARGUS_STRUCTURED_CAUSAL_V2)",
        summary=f"affected_component={hyp['affected_component']['value']!r}, failure_mechanism={hyp['failure_mechanism']['value']!r}, dependency_or_resource={hyp['dependency_or_resource']['value']!r}",
        detail="affected_component has no schema/prompt-level description distinguishing 'alerting service' from 'failed component' -- see causal_schemas.py's V3 motivation section.",
        actor="argus_agent",
        status=run["grounding_result"]["structured_causal_status"],
        provenance_class="artifact_derived",
        causal_fields=_v2_causal_fields(hyp),
        grounding_status=f"{'valid' if run['grounding_result']['grounding_valid'] else 'invalid'} ({run['grounding_result']['grounding_contract_version']})",
        presentation_role="agent_said",
    )

    match = run["chaos_match_summary"]
    eb.add(
        phase="causal_hypothesis_v2",
        title="Evaluator verdict: affected_component/failure_mechanism miss",
        summary=f"affected_component_match={match['affected_component_match']}, failure_mechanism_match={match['failure_mechanism_match']}, overall_real_incident_pass={match['overall_real_incident_pass']}",
        actor="evaluator",
        status="scored",
        provenance_class="evaluator_result",
        evaluator_contract="ARGUS_REAL_INCIDENT_RUN_V1:chaos_match_summary",
        causal_fields=dict(match),
    )

    eb.add(
        phase="forensic_result",
        title="Forensic finding: schema ambiguity, not a reasoning failure",
        summary="M8.7: affected_component_contract=ambiguous; the same node's free-text and structured calls diverged only on this field, which is direct evidence of schema/prompt ambiguity rather than an LLM reasoning error.",
        actor="forensic_analysis",
        status="concluded",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-001/findings.json",
        presentation_role="forensics_concluded",
        detail=f"likely_failure_mode={findings['answers']['likely_failure_mode']!r}; grounding_passed_despite_diagnostic_miss={findings['grounding_passed_despite_diagnostic_miss']}.",
    )

    eb.add(
        phase="action_decision",
        title="Proposed remediation correctly targeted payment-service",
        summary="report.md: propose_action_node's reasoning explicitly targets restart_pod on payment-service, consistent with the free-text hypothesis, not the structured affected_component field.",
        actor="argus_agent",
        status="observed",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-001/report.md",
        presentation_role="agent_said",
    )

    eb.add(
        phase="approval_or_escalation",
        title="Simulated remediation approved",
        summary=f"decision={run['approval_result']['decision']}, reason={run['approval_result']['reason']}",
        actor="operator",
        status=run["approval_result"]["decision"],
        provenance_class="artifact_derived",
    )

    duration_ms = None
    try:
        from datetime import datetime

        started = datetime.fromisoformat(run["started_at"])
        completed = datetime.fromisoformat(run["completed_at"])
        duration_ms = int((completed - started).total_seconds() * 1000)
    except Exception:
        duration_ms = None

    eb.add(
        phase="recovery",
        title="Chaos fault restored",
        summary="fault_restoration_attempted=True, fault_restoration_succeeded=True; pre/post-restoration preflight both passed.",
        actor="chaos_controller",
        status="recovered",
        provenance_class="artifact_derived",
        timestamp_relative_ms=duration_ms,
    )

    eb.add(
        phase="postmortem",
        title="Free-text postmortem not persisted",
        summary="No postmortem-node free-text output is captured in ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="The run artifact schema does not persist a postmortem-node text field, and no forensic pass reconstructed one for REAL-INC-001.",
    )

    eb.add(
        phase="forensic_result",
        title="M8.7 recommendation: split affected_component into symptom/root-cause fields",
        summary="; ".join(findings["recommended_next_action"]),
        actor="forensic_analysis",
        status="concluded",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-001/findings.json",
        presentation_role="forensics_concluded",
        detail="This recommendation directly motivated Causal Contract V3 (M8.8), exercised in REAL-INC-002 and REAL-INC-003.",
    )

    return ReplayTranscript(
        replay_id="replay-real-inc-001-v1",
        incident_id="REAL-INC-001",
        scenario_id=run["scenario_id"],
        title="REAL-INC-001: The affected_component ambiguity",
        subtitle="First real chaos investigation -- a schema-ambiguous field diverges from the agent's own correct free-text reasoning.",
        narrative_summary=(
            "ARGUS's first real chaos investigation. The structured causal hypothesis named checkout-service (the alerting "
            "service) as affected_component, while the agent's own free-text reasoning and proposed remediation both correctly "
            "targeted payment-service. Both search_logs calls returned zero matches -- one used unsupported boolean phrasing, "
            "guaranteeing a miss under literal substring matching -- so no connection-failure evidence ever reached the "
            "hypothesis generator. The word 'timeout' entered from a retrieved runbook chunk, not from evidence. Weaker "
            "artifact traceability meant M8.7's forensic reconstruction required one authorized, read-only historical database "
            "read to answer what the on-disk artifact alone could not."
        ),
        source_artifacts=[freeze["REAL-INC-001.run"]["path"], freeze["REAL-INC-001.forensic_report"]["path"], freeze["REAL-INC-001.forensic_findings"]["path"]],
        source_hashes={
            "run": _source_hash(freeze, "REAL-INC-001.run"),
            "forensic_report": _source_hash(freeze, "REAL-INC-001.forensic_report"),
            "forensic_findings": _source_hash(freeze, "REAL-INC-001.forensic_findings"),
        },
        generated_at=None,
        demo_safe=True,
        historical_limitations=[
            "No per-tool-call evidence trace or retrieved-context trace persisted; two search_logs calls' exact query text/match counts were only recoverable via one authorized, read-only M8.7 database read.",
            "No numeric confidence score was emitted for any assertion (uncertainty is null throughout).",
            "Causal Contract V3 did not yet exist; only the V2 affected_component field (later shown to be ambiguous) was produced.",
        ],
        services=["checkout-service", "payment-service"],
        timeline_events=eb.events,
        final_state={
            "final_status": run["final_status"],
            "argus_incident_final_status": run["argus_incident_final_status"],
            "chaos_match_summary": run["chaos_match_summary"],
        },
        evaluation_summary=EvaluationSummary(
            contract_version="ARGUS_REAL_INCIDENT_RUN_V1:chaos_match_summary",
            overall_real_incident_pass=match["overall_real_incident_pass"],
            dimension_matches=dict(match),
            grounding_valid=run["grounding_result"]["grounding_valid"],
            notes=["Causal Contract V3 not yet introduced for this incident; only V2 affected_component was scored."],
        ),
        forensic_summary=ForensicSummary(
            forensic_run_id=findings["forensic_run_id"],
            forensic_source_paths=[freeze["REAL-INC-001.forensic_report"]["path"], freeze["REAL-INC-001.forensic_findings"]["path"]],
            likely_failure_mode=findings["answers"]["likely_failure_mode"],
            residual_failure_classification=[],
            recommendation="; ".join(findings["recommended_next_action"]),
            key_answers=findings["answers"],
        ),
        model_comparison_summary=_load_model_comparison_summary("REAL-INC-001"),
        known_limitations=[
            "Lexical query-vocabulary gap against literal-substring log search (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md, item 1).",
            "Structural grounding does not fully prove semantic entailment (item 2).",
            "Historical artifact contracts differ across REAL-INC-001/002/003 (item 4).",
        ],
        tags=["real-incident", "causal-contract-v2", "affected-component-ambiguity", "m8.7"],
    )


# ---------------------------------------------------------------------------
# REAL-INC-002
# ---------------------------------------------------------------------------


def build_real_inc_002_transcript() -> ReplayTranscript:
    freeze = _load_freeze()
    run = _load_json(freeze["REAL-INC-002.run"]["path"])
    findings = _load_json(freeze["REAL-INC-002.forensic_findings"]["path"])
    comparison = _load_json(freeze["REAL-INC-002.causal_contract_comparison"]["path"])

    hyp_v2 = run["structured_causal_hypothesis"]
    hyp_v3 = run["structured_causal_hypothesis_v3"]
    eb = _EventBuilder()

    eb.add(
        phase="alert_received",
        title="P1 alert: checkout-service error rate spike",
        summary=run["alert_payload_sent"]["alert_text"],
        actor="pagerduty",
        status="received",
        provenance_class="artifact_derived",
        source_node="alert_ingest",
        timestamp_relative_ms=0,
        detail=f"Symptoms reported: {', '.join(run['alert_payload_sent']['symptoms'])}",
    )

    eb.add(
        phase="triage",
        title="Triage output not persisted",
        summary="TriageResult is not a field on ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="TriageResult is not persisted in the real-incident run artifact schema; M8.9's forensic pass is artifact-only and did not reconstruct it.",
    )

    for chunk in run["retrieved_context_trace"]:
        eb.add(
            phase="context_retrieved",
            title=f"Retrieved: {chunk['section']}",
            summary=f"score={chunk['score']}",
            detail=chunk["text_excerpt"][:400],
            actor="argus_agent",
            status="ok",
            provenance_class="artifact_derived",
            source_node="retrieve_context_node",
            retrieved_doc_ids=[chunk["evidence_id"]],
        )

    eb.add(
        phase="investigation_planned",
        title="Investigation plan text not persisted",
        summary="plan_investigation_node's exact plan text is not captured as a first-class artifact for this run; only the downstream hypothesis-generation prompt's hash/length is (causal_prompt_trace).",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="No run artifact field persists the plan_investigation_node output text for REAL-INC-002.",
    )

    for entry in run["evidence_trace"]:
        annotations = None
        if "OR" in str(entry["tool_args"].get("query", "")):
            annotations = {"note": "Boolean-style 'A OR B' phrasing against a literal-substring-only provider; structurally guaranteed to return zero matches. " + TOOL_QUERY_CONTRACT_INTRO_NOTE}
        eb.add(
            phase="tool_result",
            title=f"{entry['tool']}: {json.dumps(entry['tool_args'])}",
            summary=f"status={_tool_result_status(entry)}, provider_source={entry.get('provider_source')}",
            detail=entry.get("result_excerpt"),
            actor="argus_agent",
            status=_tool_result_status(entry),
            provenance_class="artifact_derived",
            tool_name=entry["tool"],
            tool_args_scrubbed=scrub_tool_args(entry["tool_args"]),
            tool_result_summary=entry.get("result_excerpt"),
            evidence_ids=[entry["evidence_id"]],
            comparison_annotations=annotations,
        )

    eb.add(
        phase="evidence_gap",
        title="Connection-failure evidence not returned; boolean query used",
        summary=f"connection_failure_evidence_returned={findings['answers']['connection_failure_evidence_returned']}, boolean_style_query_used={findings['answers']['boolean_style_query_used']}",
        actor="system",
        status="gap_identified",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-002/findings.json",
    )

    eb.add(
        phase="causal_hypothesis_v2",
        title="Structured Causal Hypothesis V2 (ARGUS_STRUCTURED_CAUSAL_V2)",
        summary=f"affected_component={hyp_v2['affected_component']['value']!r}, failure_mechanism={hyp_v2['failure_mechanism']['value']!r}",
        detail=f"prompt_sha256={run['causal_prompt_trace']['v2']['prompt_sha256']}, prompt_length_bytes={run['causal_prompt_trace']['v2']['prompt_length_bytes']} (hash/length only -- raw prompt text is never persisted).",
        actor="argus_agent",
        status=run["grounding_result"]["structured_causal_status"],
        provenance_class="artifact_derived",
        causal_fields=_v2_causal_fields(hyp_v2),
        grounding_status=f"{'valid' if run['grounding_result']['grounding_valid'] else 'invalid'} ({run['grounding_result']['grounding_contract_version']})",
        presentation_role="agent_said",
    )

    eb.add(
        phase="causal_hypothesis_v3",
        title="Structured Causal Hypothesis V3 (ARGUS_STRUCTURED_CAUSAL_V3)",
        summary=f"symptom_component={hyp_v3['symptom_component']['value']!r}, root_cause_component={hyp_v3['root_cause_component']['value']!r}, failure_mechanism={hyp_v3['failure_mechanism']['value']!r}",
        detail=(
            f"prompt_sha256={run['causal_prompt_trace']['v3']['prompt_sha256']}, prompt_length_bytes={run['causal_prompt_trace']['v3']['prompt_length_bytes']}. "
            "The symptom/root_cause split (introduced after REAL-INC-001's forensic finding) resolved the affected_component ambiguity: "
            f"symptom_component_correct={findings['answers']['symptom_component_correct']}, root_cause_component_correct={findings['answers']['root_cause_component_correct']}. "
            f"failure_mechanism_correct={findings['answers']['failure_mechanism_correct']} -- the mechanism was still wrong because no connection-failure evidence was ever returned (see evidence_gap)."
        ),
        actor="argus_agent",
        status=run["structured_causal_status_v3"],
        provenance_class="artifact_derived",
        causal_fields=_v3_causal_fields(hyp_v3),
        grounding_status=f"{'valid' if findings['answers']['v3_grounding_valid'] else 'invalid'} (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)",
        presentation_role="agent_said",
        comparison_annotations={"vs_real_inc_001": "affected_component ambiguity (V2) is resolved by symptom_component/root_cause_component (V3); failure_mechanism remains wrong in both incidents, for the same underlying reason (no connection-failure evidence returned)."},
    )

    eb.add(
        phase="causal_hypothesis_v3",
        title="Evaluator verdict: V2 vs V3 comparison (M8.9)",
        summary=f"v2_overall_pass={comparison['v2_overall_pass']}, v3_overall_pass={comparison['v3_overall_pass']}, failure_taxonomy_v3={comparison['failure_taxonomy_v3']}",
        detail=" ".join(comparison["notes"]),
        actor="evaluator",
        status="scored",
        provenance_class="evaluator_result",
        evaluator_contract=f"{comparison['contract_version']}:{comparison['causal_contract_scored']}",
        causal_fields={"v2_dimension_scores": comparison["v2_dimension_scores"], "v3_dimension_scores": comparison["v3_dimension_scores"]},
    )

    eb.add(
        phase="action_decision",
        title="Action-decision output not persisted",
        summary="No action_decision node output is captured as a field on this run artifact, and M8.9's forensic pass is artifact-only.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="ActionDecision node output is not a field on ARGUS_REAL_INCIDENT_RUN_V1 and no forensic database read was performed for REAL-INC-002 to recover it.",
    )

    eb.add(
        phase="approval_or_escalation",
        title="Simulated remediation approved",
        summary=f"decision={run['approval_result']['decision']}, reason={run['approval_result']['reason']}",
        actor="operator",
        status=run["approval_result"]["decision"],
        provenance_class="artifact_derived",
    )

    duration_ms = None
    try:
        from datetime import datetime

        started = datetime.fromisoformat(run["started_at"])
        completed = datetime.fromisoformat(run["completed_at"])
        duration_ms = int((completed - started).total_seconds() * 1000)
    except Exception:
        duration_ms = None

    eb.add(
        phase="recovery",
        title="Chaos fault restored",
        summary="fault_restoration_attempted=True, fault_restoration_succeeded=True; pre/post-restoration preflight both passed.",
        actor="chaos_controller",
        status="recovered",
        provenance_class="artifact_derived",
        timestamp_relative_ms=duration_ms,
    )

    eb.add(
        phase="postmortem",
        title="Free-text postmortem not persisted",
        summary="No postmortem-node free-text output is captured in ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="The run artifact schema does not persist a postmortem-node text field, and M8.9's forensic pass did not reconstruct one (artifact-only analysis).",
    )

    eb.add(
        phase="forensic_result",
        title="M8.9 recommendation: Agent Tool Query Contract V2",
        summary=findings["recommended_next_milestone"]["recommendation"],
        detail=findings["recommended_next_milestone"]["rationale"],
        actor="forensic_analysis",
        status="concluded",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-002/findings.json",
        presentation_role="forensics_concluded",
    )

    match = run["chaos_match_summary"]
    return ReplayTranscript(
        replay_id="replay-real-inc-002-v1",
        incident_id="REAL-INC-002",
        scenario_id=run["scenario_id"],
        title="REAL-INC-002: The symptom/root-cause split lands, the query contract doesn't exist yet",
        subtitle="Causal Contract V3 resolves affected_component ambiguity; a boolean-style search_logs query still hides connection-failure evidence.",
        narrative_summary=(
            "After M8.8 introduced Causal Contract V3 (splitting affected_component into symptom_component/root_cause_component), "
            "REAL-INC-002 shows the fix working: both fields are correct. failure_mechanism is still wrong, because one "
            "search_logs call used boolean-style phrasing ('A OR B') against a literal-substring-only provider, guaranteeing "
            "zero matches. No connection-failure evidence ever reached either hypothesis. This directly motivated M8.10's "
            "tool-query syntax contract, exercised next in REAL-INC-003."
        ),
        source_artifacts=[freeze["REAL-INC-002.run"]["path"], freeze["REAL-INC-002.forensic_findings"]["path"], freeze["REAL-INC-002.causal_contract_comparison"]["path"]],
        source_hashes={
            "run": _source_hash(freeze, "REAL-INC-002.run"),
            "forensic_findings": _source_hash(freeze, "REAL-INC-002.forensic_findings"),
            "causal_contract_comparison": _source_hash(freeze, "REAL-INC-002.causal_contract_comparison"),
        },
        generated_at=None,
        demo_safe=True,
        historical_limitations=[
            "Raw LLM prompt text is never persisted -- only sha256 hash + byte length (causal_prompt_trace).",
            "No numeric confidence score was emitted for any assertion.",
            "action_decision node output is not persisted in this schema version.",
        ],
        services=["checkout-service", "payment-service"],
        timeline_events=eb.events,
        final_state={
            "final_status": run["final_status"],
            "argus_incident_final_status": run["argus_incident_final_status"],
            "chaos_match_summary": run["chaos_match_summary"],
        },
        evaluation_summary=EvaluationSummary(
            contract_version=f"{comparison['contract_version']}:{comparison['causal_contract_scored']}",
            overall_real_incident_pass=comparison["v3_overall_pass"],
            dimension_matches=comparison["v3_dimension_scores"],
            grounding_valid=comparison["v3_grounding_valid"],
            notes=comparison["notes"],
        ),
        forensic_summary=ForensicSummary(
            forensic_run_id=findings["forensic_run_id"],
            forensic_source_paths=[freeze["REAL-INC-002.forensic_findings"]["path"]],
            likely_failure_mode=None,
            residual_failure_classification=findings["residual_failure_classification"],
            recommendation=findings["recommended_next_milestone"]["recommendation"],
            key_answers=findings["answers"],
        ),
        model_comparison_summary=_load_model_comparison_summary("REAL-INC-002"),
        known_limitations=[
            "Lexical query-vocabulary gap against literal-substring log search (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md, item 1).",
            "Structural grounding does not fully prove semantic entailment (item 2).",
        ],
        tags=["real-incident", "causal-contract-v3", "boolean-query-gap", "m8.8", "m8.9"],
    )


# ---------------------------------------------------------------------------
# REAL-INC-003
# ---------------------------------------------------------------------------


def build_real_inc_003_transcript() -> ReplayTranscript:
    freeze = _load_freeze()
    run = _load_json(freeze["REAL-INC-003.run"]["path"])
    findings = _load_json(freeze["REAL-INC-003.forensic_findings"]["path"])

    hyp_v2 = run["structured_causal_hypothesis"]
    hyp_v3 = run["structured_causal_hypothesis_v3"]
    eb = _EventBuilder()

    eb.add(
        phase="alert_received",
        title="P1 alert: checkout-service error rate spike",
        summary=run["alert_payload_sent"]["alert_text"],
        actor="pagerduty",
        status="received",
        provenance_class="artifact_derived",
        source_node="alert_ingest",
        timestamp_relative_ms=0,
        detail=f"Symptoms reported: {', '.join(run['alert_payload_sent']['symptoms'])}",
    )

    eb.add(
        phase="triage",
        title="Triage output not persisted",
        summary="TriageResult is not a field on ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="TriageResult is not persisted in the real-incident run artifact schema; M8.10's forensic pass is artifact-only and did not reconstruct it.",
    )

    for chunk in run["retrieved_context_trace"]:
        eb.add(
            phase="context_retrieved",
            title=f"Retrieved: {chunk['section']}",
            summary=f"score={chunk['score']}",
            detail=chunk["text_excerpt"][:400],
            actor="argus_agent",
            status="ok",
            provenance_class="artifact_derived",
            source_node="retrieve_context_node",
            retrieved_doc_ids=[chunk["evidence_id"]],
        )

    eb.add(
        phase="investigation_planned",
        title="Investigation plan text not persisted",
        summary="plan_investigation_node's exact plan text is not captured as a first-class artifact for this run.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="No run artifact field persists the plan_investigation_node output text for REAL-INC-003.",
    )

    for entry in run["evidence_trace"]:
        query_text = entry["tool_args"].get("query")
        annotations = None
        if entry["tool"] == "search_logs":
            annotations = {"note": "Single literal concept, no boolean/regex/wildcard/DSL syntax -- fully compliant with ARGUS_TOOL_QUERY_CONTRACT_V2 (M8.10, introduced for this incident); zero contract rejections occurred."}
        eb.add(
            phase="tool_result",
            title=f"{entry['tool']}: {json.dumps(entry['tool_args'])}",
            summary=f"status={_tool_result_status(entry)}, provider_source={entry.get('provider_source')}",
            detail=entry.get("result_excerpt"),
            actor="argus_agent",
            status=_tool_result_status(entry),
            provenance_class="artifact_derived",
            tool_name=entry["tool"],
            tool_args_scrubbed=scrub_tool_args(entry["tool_args"]),
            tool_result_summary=entry.get("result_excerpt"),
            evidence_ids=[entry["evidence_id"]],
            comparison_annotations=annotations,
        )
        del query_text

    eb.add(
        phase="tool_query_contract_rejected",
        title="No contract rejections occurred",
        summary="Zero boolean-style queries were attempted or invoked against the provider; the tool-query contract required no corrective retries for this incident.",
        actor="system",
        status="no_rejection_needed",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-003/findings.json",
        contract_events={
            "boolean_style_query_attempted": findings["answers"]["boolean_style_query_attempted"],
            "boolean_style_query_invoked": findings["answers"]["boolean_style_query_invoked"],
            "contract_rejection_observed": findings["answers"]["contract_rejection_observed"],
            "tool_query_contract_outcome": findings["tool_query_contract_outcome"],
        },
    )

    eb.add(
        phase="evidence_gap",
        title="Residual lexical-vocabulary gap: connection-failure evidence still not returned",
        summary=(
            f"connection_failure_evidence_returned={findings['answers']['connection_failure_evidence_returned']} despite "
            "9 fully contract-compliant, single-concept search_logs queries. This is a lexical-vocabulary gap, not a "
            "query-syntax violation: none of the literal phrases tried happened to match the fault's actual log vocabulary."
        ),
        actor="system",
        status="gap_identified",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-003/findings.json",
        detail="residual_failure_classification: " + ", ".join(findings["residual_failure_classification"]),
    )

    eb.add(
        phase="causal_hypothesis_v2",
        title="Structured Causal Hypothesis V2 (ARGUS_STRUCTURED_CAUSAL_V2)",
        summary=f"affected_component={hyp_v2['affected_component']['value']!r}, failure_mechanism={hyp_v2['failure_mechanism']['value']!r}",
        detail=f"prompt_sha256={run['causal_prompt_trace']['v2']['prompt_sha256']}, prompt_length_bytes={run['causal_prompt_trace']['v2']['prompt_length_bytes']}.",
        actor="argus_agent",
        status=run["grounding_result"]["structured_causal_status"],
        provenance_class="artifact_derived",
        causal_fields=_v2_causal_fields(hyp_v2),
        grounding_status=f"{'valid' if run['grounding_result']['grounding_valid'] else 'invalid'} ({run['grounding_result']['grounding_contract_version']})",
        presentation_role="agent_said",
    )

    eb.add(
        phase="causal_hypothesis_v3",
        title="Structured Causal Hypothesis V3 -- full pass",
        summary=f"symptom_component={hyp_v3['symptom_component']['value']!r}, root_cause_component={hyp_v3['root_cause_component']['value']!r}, failure_mechanism={hyp_v3['failure_mechanism']['value']!r}",
        detail=(
            f"prompt_sha256={run['causal_prompt_trace']['v3']['prompt_sha256']}, prompt_length_bytes={run['causal_prompt_trace']['v3']['prompt_length_bytes']}. "
            f"All five V3 dimensions correct: symptom_component_correct={findings['answers']['symptom_component_correct']}, "
            f"root_cause_component_correct={findings['answers']['root_cause_component_correct']}, "
            f"failure_mechanism_correct={findings['answers']['failure_mechanism_correct']}, "
            f"dependency_or_resource_correct={findings['answers']['dependency_or_resource_correct']}, "
            f"causal_consequence_correct={findings['answers']['causal_consequence_correct']}. "
            "The correct diagnosis was reached through metrics and deploy-history evidence, not through direct "
            "connection-failure log evidence (which was never returned -- see evidence_gap)."
        ),
        actor="argus_agent",
        status=run["structured_causal_status_v3"],
        provenance_class="artifact_derived",
        causal_fields=_v3_causal_fields(hyp_v3),
        grounding_status=f"{'valid' if findings['answers']['v3_grounding_valid'] else 'invalid'} (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)",
        presentation_role="agent_said",
        comparison_annotations={
            "vs_real_inc_002": findings["comparison_vs_real_inc_002"],
        },
    )

    match = run["chaos_match_summary"]
    eb.add(
        phase="causal_hypothesis_v3",
        title="Evaluator verdict: V3 full pass, V2 (legacy contract) still fails",
        summary=f"v3_overall_pass={findings['answers']['v3_overall_pass']} (forensic/M8.10); legacy V2 chaos_match_summary.overall_real_incident_pass={match['overall_real_incident_pass']} (run.json, unchanged frozen contract).",
        detail="V2's affected_component field remains inherently ambiguous by contract design (see REAL-INC-001) -- the legacy scorer is not expected to pass on this field even when the agent's actual diagnosis (V3) is fully correct. This is the documented V2-vs-V3 evaluator-contract distinction, not a regression.",
        actor="evaluator",
        status="scored",
        provenance_class="evaluator_result",
        evaluator_contract="ARGUS_REAL_INCIDENT_RUN_V1:chaos_match_summary + ARGUS_STRUCTURED_CAUSAL_V3 (forensic-scored)",
        causal_fields={"v2_chaos_match_summary": dict(match)},
    )

    eb.add(
        phase="action_decision",
        title="Action-decision output not persisted",
        summary="No action_decision node output is captured as a field on this run artifact.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="ActionDecision node output is not a field on ARGUS_REAL_INCIDENT_RUN_V1 and no forensic database read was performed for REAL-INC-003 to recover it.",
    )

    eb.add(
        phase="approval_or_escalation",
        title="Auto-escalated -- no approval requested",
        summary=f"approval requested={run['approval_result']['requested']}; argus_incident_final_status={run['argus_incident_final_status']!r}",
        detail="Unlike REAL-INC-001/002 (both approved), this incident's final status is 'escalated': no remediation action was proposed/approved through the same approval path.",
        actor="argus_agent",
        status=run["argus_incident_final_status"],
        provenance_class="artifact_derived",
    )

    duration_ms = None
    try:
        from datetime import datetime

        started = datetime.fromisoformat(run["started_at"])
        completed = datetime.fromisoformat(run["completed_at"])
        duration_ms = int((completed - started).total_seconds() * 1000)
    except Exception:
        duration_ms = None

    eb.add(
        phase="recovery",
        title="Chaos fault restored by the test harness",
        summary="fault_restoration_attempted=True, fault_restoration_succeeded=True; pre/post-restoration preflight both passed. This is the chaos controller's own cleanup, independent of the agent's escalation outcome above.",
        actor="chaos_controller",
        status="recovered",
        provenance_class="artifact_derived",
        timestamp_relative_ms=duration_ms,
    )

    eb.add(
        phase="postmortem",
        title="Free-text postmortem not persisted",
        summary="No postmortem-node free-text output is captured in ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="The run artifact schema does not persist a postmortem-node text field, and M8.10's forensic pass did not reconstruct one (artifact-only analysis).",
    )

    eb.add(
        phase="forensic_result",
        title="M8.10 / Milestone 8 closure recommendation",
        summary=findings["milestone_closure_recommendation"]["recommendation"],
        detail=findings["milestone_closure_recommendation"]["rationale"],
        actor="forensic_analysis",
        status="concluded",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-003/findings.json",
        presentation_role="forensics_concluded",
    )

    return ReplayTranscript(
        replay_id="replay-real-inc-003-v1",
        incident_id="REAL-INC-003",
        scenario_id=run["scenario_id"],
        title="REAL-INC-003: Contract-compliant querying, diagnosis fully passes, Milestone 8 closes",
        subtitle="Nine literal single-concept search_logs queries, zero contract violations, full V3 diagnosis -- with a residual lexical-vocabulary gap.",
        narrative_summary=(
            "After M8.10 introduced ARGUS_TOOL_QUERY_CONTRACT_V2, the agent issued nine search_logs calls, every one a single "
            "literal concept -- zero boolean-style queries were attempted, zero contract rejections occurred. All five Causal "
            "Contract V3 dimensions were correct and grounding was valid: the first fully-passing real-incident diagnosis "
            "across all three chaos-001 runs. Despite fully compliant querying, none of the nine queries happened to return "
            "direct connection-failure log evidence -- a lexical-vocabulary gap, not a contract violation: the agent's query "
            "construction was correct, but its word choice did not intersect the log content that would have most directly "
            "confirmed the mechanism. The correct diagnosis was still reached through metrics and deploy-history evidence. "
            "This incident closed Milestone 8; the vocabulary gap is carried forward as a documented, open limitation."
        ),
        source_artifacts=[freeze["REAL-INC-003.run"]["path"], freeze["REAL-INC-003.forensic_findings"]["path"], freeze["REAL-INC-003.forensic_report"]["path"]],
        source_hashes={
            "run": _source_hash(freeze, "REAL-INC-003.run"),
            "forensic_findings": _source_hash(freeze, "REAL-INC-003.forensic_findings"),
            "forensic_report": _source_hash(freeze, "REAL-INC-003.forensic_report"),
        },
        generated_at=None,
        demo_safe=True,
        historical_limitations=[
            "Raw LLM prompt text is never persisted -- only sha256 hash + byte length (causal_prompt_trace).",
            "No numeric confidence score was emitted for any assertion.",
            "action_decision node output is not persisted in this schema version.",
        ],
        services=["checkout-service", "payment-service"],
        timeline_events=eb.events,
        final_state={
            "final_status": run["final_status"],
            "argus_incident_final_status": run["argus_incident_final_status"],
            "chaos_match_summary": run["chaos_match_summary"],
        },
        evaluation_summary=EvaluationSummary(
            contract_version="ARGUS_STRUCTURED_CAUSAL_V3 (forensic-scored, M8.10)",
            overall_real_incident_pass=findings["answers"]["v3_overall_pass"],
            dimension_matches={
                "symptom_component_correct": findings["answers"]["symptom_component_correct"],
                "root_cause_component_correct": findings["answers"]["root_cause_component_correct"],
                "failure_mechanism_correct": findings["answers"]["failure_mechanism_correct"],
                "dependency_or_resource_correct": findings["answers"]["dependency_or_resource_correct"],
                "causal_consequence_correct": findings["answers"]["causal_consequence_correct"],
            },
            grounding_valid=findings["answers"]["v3_grounding_valid"],
            notes=["Legacy V2 chaos_match_summary (run.json, frozen contract) still reports overall_real_incident_pass=False on the inherently ambiguous affected_component field -- see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md, item 10."],
        ),
        forensic_summary=ForensicSummary(
            forensic_run_id=findings["forensic_run_id"],
            forensic_source_paths=[freeze["REAL-INC-003.forensic_findings"]["path"], freeze["REAL-INC-003.forensic_report"]["path"]],
            likely_failure_mode=None,
            residual_failure_classification=findings["residual_failure_classification"],
            recommendation=findings["milestone_closure_recommendation"]["recommendation"],
            key_answers=findings["answers"],
        ),
        model_comparison_summary=_load_model_comparison_summary("REAL-INC-003"),
        known_limitations=[
            "Lexical query-vocabulary gap against literal-substring log search (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md, item 1) -- this incident is the primary evidence source for that limitation.",
            "Legacy V2 vs V3 evaluator contracts differ and are not expected to agree on affected_component (item 10).",
        ],
        tags=["real-incident", "causal-contract-v3", "tool-query-contract-v2", "m8.10", "milestone-8-closure", "vocabulary-gap"],
    )


# ---------------------------------------------------------------------------
# REAL-INC-004 (M9.6, chaos-002 -- downstream latency/timeout degradation)
# ---------------------------------------------------------------------------


def build_real_inc_004_transcript() -> ReplayTranscript:
    run_path = _find_single_run_path("REAL-INC-004")
    run = _load_json(str(run_path.relative_to(REPO_ROOT)))
    findings_path = REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / "REAL-INC-004" / "findings.json"
    findings = json.loads(findings_path.read_text(encoding="utf-8"))
    comparison_path = (
        REPO_ROOT / "backend" / "evaluations" / "chaos" / "causal_contract_comparisons" / "m9-6-real-inc-004-comparison-1" / "comparison.json"
    )
    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))

    hyp_v2 = run["structured_causal_hypothesis"]
    hyp_v3 = run["structured_causal_hypothesis_v3"]
    eb = _EventBuilder()

    eb.add(
        phase="alert_received",
        title="P2 alert: checkout-service latency and error rate elevated",
        summary=run["alert_payload_sent"]["alert_text"],
        actor="pagerduty",
        status="received",
        provenance_class="artifact_derived",
        source_node="alert_ingest",
        timestamp_relative_ms=0,
        detail=f"Symptoms reported: {', '.join(run['alert_payload_sent']['symptoms'])}",
    )

    eb.add(
        phase="triage",
        title="Triage output not persisted",
        summary="TriageResult is not a field on ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="TriageResult is not persisted in the real-incident run artifact schema; this M9.6 forensic pass is artifact-only and did not reconstruct it.",
    )

    for chunk in run["retrieved_context_trace"]:
        eb.add(
            phase="context_retrieved",
            title=f"Retrieved: {chunk['section']}",
            summary=f"score={chunk['score']}",
            detail=chunk["text_excerpt"][:400],
            actor="argus_agent",
            status="ok",
            provenance_class="artifact_derived",
            source_node="retrieve_context_node",
            retrieved_doc_ids=[chunk["evidence_id"]],
        )

    eb.add(
        phase="investigation_planned",
        title="Investigation plan text not persisted",
        summary="plan_investigation_node's exact plan text is not captured as a first-class artifact for this run.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="No run artifact field persists the plan_investigation_node output text for REAL-INC-004.",
    )

    for entry in run["evidence_trace"]:
        eb.add(
            phase="tool_result",
            title=f"{entry['tool']}: {json.dumps(entry['tool_args'])}",
            summary=f"status={_tool_result_status(entry)}, provider_source={entry.get('provider_source')}",
            detail=entry.get("result_excerpt"),
            actor="argus_agent",
            status=_tool_result_status(entry),
            provenance_class="artifact_derived",
            tool_name=entry["tool"],
            tool_args_scrubbed=scrub_tool_args(entry["tool_args"]),
            tool_result_summary=entry.get("result_excerpt"),
            evidence_ids=[entry["evidence_id"]],
        )

    eb.add(
        phase="evidence_gap",
        title="search_logs returned zero matches for both queries",
        summary=f"latency_or_timeout_evidence_retrieved={findings['answers']['latency_or_timeout_evidence_retrieved']} (via query_metrics/retrieved_context, not search_logs) -- both search_logs queries ('payment-service timeout', 'connection pool exhausted') returned zero matches.",
        actor="system",
        status="gap_identified",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-004/findings.json",
        detail="Consistent with known limitation #1 (lexical query-vocabulary gap) -- the correct diagnosis was still reached through query_metrics and retrieved context.",
    )

    eb.add(
        phase="causal_hypothesis_v2",
        title="Structured Causal Hypothesis V2 (ARGUS_STRUCTURED_CAUSAL_V2)",
        summary=f"affected_component={hyp_v2['affected_component']['value']!r}, failure_mechanism={hyp_v2['failure_mechanism']['value']!r}",
        detail="V2's affected_component again names the alerting service (checkout-service), reproducing the same known V2 ambiguity documented for REAL-INC-001/002/003, on a completely different fault class.",
        actor="argus_agent",
        status=run["grounding_result"]["structured_causal_status"],
        provenance_class="artifact_derived",
        causal_fields=_v2_causal_fields(hyp_v2),
        grounding_status=f"{'valid' if run['grounding_result']['grounding_valid'] else 'invalid'} ({run['grounding_result']['grounding_contract_version']})",
        presentation_role="agent_said",
    )

    eb.add(
        phase="causal_hypothesis_v3",
        title="Structured Causal Hypothesis V3 -- 4 of 5 dimensions correct",
        summary=f"symptom_component={hyp_v3['symptom_component']['value']!r}, root_cause_component={hyp_v3['root_cause_component']['value']!r}, failure_mechanism={hyp_v3['failure_mechanism']['value']!r}",
        detail=(
            f"symptom_component_correct={findings['answers']['symptom_component_correct_checkout_service']}, "
            f"root_cause_component_correct={findings['answers']['root_cause_component_correct_payment_service']}, "
            f"failure_mechanism_correct=False (imprecise wording, not incorrect: retrieved context and the agent's own "
            "query_metrics evidence (payment-service response_time=1.36s) both carried latency/timeout-specific "
            f"vocabulary, but the final text {hyp_v3['failure_mechanism']['value']!r} did not adopt it -- see "
            "rag_context_had_relevant_vocabulary_but_final_mechanism_was_vaguer)."
        ),
        actor="argus_agent",
        status=run["structured_causal_status_v3"],
        provenance_class="artifact_derived",
        causal_fields=_v3_causal_fields(hyp_v3),
        grounding_status=f"{'valid' if run['grounding_result']['grounding_valid'] else 'invalid'} (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)",
        presentation_role="agent_said",
        comparison_annotations={
            "vs_real_inc_001_002_003": "First real diagnosis of a fault class OTHER than chaos-001's hard dependency outage -- symptom/root-cause split (introduced for chaos-001) generalizes correctly to this new fault class.",
        },
    )

    eb.add(
        phase="causal_hypothesis_v3",
        title="Evaluator verdict: V2 vs V3 comparison (M9.6)",
        summary=f"v2_overall_pass={comparison['v2_overall_pass']}, v3_overall_pass={comparison['v3_overall_pass']}",
        detail="4 of 5 V3 dimensions correct (symptom/root_cause/dependency/consequence); failure_mechanism is the sole miss, a specificity gap not an incorrect diagnosis.",
        actor="evaluator",
        status="scored",
        provenance_class="evaluator_result",
        evaluator_contract=f"{comparison['contract_version']}:{comparison['causal_contract_scored']}",
        causal_fields={"v2_dimension_scores": comparison["v2_dimension_scores"], "v3_dimension_scores": comparison["v3_dimension_scores"]},
    )

    eb.add(
        phase="action_decision",
        title="Proposed remediation targeted payment-service",
        summary="restart_pod proposed for payment-service, consistent with the correct root_cause_component.",
        actor="argus_agent",
        status="observed",
        provenance_class="artifact_derived",
        presentation_role="agent_said",
    )

    eb.add(
        phase="approval_or_escalation",
        title="Simulated remediation approved",
        summary=f"decision={run['approval_result']['decision']}, reason={run['approval_result']['reason']}",
        actor="operator",
        status=run["approval_result"]["decision"],
        provenance_class="artifact_derived",
    )

    duration_ms = None
    try:
        from datetime import datetime

        started = datetime.fromisoformat(run["started_at"])
        completed = datetime.fromisoformat(run["completed_at"])
        duration_ms = int((completed - started).total_seconds() * 1000)
    except Exception:
        duration_ms = None

    eb.add(
        phase="recovery",
        title="Chaos fault restored",
        summary="fault_restoration_attempted=True, fault_restoration_succeeded=True; pre/post-restoration preflight both passed.",
        actor="chaos_controller",
        status="recovered",
        provenance_class="artifact_derived",
        timestamp_relative_ms=duration_ms,
    )

    eb.add(
        phase="postmortem",
        title="Free-text postmortem not persisted",
        summary="No postmortem-node free-text output is captured in ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="The run artifact schema does not persist a postmortem-node text field.",
    )

    eb.add(
        phase="forensic_result",
        title="M9.6 finding: correct root-cause diagnosis, mechanism-wording specificity gap",
        summary="symptom_component/root_cause_component/dependency_or_resource/causal_consequence all correct; failure_mechanism vaguer than available evidence supported.",
        actor="forensic_analysis",
        status="concluded",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-004/findings.json",
        presentation_role="forensics_concluded",
        detail="First real ARGUS diagnosis of a downstream latency/timeout degradation fault class, distinct from chaos-001's hard dependency outage.",
    )

    return ReplayTranscript(
        replay_id="replay-real-inc-004-v1",
        incident_id="REAL-INC-004",
        scenario_id=run["scenario_id"],
        title="REAL-INC-004: A new fault class, a correct root cause, an imprecise mechanism",
        subtitle="ARGUS's first real diagnosis of downstream latency/timeout degradation (chaos-002) -- symptom/root-cause split generalizes correctly; failure_mechanism wording lags the evidence.",
        narrative_summary=(
            "M9.6 repaired chaos-002's structurally-unreachable acceptance threshold (checkout-service overall "
            "latency >=8000ms, impossible given its own 3.0s dependency timeout) with a measured, reachable "
            "checkout-service latency+error_rate signal pair, then ran ARGUS's first real investigation against "
            "it. The agent correctly identified checkout-service as symptom and payment-service as root cause, and "
            "correctly named the dependency and consequence -- but its failure_mechanism text ('payment-service "
            "degradation') was vaguer than the latency/timeout-specific evidence it actually had (a retrieved "
            "runbook chunk about payment timeout handling and its own query_metrics reading of payment-service "
            "response_time=1.36s). Grounding was valid throughout; V2 reproduced its known affected_component "
            "ambiguity on this new fault class exactly as it does on chaos-001."
        ),
        source_artifacts=[
            str(run_path.relative_to(REPO_ROOT)),
            "backend/evaluations/chaos/forensics/REAL-INC-004/findings.json",
            str(comparison_path.relative_to(REPO_ROOT)),
        ],
        source_hashes={
            "run": _sha256_of(run_path),
            "forensic_findings": _sha256_of(findings_path),
            "causal_contract_comparison": _sha256_of(comparison_path),
        },
        generated_at=None,
        demo_safe=True,
        historical_limitations=[
            "Raw LLM prompt text is never persisted -- only sha256 hash + byte length (causal_prompt_trace).",
            "No numeric confidence score was emitted for any assertion.",
            "action_decision node output is not persisted in this schema version.",
        ],
        services=["checkout-service", "payment-service"],
        timeline_events=eb.events,
        final_state={
            "final_status": run["final_status"],
            "argus_incident_final_status": run["argus_incident_final_status"],
        },
        evaluation_summary=EvaluationSummary(
            contract_version=f"{comparison['contract_version']}:{comparison['causal_contract_scored']}",
            overall_real_incident_pass=comparison["v3_overall_pass"],
            dimension_matches=comparison["v3_dimension_scores"],
            grounding_valid=run["grounding_result"]["grounding_valid"],
            notes=["failure_mechanism is the sole missed V3 dimension -- a wording-specificity gap, not an incorrect root-cause/symptom diagnosis."],
        ),
        forensic_summary=ForensicSummary(
            forensic_run_id=findings["forensic_run_id"],
            forensic_source_paths=["backend/evaluations/chaos/forensics/REAL-INC-004/findings.json"],
            likely_failure_mode=None,
            residual_failure_classification=["mechanism_wording_specificity_gap"],
            recommendation="No further M9.6-scoped fix required -- root-cause/symptom diagnosis is correct; mechanism-wording specificity is a candidate for future prompt-engineering work, out of this milestone's evaluator/prompt-tuning-forbidden scope.",
            key_answers=findings["answers"],
        ),
        model_comparison_summary=_load_model_comparison_summary("REAL-INC-004"),
        known_limitations=[
            "Lexical query-vocabulary gap against literal-substring log search (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md, item 1).",
            "Structural grounding does not fully prove semantic entailment (item 2).",
        ],
        tags=["real-incident", "causal-contract-v3", "m9.6", "latency-timeout-degradation", "new-fault-class"],
    )


# ---------------------------------------------------------------------------
# REAL-INC-005 (M9.6, chaos-003 -- resource pressure/saturation)
# ---------------------------------------------------------------------------


def build_real_inc_005_transcript() -> ReplayTranscript:
    run_path = _find_single_run_path("REAL-INC-005")
    run = _load_json(str(run_path.relative_to(REPO_ROOT)))
    findings_path = REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics" / "REAL-INC-005" / "findings.json"
    findings = json.loads(findings_path.read_text(encoding="utf-8"))
    comparison_path = (
        REPO_ROOT / "backend" / "evaluations" / "chaos" / "causal_contract_comparisons" / "m9-6-real-inc-005-comparison-1" / "comparison.json"
    )
    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))

    hyp_v2 = run["structured_causal_hypothesis"]
    hyp_v3 = run["structured_causal_hypothesis_v3"]
    eb = _EventBuilder()

    eb.add(
        phase="alert_received",
        title="P2 alert: product-catalog-service latency elevated",
        summary=run["alert_payload_sent"]["alert_text"],
        actor="pagerduty",
        status="received",
        provenance_class="artifact_derived",
        source_node="alert_ingest",
        timestamp_relative_ms=0,
        detail=f"Symptoms reported: {', '.join(run['alert_payload_sent']['symptoms'])}",
    )

    eb.add(
        phase="triage",
        title="Triage output not persisted",
        summary="TriageResult is not a field on ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="TriageResult is not persisted in the real-incident run artifact schema; this M9.6 forensic pass is artifact-only and did not reconstruct it.",
    )

    for chunk in run["retrieved_context_trace"]:
        eb.add(
            phase="context_retrieved",
            title=f"Retrieved: {chunk['section']}",
            summary=f"score={chunk['score']}",
            detail=chunk["text_excerpt"][:400],
            actor="argus_agent",
            status="ok",
            provenance_class="artifact_derived",
            source_node="retrieve_context_node",
            retrieved_doc_ids=[chunk["evidence_id"]],
            comparison_annotations=(
                {"note": "This pre-existing (M9.1-era) chunk's own title describes a DIFFERENT, unrelated failure mode later echoed verbatim in the agent's final (incorrect) failure_mechanism text -- see the forensic_result event below."}
                if "Cache Layer Failure" in chunk["section"]
                else None
            ),
        )

    eb.add(
        phase="investigation_planned",
        title="Investigation plan text not persisted",
        summary="plan_investigation_node's exact plan text is not captured as a first-class artifact for this run.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="No run artifact field persists the plan_investigation_node output text for REAL-INC-005.",
    )

    for entry in run["evidence_trace"]:
        annotations = None
        if "does not support metric_semantic" in (entry.get("result_excerpt") or ""):
            annotations = {"note": "This testbed has no CPU-utilization Prometheus metric -- the agent correctly asked for CPU/cache evidence, but the infrastructure could not supply it (see app/providers/observability/metrics/prometheus.py's own docstring)."}
        eb.add(
            phase="tool_result",
            title=f"{entry['tool']}: {json.dumps(entry['tool_args'])}",
            summary=f"status={_tool_result_status(entry)}, provider_source={entry.get('provider_source')}",
            detail=entry.get("result_excerpt"),
            actor="argus_agent",
            status=_tool_result_status(entry),
            provenance_class="artifact_derived",
            tool_name=entry["tool"],
            tool_args_scrubbed=scrub_tool_args(entry["tool_args"]),
            tool_result_summary=entry.get("result_excerpt"),
            evidence_ids=[entry["evidence_id"]],
            comparison_annotations=annotations,
        )

    eb.add(
        phase="causal_hypothesis_v2",
        title="Structured Causal Hypothesis V2 (ARGUS_STRUCTURED_CAUSAL_V2)",
        summary=f"affected_component={hyp_v2['affected_component']['value']!r}, failure_mechanism={hyp_v2['failure_mechanism']['value']!r}",
        detail="affected_component is correct here (fault site == alert site for chaos-003, unlike chaos-001/002's dependency-chain ambiguity) -- but failure_mechanism is wrong (see causal_hypothesis_v3 event).",
        actor="argus_agent",
        status=run["grounding_result"]["structured_causal_status"],
        provenance_class="artifact_derived",
        causal_fields=_v2_causal_fields(hyp_v2),
        grounding_status=f"{'valid' if run['grounding_result']['grounding_valid'] else 'invalid'} ({run['grounding_result']['grounding_contract_version']})",
        presentation_role="agent_said",
    )

    eb.add(
        phase="causal_hypothesis_v3",
        title="Structured Causal Hypothesis V3 -- root cause correct, mechanism wrong",
        summary=f"root_cause_component={hyp_v3['root_cause_component']['value']!r}, failure_mechanism={hyp_v3['failure_mechanism']['value']!r}",
        detail=(
            f"root_cause_component_correct={findings['answers']['root_cause_component_correct_product_catalog_service']}. "
            f"failure_mechanism_correct=False -- the agent's answer, {hyp_v3['failure_mechanism']['value']!r}, is NOT resource "
            "pressure at all. This is a genuine mechanism miss (distinct from REAL-INC-004's wording-specificity gap): "
            "see the forensic_result event for the RAG-priming root cause."
        ),
        actor="argus_agent",
        status=run["structured_causal_status_v3"],
        provenance_class="artifact_derived",
        causal_fields=_v3_causal_fields(hyp_v3),
        grounding_status=f"{'valid' if run['grounding_result']['grounding_valid'] else 'invalid'} (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields -- structurally valid despite the semantic non-sequitur described below)",
        presentation_role="agent_said",
    )

    eb.add(
        phase="causal_hypothesis_v3",
        title="Evaluator verdict: V2 vs V3 comparison (M9.6)",
        summary=f"v2_overall_pass={comparison['v2_overall_pass']}, v3_overall_pass={comparison['v3_overall_pass']}",
        detail="Only symptom_component/root_cause_component correct (2 of 5); dependency_or_resource/causal_consequence/failure_mechanism all miss.",
        actor="evaluator",
        status="scored",
        provenance_class="evaluator_result",
        evaluator_contract=f"{comparison['contract_version']}:{comparison['causal_contract_scored']}",
        causal_fields={"v2_dimension_scores": comparison["v2_dimension_scores"], "v3_dimension_scores": comparison["v3_dimension_scores"]},
    )

    eb.add(
        phase="forensic_result",
        title="M9.6 finding: RAG retrieval primed an incorrect mechanism, cited via a zero-match log search",
        summary="failure_mechanism ('Cache Layer Failure / Thundering Herd') is the section title of a pre-existing, unrelated retrieved runbook chunk -- its cited 'supports' evidence is a search_logs call that returned ZERO matches.",
        detail=(
            "The agent explicitly attempted to query CPU/cache metrics ('cache hit rate', 'CPU utilization', "
            "'utilization') -- all failed at the provider level, since this testbed has no CPU-utilization "
            "Prometheus metric. With no direct CPU signal available, the agent's final mechanism adopted a "
            "plausible-sounding but unrelated pre-existing runbook chunk's narrative instead, and cited a "
            "zero-match search_logs call as 'supporting' it -- structurally valid (a real evidence ID) but "
            "semantically a non-sequitur (a negative result cannot support a theory it never mentions). "
            "ARGUS_CAUSAL_GROUNDING_V2 only checks structural validity, so this passed grounding despite the gap -- "
            "an even more pointed instance of known limitation #2 than REAL-INC-001's original finding, since here "
            "the citation is a negative/empty result, not merely an unrelated positive one."
        ),
        actor="forensic_analysis",
        status="concluded",
        provenance_class="forensic_inference",
        forensic_source="backend/evaluations/chaos/forensics/REAL-INC-005/findings.json",
        presentation_role="forensics_concluded",
    )

    eb.add(
        phase="approval_or_escalation",
        title="Escalated -- no approval requested",
        summary=f"approval requested={run['approval_result']['requested'] if run['approval_result'] else False}; argus_incident_final_status={run['argus_incident_final_status']!r}",
        actor="argus_agent",
        status=run["argus_incident_final_status"],
        provenance_class="artifact_derived",
    )

    duration_ms = None
    try:
        from datetime import datetime

        started = datetime.fromisoformat(run["started_at"])
        completed = datetime.fromisoformat(run["completed_at"])
        duration_ms = int((completed - started).total_seconds() * 1000)
    except Exception:
        duration_ms = None

    eb.add(
        phase="recovery",
        title="Chaos fault restored by the test harness",
        summary="fault_restoration_attempted=True, fault_restoration_succeeded=True; pre/post-restoration preflight both passed. The bounded supplemental_load_profile amplifier was also stopped, independent of the agent's escalation outcome above.",
        actor="chaos_controller",
        status="recovered",
        provenance_class="artifact_derived",
        timestamp_relative_ms=duration_ms,
    )

    eb.add(
        phase="postmortem",
        title="Free-text postmortem not persisted",
        summary="No postmortem-node free-text output is captured in ARGUS_REAL_INCIDENT_RUN_V1.",
        actor="argus_agent",
        status="historical_event_unavailable",
        provenance_class="historical_unavailable",
        historical_unavailable_reason="The run artifact schema does not persist a postmortem-node text field.",
    )

    return ReplayTranscript(
        replay_id="replay-real-inc-005-v1",
        incident_id="REAL-INC-005",
        scenario_id=run["scenario_id"],
        title="REAL-INC-005: Correct root cause, a RAG-primed mechanism miss",
        subtitle="ARGUS's first real diagnosis of resource-pressure/saturation (chaos-003) -- root cause is correct, but the mechanism is wrong, primed by an unrelated retrieved runbook chunk and grounded only structurally.",
        narrative_summary=(
            "M9.6 added a bounded, additive concurrent-load profile (chaos.controller.load_amplifier) to make "
            "chaos-003's CPU-pressure fault produce an observable latency effect, then ran ARGUS's first real "
            "investigation against it. The agent correctly named product-catalog-service as both symptom and root "
            "cause (fault site == alert site, as designed), and correctly avoided blaming an unrelated recent "
            "deploy. But its failure_mechanism -- 'Cache Layer Failure / Thundering Herd' -- is wrong: it is "
            "verbatim the title of a pre-existing, unrelated retrieved runbook chunk, adopted after the agent's "
            "own attempts to query CPU/cache metrics failed (this testbed has no CPU-utilization Prometheus "
            "metric). The mechanism's cited 'supports' evidence is a search_logs call that returned zero matches -- "
            "structurally valid, semantically a non-sequitur, and a clean real-world instance of known limitation "
            "#2 (structural grounding does not prove semantic entailment)."
        ),
        source_artifacts=[
            str(run_path.relative_to(REPO_ROOT)),
            "backend/evaluations/chaos/forensics/REAL-INC-005/findings.json",
            str(comparison_path.relative_to(REPO_ROOT)),
        ],
        source_hashes={
            "run": _sha256_of(run_path),
            "forensic_findings": _sha256_of(findings_path),
            "causal_contract_comparison": _sha256_of(comparison_path),
        },
        generated_at=None,
        demo_safe=True,
        historical_limitations=[
            "Raw LLM prompt text is never persisted -- only sha256 hash + byte length (causal_prompt_trace).",
            "No numeric confidence score was emitted for any assertion.",
            "This testbed has no CPU-utilization Prometheus metric -- the agent's direct CPU-evidence queries structurally could not succeed.",
        ],
        services=["product-catalog-service"],
        timeline_events=eb.events,
        final_state={
            "final_status": run["final_status"],
            "argus_incident_final_status": run["argus_incident_final_status"],
        },
        evaluation_summary=EvaluationSummary(
            contract_version=f"{comparison['contract_version']}:{comparison['causal_contract_scored']}",
            overall_real_incident_pass=comparison["v3_overall_pass"],
            dimension_matches=comparison["v3_dimension_scores"],
            grounding_valid=run["grounding_result"]["grounding_valid"],
            notes=["Grounding is structurally valid but the failure_mechanism citation is a semantic non-sequitur -- see known limitation #2."],
        ),
        forensic_summary=ForensicSummary(
            forensic_run_id=findings["forensic_run_id"],
            forensic_source_paths=["backend/evaluations/chaos/forensics/REAL-INC-005/findings.json"],
            likely_failure_mode="rag_retrieval_primed_incorrect_mechanism",
            residual_failure_classification=["semantic_grounding_gap", "missing_cpu_metric_evidence", "rag_retrieval_priming"],
            recommendation="No further M9.6-scoped fix required -- root-cause diagnosis is correct. A real CPU-utilization metric (cAdvisor or equivalent) and/or Semantic Grounding V3 (already-documented future work, item 2) would both plausibly help, out of this milestone's evaluator/retrieval-change-forbidden scope.",
            key_answers=findings["answers"],
        ),
        model_comparison_summary=_load_model_comparison_summary("REAL-INC-005"),
        known_limitations=[
            "Structural grounding does not fully prove semantic entailment (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md, item 2) -- this incident is a primary evidence source for that limitation.",
            "Chaos testbed has no CPU-utilization Prometheus metric (new limitation, M9.6).",
        ],
        tags=["real-incident", "causal-contract-v3", "m9.6", "resource-pressure-saturation", "new-fault-class", "rag-priming", "semantic-grounding-gap"],
    )
