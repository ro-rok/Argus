"""The dependency-aware, evidence-gated investigation.

No model is called: the graph runs against a scripted stand-in, so what is
tested is the logic around the model, including what it refuses from it.
"""

import json
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from app.agent.investigation import gated, nodes
from app.agent.investigation.budget import BudgetExhausted, InvestigationBudget, use_budget
from app.agent.investigation.causal_chain import (
    CONFIRMED,
    CONTRADICTORY,
    INSUFFICIENT,
    NO_FAULT,
    PLAUSIBLE,
    decide_outcome,
    verify_chain,
)
from app.agent.investigation.schemas import TriageResult
from app.domain import baseline
from app.domain.topology import TESTBED_EDGES, call_path, investigation_scope
from app.providers.llm import routing
from app.providers.llm.groq import GroqFailoverClient
from argus_lab.bundle import load_agent_view
from argus_lab.diagnose import diagnose
from argus_lab.replay import ExperimentTelemetry

EXPERIMENTS = Path(__file__).resolve().parents[2] / "experiments"
DEPENDENCY_FAILURE = "sim-dependency-failure-payment-high-120-11"
HEALTHY = "sim-healthy-checkout-low-120-41"

# ---- topology and baselines ---------------------------------------------------


def test_scope_holds_dependencies_and_direct_callers_only():
    services, edges = investigation_scope("checkout-service", TESTBED_EDGES)

    assert set(services) == {"checkout-service", "payment-service", "gateway"}
    assert ("checkout-service", "payment-service") in edges
    assert call_path("gateway", "payment-service", TESTBED_EDGES) == [
        ("gateway", "checkout-service"), ("checkout-service", "payment-service")
    ]
    assert call_path("payment-service", "gateway", TESTBED_EDGES) is None


def _buckets(values):
    start = datetime(2026, 1, 1)
    return [(start + timedelta(seconds=5 * i), value, weight) for i, (value, weight) in enumerate(values)]


@pytest.mark.parametrize(
    ("values", "status"),
    [
        ([(0, 10)] * 12 + [(8, 10)] * 6, baseline.DEGRADED),
        ([(0, 10)] * 18, baseline.NORMAL),
        # One bad reading is not degradation.
        ([(0, 10)] * 12 + [(8, 10)] + [(0, 10)] * 5, baseline.NORMAL),
        ([(8, 10)] * 3, baseline.UNAVAILABLE),
        ([], baseline.UNAVAILABLE),
    ],
)
def test_degradation_needs_a_baseline_and_persistence(values, status):
    assert baseline.compare("error_rate", _buckets(values))["status"] == status


def test_the_probe_never_reads_past_what_was_observed():
    view = load_agent_view(EXPERIMENTS / DEPENDENCY_FAILURE)
    telemetry = ExperimentTelemetry(view)

    buckets = telemetry.metric_buckets("checkout-service", "error_rate")

    assert buckets and max(at for at, _, _ in buckets) <= view.observed_until
    assert all(r["timestamp"] <= view.observed_until.strftime("%Y-%m-%dT%H:%M:%S") for r in telemetry.log_records())


# ---- the causal chain ---------------------------------------------------------


def _service(evidence_id, service, **degraded):
    signals = {
        name: {"status": "degraded", "baseline": 0, "observed": 90, "unit": "percent", "onset": onset}
        for name, onset in degraded.items()
    } or {"error_rate": {"status": "normal", "baseline": 0, "observed": 0, "unit": "percent"}}
    return {
        "tool": "compare_service", "args": {"service": service}, "status": "ok", "evidence_id": evidence_id,
        "result": {"service": service, "status": "degraded" if degraded else "normal", "signals": signals},
    }


def _edge(evidence_id, caller, callee, kind="connection_error", onset="2026-01-01T00:01:00", signal="error_rate"):
    return {
        "tool": "compare_dependency", "args": {"caller": caller, "dependency": callee}, "status": "ok",
        "evidence_id": evidence_id,
        "result": {
            "service": caller, "dependency": callee, "status": "degraded",
            "failure_kinds": {kind: 40} if kind else {},
            "signals": {signal: {"status": "degraded", "baseline": 0, "observed": 90, "unit": "percent", "onset": onset}},
        },
    }


def _claim(value, *ids, relationship="supports"):
    return {"value": value, "evidence_references": [{"evidence_id": i, "relationship": relationship} for i in ids]}


