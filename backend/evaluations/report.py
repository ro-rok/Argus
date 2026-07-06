"""M7.2 Phase 8: deterministic Markdown report renderer.

Pure string formatting over an already-computed `EvaluationRunSummary`
(`evaluations.schemas`) and `RunMetadata` (`evaluations.artifacts`) -- no LLM
call, no charts, no live I/O. Given the same summary/metadata/records input,
`render_report()` produces byte-identical output except for whatever the
caller's metadata timestamp happens to be -- every other field is formatted
from stable, already-sorted data structures.
"""

from evaluations.artifacts import RunMetadata
from evaluations.schemas import EvaluationRunSummary, IncidentEvaluationRecord


def _fmt(value, digits: int = 4) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _fmt_pct(value) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.2f}%"


def render_report(summary: EvaluationRunSummary, metadata: RunMetadata, records: list[IncidentEvaluationRecord]) -> str:
    detail = summary.metrics_detail or {}
    lines: list[str] = []

    lines += _identity_section(summary, metadata)
    lines += _topline_section(summary, detail)
    lines += _calibration_section(detail)
    lines += _confidence_band_section(detail)
    lines += _selective_accuracy_section(detail)
    lines += _service_breakdown_section(summary)
    lines += _category_breakdown_section(summary)
    lines += _overconfident_failures_section(detail)
    lines += _failure_taxonomy_section(summary, detail)
    lines += _provenance_section(summary, detail)
    lines += _unavailable_section(summary)
    lines += _limitations_section(summary, records)

    return "\n".join(lines) + "\n"


def _identity_section(summary: EvaluationRunSummary, metadata: RunMetadata) -> list[str]:
    return [
        "# Argus M7 Evaluation Report",
        "",
        f"- **Evaluation run ID:** {summary.evaluation_run_id}",
        f"- **Evaluator version:** {summary.evaluator_version}",
        f"- **Is baseline:** {summary.is_baseline}",
        f"- **Timestamp:** {summary.timestamp}",
        f"- **Dataset version:** {summary.dataset_version}",
        f"- **Corpus identifier:** {summary.corpus_identifier}",
        f"- **Git commit SHA:** {metadata.git_commit_sha}",
        f"- **Model/provider identifier:** {metadata.model_provider_identifier}",
        f"- **Retrieval index names:** {metadata.retrieval_index_names}",
        f"- **Confidence policy identifier:** {metadata.confidence_policy_identifier}",
        f"- **Incident count:** {summary.incident_count}",
        f"- **Scored incident count:** {summary.scored_incident_count}",
        f"- **Evaluation error count:** {summary.evaluation_error_count}",
        "",
    ]


def _topline_section(summary: EvaluationRunSummary, detail: dict) -> list[str]:
    rc = detail.get("root_cause_hit_at_1", {})
    cat = detail.get("category_hit_at_1", {})
    ret = detail.get("retrieval_hit_at_2", {})
    lines = [
        "## Top-line metrics",
        "",
        "| Metric | Numerator | Denominator | Rate |",
        "|---|---|---|---|",
        f"| Root-cause Hit@1 (PRIMARY) | {rc.get('numerator', 'n/a')} | {rc.get('denominator', 'n/a')} | {_fmt_pct(summary.root_cause_hit_at_1)} |",
        f"| Category Hit@1 (secondary) | {cat.get('numerator', 'n/a')} | {cat.get('denominator', 'n/a')} | {_fmt_pct(summary.category_hit_at_1)} |",
        f"| Retrieval Hit@2 | {ret.get('numerator', 'n/a')} | {ret.get('denominator', 'n/a')} | {_fmt_pct(summary.retrieval_hit_at_2)} |",
        "",
        f"- **Unresolved root-cause predictions:** {rc.get('unresolved_count', 'n/a')}",
        f"- **Evidence sufficiency rate:** {_fmt_pct(summary.evidence_sufficiency_rate)}",
        f"- **Escalation rate:** {_fmt_pct(summary.escalation_rate)}",
        f"- **Tool success rate:** {_fmt_pct(summary.tool_success_rate)}",
        f"- **Evidence rounds:** average {_fmt(summary.average_evidence_rounds, 2)}, median {_fmt(summary.median_evidence_rounds, 2)}, maximum {_fmt(summary.maximum_evidence_rounds, 0)}",
        f"- **Latency:** P50 {_fmt(summary.p50_latency_ms, 1)} ms, P95 {_fmt(summary.p95_latency_ms, 1)} ms",
        "",
    ]
    return lines


