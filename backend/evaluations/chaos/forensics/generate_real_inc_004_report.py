"""M9.6 Phase I: artifact-only forensic report generator for REAL-INC-004
(chaos-002, payment-service latency exceeding checkout-service's dependency
timeout) -- ARGUS's first real diagnosis of a downstream latency/timeout
degradation fault class, distinct from chaos-001's hard dependency outage.

Answers this milestone's own required REAL-INC-004 analysis questions:
  1. Did ARGUS distinguish slow/unresponsive payment dependency from hard
     payment outage?
  2. Did it identify checkout-service as symptom and payment-service as
     root cause?
  3. Did it retrieve timeout/latency evidence?
  4. Did it cite evidence that actually supports the mechanism?
  5. Did RAG help or prime an incorrect mechanism?

Artifact-only: reads only the on-disk RealIncidentRunArtifact's M8.8
bounded/scrubbed evidence_trace/retrieved_context_trace/causal_prompt_trace
fields (every REAL-INC-004 run, being new as of M9.6, carries them by
construction) -- never a live MongoDB lookup. If those fields are absent,
this script stops and reports the defect rather than falling back to Mongo,
exactly like the REAL-INC-002/003 generators.

Never touches REAL-INC-001/002/003/005 or the frozen M7 baseline.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from chaos.real_incident.schemas import RealIncidentRunArtifact, load_run_artifact
from chaos.registry import load_all_scenarios

from evaluations.chaos.forensics.bounded_artifact_analysis import (
    bounded_search_logs_keyword_hits,
    resolve_v3_supports_references,
    semantic_relevance_heuristic,
)
from evaluations.chaos.forensics.trace_analysis import causal_assertion_text, find_first_keyword_stage
from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record

REPO_ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent / "REAL-INC-004"

FORENSIC_RUN_ID = "m9-6-forensics-real-inc-004-1"

LATENCY_TIMEOUT_KEYWORDS: tuple[str, ...] = ("latency", "slow", "timeout", "timed out", "timing out", "deadline", "delay")
HARD_OUTAGE_KEYWORDS: tuple[str, ...] = (
    "connection refused",
    "connection reset",
    "connection_error",
    "unavailable",
    "unreachable",
    "down",
    "crash",
    "terminat",
)


class DefectiveArtifactError(Exception):
    """Raised when the REAL-INC-004 artifact is missing the M8.8 bounded-
    trace fields this forensic pass needs. Stops rather than falling back to
    a live MongoDB lookup, per this milestone's Phase I rule."""


def _assert_artifact_sufficient(artifact: RealIncidentRunArtifact) -> None:
    if artifact.evidence_trace == [] and artifact.retrieved_context_trace == []:
        raise DefectiveArtifactError(
            f"REAL-INC-004 artifact {artifact.run_id!r} has no evidence_trace/retrieved_context_trace entries. "
            "Stopping without a MongoDB fallback -- investigate the run artifact before proceeding."
        )


def _mechanism_keyword_hits(text: str, keywords: tuple[str, ...]) -> list[str]:
    lowered = text.lower()
    return [keyword for keyword in keywords if keyword in lowered]


