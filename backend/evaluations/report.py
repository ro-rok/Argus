"""M7.2 Phase 8 (+ M7.2 correction pass, Fix 2 + Fix 5): deterministic
Markdown report renderer.

Pure string formatting over an already-computed, fully-typed
`EvaluationRunSummary` (`evaluations.schemas`, with a typed
`EvaluationMetricsDetail` on `.metrics_detail` -- see `evaluations.metric_schemas`)
and `RunMetadata` (`evaluations.artifacts`) -- no LLM call, no charts, no live
I/O. Every value is read off a typed attribute, never via `.get()` on an
arbitrary dict -- a malformed metrics payload fails Pydantic validation
upstream in `evaluations.engine`, before it can ever reach this renderer.
Given the same summary/metadata/records input, `render_report()` produces
byte-identical output except for whatever the caller's metadata timestamp
happens to be.

M7.2 correction pass, Fix 5 -- interval rendering
--------------------------------------------------
Two rendering defects are corrected here:

* The ECE table previously wrote the same interval string into both a "Bin"
  and a "Bounds" column. "Bin" is now the bin's integer index (0-9); "Bounds"
  is the interval text.
* The confidence-band table previously rendered every band with closed
  brackets on both ends regardless of the band's actual inclusivity. Bands
  are half-open except the final one (`ConfidenceBandMetric.lower_inclusive`
  / `.upper_inclusive`, mirroring the ECE bins) -- the rendered bracket
  characters now reflect that: `[0.00, 0.50)`, `[0.50, 0.80)`, `[0.80, 1.00]`.
"""

from evaluations.artifacts import RunMetadata
from evaluations.metric_schemas import ConfidenceBandMetric, ECEBinMetric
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


def _interval_text(lower: float, upper: float, lower_inclusive: bool, upper_inclusive: bool) -> str:
    left = "[" if lower_inclusive else "("
    right = "]" if upper_inclusive else ")"
    return f"{left}{lower:.2f}, {upper:.2f}{right}"


def _ece_bin_index(bin_: ECEBinMetric) -> int:
    """The bin's integer index (0-9), derived from its lower bound -- kept
    distinct from the interval text so the "Bin" and "Bounds" report columns
    are no longer the same string twice (M7.2 correction pass, Fix 5)."""
    return round(bin_.lower_bound * 10)


def render_report(summary: EvaluationRunSummary, metadata: RunMetadata, records: list[IncidentEvaluationRecord]) -> str:
    detail = summary.metrics_detail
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
    lines += _limitations_section(summary, metadata, records)

    return "\n".join(lines) + "\n"


