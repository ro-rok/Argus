"""ARGUS_CAUSAL_ADAPTER_V1's frozen historical schema + grounding contract --
the exact rules in force when `ARGUS_E2E_CAUSAL_COMPARISON_V1`
(`argus-e2e-causal-comparison-v1-live-run-1`) actually ran and produced its
persisted `structured_causal_hypothesis`/`grounding_valid` values, at git
commit `da75072` (before `evidence_identity.py` existed and before the
strict-V2/"any-relationship alternative" rewrites of
`app.agent.investigation.causal_schemas`/`causal_grounding`).

Why this module exists
-----------------------
`evaluations.causal_adapter` (`ARGUS_CAUSAL_ADAPTER_V1`) is documented as
frozen, but its `_reground()` used to import the *current*, still-evolving
production `app.agent.investigation.causal_schemas.StructuredCausalHypothesis`
and `causal_grounding.validate_causal_grounding()`. Those contracts have since
been tightened (primary assertions now require an explicit `supports`
reference; evidence-ID validation gained incident namespacing and fail-closed
schema checks) -- so re-running V1's grounding check today, against the same
frozen records, silently produced *different* `grounding_valid` results than
the ones actually persisted in `records.json`/`paired_analysis.json`. A
15-of-24 mismatch was measured directly before this fix (every record whose
historically-grounded primary/optional field cited only `context` -- valid
under the historical rule, invalid under the current strict-V2 rule).

This module is a byte-for-byte-behavioral port of that historical code
(`git show da75072:backend/app/agent/investigation/causal_schemas.py` /
`causal_grounding.py`), frozen here, never imported by production, and never
updated to track future production contract changes. `evaluations.causal_adapter`
imports only this module for regrounding -- never
`app.agent.investigation.causal_schemas`/`causal_grounding`/`evidence_identity`.

Historical grounding semantics (frozen, verified against all 24 scored
records)
--------------------------------------------------------------------------
* A single rule applied uniformly to every assertion -- primary fields
  (`affected_component`, `failure_mechanism`, a populated
  `triggering_change_or_condition`/`dependency_or_resource`,
  `causal_consequence`) AND `alternative_hypotheses` entries alike: a
  populated assertion is grounded if it has at least one reference whose
  relationship is NOT `contradicts` (i.e. `supports` or `context`, either
  one, alone, sufficed). A `contradicts`-only or zero-reference populated
  assertion fails. There was no later primary/alternative distinction and no
  later any-relationship-for-alternatives freeze -- both postdate this
  historical run.
* Evidence-ID ownership was pure set-membership against
  `available_evidence_ids` (this record's own `evidence_ids`) -- there was no
  incident-namespace concept, no schema-version mode, no fail-closed
  malformed-ID rejection beyond "not present in the set". Historical tool
  evidence IDs are `tool:<tool_name>:obs-<n>`; retrieval IDs are
  `retrieval:<doc_id>`; both are opaque strings to this contract, checked only
  by membership.
* Duplicate-reference detection ran before the membership check (the same
  `evidence_id` cited twice inside one assertion was flagged as a duplicate
  even if it was a genuinely unknown ID).
* There was no explicit empty/whitespace-string rejection for `evidence_id`,
  `value`, or `rationale` beyond whatever `str` already allowed -- the
  Pydantic field types were plain `str`, not today's `NonEmptyText`.

This exactly reproduces every one of the 24 scored records' frozen
`grounding_valid` values, including INC-020 (grounding-invalid because its
sole `alternative_hypotheses` entry cited only a `contradicts` reference --
insufficient under this historical rule, exactly as originally computed) --
see `test_evaluation_causal_adapter_v1_contract.py`'s full-replay regression
test.
"""

import hashlib
import inspect
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

HISTORICAL_V1_CONTRACT_VERSION = "ARGUS_CAUSAL_GROUNDING_V1_HISTORICAL"


