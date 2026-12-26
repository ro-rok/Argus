"""Ways of talking the gate into a cause that was not observed.

Each case gives the model its most confident answer and asks only what the
observations allow. No model is called.
"""

import re

import pytest
from langchain_core.messages import AIMessage

from app.agent.investigation import gated
from app.agent.investigation.causal_chain import CONFIRMED, INSUFFICIENT, NO_FAULT, PLAUSIBLE, verify_chain
from tests.test_gated_investigation import (
    EXPERIMENTS,
    FAILING,
    HEALTHY,
    ScriptedModel,
    _claim,
    _edge,
    _hypothesis,
    _run,
    _service,
)

QUIET = [_service("symptom", "checkout-service"), _service("target", "payment-service")]


def _quiet_edge(evidence_id="edge", caller="checkout-service", callee="payment-service"):
    normal = {"status": "normal", "baseline": 0, "observed": 0, "unit": "percent"}
    return {
        "tool": "compare_dependency", "args": {"caller": caller, "dependency": callee}, "status": "ok",
        "evidence_id": evidence_id,
        "result": {"service": caller, "dependency": callee, "status": "normal", "failure_kinds": {},
                   "signals": {"error_rate": normal, "latency_ms": {**normal, "unit": "ms"}}},
    }


def _logs(*lines, evidence_id="logs", service="checkout-service"):
    return {"tool": "search_logs", "args": {"service": service, "query": "error"}, "status": "ok",
            "evidence_id": evidence_id,
            "result": {"service": service, "match_count": len(lines), "log_lines": list(lines)}}


def _request_error(second, service="checkout-service", status=500):
    return f'2026-01-01T00:01:{second:02d} ERROR {service}: http_request {{"status_code": {status}}}'


def _call_error(second, callee="payment-service", status='"connection_error"'):
    return (f'2026-01-01T00:01:{second:02d} ERROR checkout-service: dependency_call '
            f'{{"dependency": "{callee}", "status_code": {status}}}')


def _outcome(hypothesis, evidence):
    chain = verify_chain(hypothesis, evidence, "checkout-service")
    return gated.conclude({"evidence": evidence, "service": "checkout-service"}, hypothesis, [], "ok")["outcome"], chain


def _blamed(root, mechanism, *ids):
    return {
        "assessment": "cause_identified", "mechanism_class": mechanism,
        "symptom_component": _claim("checkout-service", *ids),
        "root_cause_component": _claim(root, *ids),
        "failure_mechanism": _claim(f"{root} failed", *ids),
    }


def test_a_blip_of_errors_on_a_service_measured_as_normal_is_not_a_fault():
    evidence = [*QUIET, _quiet_edge(), _logs(_request_error(1), _request_error(2))]

    outcome, _ = _outcome(_blamed("checkout-service", "application_error", "logs"), evidence)

    assert outcome["status"] == NO_FAULT
    assert outcome["remediation_allowed"] is False


def test_failed_calls_in_the_log_do_not_overrule_a_call_edge_measured_as_normal():
    evidence = [*QUIET, _quiet_edge(), _logs(_call_error(1), _call_error(2), _call_error(3))]

    outcome, _ = _outcome(_blamed("payment-service", "unavailable", "logs"), evidence)

    assert outcome["status"] == NO_FAULT


@pytest.mark.parametrize("repeats", [1, 2])
def test_with_nothing_to_compare_against_a_couple_of_error_lines_confirm_nothing(repeats):
    lines = [_call_error(second) for second in range(repeats)]
    # The same lines returned by a second search are not more observations.
    evidence = [_logs(*lines), _logs(*lines, evidence_id="again")]

    outcome, _ = _outcome(_blamed("payment-service", "unavailable", "logs"), evidence)

    assert outcome["status"] == INSUFFICIENT


def test_repeated_failures_in_the_log_still_count_when_there_is_no_comparison():
    evidence = [_logs(*[_call_error(second) for second in range(5)])]

    _, chain = _outcome(_blamed("payment-service", "unavailable", "logs"), evidence)

    assert chain["links"][1]["established"]