def _hypothesis(root, mechanism="unavailable", symptom="checkout-service", assessment="cause_identified"):
    return {
        "assessment": assessment, "mechanism_class": mechanism,
        "symptom_component": _claim(symptom, "symptom"),
        "root_cause_component": _claim(root, "edge") if root else None,
        "failure_mechanism": _claim(f"{root} refused connections", "edge") if root else None,
    }


FAILING = [
    _service("symptom", "checkout-service", error_rate="2026-01-01T00:01:05"),
    _service("target", "payment-service"),
    _edge("edge", "checkout-service", "payment-service"),
]


def test_the_cause_can_be_below_the_alerting_service():
    chain = verify_chain(_hypothesis("payment-service"), FAILING, "checkout-service")

    assert chain["status"] == CONFIRMED
    assert chain["symptom_component"] == "checkout-service"
    assert chain["root_cause_component"] == "payment-service"
    assert all(link["established"] for link in chain["links"])


def test_stopping_at_the_alerting_service_is_refused():
    chain = verify_chain(_hypothesis("checkout-service"), FAILING, "checkout-service")

    assert chain["status"] == CONTRADICTORY
    assert chain["points_further_to"] == ["payment-service"]
    assert any("payment-service" in item for item in chain["recommended_observations"])


@pytest.mark.parametrize(
    "evidence",
    [
        # a failed call, an empty search, a single reading with nothing to compare it with
        [{"tool": "search_logs", "status": "failed", "evidence_id": "edge", "result": {"error": "x"}}],
        [{"tool": "search_logs", "status": "ok", "evidence_id": "edge", "result": {"match_count": 0, "log_lines": []}}],
        [{"tool": "query_metrics", "status": "ok", "evidence_id": "edge",
          "result": {"service": "payment-service", "metric_semantic": "error_rate", "current": 80.0}}],
    ],
)
def test_nothing_observed_establishes_nothing(evidence):
    chain = verify_chain(_hypothesis("payment-service"), evidence, "checkout-service")

    assert chain["status"] == INSUFFICIENT
    assert not any(link["established"] for link in chain["links"])


def test_a_deploy_is_a_correlation_not_a_mechanism():
    chain = verify_chain(_hypothesis("payment-service", mechanism="change_related"), FAILING, "checkout-service")

    assert chain["status"] == PLAUSIBLE


def test_a_cause_seen_after_its_effect_is_not_confirmed():
    late = [FAILING[0], FAILING[1], _edge("edge", "checkout-service", "payment-service", onset="2026-01-01T00:05:00")]

    chain = verify_chain(_hypothesis("payment-service"), late, "checkout-service")

    assert chain["status"] == PLAUSIBLE
    assert "started before" in chain["links"][-1]["detail"]


def test_quiet_telemetry_is_no_fault_and_absent_telemetry_is_not():
    healthy = [_service("symptom", "checkout-service"), _service("target", "payment-service")]
    blind = [{"tool": "compare_service", "args": {"service": "checkout-service"}, "status": "ok", "evidence_id": "symptom",
              "result": {"service": "checkout-service", "status": "unavailable", "signals": {}}}]

    assert verify_chain(None, healthy, "checkout-service")["status"] == NO_FAULT
    assert verify_chain(None, blind, "checkout-service")["status"] == INSUFFICIENT


@pytest.mark.parametrize(
    ("assessment", "cited", "expected"),
    [
        ("cause_identified", True, CONFIRMED),
        ("cause_identified", False, PLAUSIBLE),
        ("possible_cause", True, PLAUSIBLE),
        ("cannot_determine", True, INSUFFICIENT),
        ("conflicting_evidence", True, CONTRADICTORY),
        ("no_fault_visible", True, CONTRADICTORY),
    ],
)
def test_the_outcome_is_never_stronger_than_the_model_or_the_chain(assessment, cited, expected):
    hypothesis = _hypothesis("payment-service", assessment=assessment)
    outcome = decide_outcome(hypothesis, verify_chain(hypothesis, FAILING, "checkout-service"), cited)

    assert outcome["status"] == expected
    assert outcome["remediation_allowed"] is (expected == CONFIRMED)
    if expected not in (CONFIRMED, PLAUSIBLE):
        assert outcome["root_cause_component"] is None
        assert outcome["unconfirmed_hypothesis"]["root_cause_component"] == "payment-service"


# ---- what is accepted from a model --------------------------------------------


def _answer(root_ids=("edge",), **overrides):
    data = {"assessment": "cause_identified", "symptom_component": _claim("checkout-service", "symptom"),
            "root_cause_component": _claim("payment-service", *root_ids), **overrides}
    for key in ("symptom_component", "root_cause_component"):
        if data[key]:
            data[key] = {**data[key], "uncertainty": "low",
                         "evidence_references": [{**r, "rationale": "r"} for r in data[key]["evidence_references"]]}
    return gated.GatedDiagnosis.model_validate(data)


