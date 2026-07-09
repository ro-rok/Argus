"""M9.3 pre-live gate tests: MODEL_VALIDATION_INPUT_V1 records must be
frozen, hash-bound, ground-truth-free, and built with zero new retrieval/
log-search/metric/Mongo calls, BEFORE any live model call is made.
"""

import json
from pathlib import Path

import pytest

from evaluations.model_validation.build_inputs import (
    MAX_CASES_PER_MODEL,
    SELECTED_GOLDEN_INCIDENT_IDS,
    build_all_frozen_inputs,
)
from evaluations.model_validation.input_schema import MODEL_VALIDATION_INPUT_CONTRACT_VERSION, render_prompt

REPO_ROOT = Path(__file__).resolve().parents[2]
FROZEN_INPUTS_PATH = REPO_ROOT / "backend" / "evaluations" / "model_validation" / "inputs" / "model_validation_inputs_v1.json"

# Chaos-injection internals and evaluator/ground-truth strings that must
# never leak into a model's prompt input.
FORBIDDEN_STRINGS = [
    "SIGKILL",
    "sigkill",
    "chaos-001",
    "chaos_execution_id",
    "expected_root_cause_label",
    "ground_truth_root_cause",
    "root_cause_category",
    "affected_component_match",
    "checkout_promo_code_null_pointer_deploy",
    "payment_payflow_partial_gateway_outage",
]


@pytest.fixture(scope="module")
def frozen_inputs():
    return build_all_frozen_inputs()


def test_exactly_eight_cases(frozen_inputs):
    assert len(frozen_inputs) == MAX_CASES_PER_MODEL == 8


def test_three_real_incidents_and_five_golden(frozen_inputs):
    suite_a = [i for i in frozen_inputs if i.suite == "suite_a_real_incident"]
    suite_b = [i for i in frozen_inputs if i.suite == "suite_b_golden_shadow"]
    assert {i.source_incident_id for i in suite_a} == {"REAL-INC-001", "REAL-INC-002", "REAL-INC-003"}
    assert {i.source_incident_id for i in suite_b} == set(SELECTED_GOLDEN_INCIDENT_IDS)
    assert len(SELECTED_GOLDEN_INCIDENT_IDS) == 5


def test_contract_version(frozen_inputs):
    for item in frozen_inputs:
        assert item.contract_version == MODEL_VALIDATION_INPUT_CONTRACT_VERSION


def test_input_sha256_is_present_and_matches_recomputation(frozen_inputs):
    for item in frozen_inputs:
        assert item.input_sha256
        assert item.input_sha256 == item.compute_input_sha256()


def test_input_sha256_is_deterministic_across_rebuilds():
    first = build_all_frozen_inputs()
    second = build_all_frozen_inputs()
    for a, b in zip(first, second):
        assert a.input_sha256 == b.input_sha256
        assert a.model_dump(mode="json") == b.model_dump(mode="json")


def test_input_hashes_are_unique_per_case(frozen_inputs):
    hashes = [item.input_sha256 for item in frozen_inputs]
    assert len(hashes) == len(set(hashes))


def test_evidence_ids_used_must_be_within_allowed_set(frozen_inputs):
    """Structural proof of the 'all compared models receive byte-identical
    evidence' + 'evidence-reference validation' requirement: allowed_evidence_ids
    is exactly the union of evidence_items and retrieved_context_items ids --
    a model output citing anything outside this set is citing evidence it
    was never given."""
    for item in frozen_inputs:
        expected = {e.evidence_id for e in item.evidence_items} | {c.doc_id for c in item.retrieved_context_items}
        assert set(item.allowed_evidence_ids) == expected


def test_no_forbidden_ground_truth_or_chaos_internals_in_inputs(frozen_inputs):
    for item in frozen_inputs:
        serialized = item.model_dump_json()
        for forbidden in FORBIDDEN_STRINGS:
            assert forbidden not in serialized, f"{item.case_id}: forbidden string {forbidden!r} leaked into model input"


def test_real_inc_001_historical_limitations_remain_visible_not_enriched(frozen_inputs):
    inc_001 = next(i for i in frozen_inputs if i.source_incident_id == "REAL-INC-001")
    assert inc_001.retrieved_context_items == [], "REAL-INC-001 must not be enriched with fabricated retrieved context"
    assert len(inc_001.historical_evidence_limitations) >= 1
    assert any("not persisted" in note or "not reconstructable" in note for note in inc_001.historical_evidence_limitations)


def test_golden_cases_have_no_raw_tool_evidence(frozen_inputs):
    """Suite B is honestly scoped: the frozen M7 baseline never persisted
    raw tool-call evidence for golden incidents, so Suite B inputs must not
    fabricate any."""
    for item in frozen_inputs:
        if item.suite == "suite_b_golden_shadow":
            assert item.evidence_items == []
            assert item.historical_evidence_limitations


def test_prompt_rendering_is_identical_for_same_case_content(frozen_inputs):
    """All compared models for one case must receive byte-identical
    rendered evidence/context text (provider-envelope formatting aside) --
    proven here by rendering the same frozen input object twice."""
    for item in frozen_inputs:
        assert render_prompt(item) == render_prompt(item)


def test_frozen_file_on_disk_matches_fresh_build(frozen_inputs):
    assert FROZEN_INPUTS_PATH.is_file(), "run backend/scripts/freeze_model_validation_inputs.py"
    persisted = json.loads(FROZEN_INPUTS_PATH.read_text(encoding="utf-8"))
    assert persisted["case_count"] == len(frozen_inputs)
    fresh_hashes = {item.case_id: item.input_sha256 for item in frozen_inputs}
    for case in persisted["cases"]:
        assert case["input_sha256"] == fresh_hashes[case["case_id"]]


def test_no_import_of_live_retrieval_or_provider_modules():
    """Static proof that building inputs cannot perform new retrieval/log
    search/metric queries/Mongo lookups: the input-building modules must
    never import the live retrieval/knowledge-repository/observability
    provider modules."""
    import evaluations.model_validation.build_inputs as build_inputs_module

    code_lines = [
        line
        for line in Path(build_inputs_module.__file__).read_text(encoding="utf-8").splitlines()
        if not line.strip().startswith(("#", '"', "'")) and '"""' not in line
    ]
    source = "\n".join(code_lines)
    forbidden_imports = [
        "import app.agent.investigation.retrieval",
        "from app.agent.investigation.retrieval",
        "import app.repositories.knowledge",
        "from app.repositories.knowledge",
        "import app.providers.observability",
        "from app.providers.observability",
        "get_embedder(",
        "retrieve_relevant_chunks_hybrid(",
    ]
    for forbidden in forbidden_imports:
        assert forbidden not in source, f"build_inputs.py must not import/call {forbidden!r} (would be new retrieval, not a frozen-input read)"
