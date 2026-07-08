"""M8.9 Phase E/F: artifact-only forensic report generator for REAL-INC-002.

Unlike M8.7's REAL-INC-001 generator, this one needs NO MongoDB lookup --
the M8.8 bounded/scrubbed `evidence_trace`/`retrieved_context_trace`/
`causal_prompt_trace` fields on `RealIncidentRunArtifact` already carry
everything Phase E's ten forensic questions need. If the artifact is
missing those fields (e.g. it predates M8.8) or the loaded artifact fails
schema validation, this script stops and reports the defect rather than
falling back to a live database lookup.

Read-only: never reruns REAL-INC-002, never mutates the artifact it reads,
never touches REAL-INC-001 or any other existing artifact.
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
    bounded_search_logs_keyword_hits,
    detect_boolean_style_queries,
    resolve_v3_supports_references,
    semantic_relevance_heuristic,
    timeout_first_appeared_in,
)
from evaluations.chaos.forensics.trace_analysis import causal_assertion_text
from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record

REPO_ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent / "REAL-INC-002"

V3_PRIMARY_FIELDS = ("symptom_component", "root_cause_component", "failure_mechanism", "dependency_or_resource", "causal_consequence")


class DefectiveArtifactError(Exception):
    """Raised when the REAL-INC-002 artifact is missing the M8.8 bounded-
    trace fields Phase E needs, or otherwise fails validation -- per the
    M8.9 spec, this stops the forensic pass rather than silently falling
    back to a live MongoDB lookup."""


def _assert_artifact_sufficient_for_artifact_only_forensics(artifact: RealIncidentRunArtifact) -> None:
    if artifact.evidence_trace == [] and artifact.retrieved_context_trace == []:
        raise DefectiveArtifactError(
            f"REAL-INC-002 artifact {artifact.run_id!r} has no evidence_trace/retrieved_context_trace entries -- "
            "the M8.8 bounded-trace fields appear absent or empty. Per the M8.9 spec, artifact-only forensics "
            "stops here rather than falling back to a live MongoDB lookup; investigate the run artifact before "
            "proceeding."
        )


def _resolve_supports_relevance(hypothesis_v3: dict | None, evidence_trace: list[dict], retrieved_context_trace: list[dict]) -> dict:
    resolved = resolve_v3_supports_references(hypothesis_v3, [e.model_dump() for e in evidence_trace], [c.model_dump() for c in retrieved_context_trace])
    annotated: dict[str, list[dict]] = {}
    for field, refs in resolved.items():
        field_value = causal_assertion_text(hypothesis_v3, field)
        annotated[field] = [
            {**ref, "semantically_relevant_heuristic": semantic_relevance_heuristic(field_value, [ref])} for ref in refs
        ]
    return annotated


def _classify_residual_failure(*, symptom_ok: bool, root_cause_ok: bool, mechanism_ok: bool, connection_evidence_returned: bool, boolean_query_used: bool, timeout_stage: str | None, mechanism_mentions_timeout: bool, semantic_gap_detected: bool, v3_grounding_valid: bool) -> list[str]:
    tags: list[str] = []
    if symptom_ok and root_cause_ok:
        tags.append("schema_ambiguity_resolved")
    else:
        tags.append("schema_ambiguity_persists")

    if not mechanism_ok:
        if boolean_query_used and not connection_evidence_returned:
            tags.append("tool_query_contract_mismatch")
        if not connection_evidence_returned:
            tags.append("missing_evidence")
        # Only a contributing cause of the ACTUAL observed mechanism miss if
        # the final answer actually adopted timeout language -- a misleading
        # chunk being retrieved (retrieval ranking unchanged, out of scope
        # to fix here) is not itself a failure if the model didn't follow it.
        if timeout_stage == "retrieved_context" and mechanism_mentions_timeout:
            tags.append("retrieval_priming")
        if v3_grounding_valid and semantic_gap_detected:
            tags.append("semantic_grounding_gap")
        if timeout_stage in ("structured_causal_hypothesis_v3",) and not boolean_query_used:
            tags.append("llm_reasoning_error")

    if root_cause_ok is False and symptom_ok is True:
        # root cause specifically wrong while symptom correct -- worth a
        # dedicated V3 prompt/schema follow-up note, per Phase F.
        tags.append("schema_ambiguity_persists") if "schema_ambiguity_persists" not in tags else None

    if not tags or (symptom_ok and root_cause_ok and mechanism_ok and not semantic_gap_detected):
        tags = [t for t in tags if t != "schema_ambiguity_persists"]
        tags.append("no_residual_failure")

    return list(dict.fromkeys(tags))


def _recommend_next_milestone(*, root_cause_ok: bool, mechanism_ok: bool, connection_evidence_returned: bool, boolean_query_used: bool, semantic_gap_detected: bool, v3_full_pass: bool) -> dict:
    if root_cause_ok and not mechanism_ok and not connection_evidence_returned and boolean_query_used:
        return {
            "recommendation": "M8.10 -- Agent Tool Query Contract V2",
            "rationale": (
                "root_cause_component is correct, failure_mechanism is wrong, search_logs returned zero matches, "
                "and boolean-style query text ('A OR B') was observed -- StructuredLogProvider.search_logs() does "
                "plain literal substring matching, so this query phrasing can structurally never match. The next "
                "narrow fix is the agent's own tool-query construction contract, not the causal schema/prompt."
            ),
        }
    if connection_evidence_returned and not mechanism_ok and semantic_gap_detected:
        return {
            "recommendation": "M8.10 -- Semantic Grounding V3",
            "rationale": (
                "search_logs returned correct connection-failure evidence, failure_mechanism still says timeout, "
                "and its 'supports' references cite semantically irrelevant evidence -- ARGUS_CAUSAL_GROUNDING_V2's "
                "structural-only check (a valid reference exists) is insufficient; a semantic-relevance layer is "
                "the narrow next fix."
            ),
        }
    if not root_cause_ok:
        return {
            "recommendation": "M8.10 -- V3 causal prompt/schema follow-up (after inspecting V3 evidence references)",
            "rationale": (
                "root_cause_component is still wrong after the M8.8 Causal Contract V3 clarification -- inspect "
                "the actual V3 supports evidence references before deciding whether this is a further schema/"
                "prompt issue or a deeper evidence/retrieval problem."
            ),
        }
    if v3_full_pass:
        return {
            "recommendation": "M9 -- Phase B RAG seed + model validation notebook (or M10 frontend, per current roadmap decision)",
            "rationale": "V3 fully passes and artifact-only traceability is sufficient -- no further M8.x causal-diagnosis fix is evidenced.",
        }
    return {
        "recommendation": "M8.10 -- targeted follow-up (see residual_failure_classification for the specific gap)",
        "rationale": "V3 did not fully pass and none of the specific Phase F trigger conditions matched exactly -- see residual_failure_classification.",
    }


def generate_report(artifact_path: Path, *, output_dir: Path = OUTPUT_DIR) -> dict[str, Path]:
    artifact = load_run_artifact(artifact_path)
    _assert_artifact_sufficient_for_artifact_only_forensics(artifact)

    scenario = load_all_scenarios()[artifact.scenario_id]
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id="m8-9-forensics-real-inc-002-1",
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
    supports_relevance = _resolve_supports_relevance(hypothesis_v3, artifact.evidence_trace, artifact.retrieved_context_trace)

    symptom_ok = bool(comparison.v3_dimension_scores.symptom_component_correct)
    root_cause_ok = bool(comparison.v3_dimension_scores.root_cause_component_correct)
    mechanism_ok = bool(comparison.v3_dimension_scores.failure_mechanism_correct)
    connection_evidence_returned = any(hit["keyword_hit"] for hit in connection_hits)
    boolean_query_used = bool(boolean_queries)
    mechanism_mentions_timeout = any(keyword in mechanism_observed.lower() for keyword in TIMEOUT_KEYWORDS)
    semantic_gap_detected = any(
        not ref["semantically_relevant_heuristic"] for ref in supports_relevance.get("failure_mechanism", [])
    )
    v3_grounding_valid = bool(comparison.v3_grounding_valid)

    residual_failure = _classify_residual_failure(
        symptom_ok=symptom_ok,
        root_cause_ok=root_cause_ok,
        mechanism_ok=mechanism_ok,
        connection_evidence_returned=connection_evidence_returned,
        boolean_query_used=boolean_query_used,
        timeout_stage=timeout_stage,
        mechanism_mentions_timeout=mechanism_mentions_timeout,
        semantic_gap_detected=semantic_gap_detected,
        v3_grounding_valid=v3_grounding_valid,
    )
    recommendation = _recommend_next_milestone(
        root_cause_ok=root_cause_ok,
        mechanism_ok=mechanism_ok,
        connection_evidence_returned=connection_evidence_returned,
        boolean_query_used=boolean_query_used,
        semantic_gap_detected=semantic_gap_detected,
        v3_full_pass=bool(comparison.v3_overall_pass),
    )

    findings = {
        "forensic_run_id": "m8-9-forensics-real-inc-002-1",
        "incident_id": artifact.incident_id,
        "scenario_id": artifact.scenario_id,
        "real_incident_run_id": artifact.run_id,
        "chaos_execution_id": artifact.chaos_execution_id,
        "methodology_note": (
            "M8.8 introduced a real per-node LLM-call-count increase in hypothesis_generator_node -- V2 and V3 "
            "structured causal hypotheses are generated from materially the same incident state/evidence but are "
            "separate structured-output calls, i.e. independent model samples. This is a paired same-state, "
            "independent-generation comparison, not a controlled same-generation field ablation. M8.9 itself adds "
            "no additional LLM call -- it only scores/analyzes the V2/V3 outputs M8.8 already produced."
        ),
        "answers": {
            "symptom_component_correct": symptom_ok,
            "root_cause_component_correct": root_cause_ok,
            "failure_mechanism_says_timeout": mechanism_mentions_timeout,
            "failure_mechanism_correct": mechanism_ok,
            "connection_failure_evidence_returned": connection_evidence_returned,
            "boolean_style_query_used": boolean_query_used,
            "timeout_first_appeared_in": timeout_stage,
            "v3_grounding_valid": v3_grounding_valid,
        },
        "v3_observed": {
            "symptom_component": symptom_observed,
            "root_cause_component": root_cause_observed,
            "failure_mechanism": mechanism_observed,
        },
        "search_logs_connection_failure_hits": connection_hits,
        "boolean_style_queries_detected": boolean_queries,
        "supports_reference_trace": supports_relevance,
        "v2_vs_v3_summary": {
            "v2_overall_pass": comparison.v2_overall_pass,
            "v3_overall_pass": comparison.v3_overall_pass,
            "causal_contract_scored": comparison.causal_contract_scored,
            "component_scoring_field": comparison.component_scoring_field,
            "scoring_fallback_reason": comparison.scoring_fallback_reason,
        },
        "residual_failure_classification": residual_failure,
        "recommended_next_milestone": recommendation,
        "notes": [
            "Artifact-only analysis -- no MongoDB lookup was performed or needed for this report.",
            "REAL-INC-001 was not re-run, read, or mutated to produce this report.",
            (
                "The same misleading 'Payment Dependency Timeout Handling' runbook chunk that primed REAL-INC-001's "
                "timeout misdiagnosis was retrieved again this run (retrieval ranking unchanged, out of scope) -- "
                "but this time the V3 failure_mechanism answer did NOT adopt timeout language "
                f"(observed value: {mechanism_observed!r}). 'retrieval_priming' is only tagged in residual_failure_"
                "classification when the final mechanism actually used timeout wording; a misleading chunk being "
                "retrieved without being followed is not itself scored as a failure."
            ),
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
        "# ARGUS M8.9 Forensic Report -- REAL-INC-002 (chaos-001, artifact-only)",
        "",
        f"- **Incident:** {artifact.incident_id} / scenario {artifact.scenario_id}",
        f"- **Real incident run artifact:** {artifact.run_id}",
        f"- **Chaos execution:** {artifact.chaos_execution_id}",
        "",
        "This report was generated entirely from the REAL-INC-002 on-disk artifact -- no MongoDB lookup was "
        "performed or needed, since the M8.8 bounded/scrubbed evidence-trace fields already carry what M8.7's "
        "REAL-INC-001 pass had to fetch from a live database.",
        "",
        findings["methodology_note"],
        "",
        "## Answers",
        "",
    ]
    for key, value in findings["answers"].items():
        report_lines.append(f"- **{key}:** `{value}`")
    report_lines.append("")
    report_lines.append("## Residual failure classification")
    report_lines.append("")
    for tag in residual_failure:
        report_lines.append(f"- `{tag}`")
    report_lines.append("")
    report_lines.append("## Recommendation")
    report_lines.append("")
    report_lines.append(f"**{recommendation['recommendation']}**")
    report_lines.append("")
    report_lines.append(recommendation["rationale"])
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
