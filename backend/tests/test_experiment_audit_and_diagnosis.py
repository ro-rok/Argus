import json

import pytest

from argus_lab.audit import CONTRADICTED, INSUFFICIENT, NEEDS_JUDGMENT, SUPPORTED, UNSUPPORTED, audit_hypothesis
from argus_lab.bundle import BundleError
from argus_lab.diagnose import diagnose
from argus_lab.evaluate import evaluate
from experiment_fixtures import make_bundle


def _log_evidence(evidence_id="logs"):
    line = 'INFO checkout-service: dependency_call {"dependency": "payment-service", "status_code": "connection_error"}'
    return {"tool": "search_logs", "status": "ok", "evidence_id": evidence_id,
            "result": {"match_count": 1, "log_lines": [line]}}


def _rate(evidence_id, service, current):
    return {"tool": "query_metrics", "status": "ok", "evidence_id": evidence_id,
            "result": {"service": service, "metric_semantic": "error_rate", "current": current, "baseline": 0.0}}


EVIDENCE = [
    _log_evidence(),
    _rate("checkout-bad", "checkout-service", 30.0),
    _rate("payment-fine", "payment-service", 0.2),
    {"tool": "query_metrics", "status": "failed", "evidence_id": "failed", "result": {"error": "x"}},
    {"tool": "search_logs", "status": "ok", "evidence_id": "empty", "result": {"match_count": 0, "log_lines": []}},
]


def _verdict(field, value, *ids):
    references = [{"evidence_id": i, "relationship": "supports"} for i in ids]
    audit = audit_hypothesis({field: {"value": value, "evidence_references": references}}, EVIDENCE)
    return audit["claims"][0]["verdict"]


@pytest.mark.parametrize(
    ("field", "value", "ids", "expected"),
    [
        ("root_cause_component", "payment-service", ("logs",), SUPPORTED),
        ("symptom_component", "checkout-service", ("checkout-bad",), SUPPORTED),
        ("root_cause_component", "checkout-service", ("logs", "checkout-bad"), UNSUPPORTED),
        ("root_cause_component", "checkout-service", ("checkout-bad",), NEEDS_JUDGMENT),
        ("root_cause_component", "shipping-service", ("logs",), UNSUPPORTED),
        ("root_cause_component", "payment-service", ("failed",), INSUFFICIENT),
        ("root_cause_component", "payment-service", (), INSUFFICIENT),
        ("root_cause_component", "payment-service", ("empty",), UNSUPPORTED),
        ("failure_mechanism", "payment-service returned errors", ("payment-fine",), CONTRADICTED),
        ("failure_mechanism", "connection pool exhaustion", ("logs",), NEEDS_JUDGMENT),
    ],
)
def test_claim_verdicts(field, value, ids, expected):
    assert _verdict(field, value, *ids) == expected


@pytest.mark.parametrize(("window", "expected"), [(2, CONTRADICTED), (30, NEEDS_JUDGMENT)])
def test_a_long_window_average_cannot_contradict(window, expected):
    entry = _rate("low", "payment-service", 0.2)
    entry["result"]["window_minutes"] = window
    claim = {"value": "payment-service returned errors",
             "evidence_references": [{"evidence_id": "low", "relationship": "supports"}]}
    assert audit_hypothesis({"failure_mechanism": claim}, [entry])["claims"][0]["verdict"] == expected


def test_prose_only_evidence_is_left_to_judgement():
    entry = {"tool": "search_logs", "status": "ok", "evidence_id": "prose", "result": {"recorded_text": "errors seen"}}
    claim = {"value": "payment-service", "evidence_references": [{"evidence_id": "prose", "relationship": "supports"}]}
    assert audit_hypothesis({"root_cause_component": claim}, [entry])["claims"][0]["verdict"] == NEEDS_JUDGMENT


def test_audit_reports_bad_calls_and_unknown_references():
    audit = audit_hypothesis(
        {"root_cause_component": {"value": "payment-service",
                                  "evidence_references": [{"evidence_id": "nope", "relationship": "supports"}]}},
        EVIDENCE,
    )
    assert audit["failed_calls"] == ["failed"] and audit["empty_calls"] == ["empty"]
    assert audit["warnings"] and audit["first_observed_anomaly"]["service"] == "payment-service"


def test_evaluation_scores_only_components():
    truth = {"expected_root_cause_component": "payment-service", "expected_symptom_component": "checkout-service"}
    result = evaluate({"root_cause_component": {"value": "checkout-service"}}, truth)
    assert result["root_cause_component"]["outcome"] == "incorrect"
    assert result["failure_mechanism"]["outcome"] == "not_scored_deterministically"
    healthy = evaluate({"root_cause_component": {"value": "payment-service"}}, {})
    assert healthy["root_cause_component"]["outcome"] == "false_positive"


def test_diagnosis_runs_on_the_bundle_and_is_recorded(tmp_path, monkeypatch):
    from app.agent.investigation import nodes

    seen = []
    for name in ("invoke", "invoke_with_tools", "invoke_structured"):
        original = getattr(nodes.llm_client, name)

        def spy(*args, _original=original, **kwargs):
            seen.append(str(args) + str(kwargs))
            return _original(*args, **kwargs)

        monkeypatch.setattr(nodes.llm_client, name, spy)

    root = tmp_path / "exp"
    make_bundle(root)
    result = diagnose(root, "fake-run-1", model_info={"provider": "test-double"})
    folder = root / "diagnoses" / "fake-run-1"
    assert sorted(p.name for p in folder.iterdir()) == [
        "audit.json", "evaluation.json", "evidence.json", "hypothesis.json", "trace.json",
    ]
    assert any(event["event_type"] == "node.completed" for event in result["trace"]["events"])
    evidence = json.loads((folder / "evidence.json").read_text())["tool_evidence"]
    assert all(entry["evidence_id"].startswith("incident:EXP-FIXTURE-001:") for entry in evidence)
    assert any(entry["result"].get("provider_source") == "experiment_replay" for entry in evidence)
    assert seen and not any("SECRET-ANSWER" in text for text in seen)
    with pytest.raises(BundleError, match="not overwritten"):
        diagnose(root, "fake-run-1", model_info={})


@pytest.mark.parametrize("mode, limited", [("baseline", False), ("gated", True)])
def test_only_the_gated_investigation_runs_under_a_budget(tmp_path, mode, limited):
    """The baseline never had one; imposing it would change what it is compared as."""
    from app.agent.investigation.budget import current_budget

    seen = []

    class Graph:
        def invoke(self, state, config):
            seen.append(current_budget() is not None)
            return state

    root = tmp_path / "exp"
    make_bundle(root)
    diagnose(root, "fake-run-1", model_info={}, graph=Graph(), mode=mode)
    assert seen == [limited]
