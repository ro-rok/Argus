"""M8.7 offline tests: structural validation of the committed REAL-INC-001
forensic report package (`evaluations/chaos/forensics/REAL-INC-001/`). Reads
only the already-generated, committed JSON/Markdown files -- no MongoDB
connection, no I/O beyond local file reads, no live infrastructure."""

import json
from pathlib import Path

REPORT_DIR = Path(__file__).resolve().parents[1] / "evaluations" / "chaos" / "forensics" / "REAL-INC-001"


def _load(name: str):
    return json.loads((REPORT_DIR / name).read_text(encoding="utf-8"))


def test_report_package_files_exist():
    assert (REPORT_DIR / "report.md").exists()
    assert (REPORT_DIR / "findings.json").exists()
    assert (REPORT_DIR / "evidence_trace.json").exists()


def test_findings_answers_match_the_forensic_conclusions():
    findings = _load("findings.json")
    answers = findings["answers"]
    assert answers["connection_refused_present_in_raw_evidence"] is False
    assert answers["connection_refused_reached_hypothesis_input"] is False
    assert answers["affected_component_contract"] == "ambiguous"
    assert answers["timeout_first_appeared_at"] == "retrieved_context"
    assert answers["likely_failure_mode"] == "schema_ambiguity"


def test_findings_reports_real_provider_source_and_grounding_passed():
    findings = _load("findings.json")
    assert findings["provider_source_real"] is True
    assert findings["grounding_passed_despite_diagnostic_miss"] is True


def test_findings_never_recommends_weakening_the_evaluator_or_grounding():
    findings = _load("findings.json")
    assert "evaluator_rule_mismatch" in findings["do_not_recommend"]
    actions = findings["recommended_next_action"]
    assert "evaluator_rule_adjustment" not in actions
    for action in actions:
        assert "grounding" not in action
        assert "confidence" not in action
        assert "retrieval" not in action


def test_evidence_trace_search_logs_calls_both_returned_zero_matches():
    trace = _load("evidence_trace.json")
    calls = trace["search_logs_keyword_analysis"]["calls"]
    assert len(calls) == 2
    for call in calls:
        assert call["match_count"] == 0
        assert call["keyword_hit_in_returned_lines"] is False


def test_evidence_trace_first_keyword_occurrence_matches_report():
    trace = _load("evidence_trace.json")
    assert trace["first_keyword_occurrence"]["timeout_family"] == "retrieved_context"
    assert trace["first_keyword_occurrence"]["connection_refused_family"] is None


def test_evidence_trace_free_text_and_structured_hypothesis_disagree_on_affected_component():
    """Direct evidence for the schema_ambiguity finding: the free-text
    hypothesis names payment-service, the structured affected_component
    field names checkout-service, from the same node invocation."""
    trace = _load("evidence_trace.json")
    hypothesis_stage = next(s for s in trace["pipeline_stages"] if s["stage"] == "hypothesis_generator")
    free_text = hypothesis_stage["free_text_hypothesis"].lower()
    structured_component = hypothesis_stage["structured_causal_hypothesis"]["affected_component"]["value"].lower()
    assert "payment-service" in free_text
    assert structured_component == "checkout-service"


def test_no_secrets_in_report_package():
    forbidden = ("api_key", "apikey", "password", "secret", "mongodb://", "mongodb+srv", "redis://", "bearer ")
    for name in ("report.md", "findings.json", "evidence_trace.json"):
        text = (REPORT_DIR / name).read_text(encoding="utf-8").lower()
        for needle in forbidden:
            assert needle not in text, f"{name} contains forbidden substring {needle!r}"


def test_report_states_no_production_behavior_changed():
    report_text = (REPORT_DIR / "report.md").read_text(encoding="utf-8")
    assert "No production graph, prompt, confidence weight, retrieval ranking, grounding semantics, or evidence-ID semantics were changed" in report_text
    assert "live incident was not re-run" in report_text
