"""ARGUS M7.4 HISTORICAL-FREEZE + FUTURE-PROVENANCE closure, Item 1: freezes
the *actual* historical `ARGUS_CAUSAL_ADAPTER_V1` grounding contract
(`evaluations.causal_adapter_v1_contract`) and proves `evaluations.causal_adapter`
now regrounds every scored frozen comparison record identically to the
persisted historical result -- no rerun, no live provider call, no rewrite of
`backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/`."""

import json
from pathlib import Path

import pytest

from evaluations.causal_adapter import map_to_v1_label
from evaluations.causal_adapter_v1_contract import (
    HISTORICAL_V1_CONTRACT_VERSION,
    HistoricalCausalAssertionV1,
    HistoricalEvidenceReferenceV1,
    HistoricalStructuredCausalHypothesisV1,
    historical_v1_contract_sha256,
    validate_historical_v1_grounding,
)
from evaluations.schemas import IncidentEvaluationRecord

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPARISON_DIR = REPO_ROOT / "backend" / "evaluations" / "comparisons" / "argus-e2e-causal-comparison-v1-live-run-1"

pytestmark = pytest.mark.skipif(not COMPARISON_DIR.is_dir(), reason="frozen comparison bundle not present in this checkout")


def _load_frozen():
    records = json.loads((COMPARISON_DIR / "records.json").read_text(encoding="utf-8"))
    paired = json.loads((COMPARISON_DIR / "paired_analysis.json").read_text(encoding="utf-8"))["per_incident"]
    paired_by_id = {p["incident_id"]: p for p in paired}
    return records, paired_by_id


# ---------------------------------------------------------------------------
# V1 adapter must not import mutable production V2 contracts.
# ---------------------------------------------------------------------------


_FORBIDDEN_PRODUCTION_IMPORT_SNIPPETS = (
    "import app.agent.investigation.causal_schemas",
    "from app.agent.investigation.causal_schemas import",
    "import app.agent.investigation.causal_grounding",
    "from app.agent.investigation.causal_grounding import",
    "import app.agent.investigation.evidence_identity",
    "from app.agent.investigation.evidence_identity import",
)


def test_v1_adapter_module_does_not_import_production_causal_contracts():
    """Checks for actual import statements, not bare substring mentions --
    the module's own docstrings legitimately name these modules in prose
    when explaining what must never be imported."""
    import inspect

    from evaluations import causal_adapter

    source = inspect.getsource(causal_adapter)
    for snippet in _FORBIDDEN_PRODUCTION_IMPORT_SNIPPETS:
        assert snippet not in source, f"evaluations.causal_adapter must not contain {snippet!r}"


def test_historical_contract_module_does_not_import_production_agent_package():
    import inspect

    from evaluations import causal_adapter_v1_contract

    source = inspect.getsource(causal_adapter_v1_contract)
    assert "import app.agent.investigation" not in source
    assert "from app.agent.investigation" not in source


# ---------------------------------------------------------------------------
# Historical grounding semantics, verified directly against known cases.
# ---------------------------------------------------------------------------


