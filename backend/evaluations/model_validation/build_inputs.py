"""M9.3: builds the 8 frozen MODEL_VALIDATION_INPUT_V1 records (REAL-INC-001,
REAL-INC-002, REAL-INC-003, plus 5 representative frozen M7 golden
incidents) BEFORE any live model call.

Never performs new retrieval, log search, metric queries, or Mongo lookups:
Suite A evidence/context is read directly from the already-persisted real-
incident run artifacts (identical source to the M9.2 replay exporter);
Suite B retrieved-context text is looked up from the static M6 corpus file
by the doc_id/section the frozen M7 baseline run already recorded as
retrieved for that incident -- never re-embedded or re-ranked.

REAL-INC-001's historical evidence limitations (no per-tool-call trace) are
carried through honestly, never enriched to match REAL-INC-002/003's richer
artifacts.

Selected golden incidents (fixed, not chosen after seeing results):
  INC-001 (checkout deploy_regression), INC-002 (payment dependency_outage),
  INC-003 (cart resource_exhaustion), INC-012 (checkout dependency_outage --
  directly analogous to REAL-INC-001/002/003's payment-dependency pattern),
  INC-021 (support-assistant ai_hallucination -- category diversity).
"""

from __future__ import annotations

import json
from pathlib import Path

from evaluations.model_validation.input_schema import (
    InputEvidenceItem,
    InputRetrievedContextItem,
    ModelValidationInput,
    finalize_input,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
FREEZE_MANIFEST_PATH = REPO_ROOT / "backend" / "evaluations" / "manifests" / "showcase_source_freeze_v1.json"
GOLDEN_INCIDENTS_PATH = REPO_ROOT / "data" / "synthetic" / "incidents.json"
GOLDEN_RUNBOOKS_PATH = REPO_ROOT / "data" / "synthetic" / "runbooks.json"
BASELINE_RECORDS_PATH = REPO_ROOT / "backend" / "evaluations" / "runs" / "argus-e2e-baseline-v1-live-run-1" / "records.json"

SELECTED_GOLDEN_INCIDENT_IDS = ["INC-001", "INC-002", "INC-003", "INC-012", "INC-021"]
MAX_CASES_PER_MODEL = 8


def _load_freeze() -> dict:
    return json.loads(FREEZE_MANIFEST_PATH.read_text(encoding="utf-8"))["sources"]


def _load_json(rel_path: str) -> dict:
    return json.loads((REPO_ROOT / rel_path).read_text(encoding="utf-8"))


def _stable_chunk_text_lookup() -> dict[str, dict]:
    """Rebuilds the doc_id -> {section, text} map from the static M6 corpus
    file using the exact same chunking/id scheme as
    app.agent.investigation.retrieval, without importing app.* (this module
    stays zero-dependency on production code, matching the evaluations/
    convention) and without any embedding/retrieval call."""
    import hashlib
    import re

    def chunk_by_section(doc: dict) -> list[dict]:
        parts = re.split(r"(?m)^## ", doc["content"])
        chunks = []
        for part in parts:
            if not part.strip():
                continue
            section_name, _, body = part.partition("\n")
            chunks.append(
                {
                    "doc_id": doc["doc_id"],
                    "service": doc["service"],
                    "section": f"{doc['service']}: {section_name.strip()}",
                    "text": f"{section_name.strip()}\n{body.strip()}",
                }
            )
        return chunks

    def stable_chunk_id(doc_id: str, section: str) -> str:
        digest = hashlib.sha256(f"{doc_id}::{section}".encode("utf-8")).hexdigest()[:16]
        return f"chunk-{digest}"

    runbooks = json.loads(GOLDEN_RUNBOOKS_PATH.read_text(encoding="utf-8"))
    lookup = {}
    for runbook in runbooks:
        for chunk in chunk_by_section(runbook):
            chunk_id = stable_chunk_id(chunk["doc_id"], chunk["section"])
            lookup[chunk_id] = chunk
    return lookup


# ---------------------------------------------------------------------------
# Suite A: REAL-INC-001/002/003
# ---------------------------------------------------------------------------


def _build_real_inc_001_input() -> ModelValidationInput:
    freeze = _load_freeze()
    run = _load_json(freeze["REAL-INC-001.run"]["path"])
    findings = _load_json(freeze["REAL-INC-001.forensic_findings"]["path"])

    evidence_items = [
        InputEvidenceItem(
            evidence_id="incident:REAL-INC-001:tool:search_logs:obs-0",
            tool="search_logs",
            tool_args_scrubbed={"service": "checkout-service", "query": "connection pool exhausted OR payment dependency timeout"},
            result_summary="match_count=0, raw_line_count_scanned=168 (source: M8.7 forensic reconstruction, not persisted in run.json)",
        ),
        InputEvidenceItem(
            evidence_id="incident:REAL-INC-001:tool:query_metrics:obs-1",
            tool="query_metrics",
            tool_args_scrubbed=None,
            result_summary="High error rate observed on checkout-service (exact numeric value not persisted for this run).",
        ),
        InputEvidenceItem(
            evidence_id="incident:REAL-INC-001:tool:list_recent_deploys:obs-2",
            tool="list_recent_deploys",
            tool_args_scrubbed=None,
            result_summary="Recent deploy of checkout-service with changes to promo-code lookup.",
        ),
        InputEvidenceItem(
            evidence_id="incident:REAL-INC-001:tool:search_logs:obs-4",
            tool="search_logs",
            tool_args_scrubbed={"service": "checkout-service", "query": "5xx error"},
            result_summary="match_count=0, raw_line_count_scanned=170 (source: M8.7 forensic reconstruction, not persisted in run.json)",
        ),
        InputEvidenceItem(
            evidence_id="incident:REAL-INC-001:tool:list_recent_deploys:obs-5",
            tool="list_recent_deploys",
            tool_args_scrubbed=None,
            result_summary="Recent deploy of payment-service with a bump of the PayFlow SDK.",
        ),
    ]
    allowed_ids = [item.evidence_id for item in evidence_items]
    model_input = ModelValidationInput(
        case_id="case-real-inc-001",
        source_incident_id="REAL-INC-001",
        suite="suite_a_real_incident",
        source_artifact_hashes={
            "run": freeze["REAL-INC-001.run"]["sha256"],
            "forensic_findings": freeze["REAL-INC-001.forensic_findings"]["sha256"],
        },
        service=run["alert_payload_sent"]["service"],
        alert_text=run["alert_payload_sent"]["alert_text"],
        symptoms=run["alert_payload_sent"]["symptoms"],
        evidence_items=evidence_items,
        retrieved_context_items=[],
        allowed_evidence_ids=allowed_ids,
        historical_evidence_limitations=[
            "No retrieved_context_trace persisted for this run artifact; retrieved-chunk content is not reconstructable "
            "without a live database read, so no retrieved context is included here (Suite A/B parity note: this makes "
            "REAL-INC-001's input strictly less rich than REAL-INC-002/003, by design -- not enriched to match them).",
            "Two of five evidence items' exact tool_args/result values are only known via the M8.7 forensic report "
            f"({findings['forensic_run_id']}), not the run artifact itself.",
            "A sixth tool call (evidence_summary reports 6 total) has no reconstructable evidence_id or content.",
        ],
        scrub_status="scrubbed",
    )
    return finalize_input(model_input)


def _build_real_inc_002_input() -> ModelValidationInput:
    freeze = _load_freeze()
    run = _load_json(freeze["REAL-INC-002.run"]["path"])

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
        case_id="case-real-inc-002",
        source_incident_id="REAL-INC-002",
        suite="suite_a_real_incident",
        source_artifact_hashes={"run": freeze["REAL-INC-002.run"]["sha256"]},
        service=run["alert_payload_sent"]["service"],
        alert_text=run["alert_payload_sent"]["alert_text"],
        symptoms=run["alert_payload_sent"]["symptoms"],
        evidence_items=evidence_items,
        retrieved_context_items=context_items,
        allowed_evidence_ids=allowed_ids,
        historical_evidence_limitations=[
            "Raw LLM prompt text from the original investigation is never persisted (only sha256 hash + byte length) -- "
            "not included here since it is not available, and not relevant to this independent re-diagnosis.",
        ],
        scrub_status="scrubbed",
    )
    return finalize_input(model_input)


