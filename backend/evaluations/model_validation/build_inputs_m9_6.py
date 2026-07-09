"""M9.6: builds the 2 frozen MODEL_VALIDATION_INPUT_V1 records for
REAL-INC-004 (chaos-002) / REAL-INC-005 (chaos-003), BEFORE any live model
call -- same discipline as M9.3's build_inputs.py: evidence/context is read
directly from the already-persisted real-incident run artifacts, zero new
retrieval/log-search/metric/Mongo calls.

Separate module, separate output paths from M9.3's build_inputs.py/
model_validation_results.json (never touched by this milestone) -- this is
an ADDITIVE second shadow-comparison round, not a re-run of M9.3's 8 frozen
cases. See run_model_validation_m9_6.py.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evaluations.model_validation.input_schema import (
    InputEvidenceItem,
    InputRetrievedContextItem,
    ModelValidationInput,
    finalize_input,
)

REPO_ROOT = Path(__file__).resolve().parents[3]

MAX_CASES = 2


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _find_single_run_path(incident_id: str) -> Path:
    incident_dir = REPO_ROOT / "backend" / "chaos" / "artifacts" / "real-incidents" / incident_id
    run_dirs = sorted(p for p in incident_dir.iterdir() if p.is_dir())
    if len(run_dirs) != 1:
        raise FileNotFoundError(f"expected exactly one run directory under {incident_dir}, found {len(run_dirs)}")
    return run_dirs[0] / "run.json"


def _build_input_from_run(*, case_id: str, incident_id: str) -> ModelValidationInput:
    run_path = _find_single_run_path(incident_id)
    run = _load_json(run_path)

    evidence_items = [
        InputEvidenceItem(
            evidence_id=e["evidence_id"],
            tool=e["tool"],
            tool_args_scrubbed=e["tool_args"],
            result_summary=e.get("result_excerpt", ""),
        )
        for e in run["evidence_trace"]
    ]
    context_items = [
        InputRetrievedContextItem(doc_id=c["evidence_id"], section=c["section"], text=c["text_excerpt"], score=c["score"])
        for c in run["retrieved_context_trace"]
    ]
    allowed_ids = [item.evidence_id for item in evidence_items] + [item.doc_id for item in context_items]

    model_input = ModelValidationInput(
        case_id=case_id,
        source_incident_id=incident_id,
        suite="suite_a_real_incident",
        source_artifact_hashes={"run": _sha256_of(run_path)},
        service=run["alert_payload_sent"]["service"],
        alert_text=run["alert_payload_sent"]["alert_text"],
        symptoms=run["alert_payload_sent"]["symptoms"],
        evidence_items=evidence_items,
        retrieved_context_items=context_items,
        allowed_evidence_ids=allowed_ids,
        historical_evidence_limitations=[
            f"{incident_id} is a new M9.6 real incident (fault class distinct from chaos-001) -- its own "
            "forensic report (backend/evaluations/chaos/forensics/) is the authoritative production-Llama result; "
            "this shadow comparison exists only to answer the provider/model-boundary question on the SAME evidence.",
        ],
        scrub_status="scrubbed",
    )
    return finalize_input(model_input)


def build_real_inc_004_input() -> ModelValidationInput:
    return _build_input_from_run(case_id="case-real-inc-004", incident_id="REAL-INC-004")


def build_real_inc_005_input() -> ModelValidationInput:
    return _build_input_from_run(case_id="case-real-inc-005", incident_id="REAL-INC-005")


def build_all_m9_6_inputs() -> list[ModelValidationInput]:
    inputs = [build_real_inc_004_input(), build_real_inc_005_input()]
    assert len(inputs) == MAX_CASES, f"expected exactly {MAX_CASES} M9.6 frozen cases, built {len(inputs)}"
    return inputs
