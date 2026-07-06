"""Fix 4: frozen high-confidence threshold tests.

Proves the threshold is loaded from exactly one explicit source, is within
[0, 1], is pinned against silent drift, and that production confidence routing is
genuinely unaffected by confidence value (confirming the "no existing production
threshold" finding that justified creating an evaluation-only one). No live
provider or infrastructure.
"""

from evaluations import thresholds


def test_threshold_has_exactly_one_explicit_source():
    assert thresholds.HIGH_CONFIDENCE_THRESHOLD_SOURCE == "evaluation_only_analysis_constant"
    assert thresholds.HIGH_CONFIDENCE_THRESHOLD_RATIONALE


def test_threshold_within_unit_interval():
    assert 0.0 <= thresholds.HIGH_CONFIDENCE_THRESHOLD <= 1.0


def test_threshold_pinned_to_frozen_value():
    """Pinned exact value -- any change to this constant must also update this
    test deliberately (and, per the freeze rule, constitutes a new evaluator
    version once a live baseline exists)."""
    assert thresholds.HIGH_CONFIDENCE_THRESHOLD == 0.80


def test_production_confidence_routing_does_not_depend_on_confidence_value():
    """Empirically confirms the finding that justified Fix 4: route_after_confidence
    branches on verification_sufficient and the evidence-round cap, never on the
    numeric confidence score itself. If this test ever fails, a production change
    introduced a real confidence threshold and evaluations/thresholds.py's
    rationale (and possibly HIGH_CONFIDENCE_THRESHOLD itself) needs re-review."""
    import sys
    from pathlib import Path

    backend_dir = Path(__file__).resolve().parents[1]
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    from app.agent.investigation.routing import route_after_confidence

    base_state = {
        "verification_sufficient": False,
        "evidence_rounds": 1,
        "evidence_progress_possible": True,
    }
    low = route_after_confidence({**base_state, "confidence": 0.01})
    high = route_after_confidence({**base_state, "confidence": 0.99})
    assert low == high == "gather_evidence"

    sufficient_state = {**base_state, "verification_sufficient": True}
    low_sufficient = route_after_confidence({**sufficient_state, "confidence": 0.01})
    high_sufficient = route_after_confidence({**sufficient_state, "confidence": 0.99})
    assert low_sufficient == high_sufficient == "propose_action"