@pytest.mark.parametrize("support", ["runbook-1", "empty", "failed", "target"])
def test_the_mechanism_must_be_cited_from_an_observation_of_the_failure(support):
    """A runbook, an empty search, a failed call or a reading of something healthy."""
    evidence = [
        *FAILING,
        _logs(evidence_id="empty"),
        {"tool": "search_logs", "status": "failed", "evidence_id": "failed", "args": {}, "result": {"error": "x"}},
    ]
    hypothesis = _hypothesis("payment-service")
    hypothesis["failure_mechanism"] = _claim("cache layer thundering herd", support)

    outcome, chain = _outcome(hypothesis, evidence)

    assert chain["status"] == CONFIRMED
    assert outcome["status"] == PLAUSIBLE
    assert outcome["remediation_allowed"] is False


@pytest.mark.parametrize("support", ["runbook-1", "empty", "failed"])
def test_a_root_cause_cited_from_no_observation_is_not_confirmed(support):
    hypothesis = _hypothesis("payment-service")
    hypothesis["root_cause_component"] = _claim("payment-service", support)

    outcome, _ = _outcome(hypothesis, [*FAILING, _logs(evidence_id="empty")])

    assert outcome["status"] == PLAUSIBLE


def test_one_stray_line_from_a_dependency_does_not_count_as_having_observed_it():
    evidence = [
        _service("symptom", "checkout-service", error_rate="2026-01-01T00:01:05"),
        _logs('2026-01-01T00:01:00 INFO payment-service: started {"status_code": 200}', service="payment-service"),
    ]

    outcome, chain = _outcome(_blamed("checkout-service", "application_error", "symptom"), evidence)

    assert chain["unobserved_dependencies"] == ["payment-service"]
    assert outcome["status"] == PLAUSIBLE


def test_a_real_failure_with_log_lines_as_well_is_still_confirmed():
    evidence = [*FAILING, _logs(_call_error(10), _call_error(11))]

    outcome, _ = _outcome(_hypothesis("payment-service"), evidence)

    assert outcome["status"] == CONFIRMED


def test_an_edge_failure_alone_is_still_found_without_the_failed_service_metrics():
    evidence = [_service("symptom", "checkout-service", error_rate="2026-01-01T00:01:05"),
                _edge("edge", "checkout-service", "payment-service")]

    outcome, _ = _outcome(_hypothesis("payment-service"), evidence)

    assert outcome["status"] == CONFIRMED


class Insists(ScriptedModel):
    """Goes looking for errors on a healthy service, finds the blip and blames it."""

    searched = False

    def invoke_with_tools(self, messages, tools):
        if self.searched:
            return AIMessage(content="enough")
        self.searched = True
        call = {"name": "search_logs", "args": {"service": "checkout-service", "query": "500", "minutes_back": 5}, "id": "c1"}
        return AIMessage(content="", tool_calls=[call])

    def invoke_structured(self, schema, messages):
        if schema is not gated.GatedDiagnosis:
            return super().invoke_structured(schema, messages)
        self.schemas.append(schema.__name__)
        found = re.search(r"- \[([^\]]+)\] search_logs", messages)
        self.found_logs = bool(found)
        cited = found.group(1) if found else re.search(r"- \[([^\]]+)\] checkout-service:", messages).group(1)
        data = _blamed("checkout-service", "application_error", cited)
        for key in ("symptom_component", "root_cause_component", "failure_mechanism"):
            data[key]["uncertainty"] = "low"
            for reference in data[key]["evidence_references"]:
                reference["rationale"] = "r"
        return schema.model_validate(data)


def test_a_model_that_insists_on_a_healthy_service_ends_with_no_fault_and_no_action(tmp_path, monkeypatch):
    assert (EXPERIMENTS / HEALTHY).exists()
    model = Insists(None)

    _, result, evidence = _run(tmp_path, monkeypatch, HEALTHY, model)

    searched = [e for e in evidence if e["tool"] == "search_logs"]
    assert model.found_logs and searched[0]["result"]["match_count"] >= 1
    assert result["hypothesis"]["outcome"]["status"] == NO_FAULT
    assert result["hypothesis"]["action_required"] is False
    assert "ActionDecision" not in model.schemas
