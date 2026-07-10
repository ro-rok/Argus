"""M9.7 Phase J: REAL-INC-005 historical falsification test.

Reads the immutable, already-persisted REAL-INC-005 run artifact (never
reruns chaos-003, never touches the frozen file) and feeds its ORIGINAL
`structured_causal_hypothesis_v3` and ORIGINAL cited tool/retrieval evidence
through the new, real `ARGUS_CAUSAL_GROUNDING_V3` validator
(`app.agent.investigation.semantic_grounding.validate_semantic_grounding_v3`,
completely unmodified by this script -- production code, called exactly as
`hypothesis_generator_node` would call it when the feature is enabled).

The claim under test is narrow:
    ARGUS Grounding V3 no longer labels the original REAL-INC-005 cache/
    thundering-herd mechanism as semantically supported by its cited
    zero-match evidence.

NOT under test: whether ARGUS now diagnoses chaos-003 correctly (it does
not -- the underlying telemetry gap, limitation #13, is unchanged and out
of scope for this milestone).

Performs a real live OpenAI call. Writes its output artifact under
backend/evaluations/semantic_grounding/runs/ -- never overwrites the frozen
REAL-INC-005 run.json.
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
REAL_INC_005_RUN = REPO_ROOT / "backend/chaos/artifacts/real-incidents/REAL-INC-005/run-20260709T113208Z-c260e439/run.json"
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "evaluations" / "semantic_grounding" / "runs" / "real-inc-005-falsification-v1"


def main() -> int:
    before_hash = hashlib.sha256(REAL_INC_005_RUN.read_bytes()).hexdigest()
    run = json.loads(REAL_INC_005_RUN.read_text(encoding="utf-8"))

    # The persisted dict carries a legacy `affected_component` alias key
    # (structured_causal_hypothesis_v3_to_dict()'s own additive convention,
    # never a real field on the Pydantic model) that must be stripped before
    # reconstruction -- StructuredCausalHypothesisV3 forbids extra fields.
    v3_dict = {k: v for k, v in run["structured_causal_hypothesis_v3"].items() if k != "affected_component"}
    hypothesis = StructuredCausalHypothesisV3(**v3_dict)
    evidence = [
        {"tool": e["tool"], "args": e.get("tool_args", {}), "status": e["status"], "evidence_id": e["evidence_id"],
         "result": json.loads(e["result_excerpt"])}
        for e in run["evidence_trace"]
    ]
    retrieved_chunks = [
        {"doc_id": c["evidence_id"].split(":", 1)[1], "section": c.get("section"), "text": c.get("text_excerpt"), "evidence_id": c["evidence_id"]}
        for c in (run.get("retrieved_context_trace") or [])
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

    after_hash = hashlib.sha256(REAL_INC_005_RUN.read_bytes()).hexdigest()
    assert before_hash == after_hash, "REAL-INC-005 run.json was mutated -- this must never happen"

    report = {
        "contract_version": "ARGUS_M9_7_REAL_INC_005_FALSIFICATION_V1",
        "source_run": str(REAL_INC_005_RUN.relative_to(REPO_ROOT)),
        "source_run_sha256_before": before_hash,
        "source_run_sha256_after": after_hash,
        "source_run_byte_identical": before_hash == after_hash,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "claim_under_test": (
            "ARGUS Grounding V3 no longer labels the original REAL-INC-005 cache/thundering-herd mechanism as "
            "semantically supported by its cited zero-match evidence. NOT under test: whether ARGUS now correctly "
            "diagnoses chaos-003 (it does not -- limitation #13, missing CPU telemetry, is unchanged)."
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

    print(f"REAL-INC-005 run.json byte-identical before/after: {report['source_run_byte_identical']}")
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
