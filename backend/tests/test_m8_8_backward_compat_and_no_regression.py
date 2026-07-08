"""M8.8 Part C: backward compatibility of historical artifacts, plus
explicit regression locks proving M8.8 did not loosen the M8.6 evaluator,
change graph topology, change grounding semantics, change retrieval
ranking, or change search_logs matching behavior. No I/O beyond local file
reads; no live infrastructure; no mutation of any existing artifact."""

import hashlib
from pathlib import Path

import pytest

from chaos.real_incident.schemas import RealIncidentRunArtifact, load_run_artifact

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_INC_001_RUN_PATH = (
    REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / "REAL-INC-001" / "run-20260708T095425Z-21c390ec" / "run.json"
)


# ---------------------------------------------------------------------------
# Backward compatibility: historical (pre-M8.8) artifacts remain readable
# ---------------------------------------------------------------------------


def test_frozen_real_inc_001_artifact_still_loads_after_the_m8_8_schema_additions():
    artifact = load_run_artifact(REAL_INC_001_RUN_PATH)
    assert artifact.run_id == "run-20260708T095425Z-21c390ec"
    assert artifact.final_status == "completed"


def test_frozen_artifact_new_m8_8_fields_default_safely_when_absent():
    artifact = load_run_artifact(REAL_INC_001_RUN_PATH)
    assert artifact.structured_causal_hypothesis_v3 is None
    assert artifact.structured_causal_status_v3 is None
    assert artifact.causal_prompt_trace is None
    assert artifact.evidence_trace == []
    assert artifact.retrieved_context_trace == []


def test_loading_the_frozen_artifact_does_not_mutate_it_on_disk():
    before = hashlib.sha256(REAL_INC_001_RUN_PATH.read_bytes()).hexdigest()
    load_run_artifact(REAL_INC_001_RUN_PATH)
    load_run_artifact(REAL_INC_001_RUN_PATH)
    after = hashlib.sha256(REAL_INC_001_RUN_PATH.read_bytes()).hexdigest()
    assert before == after


def test_synthetic_pre_m8_8_shaped_dict_without_any_v3_or_trace_keys_still_validates():
    """A hand-built dict mimicking the exact pre-M8.8 artifact shape (no
    structured_causal_hypothesis_v3/causal_prompt_trace/evidence_trace/
    retrieved_context_trace keys at all) must still construct successfully."""
    old_shaped = {
        "run_id": "run-old",
        "incident_id": "REAL-INC-OLD",
        "scenario_id": "chaos-001",
        "scenario_contract_version": "ARGUS_CHAOS_SCENARIO_V1",
        "started_at": "2026-01-01T00:00:00+00:00",
        "provider_mode": {
            "metrics_provider": "prometheus",
            "log_provider": "structured",
            "prometheus_url": "http://localhost:9090",
            "testbed_log_source": "/x",
        },
        "final_status": "completed",
    }
    artifact = RealIncidentRunArtifact(**old_shaped)
    assert artifact.evidence_trace == []
    assert artifact.retrieved_context_trace == []
    assert artifact.causal_prompt_trace is None


def test_new_artifact_can_populate_all_m8_8_fields_together():
    from chaos.real_incident.schemas import (
        CausalPromptTraceEntryModel,
        CausalPromptTraceModel,
        EvidenceTraceEntryModel,
        RetrievedChunkTraceModel,
    )

    artifact = RealIncidentRunArtifact(
        run_id="run-new",
        incident_id="REAL-INC-NEW",
        scenario_id="chaos-001",
        scenario_contract_version="ARGUS_CHAOS_SCENARIO_V1",
        started_at="2026-01-01T00:00:00+00:00",
        provider_mode={
            "metrics_provider": "prometheus",
            "log_provider": "structured",
            "prometheus_url": "http://localhost:9090",
            "testbed_log_source": "/x",
        },
        structured_causal_hypothesis_v3={"symptom_component": {"value": "checkout-service"}},
        structured_causal_status_v3="ok",
        causal_prompt_trace=CausalPromptTraceModel(
            v2=CausalPromptTraceEntryModel(schema_version="ARGUS_STRUCTURED_CAUSAL_V2", prompt_sha256="a" * 64, prompt_length_chars=1, prompt_length_bytes=1),
            v3=CausalPromptTraceEntryModel(schema_version="ARGUS_STRUCTURED_CAUSAL_V3", prompt_sha256="b" * 64, prompt_length_chars=2, prompt_length_bytes=2),
        ),
        evidence_trace=[EvidenceTraceEntryModel(evidence_id="obs-0", tool="search_logs", result_excerpt="{}")],
        retrieved_context_trace=[RetrievedChunkTraceModel(evidence_id="retrieval:c1", section="s", text_excerpt="x")],
        final_status="completed",
    )
    assert artifact.structured_causal_status_v3 == "ok"
    assert artifact.evidence_trace[0].tool == "search_logs"


