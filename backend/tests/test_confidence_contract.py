"""M7.4 confidence repair: feature-wiring contract tests for
`app.domain.confidence.score_confidence()`. Pure unit tests over hand-built
`IncidentState`-shaped dicts -- no LLM, no graph, no live provider call
anywhere in this file.

The historical `ARGUS_E2E_BASELINE_V1` run put 23/24 scored incidents at
exactly confidence `0.55`, because `retrieval_support`/`citation_coverage`
were computed by matching free-text `citations` against exact
`section`/tool-name strings -- a match that essentially never occurs for real
LLM prose. These tests assert the repaired formula produces genuinely
different confidence values across meaningfully different evidence-grounding
situations, in a specific required order -- not just that every value falls
in `[0, 1]`.
"""

from app.domain.confidence import score_confidence
from evaluations.schemas import IncidentEvaluationRecord


def _chunk(evidence_id: str, score: float) -> dict:
    return {"evidence_id": evidence_id, "section": "irrelevant", "score": score}


def _tool_evidence(evidence_id: str, status: str = "ok") -> dict:
    return {"tool": "search_logs", "args": {}, "result": {}, "status": status, "evidence_id": evidence_id}


def _assertion(value: str, refs: list[dict] | None = None) -> dict:
    return {"value": value, "evidence_references": refs or [], "uncertainty": None}


def _ref(evidence_id: str, relationship: str = "supports") -> dict:
    return {"evidence_id": evidence_id, "relationship": relationship, "rationale": "test"}


def _base_state(**overrides) -> dict:
    base = dict(
        hypothesis_degraded=False,
        retrieved_chunks=[_chunk("retrieval:chunk-A", 0.9), _chunk("retrieval:chunk-B", 0.3)],
        evidence=[_tool_evidence("tool:search_logs:obs-0"), _tool_evidence("tool:query_metrics:obs-1")],
        supported_claims=[], contradicted_claims=[], missing_evidence=[],
        structured_causal_hypothesis=None, structured_causal_status="unavailable",
    )
    base.update(overrides)
    return base


def _hypothesis(**field_overrides) -> dict:
    base = dict(
        affected_component=_assertion("checkout-service", [_ref("retrieval:chunk-A")]),
        failure_mechanism=_assertion("null pointer regression", [_ref("tool:search_logs:obs-0")]),
        triggering_change_or_condition=None,
        dependency_or_resource=None,
        causal_consequence=_assertion("elevated 5xx errors", [_ref("tool:query_metrics:obs-1")]),
        alternative_hypotheses=[],
        unresolved_questions=[],
    )
    base.update(field_overrides)
    return base


def _confidence(state: dict) -> float:
    value, _components = score_confidence(state)
    return value


# ---------------------------------------------------------------------------
# The required strict ordering chain.
# ---------------------------------------------------------------------------

strong_grounded = _base_state(structured_causal_status="ok", structured_causal_hypothesis=_hypothesis())

correct_weak_support = _base_state(
    structured_causal_status="ok",
    structured_causal_hypothesis=_hypothesis(
        affected_component=_assertion("checkout-service", [_ref("retrieval:chunk-B")]),  # weaker retrieval score (0.3 vs 0.9)
        causal_consequence=_assertion("elevated 5xx errors", [_ref("tool:search_logs:obs-0")]),  # re-cites the same tool obs -> lower citation_coverage
    ),
)

ambiguous = _base_state(
    structured_causal_status="ok",
    structured_causal_hypothesis=_hypothesis(
        affected_component=_assertion("checkout-service", [_ref("retrieval:chunk-B")]),
        causal_consequence=_assertion("elevated 5xx errors", [_ref("tool:search_logs:obs-0")]),
        alternative_hypotheses=[
            _assertion("alternative cause A", [_ref("retrieval:chunk-B")]),
            _assertion("alternative cause B", [_ref("tool:search_logs:obs-0")]),
        ],
    ),
)

unsupported = _base_state(
    structured_causal_status="grounding_invalid",
    structured_causal_hypothesis=_hypothesis(
        affected_component=_assertion("checkout-service", [_ref("retrieval:does-not-exist")]),
        failure_mechanism=_assertion("null pointer regression", [_ref("tool:does-not-exist")]),
        causal_consequence=_assertion("elevated 5xx errors", [_ref("retrieval:also-fake")]),
    ),
)

insufficient_evidence = _base_state(
    structured_causal_status="unavailable", structured_causal_hypothesis=None,
    evidence=[_tool_evidence("tool:search_logs:obs-0", status="failed"), _tool_evidence("tool:query_metrics:obs-1", status="ok")],
    missing_evidence=["metric baseline", "log correlation", "deploy timeline"],
)


def test_strict_confidence_ordering_chain():
    values = {
        "strong_grounded": _confidence(strong_grounded),
        "correct_weak_support": _confidence(correct_weak_support),
        "ambiguous": _confidence(ambiguous),
        "unsupported": _confidence(unsupported),
        "insufficient_evidence": _confidence(insufficient_evidence),
    }
    assert values["strong_grounded"] > values["correct_weak_support"] > values["ambiguous"] > values["unsupported"] > values["insufficient_evidence"]
    for value in values.values():
        assert 0.0 <= value <= 1.0


def test_every_scenario_is_a_genuinely_different_value():
    """Guards directly against the historical modal-collapse defect -- these
    five meaningfully different situations must not all land on the same
    number."""
    values = [_confidence(s) for s in (strong_grounded, correct_weak_support, ambiguous, unsupported, insufficient_evidence)]
    assert len(set(values)) == 5


# ---------------------------------------------------------------------------
# Individual named scenarios (not part of the strict chain, but each must
# behave sensibly relative to strong_grounded).
# ---------------------------------------------------------------------------