def _calibration_section(detail: dict) -> list[str]:
    ece = detail.get("expected_calibration_error", {})
    lines = [
        "## Calibration",
        "",
        f"- **Brier score:** {_fmt(detail.get('brier_score'))}",
        f"- **Expected Calibration Error (10 equal-width bins):** {_fmt(ece.get('ece'))}",
        "",
        "| Bin | Bounds | Count | Mean confidence | Empirical accuracy | Gap | Weighted contribution |",
        "|---|---|---|---|---|---|---|",
    ]
    for b in ece.get("bins", []):
        lower_bracket = "[" if b["lower_inclusive"] else "("
        upper_bracket = "]" if b["upper_inclusive"] else ")"
        bounds = f"{lower_bracket}{b['lower_bound']:.1f}, {b['upper_bound']:.1f}{upper_bracket}"
        lines.append(
            f"| {bounds} | {bounds} | {b['count']} | {_fmt(b['mean_confidence'], 3)} | {_fmt(b['empirical_accuracy'], 3)} | {_fmt(b['calibration_gap'], 3)} | {_fmt(b['weighted_contribution'], 4)} |"
        )
    if not ece.get("bins"):
        lines.append("| (no calibration-eligible records) | | | | | | |")
    violations = detail.get("confidence_contract_violations", [])
    lines.append("")
    lines.append(f"- **Confidence contract violations (confidence outside [0,1], excluded from calibration):** {violations if violations else 'none'}")
    lines.append("")
    return lines


def _confidence_band_section(detail: dict) -> list[str]:
    lines = [
        "## Confidence bands",
        "",
        "| Band | Bounds | Count | Mean confidence | Accuracy | Gap |",
        "|---|---|---|---|---|---|",
    ]
    for band in detail.get("confidence_bands", []):
        bounds = f"[{band['lower_bound']:.2f}, {band['upper_bound']:.2f}]"
        lines.append(f"| {band['name']} | {bounds} | {band['count']} | {_fmt(band['mean_confidence'], 3)} | {_fmt(band['accuracy'], 3)} | {_fmt(band['confidence_gap'], 3)} |")
    lines.append("")
    return lines


def _selective_accuracy_section(detail: dict) -> list[str]:
    lines = [
        "## Selective accuracy",
        "",
        "| Cutoff | Selected | Coverage | Selected accuracy | Correct |",
        "|---|---|---|---|---|",
    ]
    for row in detail.get("selective_accuracy", []):
        lines.append(f"| {row['cutoff']:.2f} | {row['selected_count']} | {_fmt_pct(row['coverage'])} | {_fmt_pct(row['selected_accuracy'])} | {row['correct_count']} |")
    lines.append("")
    cw = detail.get("confidently_wrong", {})
    among_scored = cw.get("confidently_wrong_among_scored", {})
    among_high = cw.get("wrong_among_high_confidence", {})
    lines.append(f"- **Confidently wrong among all scored incidents:** {among_scored.get('numerator', 'n/a')} / {among_scored.get('denominator', 'n/a')} ({_fmt_pct(among_scored.get('rate'))})")
    lines.append(f"- **Wrong among high-confidence incidents (>= {cw.get('threshold', 'n/a')}):** {among_high.get('numerator', 'n/a')} / {among_high.get('denominator', 'n/a')} ({_fmt_pct(among_high.get('rate'))})")
    lines.append("")
    return lines


def _service_breakdown_section(summary: EvaluationRunSummary) -> list[str]:
    lines = ["## Service breakdown", "", "| Service | Incidents | Correct | Accuracy |", "|---|---|---|---|"]
    for service in sorted(summary.service_breakdown):
        entry = summary.service_breakdown[service]
        lines.append(f"| {service} | {entry['incident_count']} | {entry['correct_count']} | {_fmt_pct(entry['accuracy'])} |")
    lines.append("")
    return lines


