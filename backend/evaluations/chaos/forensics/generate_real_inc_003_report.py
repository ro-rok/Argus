"""M8.10 Phase I: artifact-only forensic report generator for REAL-INC-003.

Like M8.9's REAL-INC-002 generator, this needs NO MongoDB lookup -- the
M8.8 bounded/scrubbed `evidence_trace`/`retrieved_context_trace`/
`causal_prompt_trace` fields on `RealIncidentRunArtifact` already carry
everything Phase I's fourteen forensic questions need, PLUS the new M8.10
tool-query-contract events (`status == "tool_query_contract_rejected"`
entries), which flow through the SAME bounded/scrubbed evidence-trace
fields with no schema change. If the artifact is missing those fields (e.g.
it predates M8.8) or fails schema validation, this script stops and reports
the defect rather than falling back to a live database lookup.

Also loads the existing, already-persisted REAL-INC-002 artifact for the
REAL-INC-002-vs-REAL-INC-003 comparison Phase I requires -- read-only, never
mutated, never re-scored differently than its own frozen M8.9 forensic
report already did.

Read-only: never reruns REAL-INC-003, never mutates the artifact it reads,
never touches REAL-INC-001 or REAL-INC-002.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from chaos.real_incident.schemas import RealIncidentRunArtifact, load_run_artifact
from chaos.registry import load_all_scenarios

from evaluations.chaos.forensics.bounded_artifact_analysis import (
    CONNECTION_FAILURE_KEYWORDS,
    TIMEOUT_KEYWORDS,
    agent_retry_observed,
    agent_retry_search_logs_calls_after_rejection,
    boolean_style_query_attempted,
    boolean_style_query_invoked,
    bounded_search_logs_keyword_hits,
    contract_rejection_events,
    contract_rejection_observed,
    detect_boolean_style_queries,
    first_retry_query_after_rejection,
    resolve_v3_supports_references,
    semantic_relevance_heuristic,
    timeout_first_appeared_in,
)
from evaluations.chaos.forensics.trace_analysis import causal_assertion_text
from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record

REPO_ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent / "REAL-INC-003"
REAL_INC_002_RUN_PATH = (
    REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / "REAL-INC-002" / "run-20260708T170507Z-4826ef46" / "run.json"
)

V3_PRIMARY_FIELDS = ("symptom_component", "root_cause_component", "failure_mechanism", "dependency_or_resource", "causal_consequence")


class DefectiveArtifactError(Exception):
    """Raised when the REAL-INC-003 artifact is missing the M8.8 bounded-
    trace fields Phase I needs, or otherwise fails validation -- per the
    M8.10 spec, this stops the forensic pass rather than silently falling
    back to a live MongoDB lookup."""


def _assert_artifact_sufficient_for_artifact_only_forensics(artifact: RealIncidentRunArtifact) -> None:
    if artifact.evidence_trace == [] and artifact.retrieved_context_trace == []:
        raise DefectiveArtifactError(
            f"REAL-INC-003 artifact {artifact.run_id!r} has no evidence_trace/retrieved_context_trace entries -- "
            "the M8.8 bounded-trace fields appear absent or empty. Per the M8.10 spec, artifact-only forensics "
            "stops here rather than falling back to a live MongoDB lookup; investigate the run artifact before "
            "proceeding."
        )


def _resolve_supports_relevance(hypothesis_v3: dict | None, evidence_trace: list[dict], retrieved_context_trace: list[dict]) -> dict:
    resolved = resolve_v3_supports_references(hypothesis_v3, evidence_trace, retrieved_context_trace)
    annotated: dict[str, list[dict]] = {}
    for field, refs in resolved.items():
        field_value = causal_assertion_text(hypothesis_v3, field)
        annotated[field] = [
            {**ref, "semantically_relevant_heuristic": semantic_relevance_heuristic(field_value, [ref])} for ref in refs
        ]
    return annotated


def _classify_tool_query_contract_outcome(*, attempted: bool, invoked: bool, rejection_observed: bool, retry_observed: bool) -> str:
    """The Phase J Path A / Path B / regression / stuck classification --
    purely mechanical over the four measured booleans, never a semantic
    judgment."""
    if not attempted:
        return "path_a_prompt_level_compliance"
    if invoked:
        return "contract_not_enforced_regression"
    if rejection_observed and retry_observed:
        return "path_b_runtime_contract_recovery"
    if rejection_observed and not retry_observed:
        return "contract_enforced_agent_never_retried"
    return "unexplained_non_invocation"


def _classify_residual_failure(
    *,
    tool_query_contract_outcome: str,
    connection_evidence_returned: bool,
    root_cause_ok: bool,
    mechanism_ok: bool,
    semantic_gap_detected: bool,
    v3_grounding_valid: bool,
) -> list[str]:
    tags: list[str] = []
    if tool_query_contract_outcome == "path_a_prompt_level_compliance":
        tags.append("tool_query_contract_compliant_no_violation_attempted")
    elif tool_query_contract_outcome == "path_b_runtime_contract_recovery":
        tags.append("tool_query_contract_enforced_and_recovered")
    elif tool_query_contract_outcome == "contract_not_enforced_regression":
        tags.append("tool_query_contract_mismatch")
    elif tool_query_contract_outcome == "contract_enforced_agent_never_retried":
        tags.append("tool_query_contract_enforced_but_agent_did_not_retry")
    else:
        tags.append("tool_query_contract_outcome_unexplained")

    if not connection_evidence_returned:
        tags.append("missing_evidence")
    if not root_cause_ok:
        tags.append("root_cause_component_regression")
    if connection_evidence_returned and not mechanism_ok:
        if v3_grounding_valid and semantic_gap_detected:
            tags.append("semantic_grounding_gap")
        else:
            tags.append("failure_mechanism_wording_miss")

    if connection_evidence_returned and root_cause_ok and tool_query_contract_outcome in (
        "path_a_prompt_level_compliance",
        "path_b_runtime_contract_recovery",
    ):
        tags.append("m8_10_primary_success_criteria_met")

    return list(dict.fromkeys(tags))


def _milestone_closure_recommendation(*, tool_query_contract_outcome: str, connection_evidence_returned: bool, root_cause_ok: bool, mechanism_ok: bool, semantic_gap_detected: bool) -> dict:
    contract_path_ok = tool_query_contract_outcome in ("path_a_prompt_level_compliance", "path_b_runtime_contract_recovery")

    if contract_path_ok and connection_evidence_returned and root_cause_ok:
        if mechanism_ok:
            return {
                "recommendation": "Close M8 -- proceed to M9/M10 per roadmap",
                "path": tool_query_contract_outcome,
                "rationale": (
                    "Connection-failure evidence was returned, root_cause_component remains correct, and "
                    "failure_mechanism is correct -- the M8.10 primary success criteria are fully met."
                ),
            }
        return {
            "recommendation": "Close M8 -- proceed to M9/M10 per roadmap; document Semantic Grounding V3 as future work",
            "path": tool_query_contract_outcome,
            "rationale": (
                "Connection-failure evidence was returned and root_cause_component remains correct (the M8.10 "
                "primary success criteria), but failure_mechanism is still not scored correct" +
                (" and cites semantically irrelevant evidence" if semantic_gap_detected else "") +
                ". Per the M8.10 spec, this is documented as Semantic Grounding V3 future work rather than "
                "expanding M8, unless it blocks the demo or makes the replay misleading."
            ),
        }

    if not contract_path_ok:
        return {
            "recommendation": "Do not close M8 -- tool-query contract did not behave as required",
            "path": tool_query_contract_outcome,
            "rationale": "The tool-query-contract outcome was not Path A or Path B -- diagnose the enforcement gap before re-attempting a live incident.",
        }

    if not root_cause_ok:
        return {
            "recommendation": "Do not close M8 -- root_cause_component regressed",
            "path": tool_query_contract_outcome,
            "rationale": (
                "The tool-query contract behaved correctly (Path A/B), but root_cause_component_correct=False -- "
                "this is a causal-diagnosis regression unrelated to the tool-query contract and must be investigated "
                "before closing M8."
            ),
        }

    return {
        "recommendation": (
            "Evaluate for closure -- tool-query contract fully compliant and root_cause_component correct, but "
            "connection_failure_evidence_returned=False; diagnose the residual evidence-acquisition gap before deciding"
        ),
        "path": tool_query_contract_outcome,
        "rationale": (
            "The tool-query contract behaved correctly and root_cause_component remains correct, but "
            f"connection_failure_evidence_returned=False. Diagnose whether the agent failed to retry, the retry/"
            "single-concept query text still didn't match the testbed's actual literal log vocabulary, the provider "
            "returned no matching lines, the bounded trace truncated the relevant content, or the testbed did not "
            "emit the expected logs -- then weigh that diagnosis against whether failure_mechanism/V3 overall still "
            "passed through other evidence before deciding to close M8 or run one final follow-up."
        ),
    }


def generate_report(artifact_path: Path, *, output_dir: Path = OUTPUT_DIR, real_inc_002_path: Path = REAL_INC_002_RUN_PATH) -> dict[str, Path]:
    artifact = load_run_artifact(artifact_path)
    _assert_artifact_sufficient_for_artifact_only_forensics(artifact)

    scenario = load_all_scenarios()[artifact.scenario_id]
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="m8-10-forensics-real-inc-003-1",
        scenario=scenario,
        execution_record=None,
        real_incident_run=artifact,
        source_artifact_paths={"real_incident_run": str(artifact_path)},
    )

    hypothesis_v3 = artifact.structured_causal_hypothesis_v3
    evidence_trace_dicts = [e.model_dump() for e in artifact.evidence_trace]
    retrieved_context_dicts = [c.model_dump() for c in artifact.retrieved_context_trace]

    symptom_observed = causal_assertion_text(hypothesis_v3, "symptom_component")
    root_cause_observed = causal_assertion_text(hypothesis_v3, "root_cause_component")
    mechanism_observed = causal_assertion_text(hypothesis_v3, "failure_mechanism")

    connection_hits = bounded_search_logs_keyword_hits(evidence_trace_dicts, CONNECTION_FAILURE_KEYWORDS)
    boolean_queries = detect_boolean_style_queries(evidence_trace_dicts)
    timeout_stage = timeout_first_appeared_in(retrieved_context_dicts, evidence_trace_dicts, hypothesis_v3)
    supports_relevance = _resolve_supports_relevance(hypothesis_v3, evidence_trace_dicts, retrieved_context_dicts)

    symptom_ok = bool(comparison.v3_dimension_scores.symptom_component_correct)
    root_cause_ok = bool(comparison.v3_dimension_scores.root_cause_component_correct)
    mechanism_ok = bool(comparison.v3_dimension_scores.failure_mechanism_correct)
    causal_consequence_ok = bool(comparison.v3_dimension_scores.causal_consequence_correct)
    dependency_ok = bool(comparison.v3_dimension_scores.dependency_or_resource_correct)
    connection_evidence_returned = any(hit["keyword_hit"] for hit in connection_hits)
    mechanism_mentions_timeout = any(keyword in mechanism_observed.lower() for keyword in TIMEOUT_KEYWORDS)
    semantic_gap_detected = any(not ref["semantically_relevant_heuristic"] for ref in supports_relevance.get("failure_mechanism", []))
    v3_grounding_valid = bool(comparison.v3_grounding_valid)

    attempted = boolean_style_query_attempted(evidence_trace_dicts)
    invoked = boolean_style_query_invoked(evidence_trace_dicts)
    rejection_observed = contract_rejection_observed(evidence_trace_dicts)
    retry_observed = agent_retry_observed(evidence_trace_dicts)
    retry_queries = agent_retry_search_logs_calls_after_rejection(evidence_trace_dicts)
    retry_query_used = first_retry_query_after_rejection(evidence_trace_dicts)
    rejection_events = contract_rejection_events(evidence_trace_dicts)

    tool_query_contract_outcome = _classify_tool_query_contract_outcome(
        attempted=attempted, invoked=invoked, rejection_observed=rejection_observed, retry_observed=retry_observed
    )

    residual_failure = _classify_residual_failure(
        tool_query_contract_outcome=tool_query_contract_outcome,
        connection_evidence_returned=connection_evidence_returned,
        root_cause_ok=root_cause_ok,
        mechanism_ok=mechanism_ok,
        semantic_gap_detected=semantic_gap_detected,
        v3_grounding_valid=v3_grounding_valid,
    )
    closure = _milestone_closure_recommendation(
        tool_query_contract_outcome=tool_query_contract_outcome,
        connection_evidence_returned=connection_evidence_returned,
        root_cause_ok=root_cause_ok,
        mechanism_ok=mechanism_ok,
        semantic_gap_detected=semantic_gap_detected,
    )

    # Read-only comparison against the already-persisted, already-frozen
    # REAL-INC-002 artifact/forensic findings -- never re-scored differently.
    real_inc_002_comparison: dict = {"real_inc_002_artifact_available": False}
    if real_inc_002_path.exists():
        inc002_artifact = load_run_artifact(real_inc_002_path)
        inc002_evidence_trace = [e.model_dump() for e in inc002_artifact.evidence_trace]
        inc002_boolean_invoked = boolean_style_query_invoked(inc002_evidence_trace)
        inc002_connection_hits = bounded_search_logs_keyword_hits(inc002_evidence_trace, CONNECTION_FAILURE_KEYWORDS)
        inc002_comparison = build_causal_contract_comparison_record(
            evaluation_run_id="m8-10-forensics-real-inc-002-comparator",
            scenario=scenario,
            execution_record=None,
            real_incident_run=inc002_artifact,
            source_artifact_paths={"real_incident_run": str(real_inc_002_path)},
        )
        real_inc_002_comparison = {
            "real_inc_002_artifact_available": True,
            "real_inc_002_run_id": inc002_artifact.run_id,
            "boolean_query_invoked_against_provider": {"real_inc_002": inc002_boolean_invoked, "real_inc_003": invoked},
            "connection_failure_evidence_returned": {
                "real_inc_002": any(hit["keyword_hit"] for hit in inc002_connection_hits),
                "real_inc_003": connection_evidence_returned,
            },
            "root_cause_component_correct": {
                "real_inc_002": bool(inc002_comparison.v3_dimension_scores.root_cause_component_correct),
                "real_inc_003": root_cause_ok,
            },
            "failure_mechanism_correct": {
                "real_inc_002": bool(inc002_comparison.v3_dimension_scores.failure_mechanism_correct),
                "real_inc_003": mechanism_ok,
            },
        }

    findings = {
        "forensic_run_id": "m8-10-forensics-real-inc-003-1",
        "incident_id": artifact.incident_id,
        "scenario_id": artifact.scenario_id,
        "real_incident_run_id": artifact.run_id,
        "chaos_execution_id": artifact.chaos_execution_id,
        "methodology_note": (
            "M8.10 changes ONLY the tool-use instruction section (plan_investigation_node's SystemMessage + "
            "search_logs's @tool description) and adds deterministic pre-invocation validation in "
            "gather_evidence_node. The causal-diagnosis prompt builders (build_causal_hypothesis_prompt/_v3) are "
            "byte-for-byte unmodified from M8.9 -- see app/agent/investigation/nodes.py's git diff. V2 and V3 "
            "structured causal hypotheses remain independent structured-output calls (M8.8's paired same-state, "
            "independent-generation comparison property, unchanged by M8.10)."
        ),
        "answers": {
            "symptom_component_correct": symptom_ok,
            "root_cause_component_correct": root_cause_ok,
            "failure_mechanism_correct": mechanism_ok,
            "failure_mechanism_says_timeout": mechanism_mentions_timeout,
            "dependency_or_resource_correct": dependency_ok,
            "causal_consequence_correct": causal_consequence_ok,
            "connection_failure_evidence_returned": connection_evidence_returned,
            "boolean_style_query_attempted": attempted,
            "boolean_style_query_invoked": invoked,
            "contract_rejection_observed": rejection_observed,
            "agent_retry_observed": retry_observed,
            "retry_query_used": retry_query_used,
            "timeout_first_appeared_in": timeout_stage,
            "v3_grounding_valid": v3_grounding_valid,
            "v3_overall_pass": bool(comparison.v3_overall_pass),
        },
        "v3_observed": {
            "symptom_component": symptom_observed,
            "root_cause_component": root_cause_observed,
            "failure_mechanism": mechanism_observed,
        },
        "tool_query_contract_outcome": tool_query_contract_outcome,
        "tool_query_contract_events": {
            "boolean_style_queries_detected": boolean_queries,
            "contract_rejection_events": rejection_events,
            "retry_search_logs_calls_after_rejection": retry_queries,
        },
        "search_logs_connection_failure_hits": connection_hits,
        "supports_reference_trace": supports_relevance,
        "v2_vs_v3_summary": {
            "v2_overall_pass": comparison.v2_overall_pass,
            "v3_overall_pass": comparison.v3_overall_pass,
            "causal_contract_scored": comparison.causal_contract_scored,
            "component_scoring_field": comparison.component_scoring_field,
            "scoring_fallback_reason": comparison.scoring_fallback_reason,
        },
        "comparison_vs_real_inc_002": real_inc_002_comparison,
        "residual_failure_classification": residual_failure,
        "milestone_closure_recommendation": closure,
        "notes": [
            "Artifact-only analysis -- no MongoDB lookup was performed or needed for this report.",
            "REAL-INC-001 and REAL-INC-002 were not re-run, mutated, or rescored differently to produce this report.",
        ],
    }

    evidence_trace_artifact = {
        "incident_id": artifact.incident_id,
        "source": "RealIncidentRunArtifact's own M8.8 bounded/scrubbed fields -- no MongoDB lookup performed.",
        "evidence_trace": evidence_trace_dicts,
        "retrieved_context_trace": retrieved_context_dicts,
        "causal_prompt_trace": artifact.causal_prompt_trace.model_dump() if artifact.causal_prompt_trace else None,
        "structured_causal_hypothesis": artifact.structured_causal_hypothesis,
        "structured_causal_hypothesis_v3": hypothesis_v3,
    }

    report_lines = [
        "# ARGUS M8.10 Forensic Report -- REAL-INC-003 (chaos-001, artifact-only)",
        "",
        f"- **Incident:** {artifact.incident_id} / scenario {artifact.scenario_id}",
        f"- **Real incident run artifact:** {artifact.run_id}",
        f"- **Chaos execution:** {artifact.chaos_execution_id}",
        "",
        "This report was generated entirely from the REAL-INC-003 on-disk artifact -- no MongoDB lookup was "
        "performed or needed.",
        "",
        findings["methodology_note"],
        "",
        "## Answers",
        "",
    ]
    for key, value in findings["answers"].items():
        report_lines.append(f"- **{key}:** `{value}`")
    report_lines.append("")
    report_lines.append("## Tool-query contract outcome")
    report_lines.append("")
    report_lines.append(f"**{tool_query_contract_outcome}**")
    report_lines.append("")
    report_lines.append("## Residual failure classification")
    report_lines.append("")
    for tag in residual_failure:
        report_lines.append(f"- `{tag}`")
    report_lines.append("")
    report_lines.append("## Milestone 8 closure recommendation")
    report_lines.append("")
    report_lines.append(f"**{closure['recommendation']}**")
    report_lines.append("")
    report_lines.append(closure["rationale"])
    report_lines.append("")
    if real_inc_002_comparison.get("real_inc_002_artifact_available"):
        report_lines.append("## REAL-INC-002 vs REAL-INC-003")
        report_lines.append("")
        for key, value in real_inc_002_comparison.items():
            if key == "real_inc_002_artifact_available":
                continue
            report_lines.append(f"- **{key}:** `{value}`")
        report_lines.append("")

    output_dir.mkdir(parents=True, exist_ok=True)
    findings_path = output_dir / "findings.json"
    evidence_trace_path = output_dir / "evidence_trace.json"
    report_path = output_dir / "report.md"

    findings_path.write_text(json.dumps(findings, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    evidence_trace_path.write_text(json.dumps(evidence_trace_artifact, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    return {"findings": findings_path, "evidence_trace": evidence_trace_path, "report": report_path}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-path", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    try:
        paths = generate_report(args.artifact_path, output_dir=args.output_dir)
    except DefectiveArtifactError as error:
        print(f"DEFECTIVE ARTIFACT -- stopping without a MongoDB fallback: {error}")
        return 1

    print(f"wrote {args.output_dir}/{{findings.json,evidence_trace.json,report.md}}")
    for name, path in paths.items():
        print(f"  {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