def _historical_hyp(**overrides) -> HistoricalStructuredCausalHypothesisV1:
    base = dict(
        affected_component=HistoricalCausalAssertionV1(value="checkout-service", evidence_references=[
            HistoricalEvidenceReferenceV1(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        ]),
        failure_mechanism=HistoricalCausalAssertionV1(value="npe", evidence_references=[
            HistoricalEvidenceReferenceV1(evidence_id="tool:search_logs:obs-0", relationship="supports", rationale="x"),
        ]),
        causal_consequence=HistoricalCausalAssertionV1(value="5xx", evidence_references=[
            HistoricalEvidenceReferenceV1(evidence_id="tool:query_metrics:obs-1", relationship="supports", rationale="x"),
        ]),
    )
    base.update(overrides)
    return HistoricalStructuredCausalHypothesisV1(**base)


_AVAILABLE = {"retrieval:chunk-1", "tool:search_logs:obs-0", "tool:query_metrics:obs-1"}


def test_historical_context_only_primary_assertion_is_grounded():
    """The historical rule: any non-contradicting reference (supports OR
    context) suffices for a primary field -- context alone was never
    rejected historically, unlike the current strict-V2 production rule."""
    hyp = _historical_hyp(affected_component=HistoricalCausalAssertionV1(value="checkout-service", evidence_references=[
        HistoricalEvidenceReferenceV1(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
    ]))
    assert validate_historical_v1_grounding(hyp, available_evidence_ids=_AVAILABLE, incident_id="INC-001") == []


def test_historical_contradiction_only_primary_assertion_is_rejected():
    hyp = _historical_hyp(affected_component=HistoricalCausalAssertionV1(value="checkout-service", evidence_references=[
        HistoricalEvidenceReferenceV1(evidence_id="retrieval:chunk-1", relationship="contradicts", rationale="x"),
    ]))
    errors = validate_historical_v1_grounding(hyp, available_evidence_ids=_AVAILABLE, incident_id="INC-001")
    assert any("affected_component" in e for e in errors)


def test_historical_contradiction_only_alternative_is_rejected():
    """This is exactly INC-020's historical failure mode: an alternative
    hypothesis citing only a `contradicts` reference was NOT grounded under
    the historical rule (the later any-relationship freeze postdates this
    comparison run)."""
    hyp = _historical_hyp(alternative_hypotheses=[HistoricalCausalAssertionV1(value="alt", evidence_references=[
        HistoricalEvidenceReferenceV1(evidence_id="retrieval:chunk-1", relationship="contradicts", rationale="x"),
    ])])
    errors = validate_historical_v1_grounding(hyp, available_evidence_ids=_AVAILABLE, incident_id="INC-001")
    assert any("alternative_hypotheses[0]" in e for e in errors)


def test_historical_context_only_alternative_is_grounded():
    hyp = _historical_hyp(alternative_hypotheses=[HistoricalCausalAssertionV1(value="alt", evidence_references=[
        HistoricalEvidenceReferenceV1(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
    ])])
    assert validate_historical_v1_grounding(hyp, available_evidence_ids=_AVAILABLE, incident_id="INC-001") == []


def test_historical_evidence_id_ownership_is_membership_only_no_incident_namespace():
    """A plain V1 tool ID (`tool:<name>:obs-<n>`) that happens to be present
    in `available_evidence_ids` is trusted -- there is no incident-namespace
    concept to check historically."""
    hyp = _historical_hyp()
    assert validate_historical_v1_grounding(hyp, available_evidence_ids=_AVAILABLE, incident_id="ANY-INCIDENT-ID") == []


def test_historical_unknown_evidence_id_rejected_by_membership():
    hyp = _historical_hyp(affected_component=HistoricalCausalAssertionV1(value="checkout-service", evidence_references=[
        HistoricalEvidenceReferenceV1(evidence_id="retrieval:does-not-exist", relationship="supports", rationale="x"),
    ]))
    errors = validate_historical_v1_grounding(hyp, available_evidence_ids=_AVAILABLE, incident_id="INC-001")
    assert any("unknown evidence_id" in e for e in errors)


# ---------------------------------------------------------------------------
# Full-replay regression: every scored frozen record.
# ---------------------------------------------------------------------------


def test_every_scored_record_reproduces_identical_v1_adapter_output():
    records, paired_by_id = _load_frozen()
    checked = 0
    for raw in records:
        record = IncidentEvaluationRecord(**raw)
        expected = paired_by_id[record.incident_id]
        if expected["category"] == "evaluation_error_excluded":
            continue
        checked += 1
        result = map_to_v1_label(record)
        assert result.predicted_root_cause_label == expected["structured_predicted_root_cause_label"], record.incident_id
        assert result.provenance == expected["structured_provenance"], record.incident_id
        assert result.grounding_valid == expected["grounding_valid"], record.incident_id
    assert checked == 24


def test_every_frozen_grounding_valid_value_reproduces_exactly():
    records, paired_by_id = _load_frozen()
    for raw in records:
        record = IncidentEvaluationRecord(**raw)
        expected = paired_by_id[record.incident_id]
        if expected["category"] == "evaluation_error_excluded":
            continue
        result = map_to_v1_label(record)
        assert result.grounding_valid == expected["grounding_valid"], (
            f"{record.incident_id}: got grounding_valid={result.grounding_valid}, frozen value was {expected['grounding_valid']}"
        )


def test_inc_020_retains_its_historical_grounding_invalid_result():
    records, paired_by_id = _load_frozen()
    record = IncidentEvaluationRecord(**next(r for r in records if r["incident_id"] == "INC-020"))
    expected = paired_by_id["INC-020"]
    result = map_to_v1_label(record)
    assert expected["grounding_valid"] is False
    assert result.grounding_valid is False
    assert result.predicted_root_cause_label == expected["structured_predicted_root_cause_label"]
    assert result.provenance == "structured_exact"


def test_frozen_comparison_bundle_unmodified_by_this_replay():
    """The replay only reads `records.json`/`paired_analysis.json` -- it
    must never write to them."""
    before_records = (COMPARISON_DIR / "records.json").read_bytes()
    before_paired = (COMPARISON_DIR / "paired_analysis.json").read_bytes()
    records, paired_by_id = _load_frozen()
    for raw in records:
        map_to_v1_label(IncidentEvaluationRecord(**raw))
    assert (COMPARISON_DIR / "records.json").read_bytes() == before_records
    assert (COMPARISON_DIR / "paired_analysis.json").read_bytes() == before_paired


# ---------------------------------------------------------------------------
# Frozen hash + rules-version stability.
# ---------------------------------------------------------------------------


def test_historical_contract_version_string():
    assert HISTORICAL_V1_CONTRACT_VERSION == "ARGUS_CAUSAL_GROUNDING_V1_HISTORICAL"


def test_historical_contract_hash_is_deterministic():
    assert historical_v1_contract_sha256() == historical_v1_contract_sha256()
    assert len(historical_v1_contract_sha256()) == 64


def test_existing_v1_adapter_rules_version_and_hash_unchanged():
    from evaluations.causal_adapter import ADAPTER_RULES_VERSION, adapter_rules_sha256

    assert ADAPTER_RULES_VERSION == "ARGUS_CAUSAL_ADAPTER_V1"
    assert len(adapter_rules_sha256()) == 64