def _category_breakdown_section(summary: EvaluationRunSummary) -> list[str]:
    lines = ["## Category breakdown", ""]
    if summary.category_breakdown is None:
        lines.append("_No category metadata available for this run._")
        lines.append("")
        return lines
    lines += ["| Category | Incidents | Correct | Accuracy |", "|---|---|---|---|"]
    for category in sorted(summary.category_breakdown):
        entry = summary.category_breakdown[category]
        lines.append(f"| {category} | {entry['incident_count']} | {entry['correct_count']} | {_fmt_pct(entry['accuracy'])} |")
    lines.append("")
    return lines


def _overconfident_failures_section(detail: dict) -> list[str]:
    lines = [
        "## Overconfident failures",
        "",
        "Ranked by confidence descending, incident ID ascending as a stable tie-breaker.",
        "",
        "| Incident | Expected | Predicted | Provenance | Confidence | Retrieval Hit@2 | Evidence sufficient | Tool failures | Failure categories |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    failures = detail.get("overconfident_failures", [])
    for f in failures:
        lines.append(
            f"| {f['incident_id']} | {f['expected_root_cause_label']} | {f['predicted_root_cause_label']} | "
            f"{f['root_cause_normalization_provenance']} | {_fmt(f['deterministic_confidence'], 3)} | "
            f"{f['retrieval_hit_at_2']} | {f['evidence_sufficient']} | {f['tool_failure_count']} | "
            f"{', '.join(f['failure_categories']) or '(none)'} |"
        )
    if not failures:
        lines.append("| (no wrong predictions with a valid confidence) | | | | | | | | |")
    lines.append("")
    return lines


def _failure_taxonomy_section(summary: EvaluationRunSummary, detail: dict) -> list[str]:
    lines = ["## Failure taxonomy", "", "| Category | Count |", "|---|---|"]
    for category in sorted(summary.failure_category_counts):
        lines.append(f"| {category} | {summary.failure_category_counts[category]} |")
    restricted = detail.get("failure_taxonomy", {}).get("restricted", {})
    for category in sorted(restricted):
        lines.append(f"| {category} | {restricted[category]} |")
    lines.append("")
    return lines


def _provenance_section(summary: EvaluationRunSummary, detail: dict) -> list[str]:
    missing = detail.get("missing_evidence_summary", {})
    violations = detail.get("supported_contradicted_violations", [])
    lines = [
        "## Structural grounding / provenance",
        "",
        f"- **Evidence-reference validity:** {summary.evidence_reference_validity}",
        f"- **Numeric provenance completeness:** {summary.numeric_provenance_completeness}",
        f"- **Supported/contradicted consistency violations:** {len(violations)}",
        f"- **Total missing-evidence count (across all records):** {missing.get('total_missing_evidence_count', 'n/a')}",
        f"- **Incidents with non-empty missing evidence:** {missing.get('incidents_with_missing_evidence', [])}",
        f"- **Missing-evidence descriptions:** {missing.get('missing_evidence_descriptions', 'n/a')}",
        "",
    ]
    return lines


def _unavailable_section(summary: EvaluationRunSummary) -> list[str]:
    return [
        "## Unavailable / not-assessable metrics",
        "",
        "| Metric | Status |",
        "|---|---|",
        f"| Evidence-reference validity | {summary.evidence_reference_validity} |",
        f"| Numeric provenance completeness | {summary.numeric_provenance_completeness} |",
        "| Provider/model metadata | not_available |",
        "| Token usage / cost | not_available |",
        "| `wrong_tool_selection` | not_assessed |",
        "| `correct_hypothesis_bad_action` | not_assessed |",
        "| Missing-evidence descriptions | not_available |",
        "",
    ]


def _limitations_section(summary: EvaluationRunSummary, records: list[IncidentEvaluationRecord]) -> list[str]:
    return [
        "## Limitations",
        "",
        "- This report reflects the offline M7.2 evaluation engine exercised "
        "against a frozen fixture/record set. It is **not** a live Argus "
        "benchmark run and does **not** establish `ARGUS_E2E_BASELINE_V1`.",
        "- No Groq, OpenAI, MongoDB Atlas, Redis, or ARQ call was made to "
        "produce this report.",
        f"- Records evaluated: {len(records)}. See `records.json` in this run "
        "directory for the full per-incident detail.",
        "- Metrics marked `not_assessable` or `not_available` above reflect a "
        "genuine limitation of the current production schema/execution "
        "boundary, not a bug in this report.",
        "",
    ]
