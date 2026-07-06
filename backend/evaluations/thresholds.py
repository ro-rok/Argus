"""Frozen high-confidence threshold for M7 analysis metrics (Fix 4).

Inspected `app.domain.confidence.score_confidence()` and
`app.agent.investigation.routing.route_after_confidence()` /
`app.agent.investigation.nodes.propose_action_node()` before choosing a value:

* `score_confidence()` computes a weighted `[0, 1]` score and returns it plus its
  components. It never compares that score against any threshold internally.
* `route_after_confidence()` branches on `state["verification_sufficient"]` (an
  LLM/evidence-validator judgment call) and the evidence-round cap
  (`evidence_rounds >= 3`) -- it does not read `state["confidence"]` at all.
* `propose_action_node()` includes `state['confidence']` in the action-decision
  LLM prompt as context for the model to read, but never branches on it in Python.

There is therefore no existing single production numeric threshold to adopt.
`HIGH_CONFIDENCE_THRESHOLD` below is a new, evaluation-only analysis constant,
frozen now, before any live prediction has been inspected under this contract. It
is used only to compute analysis metrics in a future evaluator version (e.g.
"confidently wrong" = wrong prediction with confidence >= this threshold). It is
NOT fed back into `score_confidence()`, `route_after_confidence()`, or any node,
and it does not change production routing or decision behavior in any way.
"""

HIGH_CONFIDENCE_THRESHOLD = 0.80

HIGH_CONFIDENCE_THRESHOLD_SOURCE = "evaluation_only_analysis_constant"

HIGH_CONFIDENCE_THRESHOLD_RATIONALE = (
    "No single explicit high-confidence threshold exists anywhere in "
    "app.domain.confidence or app.agent.investigation.routing/nodes as of the "
    "M7.1 correction pass -- route_after_confidence branches on "
    "verification_sufficient plus the evidence-round cap, not on a numeric "
    "confidence comparison, and propose_action_node only surfaces confidence to "
    "the LLM as prompt context. 0.80 is a frozen, documented, analysis-only "
    "default chosen before any live prediction was inspected under this "
    "contract -- it is not derived from, or tuned against, any benchmark output."
)

if not (0.0 <= HIGH_CONFIDENCE_THRESHOLD <= 1.0):
    raise ValueError("HIGH_CONFIDENCE_THRESHOLD must be within [0, 1]")
