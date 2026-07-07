"""M7.4 final correctness closure, Item 3 (+ M7.4 final contract consistency
closure, Item 2): incident-namespaced tool evidence IDs for future runs, plus
a typed, fail-closed evidence-ID validator.

Historical (V1) tool evidence IDs took the form `tool:<tool_name>:obs-<n>`.
That format repeats across incidents (e.g. `tool:query_metrics:obs-2` exists
independently in every incident that made a second `query_metrics` call) --
membership in one incident's own local evidence inventory
(`causal_grounding.collect_evidence_ids`) prevented most bad cross-incident
references in practice, but the textual identifier itself was never a
globally collision-safe identity contract. Historical records are frozen and
are never rewritten to the new format; this module documents that honestly
(`EVIDENCE_ID_SCHEMA_V1`) rather than claiming retroactive global uniqueness.

New (V2) tool evidence IDs explicitly embed the incident ID:

    incident:<incident_id>:tool:<tool_name>:obs-<n>

so a reference can be verified to belong to the current incident by parsing
the string alone, not merely by set membership. Retrieval evidence IDs
(`retrieval:<doc_id>`) are unaffected -- they are already content-addressed
via the chunk's own stable `doc_id` and need no incident namespace.

Fail-closed validator (`validate_evidence_id`)
-----------------------------------------------
The original `evidence_id_belongs_to_incident()` helper returned `True`
(belongs) for anything that failed to parse -- a malformed ID already present
in an incident's own evidence inventory could therefore pass ownership
validation. `validate_evidence_id()` replaces that fail-open helper entirely:
it never treats an unrecognized/malformed/wrong-schema string as belonging to
the current incident. Every caller (production grounding, both evaluation
adapters) must state an explicit `EvidenceIdSchema` -- there is no silent
default, matching "V1 compatibility requires explicit mode".
"""

import re
from dataclasses import dataclass
from typing import Literal

EVIDENCE_ID_SCHEMA_V1 = "incident_local_by_membership"
EVIDENCE_ID_SCHEMA_V2 = "explicit_incident_namespace"

EvidenceIdSchema = Literal["incident_local_by_membership", "explicit_incident_namespace"]

RETRIEVAL_EVIDENCE_ID_PREFIX = "retrieval:"

EvidenceIdStatus = Literal[
    "valid_v2_tool",
    "valid_v1_tool",
    "valid_retrieval",
    "empty_identifier",
    "malformed",
    "unsupported_schema",
    "foreign_incident",
    "invalid_observation_index",
    "unknown_prefix",
]

_VALID_STATUSES = frozenset({"valid_v2_tool", "valid_v1_tool", "valid_retrieval"})

# Observation index deliberately captures an optional leading '-' so a
# negative index is recognized and rejected as `invalid_observation_index`
# rather than silently falling through to the generic `malformed`/
# `unknown_prefix` buckets.
_V2_TOOL_EVIDENCE_ID_PATTERN = re.compile(r"^incident:(?P<incident_id>[^:]+):tool:(?P<tool_name>[^:]+):obs-(?P<obs_index>-?\d+)$")
_V1_TOOL_EVIDENCE_ID_PATTERN = re.compile(r"^tool:(?P<tool_name>[^:]+):obs-(?P<obs_index>-?\d+)$")


@dataclass(frozen=True)
class EvidenceIdValidationResult:
    status: EvidenceIdStatus
    incident_id: str | None = None
    tool_name: str | None = None
    obs_index: int | None = None

    @property
    def valid(self) -> bool:
        return self.status in _VALID_STATUSES


_SUPPORTED_SCHEMA_VERSIONS = frozenset({EVIDENCE_ID_SCHEMA_V1, EVIDENCE_ID_SCHEMA_V2})


def _is_canonical_component(component: str) -> bool:
    """`True` only for a component the canonical `build_tool_evidence_id()`
    could actually have produced -- non-empty, no leading/trailing
    whitespace, and no tab/newline/carriage-return anywhere. A regex
    character class like `[^:]` matches those control characters too, so
    this is checked explicitly rather than trusted to the pattern alone."""
    if not component or not component.strip():
        return False
    if component != component.strip():
        return False
    return not any(ch in component for ch in ("\t", "\n", "\r"))