def _identity_section(summary: EvaluationRunSummary, metadata: RunMetadata) -> list[str]:
    return [
        "# Argus M7 Evaluation Report",
        "",
        f"- **Evaluation run ID:** {summary.evaluation_run_id}",
        f"- **Evaluator version:** {summary.evaluator_version}",
        f"- **Is baseline:** {summary.is_baseline}",
        f"- **Baseline locked:** {summary.baseline_locked}",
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


def _topline_section(summary: EvaluationRunSummary, detail) -> list[str]:
    rc = detail.root_cause_hit_at_1 if detail else None
    cat = detail.category_hit_at_1 if detail else None
    ret = detail.retrieval_hit_at_2 if detail else None
    lines = [
        "## Top-line metrics",
        "",
        "| Metric | Numerator | Denominator | Rate |",
        "|---|---|---|---|",
        f"| Root-cause Hit@1 (PRIMARY) | {rc.numerator if rc else 'n/a'} | {rc.denominator if rc else 'n/a'} | {_fmt_pct(summary.root_cause_hit_at_1)} |",
        f"| Category Hit@1 (secondary) | {cat.numerator if cat else 'n/a'} | {cat.denominator if cat else 'n/a'} | {_fmt_pct(summary.category_hit_at_1)} |",
        f"| Retrieval Hit@2 | {ret.numerator if ret else 'n/a'} | {ret.denominator if ret else 'n/a'} | {_fmt_pct(summary.retrieval_hit_at_2)} |",
        "",
        f"- **Unresolved root-cause predictions:** {rc.unresolved_count if rc else 'n/a'}",
        f"- **Evidence sufficiency rate:** {_fmt_pct(summary.evidence_sufficiency_rate)}",
        f"- **Escalation rate:** {_fmt_pct(summary.escalation_rate)}",
        f"- **Tool success rate:** {_fmt_pct(summary.tool_success_rate)}",
        f"- **Evidence rounds:** average {_fmt(summary.average_evidence_rounds, 2)}, median {_fmt(summary.median_evidence_rounds, 2)}, maximum {_fmt(summary.maximum_evidence_rounds, 0)}",
        f"- **Latency:** P50 {_fmt(summary.p50_latency_ms, 1)} ms, P95 {_fmt(summary.p95_latency_ms, 1)} ms",
        "",
    ]
    return lines


def _calibration_section(detail) -> list[str]:
    ece = detail.expected_calibration_error if detail else None
    lines = [
        "## Calibration",
        "",
        f"- **Brier score:** {_fmt(detail.brier_score if detail else None)}",
        f"- **Expected Calibration Error (10 equal-width bins):** {_fmt(ece.ece if ece else None)}",
        "",
        "| Bin | Bounds | Count | Mean confidence | Empirical accuracy | Gap | Weighted contribution |",
        "|---|---|---|---|---|---|---|",
    ]
    bins = ece.bins if ece else []
    for b in bins:
        bounds = _interval_text(b.lower_bound, b.upper_bound, b.lower_inclusive, b.upper_inclusive)
        lines.append(
            f"| {_ece_bin_index(b)} | {bounds} | {b.count} | {_fmt(b.mean_confidence, 3)} | {_fmt(b.empirical_accuracy, 3)} | {_fmt(b.calibration_gap, 3)} | {_fmt(b.weighted_contribution, 4)} |"
        )
    if not bins:
        lines.append("| (no calibration-eligible records) | | | | | | |")
    violations = detail.confidence_contract_violations if detail else []
    lines.append("")
    lines.append(f"- **Confidence contract violations (confidence outside [0,1], excluded from calibration):** {violations if violations else 'none'}")
    lines.append("")
    return lines


def _confidence_band_section(detail) -> list[str]:
    lines = [
        "## Confidence bands",
        "",
        "| Band | Bounds | Count | Mean confidence | Accuracy | Gap |",
        "|---|---|---|---|---|---|",
    ]
    bands: list[ConfidenceBandMetric] = detail.confidence_bands if detail else []
    for band in bands:
        bounds = _interval_text(band.lower_bound, band.upper_bound, band.lower_inclusive, band.upper_inclusive)
        lines.append(f"| {band.name} | {bounds} | {band.count} | {_fmt(band.mean_confidence, 3)} | {_fmt(band.accuracy, 3)} | {_fmt(band.confidence_gap, 3)} |")
    lines.append("")
    return lines


def _selective_accuracy_section(detail) -> list[str]:
    lines = [
        "## Selective accuracy",
        "",
        "| Cutoff | Selected | Coverage | Selected accuracy | Correct |",
        "|---|---|---|---|---|",
    ]
    rows = detail.selective_accuracy if detail else []
    for row in rows:
        lines.append(f"| {row.cutoff:.2f} | {row.selected_count} | {_fmt_pct(row.coverage)} | {_fmt_pct(row.selected_accuracy)} | {row.correct_count} |")
    lines.append("")
    cw = detail.confidently_wrong if detail else None
    among_scored = cw.confidently_wrong_among_scored if cw else None
    among_high = cw.wrong_among_high_confidence if cw else None
    lines.append(f"- **Confidently wrong among all scored incidents:** {among_scored.numerator if among_scored else 'n/a'} / {among_scored.denominator if among_scored else 'n/a'} ({_fmt_pct(among_scored.rate if among_scored else None)})")
    lines.append(f"- **Wrong among high-confidence incidents (>= {cw.threshold if cw else 'n/a'}):** {among_high.numerator if among_high else 'n/a'} / {among_high.denominator if among_high else 'n/a'} ({_fmt_pct(among_high.rate if among_high else None)})")
    lines.append("")
    return lines


def _service_breakdown_section(summary: EvaluationRunSummary) -> list[str]:
    lines = ["## Service breakdown", "", "| Service | Incidents | Correct | Accuracy |", "|---|---|---|---|"]
    for service in sorted(summary.service_breakdown):
        entry = summary.service_breakdown[service]
        lines.append(f"| {service} | {entry.incident_count} | {entry.correct_count} | {_fmt_pct(entry.accuracy)} |")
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
        lines.append(f"| {category} | {entry.incident_count} | {entry.correct_count} | {_fmt_pct(entry.accuracy)} |")
    lines.append("")
    return lines


def _overconfident_failures_section(detail) -> list[str]:
    lines = [
        "## Overconfident failures",
        "",
        "Ranked by confidence descending, incident ID ascending as a stable tie-breaker.",
        "",
        "| Incident | Expected | Predicted | Provenance | Confidence | Retrieval Hit@2 | Evidence sufficient | Tool failures | Failure categories |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    failures = detail.overconfident_failures if detail else []
    for f in failures:
        lines.append(
            f"| {f.incident_id} | {f.expected_root_cause_label} | {f.predicted_root_cause_label} | "
            f"{f.root_cause_normalization_provenance} | {_fmt(f.deterministic_confidence, 3)} | "
            f"{f.retrieval_hit_at_2} | {f.evidence_sufficient} | {f.tool_failure_count} | "
            f"{', '.join(f.failure_categories) or '(none)'} |"
        )
    if not failures:
        lines.append("| (no wrong predictions with a valid confidence) | | | | | | | | |")
    lines.append("")
    return lines


def _failure_taxonomy_section(summary: EvaluationRunSummary, detail) -> list[str]:
    lines = ["## Failure taxonomy", "", "| Category | Count |", "|---|---|"]
    for category in sorted(summary.failure_category_counts):
        lines.append(f"| {category} | {summary.failure_category_counts[category]} |")
    restricted = detail.failure_taxonomy.restricted if detail else {}
    for category in sorted(restricted):
        lines.append(f"| {category} | {restricted[category]} |")
    lines.append("")
    return lines


def _provenance_section(summary: EvaluationRunSummary, detail) -> list[str]:
    missing = detail.missing_evidence_summary if detail else None
    violations = detail.supported_contradicted_violations if detail else []
    lines = [
        "## Structural grounding / provenance",
        "",
        f"- **Evidence-reference validity:** {summary.evidence_reference_validity}",
        f"- **Numeric provenance completeness:** {summary.numeric_provenance_completeness}",
        f"- **Supported/contradicted consistency violations:** {len(violations)}",
        f"- **Total missing-evidence count (across all records):** {missing.total_missing_evidence_count if missing else 'n/a'}",
        f"- **Incidents with non-empty missing evidence:** {missing.incidents_with_missing_evidence if missing else []}",
        f"- **Missing-evidence descriptions:** {missing.missing_evidence_descriptions if missing else 'n/a'}",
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


def _legacy_offline_only_limitations_lines() -> list[str]:
    """The original M7.2-era wording, unchanged. Used only when `metadata.execution`
    is absent (`None`) -- i.e. a caller built before the M7 post-baseline
    integrity pass (Part 4) ever existed. Kept byte-identical so regenerating
    any already-persisted pre-Part-4 report (an offline-fixture report; no live
    baseline report was ever rendered by a caller old enough to omit
    `execution`) still matches. Do not edit this wording."""
    return [
        "- This report reflects the offline M7.2 evaluation engine exercised "
        "against a frozen fixture/record set. It is **not** a live Argus "
        "benchmark run and does **not** establish `ARGUS_E2E_BASELINE_V1`.",
        "- No Groq, OpenAI, MongoDB Atlas, Redis, or ARQ call was made to "
        "produce this report.",
    ]


def _limitations_section(summary: EvaluationRunSummary, metadata: RunMetadata, records: list[IncidentEvaluationRecord]) -> list[str]:
    """M7 post-baseline integrity pass, Part 4: the Limitations section is now
    derived from `metadata.execution` (`EvaluationExecutionMetadata`) when
    present, instead of one hardcoded paragraph that assumed every run was an
    offline fixture run -- the exact defect discovered in the frozen
    `ARGUS_E2E_BASELINE_V1` report (see the erratum in
    `evaluations/errata/argus-e2e-baseline-v1-live-run-1/`). That already-persisted
    report is untouched; this function only changes what *future* renders
    produce.

    `execution=None` (the default on `RunMetadata`) reproduces the original
    M7.2-era wording exactly -- a caller that never set `execution` gets
    unchanged behavior.
    """
    execution = metadata.execution
    lines = ["## Limitations", ""]

    if execution is None:
        lines += _legacy_offline_only_limitations_lines()
    elif execution.run_mode == "offline_fixture":
        services = ", ".join(execution.external_services_exercised) or "none"
        lines += [
            "- This report reflects the offline evaluation engine exercised "
            "against a frozen fixture/record set. It is **not** a live Argus "
            "benchmark run and does **not** establish `ARGUS_E2E_BASELINE_V1`.",
            f"- Live graph executed: {execution.live_graph_executed}. External services "
            f"exercised: {services}.",
        ]
    elif execution.run_mode == "live_baseline":
        services = ", ".join(execution.external_services_exercised) or "none"
        lines += [
            "- This report reflects a **live** run of the real, unmodified compiled "
            "investigation graph and **establishes** `ARGUS_E2E_BASELINE_V1`.",
            f"- Live graph executed: {execution.live_graph_executed}. External services "
            f"exercised: {services}.",
            f"- Retrieval isolation mode: {execution.retrieval_mode}.",
            f"- Scored incidents: {summary.scored_incident_count}. Evaluation/provider "
            f"failures: {summary.evaluation_error_count}.",
        ]
    elif execution.run_mode == "live_nonbaseline":
        services = ", ".join(execution.external_services_exercised) or "none"
        lines += [
            "- This report reflects a **live** run of the real, unmodified compiled "
            "investigation graph. It does **not** establish a frozen baseline "
            "(`is_baseline` is False for this run).",
            f"- Live graph executed: {execution.live_graph_executed}. External services "
            f"exercised: {services}.",
            f"- Retrieval isolation mode: {execution.retrieval_mode}.",
        ]
    else:
        raise ValueError(f"unknown EvaluationExecutionMetadata.run_mode: {execution.run_mode!r}")

    lines += [
        f"- Records evaluated: {len(records)}. See `records.json` in this run "
        "directory for the full per-incident detail.",
        "- Metrics marked `not_assessable` or `not_available` above reflect a "
        "genuine limitation of the current production schema/execution "
        "boundary, not a bug in this report.",
        "",
    ]
    return lines