def _build_real_inc_003_input() -> ModelValidationInput:
    freeze = _load_freeze()
    run = _load_json(freeze["REAL-INC-003.run"]["path"])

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
        case_id="case-real-inc-003",
        source_incident_id="REAL-INC-003",
        suite="suite_a_real_incident",
        source_artifact_hashes={"run": freeze["REAL-INC-003.run"]["sha256"]},
        service=run["alert_payload_sent"]["service"],
        alert_text=run["alert_payload_sent"]["alert_text"],
        symptoms=run["alert_payload_sent"]["symptoms"],
        evidence_items=evidence_items,
        retrieved_context_items=context_items,
        allowed_evidence_ids=allowed_ids,
        historical_evidence_limitations=[
            "One query_metrics call (obs-12) failed at the provider level (no data returned) and is included with "
            "status reflected in its result_summary rather than omitted.",
        ],
        scrub_status="scrubbed",
    )
    return finalize_input(model_input)


# ---------------------------------------------------------------------------
# Suite B: frozen M7 golden incidents (shadow validation)
# ---------------------------------------------------------------------------


def _build_golden_input(incident_id: str, chunk_lookup: dict[str, dict]) -> ModelValidationInput:
    freeze = _load_freeze()
    golden_incidents = json.loads(GOLDEN_INCIDENTS_PATH.read_text(encoding="utf-8"))
    baseline_records = json.loads(BASELINE_RECORDS_PATH.read_text(encoding="utf-8"))

    incident = next(i for i in golden_incidents if i["incident_id"] == incident_id)
    baseline_record = next(r for r in baseline_records if r["incident_id"] == incident_id)

    context_items = []
    for chunk_id, section in zip(baseline_record["retrieved_chunk_ids"], baseline_record["retrieved_sections"]):
        chunk = chunk_lookup.get(chunk_id)
        if chunk is not None:
            context_items.append(InputRetrievedContextItem(doc_id=chunk_id, section=section, text=chunk["text"], score=None))

    allowed_ids = [item.doc_id for item in context_items]
    model_input = ModelValidationInput(
        case_id=f"case-golden-{incident_id.lower()}",
        source_incident_id=incident_id,
        suite="suite_b_golden_shadow",
        source_artifact_hashes={
            "golden_incidents": freeze["data.synthetic_incidents"]["sha256"],
            "golden_runbooks": freeze["data.synthetic_runbooks"]["sha256"],
            "m7_baseline_records": freeze["M7.baseline_records"]["sha256"],
        },
        service=incident["service"],
        alert_text=incident["alert_text"],
        symptoms=incident["symptoms"],
        evidence_items=[],
        retrieved_context_items=context_items,
        allowed_evidence_ids=allowed_ids,
        historical_evidence_limitations=[
            "The frozen ARGUS_E2E_BASELINE_V1 run only persists aggregate telemetry (tools_executed, "
            "retrieved_chunk_ids/sections, evidence counts) for golden incidents, not raw tool-call evidence content -- "
            "Suite B therefore evaluates structured-output compliance and shape given the alert plus the same "
            "retrieved knowledge-base context the original baseline run received, not full evidence-grounded parity "
            "with Suite A. retrieved_context_items are looked up by the already-recorded chunk_id/section from the "
            "static M6 corpus file -- no new retrieval or embedding call was performed to build this input.",
        ],
        scrub_status="scrubbed",
    )
    return finalize_input(model_input)


def build_all_frozen_inputs() -> list[ModelValidationInput]:
    chunk_lookup = _stable_chunk_text_lookup()
    inputs = [
        _build_real_inc_001_input(),
        _build_real_inc_002_input(),
        _build_real_inc_003_input(),
    ]
    for incident_id in SELECTED_GOLDEN_INCIDENT_IDS:
        inputs.append(_build_golden_input(incident_id, chunk_lookup))
    assert len(inputs) == MAX_CASES_PER_MODEL, f"expected exactly {MAX_CASES_PER_MODEL} frozen cases, built {len(inputs)}"
    return inputs