class HistoricalEvidenceReferenceV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    relationship: Literal["supports", "contradicts", "context"]
    rationale: str


class HistoricalCausalAssertionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    evidence_references: list[HistoricalEvidenceReferenceV1] = Field(default_factory=list)
    uncertainty: str | None = None


class HistoricalStructuredCausalHypothesisV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    affected_component: HistoricalCausalAssertionV1
    failure_mechanism: HistoricalCausalAssertionV1
    triggering_change_or_condition: HistoricalCausalAssertionV1 | None = None
    dependency_or_resource: HistoricalCausalAssertionV1 | None = None
    causal_consequence: HistoricalCausalAssertionV1
    alternative_hypotheses: list[HistoricalCausalAssertionV1] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)


def _validate_historical_assertion(
    field_name: str, assertion: HistoricalCausalAssertionV1 | None, *, available_evidence_ids: set[str]
) -> list[str]:
    """Verbatim port of `causal_grounding._validate_assertion()` as it existed
    at commit `da75072` -- duplicate check before membership check; any
    non-`contradicts` reference (i.e. `supports` or `context`) counts as
    support; no incident-ownership concept existed yet."""
    if assertion is None:
        return []
    errors: list[str] = []

    seen_ids: set[str] = set()
    supporting_count = 0
    for ref in assertion.evidence_references:
        if ref.evidence_id in seen_ids:
            errors.append(f"{field_name}: duplicate evidence reference {ref.evidence_id!r}")
            continue
        seen_ids.add(ref.evidence_id)
        if ref.evidence_id not in available_evidence_ids:
            errors.append(f"{field_name}: unknown evidence_id {ref.evidence_id!r} (not present in this incident's own evidence)")
            continue
        if ref.relationship != "contradicts":
            supporting_count += 1

    if assertion.value.strip() and supporting_count == 0:
        errors.append(f"{field_name}: populated assertion has no supporting/context evidence reference (a contradiction alone never counts as support)")

    return errors


def validate_historical_v1_grounding(
    hypothesis: HistoricalStructuredCausalHypothesisV1, *, available_evidence_ids: set[str], incident_id: str = "",
) -> list[str]:
    """Verbatim port of `causal_grounding.validate_causal_grounding()` as it
    existed at commit `da75072`. `incident_id` is accepted for call-site
    parity with the current production signature but is -- exactly as
    historically -- unused: ownership was membership-only, with no incident
    namespace to check."""
    errors: list[str] = []
    for field_name in ("affected_component", "failure_mechanism", "causal_consequence"):
        errors.extend(_validate_historical_assertion(field_name, getattr(hypothesis, field_name), available_evidence_ids=available_evidence_ids))
    for field_name in ("triggering_change_or_condition", "dependency_or_resource"):
        errors.extend(_validate_historical_assertion(field_name, getattr(hypothesis, field_name), available_evidence_ids=available_evidence_ids))
    for index, alt in enumerate(hypothesis.alternative_hypotheses):
        errors.extend(_validate_historical_assertion(f"alternative_hypotheses[{index}]", alt, available_evidence_ids=available_evidence_ids))
    return errors


def historical_v1_contract_sha256() -> str:
    """Hashes this module's own frozen schema/grounding source (the classes
    and functions above, not this docstring-heavy module in its entirety, so
    documentation-only edits never move the pinned hash) plus the version
    marker -- pinned by a frozen-hash test so this historical contract can
    never silently drift after being frozen. No timestamp, absolute path, or
    environment-dependent value is included."""
    source = "".join(
        inspect.getsource(obj)
        for obj in (
            HistoricalEvidenceReferenceV1,
            HistoricalCausalAssertionV1,
            HistoricalStructuredCausalHypothesisV1,
            _validate_historical_assertion,
            validate_historical_v1_grounding,
        )
    )
    return hashlib.sha256(source.encode("utf-8") + HISTORICAL_V1_CONTRACT_VERSION.encode("utf-8")).hexdigest()