# ---------------------------------------------------------------------------
# M8.6 evaluator not loosened
# ---------------------------------------------------------------------------


def test_m8_6_chaos_001_rule_still_requires_payment_service_for_root_cause_component_correctness():
    from evaluations.chaos.rules import SCENARIO_CAUSAL_RULES

    rules = SCENARIO_CAUSAL_RULES["chaos-001"]
    assert rules.component_match("checkout-service") is False
    assert rules.component_match("payment-service") is True


def test_m8_6_chaos_001_dependency_match_still_requires_payment_service():
    from evaluations.chaos.rules import SCENARIO_CAUSAL_RULES

    rules = SCENARIO_CAUSAL_RULES["chaos-001"]
    assert rules.dependency_match("checkout-service") is False
    assert rules.dependency_match("payment-service") is True


def test_m8_6_scorer_still_scores_a_checkout_service_affected_component_as_incorrect():
    """End-to-end regression lock: replaying the exact REAL-INC-001 V2
    hypothesis shape through the unmodified M8.6 scorer must still fail
    affected_component_correct -- M8.8 must never make this pass by
    loosening the evaluator."""
    from chaos.registry import load_all_scenarios
    from chaos.real_incident.schemas import load_run_artifact
    from evaluations.chaos.loader import load_execution_record_from_path
    from evaluations.chaos.scorer import build_evaluation_record

    scenario = load_all_scenarios()["chaos-001"]
    execution_record_path = REPO_ROOT / "backend" / "chaos" / "artifacts" / "chaos-001-20260708T095509Z-2d83d865" / "execution.json"
    execution_record = load_execution_record_from_path(execution_record_path)
    real_incident_run = load_run_artifact(REAL_INC_001_RUN_PATH)

    record = build_evaluation_record(
        evaluation_run_id="m8-8-regression-check", scenario=scenario, execution_record=execution_record, real_incident_run=real_incident_run
    )
    assert record.dimension_scores.affected_component_correct is False
    assert record.causal_diagnosis_valid is False


# ---------------------------------------------------------------------------
# No graph topology change
# ---------------------------------------------------------------------------


def test_graph_still_has_exactly_fourteen_nodes_and_the_approved_edge_set():
    from app.agent.investigation.graph import APPROVED_CONDITIONAL_EDGES, APPROVED_EDGES, APPROVED_NODES, graph

    graph_view = graph.get_graph()
    nodes_seen = set(graph_view.nodes) - {"__start__", "__end__"}
    edges_seen = {(edge.source, edge.target) for edge in graph_view.edges}
    expected_edges = set(APPROVED_EDGES)
    for source, targets in APPROVED_CONDITIONAL_EDGES.items():
        expected_edges.update((source, target) for target in targets.values())

    assert nodes_seen == set(APPROVED_NODES)
    assert len(nodes_seen) == 14
    assert edges_seen == expected_edges


# ---------------------------------------------------------------------------
# No grounding-semantics change (V2 untouched)
# ---------------------------------------------------------------------------


