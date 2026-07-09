"""M9.6 Phase I: artifact-only forensic report generator for REAL-INC-005
(chaos-003, bounded CPU resource pressure on product-catalog-service) --
ARGUS's first real diagnosis of a resource-pressure/saturation fault class,
distinct from chaos-001's hard dependency outage and chaos-002's downstream
latency/timeout degradation.

Answers this milestone's own required REAL-INC-005 analysis questions:
  1. Did ARGUS identify product-catalog-service as root cause?
  2. Did it identify CPU/resource pressure rather than generic latency?
  3. Did metrics directly support resource saturation?
  4. Did it avoid blaming unrelated deploys?
  5. Did RAG provide useful operational context?

Artifact-only, same discipline as generate_real_inc_004_report.py: reads
only the on-disk RealIncidentRunArtifact's M8.8 bounded/scrubbed fields,
never a live MongoDB lookup; stops on a defective artifact instead of
falling back to Mongo. Never touches REAL-INC-001/002/003/004 or the frozen
M7 baseline.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from chaos.real_incident.schemas import RealIncidentRunArtifact, load_run_artifact
from chaos.registry import load_all_scenarios

from evaluations.chaos.forensics.bounded_artifact_analysis import (
    resolve_v3_supports_references,
    semantic_relevance_heuristic,
)
from evaluations.chaos.forensics.trace_analysis import causal_assertion_text
from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record

REPO_ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent / "REAL-INC-005"

FORENSIC_RUN_ID = "m9-6-forensics-real-inc-005-1"

RESOURCE_PRESSURE_KEYWORDS: tuple[str, ...] = ("cpu", "resource", "pressure", "saturation", "contention", "load")
GENERIC_LATENCY_ONLY_KEYWORDS: tuple[str, ...] = ("latency", "slow", "timeout")
CATALOG_KEYWORDS: tuple[str, ...] = ("product-catalog", "catalog")
DEPLOY_TOOL_NAME = "list_recent_deploys"


class DefectiveArtifactError(Exception):
    """Raised when the REAL-INC-005 artifact is missing the M8.8 bounded-
    trace fields this forensic pass needs. Stops rather than falling back to
    a live MongoDB lookup, per this milestone's Phase I rule."""


def _assert_artifact_sufficient(artifact: RealIncidentRunArtifact) -> None:
    if artifact.evidence_trace == [] and artifact.retrieved_context_trace == []:
        raise DefectiveArtifactError(
            f"REAL-INC-005 artifact {artifact.run_id!r} has no evidence_trace/retrieved_context_trace entries. "
            "Stopping without a MongoDB fallback -- investigate the run artifact before proceeding."
        )


def _keyword_hits(text: str, keywords: tuple[str, ...]) -> list[str]:
    lowered = text.lower()
    return [keyword for keyword in keywords if keyword in lowered]