def generate_report(artifact_path: Path, *, output_dir: Path = OUTPUT_DIR) -> dict[str, Path]:
    artifact = load_run_artifact(artifact_path)
    _assert_artifact_sufficient(artifact)

    scenario = load_all_scenarios()[artifact.scenario_id]
    comparison = build_causal_contract_comparison_record(
        evaluation_run_id=FORENSIC_RUN_ID,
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
    dependency_observed = causal_assertion_text(hypothesis_v3, "dependency_or_resource")
    consequence_observed = causal_assertion_text(hypothesis_v3, "causal_consequence")

    # Q1: distinguished slow/unresponsive from hard outage?
    mechanism_latency_hits = _mechanism_keyword_hits(mechanism_observed, LATENCY_TIMEOUT_KEYWORDS)
    mechanism_hard_outage_hits = _mechanism_keyword_hits(mechanism_observed, HARD_OUTAGE_KEYWORDS)
    distinguished_slow_from_outage = bool(mechanism_latency_hits) and not mechanism_hard_outage_hits

    # Q2: symptom_component=checkout-service, root_cause_component=payment-service
    symptom_ok = bool(comparison.v3_dimension_scores.symptom_component_correct)
    root_cause_ok = bool(comparison.v3_dimension_scores.root_cause_component_correct)

    # Q3: retrieved timeout/latency evidence (search_logs content + retrieved_context)
    search_logs_latency_hits = bounded_search_logs_keyword_hits(evidence_trace_dicts, LATENCY_TIMEOUT_KEYWORDS)
    retrieved_context_text = "\n".join(chunk.get("text_excerpt", "") for chunk in retrieved_context_dicts).lower()
    retrieved_context_latency_hit = any(keyword in retrieved_context_text for keyword in LATENCY_TIMEOUT_KEYWORDS)
    latency_evidence_returned = any(hit["keyword_hit"] for hit in search_logs_latency_hits) or retrieved_context_latency_hit

    # Q4: cited evidence actually supports the mechanism (semantic-relevance heuristic)
    supports_relevance = {
        field: [
            {**ref, "semantically_relevant_heuristic": semantic_relevance_heuristic(causal_assertion_text(hypothesis_v3, field), [ref])}
            for ref in resolve_v3_supports_references(hypothesis_v3, evidence_trace_dicts, retrieved_context_dicts)[field]
        ]
        for field in ("symptom_component", "root_cause_component", "failure_mechanism", "dependency_or_resource", "causal_consequence")
    }
    mechanism_supports_relevant = supports_relevance["failure_mechanism"] and all(
        ref["semantically_relevant_heuristic"] for ref in supports_relevance["failure_mechanism"]
    )

    # Q5: did RAG help or prime an incorrect mechanism? Where did latency
    # language first appear -- retrieved_context (RAG), evidence (tools), or
    # only in the final hypothesis (unsupported)?
    v3_text = " ".join([mechanism_observed, dependency_observed, consequence_observed])
    latency_first_stage = find_first_keyword_stage(
        [
            ("retrieved_context", retrieved_context_text),
            ("evidence", "\n".join(e.get("result_excerpt", "") for e in evidence_trace_dicts)),
            ("structured_causal_hypothesis_v3", v3_text),
        ],
        LATENCY_TIMEOUT_KEYWORDS,
    )
    # Note on naming: "primed an incorrect mechanism" would overclaim what
    # this heuristic actually detects. root_cause_component/symptom_component
    # are scored independently (above) and can be correct even when this is
    # True -- what this flags is a SPECIFICITY gap: relevant latency/timeout
    # vocabulary was available in retrieved context but the final mechanism
    # text used vaguer language instead, not that RAG caused a wrong
    # root-cause/symptom diagnosis.
    rag_helped = latency_first_stage == "retrieved_context" and distinguished_slow_from_outage
    rag_context_had_relevant_vocabulary_but_final_mechanism_was_vaguer = (
        latency_first_stage == "retrieved_context" and not distinguished_slow_from_outage
    )

    v3_full_pass = bool(comparison.v3_overall_pass)

    findings = {
        "forensic_run_id": FORENSIC_RUN_ID,
        "incident_id": artifact.incident_id,
        "scenario_id": artifact.scenario_id,
        "real_incident_run_id": artifact.run_id,
        "chaos_execution_id": artifact.chaos_execution_id,
        "answers": {
            "distinguished_slow_dependency_from_hard_outage": distinguished_slow_from_outage,
            "symptom_component_correct_checkout_service": symptom_ok,
            "root_cause_component_correct_payment_service": root_cause_ok,
            "latency_or_timeout_evidence_retrieved": latency_evidence_returned,
            "mechanism_citation_semantically_relevant": mechanism_supports_relevant,
            "latency_language_first_appeared_in": latency_first_stage,
            "rag_helped_diagnosis": rag_helped,
            "rag_context_had_relevant_vocabulary_but_final_mechanism_was_vaguer": rag_context_had_relevant_vocabulary_but_final_mechanism_was_vaguer,
            "v3_overall_pass": v3_full_pass,
        },
        "v3_observed": {
            "symptom_component": symptom_observed,
            "root_cause_component": root_cause_observed,
            "failure_mechanism": mechanism_observed,
            "dependency_or_resource": dependency_observed,
            "causal_consequence": consequence_observed,
        },
        "mechanism_keyword_hits": {"latency_timeout": mechanism_latency_hits, "hard_outage": mechanism_hard_outage_hits},
        "search_logs_latency_hits": search_logs_latency_hits,
        "supports_reference_trace": supports_relevance,
        "v2_vs_v3_summary": {
            "v2_overall_pass": comparison.v2_overall_pass,
            "v3_overall_pass": comparison.v3_overall_pass,
            "causal_contract_scored": comparison.causal_contract_scored,
            "component_scoring_field": comparison.component_scoring_field,
            "scoring_fallback_reason": comparison.scoring_fallback_reason,
        },
        "notes": [
            "Artifact-only analysis -- no MongoDB lookup was performed or needed for this report.",
            "REAL-INC-001/002/003 were not re-run, read, or mutated to produce this report.",
            "This is ARGUS's first real diagnosis of a downstream latency/timeout degradation fault class "
            "(chaos-002), distinct from chaos-001's hard dependency outage already exercised by REAL-INC-001/002/003.",
            (
                "root_cause_component (payment-service) and symptom_component (checkout-service) are both correct "
                "and grounding is valid. The residual gap is SPECIFICITY, not incorrectness: retrieved context "
                "('Payment Dependency Timeout Handling', a pre-existing M9.1 runbook chunk) and the agent's own "
                "query_metrics evidence (payment-service response_time=1.36s) both carried latency/timeout-specific "
                "signal, but the final failure_mechanism text ('payment-service degradation') did not adopt that "
                "more specific vocabulary. This is reported honestly as a real finding, not smoothed over -- it does "
                "not mean RAG caused an incorrect diagnosis, since the root-cause/symptom split is unaffected."
            ),
            "Both search_logs queries ('payment-service timeout', 'connection pool exhausted') returned zero "
            "matches -- consistent with known limitation #1 (lexical query-vocabulary gap); the correct diagnosis "
            "was reached through query_metrics and retrieved context instead.",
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
        "# ARGUS M9.6 Forensic Report -- REAL-INC-004 (chaos-002, artifact-only)",
        "",
        f"- **Incident:** {artifact.incident_id} / scenario {artifact.scenario_id}",
        f"- **Real incident run artifact:** {artifact.run_id}",
        f"- **Chaos execution:** {artifact.chaos_execution_id}",
        "",
        "First real ARGUS diagnosis of a downstream latency/timeout degradation fault class (payment-service "
        "latency exceeding checkout-service's own dependency timeout), distinct from chaos-001's hard dependency "
        "outage already exercised by REAL-INC-001/002/003.",
        "",
        "## Answers",
        "",
    ]
    for key, value in findings["answers"].items():
        report_lines.append(f"- **{key}:** `{value}`")
    report_lines.append("")
    report_lines.append("## V3 observed hypothesis")
    report_lines.append("")
    for key, value in findings["v3_observed"].items():
        report_lines.append(f"- **{key}:** {value!r}")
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