def test_v2_grounding_contract_version_and_primary_fields_are_unchanged():
    from app.agent.investigation.causal_grounding import GROUNDING_CONTRACT_VERSION, HISTORICAL_GROUNDING_CONTRACT_VERSION, _PRIMARY_ASSERTION_FIELDS

    assert GROUNDING_CONTRACT_VERSION == "ARGUS_CAUSAL_GROUNDING_V2"
    assert HISTORICAL_GROUNDING_CONTRACT_VERSION == "ARGUS_CAUSAL_GROUNDING_V1"
    assert _PRIMARY_ASSERTION_FIELDS == (
        "affected_component",
        "failure_mechanism",
        "triggering_change_or_condition",
        "dependency_or_resource",
        "causal_consequence",
    )


def test_v2_validate_causal_grounding_behavior_is_unchanged():
    """Replays the exact historical fixture from test_causal_hypothesis_
    prompt.py::test_prompt_wording_agrees_with_validator_behavior to prove
    identical behavior after the M8.8 addition."""
    from app.agent.investigation.causal_grounding import validate_causal_grounding
    from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesis
    from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2

    context_only = StructuredCausalHypothesis(
        affected_component=CausalAssertion(value="checkout-service", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="context", rationale="x"),
        ]),
        failure_mechanism=CausalAssertion(value="x", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        ]),
        causal_consequence=CausalAssertion(value="y", evidence_references=[
            EvidenceReference(evidence_id="retrieval:chunk-1", relationship="supports", rationale="x"),
        ]),
    )
    errors = validate_causal_grounding(
        context_only, available_evidence_ids={"retrieval:chunk-1"}, incident_id="INC-001", evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    assert any("requires at least one 'supports'" in e for e in errors)


# ---------------------------------------------------------------------------
# No retrieval-ranking change / no search_logs-matching change
# ---------------------------------------------------------------------------


def test_evidence_trace_builder_never_reorders_or_rescoes_retrieved_chunks():
    """The M8.8 trace builder must be a pure passthrough+truncation over
    whatever order/scores retrieval already produced -- it must never
    re-rank (that would be a retrieval-ranking change)."""
    from chaos.real_incident.evidence_trace import build_retrieved_context_trace

    chunks = [
        {"evidence_id": "retrieval:low", "section": "s", "score": 0.1, "text": "a"},
        {"evidence_id": "retrieval:high", "section": "s", "score": 0.9, "text": "b"},
    ]
    entries = build_retrieved_context_trace(chunks)
    assert [e.evidence_id for e in entries] == ["retrieval:low", "retrieval:high"]


def test_evidence_trace_builder_never_re_matches_or_drops_search_logs_entries():
    """The M8.8 trace builder must represent every evidence entry it is
    given, exactly as `search_logs`/`query_metrics` already produced it --
    it must never re-run a query or apply its own matching logic (that
    would be a search_logs-matching-behavior change)."""
    from chaos.real_incident.evidence_trace import build_evidence_trace

    evidence = [
        {"evidence_id": "obs-0", "tool": "search_logs", "tool_args": {"query": "connection pool exhausted OR payment dependency timeout"}, "status": "ok", "result": {"log_lines": [], "match_count": 0, "provider_source": "structured"}},
    ]
    entries = build_evidence_trace(evidence)
    assert len(entries) == 1
    assert entries[0].tool_args["query"] == "connection pool exhausted OR payment dependency timeout"


@pytest.mark.parametrize(
    "module_path",
    [
        REPO_ROOT / "backend" / "app" / "providers" / "observability" / "logs" / "structured.py",
        REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "retrieval.py",
        REPO_ROOT / "backend" / "app" / "agent" / "investigation" / "graph.py",
        REPO_ROOT / "backend" / "app" / "domain" / "confidence.py",
        REPO_ROOT / "backend" / "chaos" / "real_incident" / "chaos_match.py",
        REPO_ROOT / "backend" / "evaluations" / "chaos" / "scorer.py",
        REPO_ROOT / "backend" / "evaluations" / "chaos" / "rules.py",
    ],
)
def test_untouched_module_files_exist_and_are_readable(module_path):
    """Sanity check that the module paths this milestone's report claims are
    untouched actually exist at the expected location (the real "untouched"
    guarantee is `git diff --stat` on these paths, verified at validation
    time -- this test only guards against a typo'd/missing path silently
    making that claim unfalsifiable)."""
    assert module_path.exists()
