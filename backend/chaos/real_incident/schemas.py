"""M8.5 Phase 6: typed, persisted run artifact for one real-incident
acceptance run (`ARGUS_REAL_INCIDENT_RUN_V1`), mirroring
`chaos/controller/execution_record.py`'s shape/persistence pattern.

This artifact is evaluator/controller-owned -- it may record `scenario_id`
and the chaos ground-truth comparison (`chaos_match_summary`), exactly like
`ExecutionRecord` is allowed to carry `ground_truth_causal_dimensions` (see
that module's docstring). The agent-visible alert payload it also records
(`alert_payload_sent`) must independently pass
`alert_builder.assert_alert_payload_is_clean()` before this artifact is ever
constructed -- this schema does not re-derive that guarantee, it only
stores the payload that already passed it.

No secrets: `log_excerpts` reuses the same bounded/truncated shape as
`chaos.controller.execution_record.LogExcerpt`; every other field is either
a fixed literal, a small typed summary, or already-public incident data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ARGUS_REAL_INCIDENT_RUN_V1 = "ARGUS_REAL_INCIDENT_RUN_V1"

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts" / "real-incidents"

MAX_LOG_LINES_PER_EXCERPT = 20
MAX_LOG_LINE_LENGTH = 500

SafeErrorClassification = Literal[
    "testbed_start_failed",
    "testbed_preflight_failed",
    "api_process_failed_to_start",
    "worker_process_failed_to_start",
    "chaos_execution_failed",
    # M8.5.1: a precise, narrower sibling of chaos_execution_failed -- the
    # fault genuinely injected, the real ARGUS investigation ran, and
    # restoration genuinely succeeded; the only problem was the chaos
    # controller's own post-restore sustained-recovery polling window
    # expiring before the recovery signal caught up, independently
    # confirmed benign by a passing post-run testbed preflight. See
    # chaos_execution_classification.py.
    "chaos_recovery_poll_timeout",
    "argus_alert_ingest_failed",
    "argus_incident_never_reached_terminal_state",
    "argus_investigation_failed",
    "approval_call_failed",
    "restoration_failed",
    "post_run_preflight_failed",
    "provider_evidence_missing_or_mock",
    "evidence_id_validation_failed",
    "grounding_invalid",
    "chaos_match_failed",
    "unknown_error",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProcessSeparation(StrictModel):
    api_pid: int
    worker_pid: int

    @model_validator(mode="after")
    def _distinct_pids(self) -> "ProcessSeparation":
        if self.api_pid == self.worker_pid:
            raise ValueError(f"api_pid and worker_pid must be genuinely separate OS processes (both were {self.api_pid})")
        return self


class ProviderMode(StrictModel):
    metrics_provider: str
    log_provider: str
    prometheus_url: str
    testbed_log_source: str


class ProviderSourceSummaryModel(StrictModel):
    query_metrics_provider_sources: list[str | None] = Field(default_factory=list)
    search_logs_provider_sources: list[str | None] = Field(default_factory=list)
    contains_mock_evidence: bool
    has_prometheus_metric_evidence: bool
    has_structured_log_evidence: bool
    query_provenance_present_for_real_evidence: bool
    all_real_no_mock: bool


class InvalidEvidenceIdModel(StrictModel):
    evidence_id: str
    status: str


class EvidenceIdValidationSummaryModel(StrictModel):
    total_evidence_ids: int
    valid_count: int
    invalid_count: int
    invalid_examples: list[InvalidEvidenceIdModel] = Field(default_factory=list)
    all_valid: bool


class GroundingResultModel(StrictModel):
    structured_causal_status: str
    grounding_contract_version: str | None = None
    grounding_errors: list[str] = Field(default_factory=list)
    ran_under_current_grounding_contract: bool
    grounding_valid: bool


class ChaosMatchSummaryModel(StrictModel):
    affected_component_match: bool
    failure_mechanism_match: bool
    dependency_match: bool
    causal_consequence_match: bool
    grounding_valid: bool
    overall_real_incident_pass: bool


class ApprovalResult(StrictModel):
    requested: bool
    decision: str | None = None
    reason: str | None = None
    response_status_code: int | None = None


class RestorationResult(StrictModel):
    fault_restoration_attempted: bool
    fault_restoration_succeeded: bool
    preflight_before_pass: bool
    preflight_after_pass: bool


class EvidenceSummary(StrictModel):
    total_evidence_entries: int
    tool_call_counts: dict[str, int] = Field(default_factory=dict)
    failed_tool_calls: int


class LogExcerpt(StrictModel):
    source: str
    lines: list[str] = Field(default_factory=list)

    @staticmethod
    def bounded(source: str, lines: list[str]) -> "LogExcerpt":
        truncated = [line[:MAX_LOG_LINE_LENGTH] for line in lines[:MAX_LOG_LINES_PER_EXCERPT]]
        return LogExcerpt(source=source, lines=truncated)


# ---------------------------------------------------------------------------
# M8.8 Part B: real-run traceability -- bounded, scrubbed excerpts of the
# evidence/retrieved-context/causal-prompt data a completed incident actually
# used, so a future forensic pass (like M8.7's, `backend/evaluations/chaos/
# forensics/REAL-INC-001/`) never again needs a live database lookup to
# answer "what evidence did the agent actually see". Building these
# excerpts (truncation, size limits, secret/PII scrubbing) is
# `chaos.real_incident.evidence_trace`'s job, never this schema module's --
# this module only defines the typed, bounded SHAPE the builder must produce.
# All new fields below are optional/default-empty so a pre-M8.8 artifact
# (including the frozen REAL-INC-001 run.json) parses unchanged.
# ---------------------------------------------------------------------------

MAX_EVIDENCE_TRACE_ENTRIES = 20
MAX_RETRIEVED_CONTEXT_TRACE_ENTRIES = 10
MAX_EVIDENCE_RESULT_EXCERPT_CHARS = 2000
MAX_RETRIEVED_CONTEXT_EXCERPT_CHARS = 1500


class EvidenceTraceEntryModel(StrictModel):
    evidence_id: str | None = None
    tool: str | None = None
    tool_args: dict = Field(default_factory=dict)
    status: str | None = None
    provider_source: str | None = None
    result_excerpt: str = ""
    result_truncated: bool = False
    raw_line_count: int | None = None
    query_provenance_summary: dict = Field(default_factory=dict)


class RetrievedChunkTraceModel(StrictModel):
    evidence_id: str | None = None
    section: str | None = None
    score: float | None = None
    text_excerpt: str = ""
    text_truncated: bool = False


class CausalPromptTraceEntryModel(StrictModel):
    schema_version: str
    prompt_sha256: str
    prompt_length_chars: int
    prompt_length_bytes: int


class CausalPromptTraceModel(StrictModel):
    v2: CausalPromptTraceEntryModel | None = None
    v3: CausalPromptTraceEntryModel | None = None


class RealIncidentRunArtifact(StrictModel):
    contract_version: Literal[ARGUS_REAL_INCIDENT_RUN_V1] = ARGUS_REAL_INCIDENT_RUN_V1
    run_id: str
    incident_id: str
    scenario_id: str
    scenario_contract_version: str
    chaos_execution_id: str | None = None

    started_at: str
    completed_at: str | None = None

    process_separation: ProcessSeparation | None = None
    provider_mode: ProviderMode

    alert_payload_sent: dict | None = None
    argus_incident_final_status: str | None = None

    structured_causal_hypothesis: dict | None = None
    grounding_result: GroundingResultModel | None = None
    evidence_summary: EvidenceSummary | None = None
    provider_source_summary: ProviderSourceSummaryModel | None = None
    evidence_id_validation_summary: EvidenceIdValidationSummaryModel | None = None
    chaos_match_summary: ChaosMatchSummaryModel | None = None

    # M8.8 Part A: the additive Causal Contract V3 hypothesis (see
    # app.agent.investigation.causal_schemas's V3 section), when the
    # completed incident's state carries one. Optional/`None` for every
    # pre-M8.8 artifact, including the frozen REAL-INC-001 run.json.
    structured_causal_hypothesis_v3: dict | None = None
    structured_causal_status_v3: str | None = None

    # M8.8 Part B: real-run traceability -- bounded, scrubbed excerpts (see
    # the block comment above `EvidenceTraceEntryModel`). Optional/empty for
    # every pre-M8.8 artifact.
    causal_prompt_trace: CausalPromptTraceModel | None = None
    evidence_trace: list[EvidenceTraceEntryModel] = Field(default_factory=list)
    retrieved_context_trace: list[RetrievedChunkTraceModel] = Field(default_factory=list)

    approval_result: ApprovalResult | None = None
    restoration_result: RestorationResult | None = None

    safe_error_classifications: list[SafeErrorClassification] = Field(default_factory=list)
    log_excerpts: list[LogExcerpt] = Field(default_factory=list)

    final_status: Literal["completed", "failed", "partial"] = "failed"


def run_artifact_path(incident_id: str, run_id: str, *, artifacts_dir: Path = ARTIFACTS_DIR) -> Path:
    return artifacts_dir / incident_id / run_id / "run.json"


def save_run_artifact(artifact: RealIncidentRunArtifact, *, artifacts_dir: Path = ARTIFACTS_DIR) -> Path:
    path = run_artifact_path(artifact.incident_id, artifact.run_id, artifacts_dir=artifacts_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(artifact.model_dump(mode="json"), indent=2, sort_keys=True), encoding="utf-8")
    return path


def load_run_artifact(path: Path) -> RealIncidentRunArtifact:
    data = json.loads(path.read_text(encoding="utf-8"))
    return RealIncidentRunArtifact(**data)
