"""M10.0: `ARGUS_INVESTIGATION_EVENT_V1` -- the versioned, durable investigation-
event contract that a live Investigation Theater frontend (M10.2+) will consume
through a resumable SSE projection (`app/api/routes/events.py`).

This module defines the EVENT ENVELOPE only: the closed event-type vocabulary,
the `InvestigationEvent` model, and the deterministic `event_id` identity rule.
It has zero dependency on LangGraph, the investigation graph, or any provider --
see `app/agent/investigation/event_payloads.py` for the investigation-specific
bounded payload projections, and `app/repositories/investigation_events.py` for
durable persistence.

Source-of-truth architecture (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_
DECISIONS.md and docs/progress-notes.md's M10.0 entry for the full rationale):

    LangGraph / ARQ worker
            v
    InvestigationEventRepository
            v
    Durable investigation event log (MongoDB, or in-memory for tests)
            v
    FastAPI SSE endpoint (read-only projection)
            v
    Browser

The durable event log is the source of truth. The SSE endpoint never writes an
event; it only reads and streams what is already durably persisted.

Closed event vocabulary
------------------------
Exactly the fifteen event types below -- see each type's docstring-equivalent
note in `event_payloads.py` for when it fires, which producer emits it, and its
payload shape. `EVENT_TYPES` is the runtime-checkable set derived from the
`InvestigationEventType` Literal so validation and documentation can never
silently drift apart.

Sequence semantics (Law 4)
----------------------------
`sequence` is strictly increasing and unique PER INCIDENT, allocated by
`InvestigationEventRepository.append_event()`/`append_event_sync()` through an
atomic per-incident counter -- never computed by a caller via
`read-latest -> increment -> write` (that pattern is race-prone under
concurrent producers). Gaps are explicitly allowed: sequence allocation and
event persistence are two separate durable operations (increment the counter,
then insert the event document); a process can allocate sequence N and crash
before inserting event N, leaving a permanent gap. The contract promises
strict ordering and per-incident uniqueness, not gaplessness.

Identity (Law 7)
-----------------
`event_id` is deterministically derived from `incident_id` and `sequence`
(`incident:<incident_id>:event:<sequence>`) rather than a random UUID --
`sequence` is already unique per incident by construction, and `incident_id`
is unique across incidents, so the composite is globally unique, stable, and
requires no second identity-generation mechanism. `event_id` is the
deduplication key for at-least-once-compatible consumers; `sequence` is the
resume/ordering cursor. `occurred_at` is never used as identity or ordering --
wall-clock time is not monotonic across processes/threads and must never be
trusted for correctness.

Producer taxonomy
-------------------
`producer` names which architectural layer emitted the event, not an OS
process ID:
  - "worker": `InvestigationService` methods that only ever run inside the
    ARQ worker process in the real distributed topology (`run_investigation`).
  - "api": `InvestigationService` methods that run inline inside a FastAPI
    request handler (`approve`).
  - "graph": the generic per-node instrumentation wrapper in
    `app/agent/investigation/graph.py`, regardless of which OS process is
    currently executing `graph.invoke()`.
  - "tool-runtime": the tool-calling loop inside `gather_evidence_node`.
Proving genuine OS-process-level distributed correctness (events survive
producer-process termination) is the job of the M10.0 smoke test
(`backend/scripts/m10_0_event_stream_smoke.py`), not a per-event field.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, field_validator

INVESTIGATION_EVENT_SCHEMA_VERSION = "ARGUS_INVESTIGATION_EVENT_V1"

InvestigationEventType = Literal[
    "investigation.started",
    "node.started",
    "node.completed",
    "node.failed",
    "node.skipped",
    "tool.call.started",
    "tool.call.completed",
    "tool.call.failed",
    "tool.call.rejected",
    "evidence.recorded",
    "approval.required",
    "approval.resolved",
    "investigation.completed",
    "investigation.failed",
    "investigation.escalated",
]

# Runtime-checkable mirror of the Literal above -- used by the repository/API
# layer for early validation without relying on Pydantic exception parsing.
EVENT_TYPES: frozenset[str] = frozenset(get_args(InvestigationEventType))

EventProducer = Literal["api", "worker", "graph", "tool-runtime"]

_MAX_NODE_NAME_LEN = 128


def build_event_id(incident_id: str, sequence: int) -> str:
    """The one canonical `event_id` construction rule -- every producer
    (repository implementations only; no other caller should ever build an
    `event_id` by hand) must go through this function so the identity rule
    documented in this module's docstring can never drift between call sites."""
    return f"incident:{incident_id}:event:{sequence}"


class InvestigationEvent(BaseModel):
    """A single durable, ordered investigation-execution event.
    `model_config.extra="forbid"` enforces the closed-payload-envelope
    requirement mechanically: an event carrying an unrecognized top-level
    field is rejected at construction time, not silently accepted."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["ARGUS_INVESTIGATION_EVENT_V1"] = INVESTIGATION_EVENT_SCHEMA_VERSION
    event_id: str
    incident_id: str
    sequence: int = Field(gt=0)
    event_type: InvestigationEventType
    occurred_at: datetime
    producer: EventProducer
    node_name: str | None = Field(default=None, max_length=_MAX_NODE_NAME_LEN)
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_id", "incident_id")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must not be empty")
        return value

    @field_validator("occurred_at")
    @classmethod
    def _must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("occurred_at must be a UTC-aware datetime (tzinfo offset zero)")
        return value


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
