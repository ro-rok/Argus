"""M8.5 Phase 4: reads (never recomputes) the production grounding result
already attached to a completed incident's state by
`app.agent.investigation.nodes.hypothesis_generator_node` --
`structured_causal_status`, `structured_causal_grounding_errors`, and
`structured_causal_contract_metadata` (a `StructuredCausalContractMetadata`
dict, see `app.agent.investigation.causal_schemas`).

This module never re-derives grounding validity from scratch and never
changes grounding semantics -- it only checks that the run happened under
the current `ARGUS_CAUSAL_GROUNDING_V2` contract and that production's own
validator found zero errors, i.e. that every populated primary causal field
already has at least one `supports` evidence reference (enforced
server-side by `causal_grounding.validate_causal_grounding`, not
re-implemented here).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.agent.investigation.causal_grounding import GROUNDING_CONTRACT_VERSION


@dataclass(frozen=True)
class GroundingResult:
    structured_causal_status: str
    grounding_contract_version: str | None
    grounding_errors: tuple[str, ...] = field(default_factory=tuple)

    @property
    def ran_under_current_grounding_contract(self) -> bool:
        return self.grounding_contract_version == GROUNDING_CONTRACT_VERSION

    @property
    def grounding_valid(self) -> bool:
        return (
            self.structured_causal_status == "ok"
            and self.ran_under_current_grounding_contract
            and not self.grounding_errors
        )

    def to_dict(self) -> dict:
        return {
            "structured_causal_status": self.structured_causal_status,
            "grounding_contract_version": self.grounding_contract_version,
            "grounding_errors": list(self.grounding_errors),
            "ran_under_current_grounding_contract": self.ran_under_current_grounding_contract,
            "grounding_valid": self.grounding_valid,
        }


def evaluate_grounding(state: dict) -> GroundingResult:
    status = state.get("structured_causal_status") or "unavailable"
    contract_metadata = state.get("structured_causal_contract_metadata") or {}
    grounding_errors = state.get("structured_causal_grounding_errors") or []
    return GroundingResult(
        structured_causal_status=status,
        grounding_contract_version=contract_metadata.get("grounding_contract_version"),
        grounding_errors=tuple(grounding_errors),
    )