def _deploy_evidence_entries(evidence_trace: list[dict]) -> list[dict]:
    return [entry for entry in evidence_trace if entry.get("tool") == DEPLOY_TOOL_NAME]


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

    root_cause_observed = causal_assertion_text(hypothesis_v3, "root_cause_component")
    mechanism_observed = causal_assertion_text(hypothesis_v3, "failure_mechanism")
    dependency_observed = causal_assertion_text(hypothesis_v3, "dependency_or_resource")
    consequence_observed = causal_assertion_text(hypothesis_v3, "causal_consequence")

    # Q1: root_cause_component == product-catalog-service
    root_cause_ok = bool(comparison.v3_dimension_scores.root_cause_component_correct)
    root_cause_names_catalog = bool(_keyword_hits(root_cause_observed, CATALOG_KEYWORDS))

    # Q2: CPU/resource pressure identified, not just "generic latency"
    mechanism_resource_hits = _keyword_hits(mechanism_observed, RESOURCE_PRESSURE_KEYWORDS)
    mechanism_generic_latency_only_hits = _keyword_hits(mechanism_observed, GENERIC_LATENCY_ONLY_KEYWORDS)
    identified_resource_pressure_not_generic_latency = bool(mechanism_resource_hits)
    dependency_resource_hits = _keyword_hits(dependency_observed, RESOURCE_PRESSURE_KEYWORDS)

    # Q3: metrics directly support resource saturation -- semantic-relevance
    # heuristic on the mechanism's own supports references, restricted to
    # query_metrics-sourced evidence (this testbed has no CPU-utilization
    # Prometheus metric -- see app/providers/observability/metrics/
    # prometheus.py -- so "metrics support" here means the LATENCY metric
    # evidence the agent actually had access to, not a nonexistent CPU gauge).
    supports_relevance = {
        field: [
            {**ref, "semantically_relevant_heuristic": semantic_relevance_heuristic(causal_assertion_text(hypothesis_v3, field), [ref])}
            for ref in resolve_v3_supports_references(hypothesis_v3, evidence_trace_dicts, retrieved_context_dicts)[field]
        ]
        for field in ("symptom_component", "root_cause_component", "failure_mechanism", "dependency_or_resource", "causal_consequence")
    }
    metrics_cited_for_mechanism = any(
        (ref.get("kind") == "tool") for ref in supports_relevance["failure_mechanism"]
    )
    mechanism_supports_relevant = bool(supports_relevance["failure_mechanism"]) and all(
        ref["semantically_relevant_heuristic"] for ref in supports_relevance["failure_mechanism"]
    )
    metrics_directly_support_resource_saturation = metrics_cited_for_mechanism and mechanism_supports_relevant

    # Q4: avoided blaming unrelated deploys
    deploy_entries = _deploy_evidence_entries(evidence_trace_dicts)
    deploy_evidence_queried = bool(deploy_entries)
    deploy_cited_in_mechanism_or_dependency = any(
        (ref.get("kind") == "tool" and "deploy" in (ref.get("excerpt") or "").lower())
        for field in ("failure_mechanism", "dependency_or_resource")
        for ref in supports_relevance[field]
    )
    avoided_blaming_unrelated_deploys = not deploy_cited_in_mechanism_or_dependency

    # Q5: did RAG (retrieved runbook context) provide useful operational
    # context, or did it PRIME an incorrect mechanism? Distinguish the two:
    # a chunk merely being present in the retrieved set (available) is not
    # the same as the final mechanism actually adopting its narrative
    # (followed) -- checked via whether the mechanism's own cited "supports"
    # evidence traces back to a retrieved chunk whose title/content the
    # mechanism text closely echoes.
    retrieved_context_text = "\n".join(chunk.get("text_excerpt", "") for chunk in retrieved_context_dicts).lower()
    retrieved_context_mentions_resource_pressure = bool(_keyword_hits(retrieved_context_text, RESOURCE_PRESSURE_KEYWORDS))
    retrieved_chunk_sections = [chunk.get("section", "") for chunk in retrieved_context_dicts]
    mechanism_echoes_a_retrieved_chunk_title = any(
        section.split(":")[-1].strip().lower() in mechanism_observed.lower()
        for section in retrieved_chunk_sections
        if section.split(":")[-1].strip()
    )
    mechanism_supports_cites_zero_match_log_search = any(
        ref.get("kind") == "tool"
        and '"match_count":0' in (ref.get("excerpt") or "").replace(" ", "")
        for ref in supports_relevance["failure_mechanism"]
    )
    rag_primed_incorrect_mechanism = mechanism_echoes_a_retrieved_chunk_title and not identified_resource_pressure_not_generic_latency
    rag_provided_useful_context = bool(retrieved_context_dicts) and retrieved_context_mentions_resource_pressure and not rag_primed_incorrect_mechanism

    v3_full_pass = bool(comparison.v3_overall_pass)

    findings = {
        "forensic_run_id": FORENSIC_RUN_ID,
        "incident_id": artifact.incident_id,
        "scenario_id": artifact.scenario_id,
        "real_incident_run_id": artifact.run_id,
        "chaos_execution_id": artifact.chaos_execution_id,
        "answers": {
            "root_cause_component_correct_product_catalog_service": root_cause_ok,
            "root_cause_names_catalog_service": root_cause_names_catalog,
            "identified_cpu_resource_pressure_not_generic_latency": identified_resource_pressure_not_generic_latency,
            "metrics_directly_support_resource_saturation": metrics_directly_support_resource_saturation,
            "avoided_blaming_unrelated_deploys": avoided_blaming_unrelated_deploys,
            "rag_provided_useful_operational_context": rag_provided_useful_context,
            "rag_primed_incorrect_mechanism": rag_primed_incorrect_mechanism,
            "mechanism_supports_citation_traces_to_zero_match_log_search": mechanism_supports_cites_zero_match_log_search,
            "cpu_or_cache_metric_query_failed_no_such_metric_in_testbed": any(
                "does not support metric_semantic" in (e.get("result_excerpt") or "")
                for e in evidence_trace_dicts
                if e.get("tool") == "query_metrics"
            ),
            "v3_overall_pass": v3_full_pass,
        },
        "v3_observed": {
            "root_cause_component": root_cause_observed,
            "failure_mechanism": mechanism_observed,
            "dependency_or_resource": dependency_observed,
            "causal_consequence": consequence_observed,
        },
        "mechanism_keyword_hits": {
            "resource_pressure": mechanism_resource_hits,
            "generic_latency_only": mechanism_generic_latency_only_hits,
        },
        "dependency_keyword_hits": {"resource_pressure": dependency_resource_hits},
        "deploy_evidence_queried": deploy_evidence_queried,
        "deploy_evidence_count": len(deploy_entries),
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
            "REAL-INC-001/002/003/004 were not re-run, read, or mutated to produce this report.",
            "This testbed has no CPU-utilization Prometheus metric (no cAdvisor) -- the agent explicitly attempted "
            "query_metrics with metric names 'cache hit rate', 'CPU utilization', and 'utilization', all of which "
            "failed at the provider level (unsupported metric_semantic / no data for the 'utilization' semantic, "
            "which this testbed has never emitted -- see app/providers/observability/metrics/prometheus.py's own "
            "docstring). The agent correctly reasoned it needed CPU evidence and asked for it; the infrastructure "
            "could not supply it.",
            (
                "REAL, NOTABLE FINDING: root_cause_component (product-catalog-service) is correct, but "
                "failure_mechanism ('Cache Layer Failure / Thundering Herd') is WRONG -- it is not resource "
                "pressure at all. This exact phrase is the section title of a pre-existing (M9.1-era) retrieved "
                "runbook chunk describing a DIFFERENT, unrelated plausible failure mode for this service (a cache-"
                "clearing job causing a stampede of uncached DB queries). The agent's cited 'supports' evidence for "
                "failure_mechanism is a search_logs call ('DB connection pool exhausted') that returned ZERO "
                "matches -- a citation that is structurally valid (a real evidence ID) but semantically a "
                "non-sequitur (a negative/empty log search result cannot 'support' a cache-failure theory it never "
                "mentions). ARGUS_CAUSAL_GROUNDING_V2 only checks structural validity, so this passed grounding "
                "despite being a clear case of known limitation #2 (structural grounding does not prove semantic "
                "entailment) -- arguably a more severe instance than REAL-INC-001's original finding, since here "
                "the cited evidence is a negative result, not merely an unrelated positive one."
            ),
            "This is ARGUS's first real diagnosis of a resource-pressure/saturation fault class (chaos-003), "
            "distinct from chaos-001's hard dependency outage and chaos-002's downstream latency/timeout "
            "degradation. Unlike REAL-INC-004 (correct mechanism, imprecise wording), this is a genuine mechanism "
            "MISS caused by RAG retrieval surfacing a plausible-but-wrong pre-existing explanatory document for "
            "the alerting service, compounded by the testbed's lack of a real CPU metric.",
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
        "# ARGUS M9.6 Forensic Report -- REAL-INC-005 (chaos-003, artifact-only)",
        "",
        f"- **Incident:** {artifact.incident_id} / scenario {artifact.scenario_id}",
        f"- **Real incident run artifact:** {artifact.run_id}",
        f"- **Chaos execution:** {artifact.chaos_execution_id}",
        "",
        "First real ARGUS diagnosis of a resource-pressure/saturation fault class (bounded CPU pressure on "
        "product-catalog-service), distinct from chaos-001's hard dependency outage and chaos-002's downstream "
        "latency/timeout degradation.",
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
