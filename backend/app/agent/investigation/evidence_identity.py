"""M7.4 final correctness closure, Item 3: incident-namespaced tool evidence
IDs for future runs.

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
"""

import re

EVIDENCE_ID_SCHEMA_V1 = "incident_local_by_membership"
EVIDENCE_ID_SCHEMA_V2 = "explicit_incident_namespace"

RETRIEVAL_EVIDENCE_ID_PREFIX = "retrieval:"

_V2_TOOL_EVIDENCE_ID_PATTERN = re.compile(r"^incident:(?P<incident_id>[^:]+):tool:(?P<tool_name>[^:]+):obs-(?P<obs_index>\d+)$")
_V1_TOOL_EVIDENCE_ID_PATTERN = re.compile(r"^tool:(?P<tool_name>[^:]+):obs-(?P<obs_index>\d+)$")


def build_tool_evidence_id(incident_id: str, tool_name: str, observation_index: int) -> str:
    """The V2 evidence-ID contract for all future tool-evidence assignment
    (`nodes.gather_evidence_node`). Raises `ValueError` for an empty
    `incident_id`/`tool_name` or one containing `:` (which would break
    parsing) -- the incident ID used here must always come from the actual
    incident state (`state["incident_id"]`), never an LLM response, a
    prompt field, an evaluator-supplied expected value, or a reconstructed
    default."""
    if not incident_id or not incident_id.strip():
        raise ValueError("incident_id must not be empty")
    if not tool_name or not tool_name.strip():
        raise ValueError("tool_name must not be empty")
    if ":" in incident_id or ":" in tool_name:
        raise ValueError(f"incident_id/tool_name must not contain ':' (incident_id={incident_id!r}, tool_name={tool_name!r})")
    return f"incident:{incident_id}:tool:{tool_name}:obs-{observation_index}"


def parse_tool_evidence_id(evidence_id: str) -> dict | None:
    """Parses a V2 (`incident:<id>:tool:<name>:obs-<n>`) or V1
    (`tool:<name>:obs-<n>`) tool evidence ID. Returns `None` for a malformed
    string, a retrieval ID, or anything else that doesn't match either
    shape -- callers must treat `None` as "not a recognized tool evidence ID"
    rather than raising."""
    if not evidence_id:
        return None
    v2_match = _V2_TOOL_EVIDENCE_ID_PATTERN.match(evidence_id)
    if v2_match:
        return {
            "schema": EVIDENCE_ID_SCHEMA_V2,
            "incident_id": v2_match.group("incident_id"),
            "tool_name": v2_match.group("tool_name"),
            "obs_index": int(v2_match.group("obs_index")),
        }
    v1_match = _V1_TOOL_EVIDENCE_ID_PATTERN.match(evidence_id)
    if v1_match:
        return {
            "schema": EVIDENCE_ID_SCHEMA_V1,
            "incident_id": None,
            "tool_name": v1_match.group("tool_name"),
            "obs_index": int(v1_match.group("obs_index")),
        }
    return None


def evidence_id_belongs_to_incident(evidence_id: str, *, incident_id: str) -> bool:
    """`True` unless `evidence_id` is an explicit V2 tool evidence ID whose
    parsed incident_id disagrees with `incident_id`. Retrieval IDs and
    legacy V1 tool IDs (which carry no incident namespace at all) are always
    considered to belong -- their ownership is enforced only by set
    membership against the current incident's own evidence inventory
    (`causal_grounding.collect_evidence_ids`), exactly as it always was."""
    parsed = parse_tool_evidence_id(evidence_id)
    if parsed is None or parsed["schema"] != EVIDENCE_ID_SCHEMA_V2:
        return True
    return parsed["incident_id"] == incident_id
