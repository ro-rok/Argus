"""M9.7 Phase D critical anti-circularity rule: the semantic grounding
validator (and its judge) must never receive expected causal labels, chaos
scenario ground truth, evaluator-expected values, V3 scorer expected
contracts, or frozen manifest answers -- and production grounding code must
never import evaluation ground truth. These are structural/AST-style proofs,
not behavioral tests -- mirrors the existing
test_causal_schemas.py/test_chaos_isolation.py pattern of asserting forbidden
strings/imports are absent from source."""

import ast
import inspect
from pathlib import Path

from app.agent.investigation import semantic_grounding, semantic_judge

## Identifiers that would only ever appear if this module actually consumed
## an expected/ground-truth value as code (a variable name, parameter, or
## real import) -- deliberately does NOT include prose module references
## like "evaluations.chaos.scorer_v3" that this module's own docstring
## legitimately uses to explain *why* it must not import that package (see
## test_production_grounding_modules_never_import_evaluations_or_chaos_
## packages for the actual import-safety proof).
FORBIDDEN_GROUND_TRUTH_TOKENS = (
    "expected_causal_labels",
    "expected_root_cause",
    "ChaosScenario",
    "scenario_id",
    "ground_truth",
    "GROUND_TRUTH",
    "root_cause_derivation",
    "frozen_manifest",
)

FORBIDDEN_IMPORT_PREFIXES = ("evaluations", "chaos")


def _module_source_files():
    return [Path(inspect.getfile(semantic_grounding)), Path(inspect.getfile(semantic_judge))]


def test_production_grounding_modules_contain_no_ground_truth_tokens():
    for path in _module_source_files():
        source = path.read_text(encoding="utf-8")
        for token in FORBIDDEN_GROUND_TRUTH_TOKENS:
            assert token not in source, f"{path.name} unexpectedly references {token!r}"


def test_production_grounding_modules_never_import_evaluations_or_chaos_packages():
    for path in _module_source_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert not any(name.startswith(prefix) for prefix in FORBIDDEN_IMPORT_PREFIXES), (
                    f"{path.name} imports {name!r}, which starts with a forbidden prefix"
                )


def test_validate_semantic_grounding_v3_signature_has_no_expected_value_parameter():
    """The public entry point's own signature is the strongest guarantee:
    there is no parameter through which an expected/ground-truth value
    could even be passed."""
    signature = inspect.signature(semantic_grounding.validate_semantic_grounding_v3)
    forbidden_param_substrings = ("expected", "ground_truth", "label", "scenario")
    for name in signature.parameters:
        for forbidden in forbidden_param_substrings:
            assert forbidden not in name.lower(), f"validate_semantic_grounding_v3 has a suspicious parameter {name!r}"


def test_call_semantic_judge_signature_has_no_expected_value_parameter():
    signature = inspect.signature(semantic_judge.call_semantic_judge)
    forbidden_param_substrings = ("expected", "ground_truth", "label", "scenario", "answer")
    for name in signature.parameters:
        for forbidden in forbidden_param_substrings:
            assert forbidden not in name.lower(), f"call_semantic_judge has a suspicious parameter {name!r}"


def test_evidence_payload_for_judge_output_keys_are_a_closed_bounded_set():
    """Locks the exact key vocabulary the judge can ever see per evidence
    item -- a future edit that starts threading in extra incident context
    (e.g. 'alert_text') would fail this test."""
    record = semantic_grounding.EvidenceRecord(evidence_id="t:1", kind="tool", tool_name="query_metrics", status="ok", content={"current": 1.0})
    payload = semantic_grounding.evidence_payload_for_judge(record)
    allowed = {"evidence_id", "source", "tool_name", "status", "service", "metric", "metric_semantic", "current", "unit", "match_count", "log_lines", "query", "deploys", "result", "section", "text"}
    assert set(payload.keys()) <= allowed
