"""M9.1: Phase B knowledge-corpus tests.

Proves:
  - every Phase B document parses and validates against PhaseBDocumentMetadata
  - REAL-INC-00N-derived postmortems default to retrieval_eligible=false
  - the seeding script's manifest never marks a retrieval-ineligible document
    as eligible, and the "documents to insert" set is exactly the eligible
    subset
  - the corpus manifest is idempotent/deterministic across rebuilds
  - forbidden ground-truth/evaluator/injection-spec strings are absent from
    every retrieval-eligible document's body
"""

import json

import pytest

from evaluations.phase_b.corpus import (
    PHASE_B_ROOT,
    build_corpus_manifest,
    discover_phase_b_documents,
    retrieval_eligible_documents,
    retrieval_excluded_documents,
)
from evaluations.phase_b.metadata_schema import PHASE_B_METADATA_CONTRACT_VERSION, REAL_INCIDENT_IDS

# Strings that must never appear in a retrieval-eligible Phase B document's
# body: chaos-injection mechanics the agent should not know before
# diagnosis, internal benchmark/evaluator identifiers, and M7 golden-dataset
# labels. Case-sensitive on purpose for the acronym-shaped entries.
FORBIDDEN_STRINGS_IN_ELIGIBLE_DOCS = [
    "SIGKILL",
    "sigkill",
    "chaos-001",
    "chaos_execution_id",
    "REAL-INC-001",
    "REAL-INC-002",
    "REAL-INC-003",
    "expected_root_cause_label",
    "root_cause_category",
    "ARGUS_STRUCTURED_CAUSAL_V2",
    "ARGUS_STRUCTURED_CAUSAL_V3",
    "ARGUS_CHAOS_EVALUATION_V1",
    "ARGUS_REAL_INCIDENT_RUN_V1",
    "payflow_partial_gateway_outage",
    "promo_code_null_pointer",
    "affected_component_match",
    # M9.6 additions: chaos-002/003 scenario IDs, their two new real
    # incidents, and the specific injection mechanics/thresholds an agent
    # should not know before diagnosis.
    "chaos-002",
    "chaos-003",
    "REAL-INC-004",
    "REAL-INC-005",
    "netem",
    "stress-ng",
    "tc qdisc",
    "9000ms",
    "injected_latency_ms",
    "pressure_target_percent",
    "safety_cap_percent",
    "supplemental_load_profile",
]


@pytest.fixture(scope="module")
def phase_b_documents():
    return discover_phase_b_documents()


def test_phase_b_root_exists():
    assert PHASE_B_ROOT.is_dir()


def test_every_document_parses_and_validates(phase_b_documents):
    assert len(phase_b_documents) >= 13
    for doc in phase_b_documents:
        assert doc.metadata.contract_version == PHASE_B_METADATA_CONTRACT_VERSION
        assert doc.body.strip(), f"{doc.metadata.doc_id} has an empty body"
        assert doc.body_sha256


def test_doc_ids_are_unique(phase_b_documents):
    doc_ids = [doc.metadata.doc_id for doc in phase_b_documents]
    assert len(doc_ids) == len(set(doc_ids))


def test_real_incident_postmortems_default_retrieval_ineligible(phase_b_documents):
    postmortems = [doc for doc in phase_b_documents if doc.metadata.derived_from_incident_id in REAL_INCIDENT_IDS]
    assert len(postmortems) == 3, "expected exactly one postmortem per real incident"
    for doc in postmortems:
        assert doc.metadata.knowledge_time_scope == "post_incident"
        assert doc.metadata.retrieval_eligible is False
        assert doc.metadata.retrieval_exclusion_reason, f"{doc.metadata.doc_id} must document its exclusion reason"


def test_showcase_only_material_never_eligible(phase_b_documents):
    for doc in phase_b_documents:
        if doc.metadata.knowledge_category == "showcase_only_explanatory":
            assert doc.metadata.retrieval_eligible is False


def test_eligible_and_excluded_partition_the_corpus(phase_b_documents):
    eligible = retrieval_eligible_documents(phase_b_documents)
    excluded = retrieval_excluded_documents(phase_b_documents)
    assert len(eligible) + len(excluded) == len(phase_b_documents)
    assert set(d.metadata.doc_id for d in eligible).isdisjoint(d.metadata.doc_id for d in excluded)
    # The three real-incident postmortems must be exactly the excluded set
    # for this corpus (no other document currently declares
    # retrieval_eligible=false).
    assert {d.metadata.doc_id for d in excluded} == {
        "phase-b-real-inc-001-postmortem",
        "phase-b-real-inc-002-postmortem",
        "phase-b-real-inc-003-postmortem",
    }


