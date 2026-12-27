"""The model writes the recovery check's arguments freely. Leaving one out must
not stop the proposed action from reaching a person for approval."""

import pytest

from app.agent.investigation import nodes
from app.agent.investigation.schemas import RecoveryCriteria


@pytest.mark.parametrize("tool_args", [{}, {"metric": "5xx_error_rate"}, {"minutes_back": 10}])
def test_missing_recovery_arguments_are_filled_in(monkeypatch, tool_args):
    answer = RecoveryCriteria(tool_name="query_metrics", tool_args=tool_args, comparison="lte", rationale="r")
    monkeypatch.setattr(nodes, "invoke_structured", lambda *a, **k: (answer, False))
    state = {"service": "checkout-service", "proposed_action": {}, "hypothesis": "h", "evidence": []}

    criteria = nodes.define_recovery_criteria_node(state)["recovery_criteria"]

    assert criteria["baseline_capture_failed"] is False, criteria.get("baseline_capture_error")
    assert criteria["tool_args"]["service"] == "checkout-service"
    assert criteria["tool_args"]["metric"]


def test_arguments_the_model_did_give_are_kept(monkeypatch):
    given = {"service": "payment-service", "metric": "latency", "minutes_back": 5}
    answer = RecoveryCriteria(tool_name="query_metrics", tool_args=given, comparison="lte", rationale="r")
    monkeypatch.setattr(nodes, "invoke_structured", lambda *a, **k: (answer, False))
    state = {"service": "checkout-service", "proposed_action": {}, "hypothesis": "h", "evidence": []}

    assert nodes.define_recovery_criteria_node(state)["recovery_criteria"]["tool_args"] == given
