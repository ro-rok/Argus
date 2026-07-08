"""M8.6 offline tests: aggregate summary, Markdown report rendering, and
atomic artifact persistence for the general chaos evaluator. No I/O outside
a pytest tmp_path directory."""

import json

import pytest

from chaos.registry import load_all_scenarios

from chaos_evaluator_fixtures import make_execution_record, make_incorrect_chaos_001_hypothesis, make_real_incident_run
from evaluations.chaos.report import (
    ChaosEvaluationRunAlreadyExistsError,
    build_summary,
    persist_run,
    render_report,
)
from evaluations.chaos.scorer import build_evaluation_record


def _m8_5_shaped_record(run_id="report-test-run"):
    scenario = load_all_scenarios()["chaos-001"]
    return build_evaluation_record(
        evaluation_run_id=run_id,
        scenario=scenario,
        execution_record=make_execution_record(),
        real_incident_run=make_real_incident_run(structured_causal_hypothesis=make_incorrect_chaos_001_hypothesis()),
    )


def test_report_states_infrastructure_evidence_and_diagnosis_separately():
    record = _m8_5_shaped_record()
    summary = build_summary(evaluation_run_id=record.evaluation_run_id, records=[record])
    report = render_report(summary, [record])
    assert "M8.5 infrastructure passed." in report
    assert "M8.5 real telemetry path passed." in report
    assert "M8.5 diagnosis did not pass." in report
    assert "symptom service with the failed dependency/component" in report
    assert "timeout rather than" in report
    assert "no prompt tuning was performed in M8.6" in report


def test_report_never_claims_a_blocked_scenario_failed_diagnosis():
    scenario = load_all_scenarios()["chaos-002"]
    record = build_evaluation_record(
        evaluation_run_id="report-test-run", scenario=scenario, execution_record=None, real_incident_run=None
    )
    summary = build_summary(evaluation_run_id=record.evaluation_run_id, records=[record])
    report = render_report(summary, [record])
    assert "not assessed" in report
    assert "**Causal diagnosis:** not assessed" in report


def test_persist_run_writes_records_summary_and_report(tmp_path):
    record = _m8_5_shaped_record(run_id="persist-test-run")
    summary = build_summary(evaluation_run_id=record.evaluation_run_id, records=[record])
    paths = persist_run(evaluation_run_id=record.evaluation_run_id, records=[record], summary=summary, runs_dir=tmp_path)

    assert paths["records"].exists()
    assert paths["summary"].exists()
    assert paths["report"].exists()

    persisted_records = json.loads(paths["records"].read_text(encoding="utf-8"))
    assert len(persisted_records) == 1
    assert persisted_records[0]["scenario_id"] == "chaos-001"
    assert persisted_records[0]["overall_real_incident_pass"] is False

    persisted_summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert persisted_summary["record_count"] == 1

    report_text = paths["report"].read_text(encoding="utf-8")
    assert "chaos-001" in report_text


def test_persist_run_refuses_to_overwrite_an_existing_run(tmp_path):
    record = _m8_5_shaped_record(run_id="dup-run")
    summary = build_summary(evaluation_run_id=record.evaluation_run_id, records=[record])
    persist_run(evaluation_run_id=record.evaluation_run_id, records=[record], summary=summary, runs_dir=tmp_path)

    with pytest.raises(ChaosEvaluationRunAlreadyExistsError):
        persist_run(evaluation_run_id=record.evaluation_run_id, records=[record], summary=summary, runs_dir=tmp_path)

    # No stray staging directories left behind after the refused attempt.
    entries = list((tmp_path / record.evaluation_run_id).iterdir())
    assert {p.name for p in entries} == {"records.json", "summary.json", "report.md"}
