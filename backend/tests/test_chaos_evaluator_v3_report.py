"""M8.9: offline tests for the additive V2/V3 causal-contract comparison
report rendering and atomic persistence (`evaluations.chaos.report`'s new
`render_causal_contract_comparison_report`/`persist_causal_contract_
comparison`). No I/O outside a pytest tmp_path directory."""

import json

import pytest
from chaos.registry import load_all_scenarios

from chaos_evaluator_fixtures import make_execution_record, make_real_incident_run
from evaluations.chaos.report import (
    ChaosCausalContractComparisonAlreadyExistsError,
    persist_causal_contract_comparison,
    render_causal_contract_comparison_report,
)
from evaluations.chaos.scorer_v3 import build_causal_contract_comparison_record


def _v3_hypothesis(symptom: str, root_cause: str) -> dict:
    return {
        "symptom_component": {"value": symptom, "evidence_references": []},
        "root_cause_component": {"value": root_cause, "evidence_references": []},
        "failure_mechanism": {"value": "payment-service unavailable, connection refused", "evidence_references": []},
        "dependency_or_resource": {"value": "payment-service", "evidence_references": []},
        "causal_consequence": {"value": "checkout error rate exceeded 20%", "evidence_references": []},
    }


def _comparison_record(run_id="report-test-run"):
    scenario = load_all_scenarios()["chaos-001"]
    real_incident_run = make_real_incident_run(
        structured_causal_hypothesis_v3=_v3_hypothesis("checkout-service", "payment-service"), structured_causal_status_v3="ok"
    )
    return build_causal_contract_comparison_record(
        evaluation_run_id=run_id, scenario=scenario, execution_record=make_execution_record(), real_incident_run=real_incident_run
    )


def test_report_states_paired_same_state_independent_generation_methodology():
    record = _comparison_record()
    report = render_causal_contract_comparison_report(record)
    assert "paired same-state, independent-generation comparison" in report
    assert "controlled same-generation field ablation" not in report or "not a controlled same-generation field ablation" in report


def test_report_shows_v2_and_v3_verdicts_separately():
    record = _comparison_record()
    report = render_causal_contract_comparison_report(record)
    assert "## V2 (`affected_component`)" in report
    assert "## V3 (`symptom_component` / `root_cause_component`)" in report
    assert "root_cause_component_correct" in report


def test_persist_writes_comparison_json_and_report(tmp_path):
    record = _comparison_record(run_id="persist-test-run")
    paths = persist_causal_contract_comparison(evaluation_run_id=record.evaluation_run_id, record=record, comparisons_dir=tmp_path)

    assert paths["comparison"].exists()
    assert paths["report"].exists()

    persisted = json.loads(paths["comparison"].read_text(encoding="utf-8"))
    assert persisted["scenario_id"] == "chaos-001"
    assert persisted["v3_dimension_scores"]["root_cause_component_correct"] is True

    report_text = paths["report"].read_text(encoding="utf-8")
    assert "chaos-001" in report_text


def test_persist_refuses_to_overwrite_an_existing_comparison(tmp_path):
    record = _comparison_record(run_id="dup-run")
    persist_causal_contract_comparison(evaluation_run_id=record.evaluation_run_id, record=record, comparisons_dir=tmp_path)
    with pytest.raises(ChaosCausalContractComparisonAlreadyExistsError):
        persist_causal_contract_comparison(evaluation_run_id=record.evaluation_run_id, record=record, comparisons_dir=tmp_path)


def test_existing_m8_6_report_generation_remains_backward_compatible(tmp_path):
    """Regression lock: the M8.6 build_summary/render_report/persist_run
    path (single-record, V2-only evaluation reports) is untouched and still
    works exactly as before the M8.9 addition."""
    from evaluations.chaos.report import build_summary, persist_run, render_report
    from evaluations.chaos.scorer import build_evaluation_record

    scenario = load_all_scenarios()["chaos-001"]
    real_incident_run = make_real_incident_run()
    record = build_evaluation_record(
        evaluation_run_id="m8-6-backcompat-check", scenario=scenario, execution_record=make_execution_record(), real_incident_run=real_incident_run
    )
    summary = build_summary(evaluation_run_id=record.evaluation_run_id, records=[record])
    report_text = render_report(summary, [record])
    assert "ARGUS M8.6 Chaos Real-Incident Evaluation Report" in report_text

    paths = persist_run(evaluation_run_id=record.evaluation_run_id, records=[record], summary=summary, runs_dir=tmp_path)
    assert paths["records"].exists()
    assert paths["summary"].exists()
    assert paths["report"].exists()