def test_unknown_evidence_ids_are_retried_then_treated_as_undetermined():
    prompts = []

    def invoke(schema, prompt):
        prompts.append(prompt)
        return _answer(root_ids=("made-up",))

    diagnosis, errors, status = gated.generate_diagnosis("p", {"symptom", "edge"}, invoke)

    assert len(prompts) == 2 and "rejected" in prompts[1]
    assert status == "grounding_invalid"
    assert diagnosis["assessment"] == "cannot_determine"
    assert any("made-up" in e for e in errors)


def test_a_component_field_holding_a_sentence_is_rejected():
    sentence = "payment-service failures may explain the checkout-service errors"
    answer = _answer(root_cause_component={**_claim(sentence, "edge")})

    diagnosis, errors, status = gated.generate_diagnosis("p", {"symptom", "edge"}, lambda schema, prompt: answer)

    assert status == "grounding_invalid"
    assert errors == ["root_cause_component must be exactly one service name"]


def test_no_usable_answer_produces_no_diagnosis():
    diagnosis, errors, status = gated.generate_diagnosis("p", {"edge"}, lambda schema, prompt: None)

    assert (diagnosis, status) == (None, "generation_failed")
    assert errors


@pytest.mark.parametrize("error", [ConnectionError("down"), routing.SpendLimitReached("limit")])
def test_a_provider_or_budget_failure_is_not_recorded_as_an_abstention(error):
    def invoke(schema, prompt):
        raise error

    with pytest.raises(type(error)):
        gated.generate_diagnosis("p", {"edge"}, invoke)


# ---- the graph ----------------------------------------------------------------


class ScriptedModel:
    """Names `root`, citing the call edge into it, and records what it was sent."""

    def __init__(self, root, assessment="cause_identified"):
        self.root, self.assessment = root, assessment
        self.prompts, self.schemas = [], []

    def invoke(self, messages):
        raise AssertionError("the gated investigation writes its own postmortem")

    def invoke_with_tools(self, messages, tools):
        self.prompts.append("\n".join(str(m.content) for m in messages))
        return AIMessage(content="nothing is missing")

    def invoke_structured(self, schema, messages):
        self.schemas.append(schema.__name__)
        self.prompts.append(messages)
        if schema is TriageResult:
            return TriageResult(severity="P2", alert_type="errors", key_entities=[])
        if schema is not gated.GatedDiagnosis:
            raise ValueError("no action is scripted")
        lines = re.findall(r"- \[([^\]]+)\] (.+)", messages)
        symptom = next(i for i, text in lines if text.startswith("checkout-service:"))
        data = {"assessment": self.assessment,
                "symptom_component": _claim("checkout-service", symptom)}
        if self.root:
            cited = next((i for i, text in lines if f"calling {self.root}:" in text and "DEGRADED" in text), symptom)
            data["root_cause_component"] = _claim(self.root, cited)
            data["mechanism_class"] = "unavailable"
            data["failure_mechanism"] = _claim(f"{self.root} refused connections", cited)
        for key in ("symptom_component", "root_cause_component", "failure_mechanism"):
            if key in data:
                data[key]["uncertainty"] = "low"
                for reference in data[key]["evidence_references"]:
                    reference["rationale"] = "r"
        return schema.model_validate(data)


def _run(tmp_path, monkeypatch, case, model):
    for name in ("invoke", "invoke_with_tools", "invoke_structured"):
        monkeypatch.setattr(nodes.llm_client, name, getattr(model, name))
    bundle = tmp_path / case
    shutil.copytree(EXPERIMENTS / case, bundle, ignore=shutil.ignore_patterns("diagnoses"))
    result = diagnose(bundle, "gated-test", model_info={"provider": "scripted"}, mode="gated")
    folder = bundle / "diagnoses" / "gated-test"
    evidence = json.loads((folder / "evidence.json").read_text())["tool_evidence"]
    return bundle, result, evidence


def test_a_failed_dependency_is_followed_from_the_alerting_service(tmp_path, monkeypatch):
    model = ScriptedModel("payment-service")

    _, result, evidence = _run(tmp_path, monkeypatch, DEPENDENCY_FAILURE, model)

    outcome = result["hypothesis"]["outcome"]
    assert outcome["status"] == CONFIRMED
    assert outcome["root_cause_component"] == "payment-service"
    compared = [e["args"] for e in evidence if e["tool"] == "compare_dependency"]
    assert {"caller": "checkout-service", "dependency": "payment-service"} in compared


