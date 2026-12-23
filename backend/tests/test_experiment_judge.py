import json

import pytest

from argus_lab import judge


def _diagnosis(tmp_path, verdict="needs_semantic_judgment"):
    (tmp_path / "audit.json").write_text(json.dumps({"claims": [
        {"field": "failure_mechanism", "value": "calls refused", "verdict": verdict,
         "evidence": [{"evidence_id": "t:0", "relationship": "supports"}]},
        {"field": "symptom_component", "value": "checkout-service", "verdict": "supported", "evidence": []},
    ]}))
    (tmp_path / "evidence.json").write_text(json.dumps({"retrieved": [], "tool_evidence": [
        {"evidence_id": "t:0", "tool": "search_logs", "args": {"query": "error"}, "result": {"match_count": 3}},
    ]}))
    return tmp_path


def _call(answers):
    queue = list(answers)

    def call(model, prompt, schema):
        assert "calls refused" in prompt and set(schema["required"]) == set(schema["properties"])
        return {"support_status": queue.pop(0), "reason": "r"}, 1000, 200

    return call


def test_only_unsettled_claims_are_sent(tmp_path):
    document = judge.build_requests(_diagnosis(tmp_path))
    assert [r["field"] for r in document["requests"]] == ["failure_mechanism"]
    assert judge.build_requests(_diagnosis(tmp_path, verdict="unsupported")) is None


def test_ambiguity_escalates_and_cost_is_recorded(tmp_path, monkeypatch):
    monkeypatch.setenv("ARGUS_SPEND_LEDGER", str(tmp_path / "spend.jsonl"))
    monkeypatch.setenv("ARGUS_BUDGET_USD", "1")
    judge.build_requests(_diagnosis(tmp_path))
    result = judge.run_judge(tmp_path, call=_call(["insufficient_evidence", "supported"]))
    claim = result["claims"][0]
    assert claim["status"] == "supported"
    assert [a["model"] for a in claim["answers"]] == ["gpt-6.1-terra", "gpt-6.2-sol"]
    assert result["estimated_cost_usd"] == pytest.approx((1000 * 1 + 200 * 5 + 1000 * 2 + 200 * 10) / 1e6)
    with pytest.raises(FileExistsError):
        judge.run_judge(tmp_path, call=_call(["supported"]))


def test_budget_and_allowlist_stop_before_a_call(tmp_path, monkeypatch):
    from app.providers.llm.routing import SpendLimitReached

    judge.build_requests(_diagnosis(tmp_path))
    with pytest.raises(ValueError, match="approved"):
        judge.run_judge(tmp_path, model="gpt-4o", call=_call([]))
    monkeypatch.setenv("ARGUS_SPEND_LEDGER", str(tmp_path / "spend.jsonl"))
    monkeypatch.setenv("ARGUS_BUDGET_USD", "0.000001")
    with pytest.raises(SpendLimitReached):
        judge.run_judge(tmp_path, call=_call([]))