def test_seeding_never_marks_ineligible_docs_as_insertable(phase_b_documents):
    """Mirrors the exact filtering seed_phase_b_knowledge.py's seed_atlas()
    applies (retrieval_eligible_documents()) -- this is the structural proof
    that an ineligible document can never reach the 'documents to insert'
    set, independent of whether Atlas is actually configured in this run."""
    manifest = build_corpus_manifest(phase_b_documents)
    insertable_doc_ids = {e["doc_id"] for e in manifest["documents"] if e["retrieval_eligible"]}
    ineligible_doc_ids = {e["doc_id"] for e in manifest["documents"] if not e["retrieval_eligible"]}
    assert insertable_doc_ids.isdisjoint(ineligible_doc_ids)
    for incident_doc_id in (
        "phase-b-real-inc-001-postmortem",
        "phase-b-real-inc-002-postmortem",
        "phase-b-real-inc-003-postmortem",
    ):
        assert incident_doc_id not in insertable_doc_ids
        assert incident_doc_id in ineligible_doc_ids


def test_corpus_manifest_is_deterministic_across_rebuilds(phase_b_documents):
    manifest_a = build_corpus_manifest(discover_phase_b_documents())
    manifest_b = build_corpus_manifest(discover_phase_b_documents())
    assert manifest_a["corpus_content_hash"] == manifest_b["corpus_content_hash"]
    assert json.dumps(manifest_a, sort_keys=True) == json.dumps(manifest_b, sort_keys=True)


def test_persisted_manifest_matches_freshly_built_manifest(phase_b_documents):
    persisted_path = PHASE_B_ROOT / "manifest" / "phase_b_corpus_manifest.json"
    assert persisted_path.is_file(), "run backend/scripts/seed_phase_b_knowledge.py to generate the manifest"
    persisted = json.loads(persisted_path.read_text(encoding="utf-8"))
    fresh = build_corpus_manifest(phase_b_documents)
    assert persisted["corpus_content_hash"] == fresh["corpus_content_hash"]


@pytest.mark.parametrize("forbidden", FORBIDDEN_STRINGS_IN_ELIGIBLE_DOCS)
def test_forbidden_strings_absent_from_eligible_documents(phase_b_documents, forbidden):
    eligible = retrieval_eligible_documents(phase_b_documents)
    offenders = [doc.metadata.doc_id for doc in eligible if forbidden in doc.body]
    assert not offenders, f"forbidden string {forbidden!r} found in retrieval-eligible doc(s): {offenders}"


def test_postmortems_may_reference_incident_specifics_since_excluded(phase_b_documents):
    """Sanity check that the exclusion filter, not accidental omission, is
    why the forbidden strings never reach the retrieval corpus -- the
    postmortems themselves are allowed and expected to name their incident."""
    postmortems = [doc for doc in phase_b_documents if doc.metadata.derived_from_incident_id in REAL_INCIDENT_IDS]
    for doc in postmortems:
        assert doc.metadata.derived_from_incident_id in doc.body


# ---------------------------------------------------------------------------
# M9.6: five new documents for the latency/resource-pressure fault classes,
# authored and frozen before REAL-INC-004/005 run (Phase L) -- plus proof
# REAL_INCIDENT_IDS' extension to cover them actually gates future postmortems.
# ---------------------------------------------------------------------------

M9_6_NEW_DOC_IDS = {
    "phase-b-payment-latency-troubleshooting",
    "phase-b-dependency-timeout-and-client-deadline-guide",
    "phase-b-product-catalog-resource-saturation-runbook",
    "phase-b-service-slo-and-latency-budget-guide",
    "phase-b-structured-log-vocabulary-guide",
}


def test_m9_6_new_documents_are_present_and_retrieval_eligible(phase_b_documents):
    by_id = {doc.metadata.doc_id: doc for doc in phase_b_documents}
    for doc_id in M9_6_NEW_DOC_IDS:
        assert doc_id in by_id, f"expected M9.6 document {doc_id!r} to exist"
        assert by_id[doc_id].metadata.retrieval_eligible is True
        assert by_id[doc_id].metadata.knowledge_time_scope == "timeless"


def test_real_incident_ids_now_covers_real_inc_004_and_005():
    """M9.6 extended the closed contamination-boundary vocabulary -- a future
    REAL-INC-004/005 postmortem is now structurally forced to be
    retrieval_eligible=false by PhaseBDocumentMetadata's own validator,
    exactly like REAL-INC-001/002/003 already are."""
    assert "REAL-INC-004" in REAL_INCIDENT_IDS
    assert "REAL-INC-005" in REAL_INCIDENT_IDS


def test_a_hypothetical_real_inc_004_postmortem_cannot_be_marked_eligible():
    """Structural contamination-boundary proof, mirroring M9.1's own
    enforcement for REAL-INC-001/002/003: constructing a post_incident
    document derived_from_incident_id='REAL-INC-004' with
    retrieval_eligible=True must be rejected by the schema itself."""
    from pydantic import ValidationError

    from evaluations.phase_b.metadata_schema import PhaseBDocumentMetadata

    with pytest.raises(ValidationError):
        PhaseBDocumentMetadata(
            doc_id="phase-b-real-inc-004-postmortem",
            document_type="postmortem",
            service_scope="payment-service",
            knowledge_category="trusted_postmortem",
            trust_status="trusted",
            version="v1",
            created_at="2026-07-09",
            source_provenance="test",
            knowledge_time_scope="post_incident",
            retrieval_eligible=True,
            derived_from_incident_id="REAL-INC-004",
        )
