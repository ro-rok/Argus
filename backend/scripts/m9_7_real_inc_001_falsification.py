"""M9.7 Phase J: REAL-INC-001 historical falsification test.

REAL-INC-001's own run.json predates the M8.8 evidence-trace instrumentation
(limitation #4) and has no V3 (`symptom_component`/`root_cause_component`)
hypothesis at all -- it only ever produced the V2 `structured_causal_
hypothesis` (`affected_component`). Two adaptations, both purely for this
evaluation's own construction, applied to neither the frozen run.json nor
any other historical record:

  1. Evidence/retrieved-context content is read from the already-persisted,
     already-authorized M8.7 forensic reconstruction
     (backend/evaluations/chaos/forensics/REAL-INC-001/evidence_trace.json)
     rather than run.json, which never captured it. This is a READ of an
     existing frozen artifact, not a new live database access (that access
     already happened, once, during M8.7 -- see that report's own
     provenance statement).
  2. `affected_component`'s real, original value/evidence_references are
     copied into BOTH `symptom_component` and `root_cause_component`, the
     same "plain copy" convention `causal_schemas.structured_causal_
     hypothesis_v3_to_dict()` already uses for the reverse (V3 -> legacy V2
     alias) direction -- necessary only because V3 did not exist yet when
     REAL-INC-001 ran, never a claim that the model actually distinguished
     symptom from root cause on this run.

`failure_mechanism`, `causal_consequence`, `dependency_or_resource`, and
`alternative_hypotheses` are copied verbatim, byte-for-byte, from the real
persisted `structured_causal_hypothesis`.

The claim under test: ARGUS Grounding V3 detects REAL-INC-001's known
semantic non-sequitur (failure_mechanism="Payment dependency timeout" citing
an unrelated checkout-service promo-code deploy) as something other than
semantically supported.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.investigation.causal_grounding import validate_causal_grounding_v3  # noqa: E402
from app.agent.investigation.causal_schemas import StructuredCausalHypothesisV3  # noqa: E402
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2  # noqa: E402
from app.agent.investigation.semantic_grounding import validate_semantic_grounding_v3  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_INC_001_RUN = REPO_ROOT / "backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json"
REAL_INC_001_TRACE = REPO_ROOT / "backend/evaluations/chaos/forensics/REAL-INC-001/evidence_trace.json"
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "evaluations" / "semantic_grounding" / "runs" / "real-inc-001-falsification-v1"


def _stage(trace: dict, node: str) -> dict:
    return next(s for s in trace["pipeline_stages"] if s["node"] == node)


def main() -> int:
    before_hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (REAL_INC_001_RUN, REAL_INC_001_TRACE)}

    run = json.loads(REAL_INC_001_RUN.read_text(encoding="utf-8"))
    trace = json.loads(REAL_INC_001_TRACE.read_text(encoding="utf-8"))

    v2_hypothesis = run["structured_causal_hypothesis"]
    v3_shaped = {
        "symptom_component": v2_hypothesis["affected_component"],
        "root_cause_component": v2_hypothesis["affected_component"],
        "failure_mechanism": v2_hypothesis["failure_mechanism"],
        "causal_consequence": v2_hypothesis["causal_consequence"],
        "dependency_or_resource": v2_hypothesis.get("dependency_or_resource"),
        "triggering_change_or_condition": v2_hypothesis.get("triggering_change_or_condition"),
        "alternative_hypotheses": v2_hypothesis.get("alternative_hypotheses", []),
        "unresolved_questions": v2_hypothesis.get("unresolved_questions", []),
    }
    hypothesis = StructuredCausalHypothesisV3(**v3_shaped)

    evidence = _stage(trace, "gather_evidence_node")["evidence"]
    retrieved_chunks = [
        {"doc_id": c["doc_id"], "service": c.get("service"), "section": c.get("section"), "text": c.get("text"), "evidence_id": c["evidence_id"]}
        for c in _stage(trace, "retrieve_context_node")["retrieved_chunks"]
    ]
    available_ids = {e["evidence_id"] for e in evidence} | {c["evidence_id"] for c in retrieved_chunks}
    incident_id = run["incident_id"]

    v2_errors = validate_causal_grounding_v3(
        hypothesis, available_evidence_ids=available_ids, incident_id=incident_id, evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    v3_result = validate_semantic_grounding_v3(
        hypothesis, evidence=evidence, retrieved_chunks=retrieved_chunks, incident_id=incident_id,
        available_evidence_ids=available_ids, evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2, judge_enabled=True,
    )

    mechanism = next(a for a in v3_result.assertions if a.assertion_field == "failure_mechanism")
    v2_mechanism_grounded = not any(e.startswith("failure_mechanism:") for e in v2_errors)

    after_hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (REAL_INC_001_RUN, REAL_INC_001_TRACE)}
    byte_identical = before_hashes == after_hashes
    assert byte_identical, "REAL-INC-001 protected artifacts were mutated -- this must never happen"

    report = {
        "contract_version": "ARGUS_M9_7_REAL_INC_001_FALSIFICATION_V1",
        "source_run": str(REAL_INC_001_RUN.relative_to(REPO_ROOT)),
        "source_forensic_trace": str(REAL_INC_001_TRACE.relative_to(REPO_ROOT)),
        "source_artifacts_byte_identical_before_after": byte_identical,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "v2_to_v3_adaptation_note": (
            "REAL-INC-001 predates the V3 causal contract (M8.8) -- affected_component was copied into BOTH "
            "symptom_component and root_cause_component for this evaluation only; this is not a claim the model "
            "distinguished them on this historical run."
        ),
        "claim_under_test": (
            "ARGUS Grounding V3 detects REAL-INC-001's known semantic non-sequitur (failure_mechanism='Payment "
            "dependency timeout' citing an unrelated checkout-service promo-code deploy) as something other than "
            "semantically supported."
        ),
        "failure_mechanism": {
            "asserted_value": mechanism.assertion_value,
            "cited_supports_evidence_ids": mechanism.cited_support_evidence_ids,
            "v2_grounding_result": "grounded" if v2_mechanism_grounded else "structurally_invalid",
            "v3_semantic_support_status": mechanism.semantic_support_status,
            "v3_reason_codes": mechanism.reason_codes,
            "v3_validator_provenance": mechanism.validator_provenance,
        },
        "falsification_result": "PASS" if mechanism.semantic_support_status != "supported" else "FAIL",
        "all_assertions": [a.model_dump(mode="json") for a in v3_result.assertions],
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"REAL-INC-001 protected artifacts byte-identical before/after: {byte_identical}")
    print(f"failure_mechanism asserted value: {mechanism.assertion_value!r}")
    print(f"cited supports evidence: {mechanism.cited_support_evidence_ids}")
    print(f"V2 grounding result:  {'grounded' if v2_mechanism_grounded else 'structurally_invalid'}")
    print(f"V3 semantic support status: {mechanism.semantic_support_status}")
    print(f"V3 reason codes: {mechanism.reason_codes}")
    print(f"FALSIFICATION RESULT: {report['falsification_result']}")
    print(f"\nWrote {OUTPUT_DIR / 'report.json'}")
    return 0 if report["falsification_result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
