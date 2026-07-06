"""M7.4 comparison benchmark: markdown report renderer.

Pure string formatting -- no I/O, no live provider call. Keeps the historical
V1-compatible metrics and the new structured-causal-adapter metrics in
clearly separate sections (never silently blended into one number), and
always renders a prominent same-25 (not-an-unbiased-holdout) limitation
paragraph -- `evaluations.comparisons._validate_staged()` refuses to persist
any report missing that paragraph.
"""

from evaluations.comparison_engine import ComparisonResult
from evaluations.schemas import EvaluationRunSummary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "not_available" if value is None else f"{value:.{digits}f}"


def _fmt_pct(value: float | None) -> str:
    return "not_available" if value is None else f"{value * 100:.2f}%"


def render_comparison_report(
    *,
    run_id: str,
    evaluator_version: str,
    baseline_run_id: str,
    v1_summary: EvaluationRunSummary,
    comparison_result: ComparisonResult,
    confidence_diagnostics: dict,
    adapter_rules_version: str,
    adapter_rules_hash: str,
) -> str:
    lines: list[str] = []
    lines.append(f"# Argus Structured Causal Comparison — `{run_id}`")
    lines.append("")
    lines.append(
        f"**This is a paired structured-output comparison against the historical V1 baseline incidents "
        f"(`{baseline_run_id}`). It is NOT a replacement baseline, NOT a corrected V1 baseline, NOT the new "
        f"official baseline, and NOT an unbiased holdout evaluation.**"
    )
    lines.append("")
    lines.append("## Identity")
    lines.append("")
    lines.append(f"- **Comparison run ID:** {run_id}")
    lines.append(f"- **Evaluator version:** {evaluator_version}")
    lines.append(f"- **Compared against (historical baseline):** {baseline_run_id}")
    lines.append(f"- **Adapter rules version:** {adapter_rules_version}")
    lines.append(f"- **Adapter rules hash:** {adapter_rules_hash}")
    lines.append(f"- **Is baseline:** {v1_summary.is_baseline}")
    lines.append(f"- **Baseline locked:** {v1_summary.baseline_locked}")
    lines.append(f"- **Incident count:** {v1_summary.incident_count}")
    lines.append(f"- **V1 scored incident count:** {v1_summary.scored_incident_count}")
    lines.append(f"- **V1 evaluation error count:** {v1_summary.evaluation_error_count}")
    lines.append("")

    lines.append("## Historical V1-compatible metrics (unchanged V1 scorer/normalizer)")
    lines.append("")
    lines.append(f"- **V1 free-text Root-cause Hit@1:** {_fmt_pct(v1_summary.root_cause_hit_at_1)}")
    lines.append(f"- **V1 Category Hit@1:** {_fmt_pct(v1_summary.category_hit_at_1)}")
    lines.append(f"- **Retrieval Hit@2:** {_fmt_pct(v1_summary.retrieval_hit_at_2)}")
    v1_unresolved = sum(1 for pc in comparison_result.per_incident if pc.v1_state == "unresolved")
    lines.append(f"- **V1 unresolved free-text predictions:** {v1_unresolved}")
    lines.append("")

    sm = comparison_result.structured_metrics
    lines.append("## Structured causal adapter metrics (new, evaluation-only)")
    lines.append("")
    lines.append(f"- **Structured causal Root-cause Hit@1:** {_fmt_pct(sm.root_cause_hit_at_1)} (scored_incident_count={sm.scored_incident_count})")
    lines.append(f"- **Structured unresolved count:** {sm.unresolved_count}")
    lines.append(f"- **Ambiguous count:** {sm.ambiguous_count}")
    lines.append(f"- **Invalid/degraded count:** {sm.invalid_or_degraded_count}")
    lines.append(f"- **Field-completeness rate:** {_fmt_pct(sm.field_completeness_rate)}")
    lines.append(f"- **Evidence-reference structural validity (grounded rate):** {_fmt_pct(sm.grounding_valid_rate)}")
    lines.append("- **Per-field availability:**")
    for field_name in ("component", "mechanism", "trigger", "dependency", "consequence"):
        lines.append(f"  - {field_name}: {_fmt_pct(sm.per_field_availability.get(field_name))}")
    lines.append("")

    lines.append("## Paired analysis")
    lines.append("")
    lines.append("| Category | Count |")
    lines.append("|---|---|")
    for category, count in sorted(comparison_result.paired_category_counts.items()):
        lines.append(f"| {category} | {count} |")
    lines.append("")
    lines.append("Structured predictions are never silently substituted for V1 predictions -- both are")
    lines.append("reported, incident by incident, in `paired_analysis.json`.")
    lines.append("")

    lines.append("## Confidence")
    lines.append("")
    lines.append(f"- **Historical modal confidence (context):** 0.55 on 23/24 scored incidents (`{baseline_run_id}`)")
    lines.append(f"- **Unique confidence values in this comparison run:** {confidence_diagnostics.get('unique_confidence_values')}")
    modal = confidence_diagnostics.get("modal_confidence_percentage")
    if modal:
        lines.append(f"- **Modal confidence value / percentage:** {modal[0]} / {_fmt_pct(modal[1])}")
    else:
        lines.append("- **Modal confidence value / percentage:** not_available")
    lines.append(f"- **Confidence variance:** {_fmt(confidence_diagnostics.get('confidence_variance'))}")
    lines.append("- **Per-component variance:**")
    for name, variance in sorted((confidence_diagnostics.get("per_component_variance") or {}).items()):
        lines.append(f"  - {name}: {_fmt(variance)}")
    lines.append("- **Per-component missing rate:**")
    for name, rate in sorted((confidence_diagnostics.get("per_component_missing_rate") or {}).items()):
        lines.append(f"  - {name}: {_fmt_pct(rate)}")
    correct_vs_incorrect = confidence_diagnostics.get("correct_vs_incorrect_separation") or {}
    lines.append(
        f"- **Confidence separation (V1-correct vs V1-incorrect):** "
        f"true_mean={_fmt(correct_vs_incorrect.get('true_mean'))} false_mean={_fmt(correct_vs_incorrect.get('false_mean'))} "
        f"gap={_fmt(correct_vs_incorrect.get('gap'))}"
    )
    grounded_vs_ungrounded = confidence_diagnostics.get("grounded_vs_ungrounded_separation") or {}
    lines.append(
        f"- **Confidence separation (grounded vs ungrounded structured output):** "
        f"true_mean={_fmt(grounded_vs_ungrounded.get('true_mean'))} false_mean={_fmt(grounded_vs_ungrounded.get('false_mean'))} "
        f"gap={_fmt(grounded_vs_ungrounded.get('gap'))}"
    )
    lines.append("")

    lines.append("## Same-25 limitation")
    lines.append("")
    lines.append("**These are the same 25 incidents already inspected during development of the V1 contract")
    lines.append("and this structured-causal pass. This run is valid for paired engineering comparison only.")
    lines.append("It is NOT an unbiased estimate of generalization. Adapter rules were frozen and hashed")
    lines.append("before this run executed and must not be tuned after inspecting these results under this")
    lines.append("same evaluator version -- any rule change requires a new evaluator version and a fresh run.")
    lines.append("Future external claims about structured-causal accuracy require an untouched holdout")
    lines.append("dataset or newly-generated chaos incidents, neither of which this run provides.**")
    lines.append("")

    return "\n".join(lines) + "\n"