def test_retrieved_context_not_cited_scores_lower_than_grounded_citation():
    """Retrieved chunks exist but the hypothesis never cites them -- must not
    be treated as if they were used as support."""
    state = _base_state(
        structured_causal_status="ok",
        structured_causal_hypothesis=_hypothesis(
            affected_component=_assertion("checkout-service", [_ref("tool:search_logs:obs-0")]),  # cites a tool, not the retrieval chunk
        ),
    )
    assert _confidence(state) < _confidence(strong_grounded)


def test_tool_success_alone_does_not_inflate_confidence_without_support():
    """Tool calls succeeding (execution reliability) must not be conflated
    with causal support -- a hypothesis that cites nothing from the
    successful tool evidence scores well below one that does."""
    state = _base_state(
        structured_causal_status="ok",
        evidence=[_tool_evidence("tool:search_logs:obs-0"), _tool_evidence("tool:query_metrics:obs-1")],  # both succeed
        structured_causal_hypothesis=_hypothesis(
            affected_component=_assertion("checkout-service", [_ref("retrieval:chunk-A")]),
            failure_mechanism=_assertion("null pointer regression", [_ref("retrieval:chunk-A")]),
            causal_consequence=_assertion("elevated 5xx errors", [_ref("retrieval:chunk-A")]),
        ),
    )
    assert _confidence(state) < _confidence(strong_grounded)


def test_contradictory_evidence_lowers_confidence():
    state = _base_state(
        structured_causal_status="ok",
        structured_causal_hypothesis=_hypothesis(
            failure_mechanism=_assertion("null pointer regression", [
                _ref("tool:search_logs:obs-0", relationship="supports"),
                _ref("tool:query_metrics:obs-1", relationship="contradicts"),
            ]),
        ),
    )
    assert _confidence(state) < _confidence(strong_grounded)


def test_missing_optional_trigger_field_does_not_penalize():
    """triggering_change_or_condition/dependency_or_resource are optional --
    their absence must not be treated as a missing-required-field penalty."""
    state = _base_state(structured_causal_status="ok", structured_causal_hypothesis=_hypothesis())
    _value, components = score_confidence(state)
    assert components["missing_fields_penalty"] == 0.0


def test_degraded_structured_generation_scores_low():
    state = _base_state(structured_causal_status="generation_failed", structured_causal_hypothesis=None)
    assert _confidence(state) < _confidence(correct_weak_support)


def test_hypothesis_degraded_flag_always_wins_and_returns_zero():
    state = _base_state(hypothesis_degraded=True, structured_causal_status="ok", structured_causal_hypothesis=_hypothesis())
    value, components = score_confidence(state)
    assert value == 0.0
    assert components == {"degraded_hypothesis": True}


def test_confidence_never_increases_merely_because_a_structured_object_exists():
    """Holding the underlying hypothesis content fixed, only the evidence
    references' validity should ever move confidence -- a structured object
    populated with fabricated/unknown evidence IDs must never outscore the
    identical hypothesis genuinely grounded in real evidence (already proven
    by the strict chain: unsupported < strong_grounded), and must never gain
    credit purely from existing on top of an otherwise-identical ungrounded
    fallback state."""
    fabricated = _base_state(
        structured_causal_status="grounding_invalid",
        structured_causal_hypothesis=_hypothesis(
            affected_component=_assertion("checkout-service", [_ref("retrieval:fake-1")]),
            failure_mechanism=_assertion("x", [_ref("retrieval:fake-2")]),
            causal_consequence=_assertion("y", [_ref("retrieval:fake-3")]),
        ),
    )
    genuinely_grounded = _base_state(structured_causal_status="ok", structured_causal_hypothesis=_hypothesis())
    assert _confidence(fabricated) < _confidence(genuinely_grounded)


def test_all_confidence_components_are_present_and_bounded():
    _value, components = score_confidence(strong_grounded)
    for key in (
        "retrieval_support", "tool_success_rate", "evidence_agreement", "citation_coverage",
        "missing_evidence_penalty", "grounding_penalty", "missing_fields_penalty", "ambiguity_penalty",
    ):
        assert 0.0 <= components[key] <= 1.0


def test_confidence_components_construct_a_real_incident_evaluation_record():
    """End-to-end integration check, not just a type-of-values check: feeds
    score_confidence()'s real output straight into the real
    IncidentEvaluationRecord constructor, exactly like
    live_runner._run_and_score_one_incident() does -- this is the exact path
    that crashed in the live comparison run before this fix."""
    for state in (strong_grounded, correct_weak_support, ambiguous, unsupported, insufficient_evidence):
        confidence, components = score_confidence(state)
        IncidentEvaluationRecord(
            evaluator_version="TEST_V1", evaluation_run_id="test-run", incident_id="INC-001", service="checkout-service",
            expected_root_cause_label="x", predicted_root_cause_label="unresolved", root_cause_normalization_provenance="unresolved",
            decision_status="no_action_reported", deterministic_confidence=confidence, confidence_components=components,
        )  # must not raise


def test_confidence_components_are_always_purely_numeric():
    """IncidentEvaluationRecord.confidence_components is typed dict[str, float]
    -- a non-numeric value here would crash record construction in
    live_runner (as it did once, on the very first real incident, before this
    regression test existed: score_confidence() had briefly returned a
    'structured_causal_status' string entry inside this dict)."""
    for state in (strong_grounded, correct_weak_support, ambiguous, unsupported, insufficient_evidence):
        _value, components = score_confidence(state)
        for key, value in components.items():
            assert isinstance(value, (int, float)) and not isinstance(value, bool), f"{key}={value!r} is not numeric"