def test_the_alerting_service_is_not_accepted_as_the_cause_of_a_failing_dependency(tmp_path, monkeypatch):
    model = ScriptedModel("checkout-service")

    _, result, evidence = _run(tmp_path, monkeypatch, DEPENDENCY_FAILURE, model)

    outcome = result["hypothesis"]["outcome"]
    assert outcome["status"] == CONTRADICTORY
    assert result["hypothesis"]["action_required"] is False
    assert "ActionDecision" not in model.schemas
    # It looked further before giving up, and no more than twice.
    assert model.schemas.count("GatedDiagnosis") == 2
    assert any(e["tool"] == "search_logs" for e in evidence)
    keys = [(e["tool"], json.dumps(e["args"], sort_keys=True)) for e in evidence]
    assert len(keys) == len(set(keys))


def test_a_healthy_alert_ends_with_no_fault_and_no_action(tmp_path, monkeypatch):
    model = ScriptedModel(None, assessment="no_fault_visible")

    _, result, _ = _run(tmp_path, monkeypatch, HEALTHY, model)

    assert result["hypothesis"]["outcome"]["status"] == NO_FAULT
    assert result["hypothesis"]["action_required"] is False
    assert result["hypothesis"]["escalation_reason"] == ""
    assert model.schemas.count("GatedDiagnosis") == 1


def test_ground_truth_never_reaches_the_model(tmp_path, monkeypatch):
    model = ScriptedModel("payment-service")

    bundle, _, evidence = _run(tmp_path, monkeypatch, DEPENDENCY_FAILURE, model)

    truth = json.loads((bundle / "ground_truth.json").read_text())
    seen = "\n".join(model.prompts) + json.dumps(evidence)
    assert truth["mechanism_summary"] not in seen
    assert truth["fault_type"] not in seen
    for key in ("fault_type", "expected_root_cause_component", "expected_symptom_component", "mechanism_summary"):
        assert key not in seen


def test_a_spent_budget_ends_in_abstention_not_a_guess(tmp_path, monkeypatch):
    class Refusing(ScriptedModel):
        def invoke_with_tools(self, messages, tools):
            raise BudgetExhausted("model_call_limit")

        def invoke_structured(self, schema, messages):
            if schema is gated.GatedDiagnosis:
                raise BudgetExhausted("model_call_limit")
            return super().invoke_structured(schema, messages)

    _, result, _ = _run(tmp_path, monkeypatch, DEPENDENCY_FAILURE, Refusing("payment-service"))

    assert result["hypothesis"]["outcome"]["status"] == INSUFFICIENT
    assert result["hypothesis"]["action_required"] is False


# ---- limits and models --------------------------------------------------------


def test_budget_limits_refuse_the_next_request():
    budget = InvestigationBudget(max_model_calls=1, max_tool_calls=1, max_input_tokens=100)
    budget.before_model_call(10)
    budget.before_tool_call()

    with pytest.raises(BudgetExhausted):
        budget.before_model_call(10)
    with pytest.raises(BudgetExhausted):
        budget.before_tool_call()
    assert budget.stopped_because == "model_call_limit"


def test_the_client_stops_at_the_budget_without_retrying(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    sent = []
    client = GroqFailoverClient(route_by_task=True)
    monkeypatch.setattr(client, "_build", lambda model, key: sent.append(model))

    with use_budget(InvestigationBudget(max_model_calls=0)), pytest.raises(BudgetExhausted):
        client.invoke("hello")

    assert sent == []


def test_openai_models_can_be_pinned_but_never_routed(monkeypatch):
    with routing.pin_model("gpt-6-luna"):
        assert routing.models_for(routing.DIAGNOSIS) == ("gpt-6-luna",)

    monkeypatch.setenv("ARGUS_MODEL_DIAGNOSIS", "gpt-6.1-terra")
    with pytest.raises(routing.ModelConfigurationError):
        routing.models_for(routing.DIAGNOSIS)


def test_a_pinned_openai_model_uses_only_the_openai_key_and_no_hidden_retries(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    client = GroqFailoverClient(route_by_task=True)

    built = client._build("gpt-6-luna", "test-openai-key")

    assert built.max_retries == 0
    assert type(built).__name__ == "ChatOpenAI"
    from app.providers.llm.groq import _keys_for
    assert _keys_for("gpt-6-luna") == [("OPENAI_API_KEY", "test-openai-key")]
