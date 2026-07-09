"""M9.2: ARGUS_INVESTIGATION_REPLAY_V1 -- read-only showcase replay contract.

Derives frontend/demo-facing replay transcripts from immutable M8
real-incident run artifacts and M8 forensic reports. This module only
defines and validates the transcript shape; `build_replay.py` does the
actual per-incident construction, reading source artifacts at build time
rather than hand-transcribing values.

Every `ReplayEvent` declares a `provenance_class` so a reader (and, later,
M10's frontend) can always tell what the agent actually did at
investigation time from what this exporter reconstructed or annotated
afterward:

  - `runtime_observed` / `artifact_derived`: the only two classes that may
    be rendered as "what happened during the original investigation" --
    the fact is directly present in the immutable run artifact.
  - `forensic_inference`: reconstructed by an M8 forensic report from
    something not directly persisted in the run artifact (e.g. a
    one-time authorized database read, or source-code analysis). Must name
    the forensic source artifact.
  - `evaluator_result`: produced by a scoring/evaluation contract (e.g.
    `chaos_match_summary`, a causal-contract comparison record). Must name
    the evaluator contract/version.
  - `showcase_annotation`: M9's own editorial gloss for the showcase
    package. Must never be presented as agent reasoning.
  - `historical_unavailable`: an explicit placeholder for a timeline phase
    this exporter could not reconstruct at all -- never silently omitted
    without a reason, per M9.2's "no fabricated missing graph events" rule.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

REPLAY_CONTRACT_VERSION = "ARGUS_INVESTIGATION_REPLAY_V1"

ProvenanceClass = Literal[
    "runtime_observed",
    "artifact_derived",
    "forensic_inference",
    "evaluator_result",
    "showcase_annotation",
    "historical_unavailable",
]

PresentationRole = Literal["agent_said", "system_observed", "forensics_concluded"]

Phase = Literal[
    "alert_received",
    "triage",
    "context_retrieved",
    "investigation_planned",
    "tool_call",
    "tool_result",
    "tool_query_contract_rejected",
    "evidence_gap",
    "hypothesis",
    "evidence_validation",
    "confidence",
    "causal_hypothesis_v2",
    "causal_hypothesis_v3",
    "action_decision",
    "approval_or_escalation",
    "recovery",
    "postmortem",
    "forensic_result",
]

RENDERABLE_AS_ORIGINAL_INVESTIGATION: frozenset[str] = frozenset({"runtime_observed", "artifact_derived"})


class ReplayEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1)
    sequence_index: int = Field(ge=0)
    timestamp_relative_ms: int | None = None
    phase: Phase
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    detail: str | None = None
    actor: str = Field(min_length=1)
    status: str = Field(min_length=1)
    provenance_class: ProvenanceClass
    presentation_role: PresentationRole | None = None
    source_node: str | None = None
    tool_name: str | None = None
    tool_args_scrubbed: dict | None = None
    tool_result_summary: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    retrieved_doc_ids: list[str] = Field(default_factory=list)
    causal_fields: dict | None = None
    confidence_snapshot: dict | None = None
    grounding_status: str | None = None
    contract_events: dict | None = None
    comparison_annotations: dict | None = None
    display_hints: dict | None = None
    forensic_source: str | None = None
    evaluator_contract: str | None = None
    historical_unavailable_reason: str | None = None

    @model_validator(mode="after")
    def _check_provenance_requirements(self) -> "ReplayEvent":
        if self.provenance_class == "forensic_inference" and not self.forensic_source:
            raise ValueError(f"{self.event_id}: forensic_inference events must set forensic_source")
        if self.provenance_class == "evaluator_result" and not self.evaluator_contract:
            raise ValueError(f"{self.event_id}: evaluator_result events must set evaluator_contract")
        if self.provenance_class == "historical_unavailable" and not self.historical_unavailable_reason:
            raise ValueError(f"{self.event_id}: historical_unavailable events must set historical_unavailable_reason")
        if self.provenance_class == "showcase_annotation" and self.presentation_role == "agent_said":
            raise ValueError(f"{self.event_id}: showcase_annotation must never use presentation_role='agent_said'")
        return self


class EvaluationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str
    overall_real_incident_pass: bool | None
    dimension_matches: dict = Field(default_factory=dict)
    grounding_valid: bool | None = None
    notes: list[str] = Field(default_factory=list)


class ForensicSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    forensic_run_id: str
    forensic_source_paths: list[str]
    likely_failure_mode: str | None = None
    residual_failure_classification: list[str] = Field(default_factory=list)
    recommendation: str | None = None
    key_answers: dict = Field(default_factory=dict)


class ReplayTranscript(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal[REPLAY_CONTRACT_VERSION] = REPLAY_CONTRACT_VERSION
    replay_id: str
    incident_id: str
    scenario_id: str
    title: str
    subtitle: str
    narrative_summary: str
    source_artifacts: list[str]
    source_hashes: dict[str, str]
    generated_at: str | None
    demo_safe: bool
    historical_limitations: list[str]
    services: list[str]
    timeline_events: list[ReplayEvent]
    final_state: dict
    evaluation_summary: EvaluationSummary
    forensic_summary: ForensicSummary
    model_comparison_summary: dict | None = None
    known_limitations: list[str]
    tags: list[str]

    @model_validator(mode="after")
    def _check_sequence_indices_are_dense_and_ordered(self) -> "ReplayTranscript":
        indices = [event.sequence_index for event in self.timeline_events]
        if indices != sorted(indices):
            raise ValueError(f"{self.replay_id}: timeline_events must be sorted by ascending sequence_index")
        if indices != list(range(len(indices))):
            raise ValueError(f"{self.replay_id}: sequence_index must be a dense 0..N-1 range with no gaps/duplicates")
        return self

    @model_validator(mode="after")
    def _check_every_event_has_source_or_unavailable_reason(self) -> "ReplayTranscript":
        for event in self.timeline_events:
            has_source = bool(event.forensic_source or event.evaluator_contract or event.source_node)
            is_self_evident = event.provenance_class in ("artifact_derived", "runtime_observed", "showcase_annotation")
            is_unavailable = event.provenance_class == "historical_unavailable" and bool(event.historical_unavailable_reason)
            if not (has_source or is_self_evident or is_unavailable):
                raise ValueError(f"{self.replay_id}/{event.event_id}: event has no source and no historical-unavailable reason")
        return self