def validate_evidence_id(evidence_id: str, *, current_incident_id: str, schema_version: EvidenceIdSchema) -> EvidenceIdValidationResult:
    """Fail-closed evidence-ID validation. Never returns a valid status for
    an empty, whitespace-only/padded, malformed, unknown-prefix, wrong-schema,
    negative-index, or foreign-incident identifier -- callers must treat
    anything but `result.valid is True` as rejected, regardless of whether
    the raw string happens to already sit in an "available" set.

    `schema_version` itself is checked FIRST, before any parsing or
    acceptance of a retrieval ID, a V2 tool ID, a V1 tool ID, or even an
    empty/malformed string -- `EvidenceIdSchema` is only a static `Literal`
    type hint, and a Python caller can still pass an arbitrary runtime
    string. An unsupported `schema_version` value must never produce a
    valid result for anything, including an otherwise-perfectly-formed ID."""
    if schema_version not in _SUPPORTED_SCHEMA_VERSIONS:
        return EvidenceIdValidationResult(status="unsupported_schema")

    if not evidence_id or not evidence_id.strip():
        return EvidenceIdValidationResult(status="empty_identifier")
    if evidence_id != evidence_id.strip():
        return EvidenceIdValidationResult(status="malformed")

    if evidence_id.startswith(RETRIEVAL_EVIDENCE_ID_PREFIX):
        doc_id = evidence_id[len(RETRIEVAL_EVIDENCE_ID_PREFIX):]
        if not _is_canonical_component(doc_id):
            return EvidenceIdValidationResult(status="malformed")
        return EvidenceIdValidationResult(status="valid_retrieval")

    v2_match = _V2_TOOL_EVIDENCE_ID_PATTERN.match(evidence_id)
    if v2_match:
        tool_name = v2_match.group("tool_name")
        parsed_incident_id = v2_match.group("incident_id")
        if not _is_canonical_component(parsed_incident_id) or not _is_canonical_component(tool_name):
            return EvidenceIdValidationResult(status="malformed")
        obs_index = int(v2_match.group("obs_index"))
        if obs_index < 0:
            return EvidenceIdValidationResult(status="invalid_observation_index", incident_id=parsed_incident_id, tool_name=tool_name)
        if parsed_incident_id != current_incident_id:
            return EvidenceIdValidationResult(status="foreign_incident", incident_id=parsed_incident_id, tool_name=tool_name, obs_index=obs_index)
        return EvidenceIdValidationResult(status="valid_v2_tool", incident_id=parsed_incident_id, tool_name=tool_name, obs_index=obs_index)

    v1_match = _V1_TOOL_EVIDENCE_ID_PATTERN.match(evidence_id)
    if v1_match:
        tool_name = v1_match.group("tool_name")
        if not _is_canonical_component(tool_name):
            return EvidenceIdValidationResult(status="malformed")
        obs_index = int(v1_match.group("obs_index"))
        if obs_index < 0:
            return EvidenceIdValidationResult(status="invalid_observation_index", tool_name=tool_name)
        if schema_version != EVIDENCE_ID_SCHEMA_V1:
            return EvidenceIdValidationResult(status="unsupported_schema", tool_name=tool_name, obs_index=obs_index)
        return EvidenceIdValidationResult(status="valid_v1_tool", tool_name=tool_name, obs_index=obs_index)

    if evidence_id.startswith("incident:") or evidence_id.startswith("tool:"):
        return EvidenceIdValidationResult(status="malformed")

    return EvidenceIdValidationResult(status="unknown_prefix")


def build_tool_evidence_id(incident_id: str, tool_name: str, observation_index: int) -> str:
    """The V2 evidence-ID contract for all future tool-evidence assignment
    (`nodes.gather_evidence_node`). Raises `ValueError` for an empty/
    whitespace-padded `incident_id`/`tool_name`, one containing `:` (which
    would break parsing), or an `observation_index` that is not a
    non-negative `int` -- `bool` is explicitly rejected even though it is a
    Python subclass of `int`. The incident ID used here must always come
    from the actual incident state (`state["incident_id"]`), never an LLM
    response, a prompt field, an evaluator-supplied expected value, or a
    reconstructed default."""
    if not isinstance(incident_id, str) or not incident_id.strip():
        raise ValueError("incident_id must not be empty")
    if incident_id != incident_id.strip():
        raise ValueError(f"incident_id must not have leading/trailing whitespace (incident_id={incident_id!r})")
    if not isinstance(tool_name, str) or not tool_name.strip():
        raise ValueError("tool_name must not be empty")
    if tool_name != tool_name.strip():
        raise ValueError(f"tool_name must not have leading/trailing whitespace (tool_name={tool_name!r})")
    if ":" in incident_id or ":" in tool_name:
        raise ValueError(f"incident_id/tool_name must not contain ':' (incident_id={incident_id!r}, tool_name={tool_name!r})")
    if isinstance(observation_index, bool):
        raise ValueError(f"observation_index must not be a bool (got {observation_index!r})")
    if not isinstance(observation_index, int):
        raise ValueError(f"observation_index must be an int (got {type(observation_index).__name__})")
    if observation_index < 0:
        raise ValueError(f"observation_index must be >= 0 (got {observation_index!r})")
    return f"incident:{incident_id}:tool:{tool_name}:obs-{observation_index}"


def parse_tool_evidence_id(evidence_id: str) -> dict | None:
    """Parses a V2 (`incident:<id>:tool:<name>:obs-<n>`) or V1
    (`tool:<name>:obs-<n>`) tool evidence ID. Returns `None` for a malformed
    string, a retrieval ID, or anything else that doesn't match either
    shape -- callers must treat `None` as "not a recognized tool evidence ID"
    rather than raising. This is a plain structural parse with no ownership
    or schema-mode judgment -- use `validate_evidence_id()` for the
    fail-closed validation contract."""
    if not evidence_id:
        return None
    v2_match = _V2_TOOL_EVIDENCE_ID_PATTERN.match(evidence_id)
    if v2_match:
        obs_index = int(v2_match.group("obs_index"))
        if obs_index < 0:
            return None
        return {
            "schema": EVIDENCE_ID_SCHEMA_V2,
            "incident_id": v2_match.group("incident_id"),
            "tool_name": v2_match.group("tool_name"),
            "obs_index": obs_index,
        }
    v1_match = _V1_TOOL_EVIDENCE_ID_PATTERN.match(evidence_id)
    if v1_match:
        obs_index = int(v1_match.group("obs_index"))
        if obs_index < 0:
            return None
        return {
            "schema": EVIDENCE_ID_SCHEMA_V1,
            "incident_id": None,
            "tool_name": v1_match.group("tool_name"),
            "obs_index": obs_index,
        }
    return None
