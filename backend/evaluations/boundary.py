"""M7 post-baseline integrity pass, Part 6: machine-verifiable execution-boundary
auditing for future live benchmark runs.

`ARGUS_E2E_BASELINE_V1` (frozen at
`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/`) was NOT produced
using this module and is not re-derived, re-scored, or re-validated by it --
this module exists purely to harden *future* runs with an independently
provable boundary invariant, on top of the same stopping logic
`evaluations.live_runner` already implemented for the M7.3 baseline run.

`consume_bounded_stream()` is a pure, graph-agnostic function over any
iterable shaped like LangGraph's `stream_mode="updates"` output -- it never
imports or calls the production graph itself, so tests can feed a synthetic
list of chunks and exercise every stop path and the forbidden-node invariant
deterministically, with no LangGraph/Groq/OpenAI/Atlas dependency at all.

Frozen M7 execution boundary (ARGUS_E2E_EVALUATION_V1.md Section 5): evaluation
must stop before `execute_report`, `verify_recovery`, `draft_postmortem`, or
`update_knowledge_base` ever run, on every path. `FORBIDDEN_EVALUATION_NODES`
makes that boundary a machine-checked invariant: if any of the four ever
appears in a stream's per-node updates, `EvaluationBoundaryViolation` is raised
immediately -- the incident fails, and (per the caller's own contract) that
failure must never be silently converted into an ordinary scored record, and
must block baseline finalization.

Even when the stream raises for an unrelated reason (a real provider/graph
failure), the raised exception has an `ExecutionBoundaryAudit` attached at
`error.boundary_audit_partial`, built from whatever state was reached before
the failure -- so a caller's per-incident provenance sidecar always has an
audit to persist, on every path, not just the successful ones.

M7 final integrity closure, Fix 3
----------------------------------
Only three stop reasons may ever produce a normal, successfully-scored
terminal record: `human_approval_interrupt`, `no_action_after_propose_action`,
`baseline_capture_failed` (`SUCCESSFUL_BOUNDARY_STOP_REASONS`). Previously,
`runner_safety_cap` (the generator-step cap) and `unexpected_graph_end` (the
stream ending without ever matching a defined stop condition) both returned an
ordinary `BoundedStreamResult` -- silently letting a runaway or malformed
graph execution be scored as if it had stopped normally. Both are now
treated as a fail-closed structural guard: `consume_bounded_stream()` raises
`FatalBoundaryOutcomeError` for either, exactly like it already did for
`EvaluationBoundaryViolation`, with `.boundary_audit_partial` attached so the
caller's generic exception handler still gets a full audit to persist. This is
honestly a *structural* guard, not proof the next graph node never executed
before the cap could be inspected -- a Python generator has already produced
its next yielded chunk before `next()` returns control to the consumer;
capping the *count* of chunks consumed cannot retroactively prevent a chunk
that was already yielded from having done its (in this case, in-memory state
mutation only) work. It still reliably prevents a capped-out incident from
ever being scored as an ordinary successful record.
"""

from dataclasses import dataclass
from typing import Any, Iterable, Literal

from evaluations.metric_schemas import StrictEvaluationModel
from evaluations.schemas import IncidentEvaluationRecord

FORBIDDEN_EVALUATION_NODES: frozenset[str] = frozenset({
    "execute_report",
    "verify_recovery",
    "draft_postmortem",
    "update_knowledge_base",
})

BoundaryStopReason = Literal[
    "human_approval_interrupt",
    "no_action_after_propose_action",
    "baseline_capture_failed",
    "graph_execution_error",
    "runner_safety_cap",
    "unexpected_graph_end",
    "forbidden_node_reached",
]

# M7 final integrity closure, Fix 3: the only stop reasons that may ever
# produce a normal, successfully-scored terminal record (empty
# `evaluation_errors`). Every other stop reason -- including
# `runner_safety_cap`/`unexpected_graph_end`/`forbidden_node_reached`, which
# are always fatal regardless of the record's own error state -- must either
# never reach a terminal record at all (they raise) or must be paired with a
# non-empty `evaluation_errors` list.
SUCCESSFUL_BOUNDARY_STOP_REASONS: frozenset[str] = frozenset({
    "human_approval_interrupt",
    "no_action_after_propose_action",
    "baseline_capture_failed",
})

# M7 final integrity closure, Fix 3: these three stop reasons must always
# block finalization of the whole run, not merely mark one incident as an
# error -- see `validate_boundary_audit_for_terminal_record()`.
FATAL_BOUNDARY_STOP_REASONS: frozenset[str] = frozenset({
    "runner_safety_cap",
    "unexpected_graph_end",
    "forbidden_node_reached",
})


class EvaluationBoundaryViolation(Exception):
    """Raised the instant a forbidden node (`FORBIDDEN_EVALUATION_NODES`) is
    observed in a stream's per-node updates. Must never be swallowed into an
    ordinary scored record -- callers are required to classify the incident as
    a fatal evaluation error and must refuse to finalize any run containing
    one."""


class FatalBoundaryOutcomeError(Exception):
    """M7 final integrity closure, Fix 3: raised by `consume_bounded_stream()`
    for `runner_safety_cap` or `unexpected_graph_end` -- both are fail-closed
    structural guards, never an ordinary scored outcome. Carries
    `.boundary_audit_partial`, exactly like `EvaluationBoundaryViolation`, so
    callers' existing generic exception handling still gets a full audit."""


class BoundaryValidationError(Exception):
    """M7 final integrity closure, Fix 3: raised by
    `validate_boundary_audit_for_terminal_record()` -- covers a missing/
    malformed audit, a successful-looking record paired with a non-success
    stop reason, any of the three always-fatal stop reasons, or an
    incident/thread-ID mismatch between the record and its audit. Must block
    finalization of the entire run, never just be logged."""


class ExecutionBoundaryAudit(StrictEvaluationModel):
    incident_id: str
    thread_id: str
    reached_nodes: list[str]
    final_observed_node: str | None
    stop_reason: BoundaryStopReason
    interrupt_observed: bool
    stream_step_count: int
    forbidden_nodes_observed: list[str]
    safety_cap_fired: bool


@dataclass
class BoundedStreamResult:
    accumulated: dict[str, Any]
    decision_status: str
    audit: ExecutionBoundaryAudit


def consume_bounded_stream(
    chunk_iterable: Iterable[dict],
    *,
    incident_id: str,
    thread_id: str,
    initial_state: dict[str, Any],
    max_steps: int,
) -> BoundedStreamResult:
    """Consumes `chunk_iterable` (a real `graph.stream(..., stream_mode="updates")`
    generator in production, or a synthetic list of chunks in tests) up to the
    frozen M7 execution boundary, and returns everything needed both to build
    an `IncidentEvaluationRecord` and to persist an independently-auditable
    `ExecutionBoundaryAudit` sidecar.

    On success, returns a `BoundedStreamResult` whose `.audit.stop_reason` is
    one of `human_approval_interrupt`, `no_action_after_propose_action`,
    `baseline_capture_failed`, or `runner_safety_cap`.

    On any exception raised while iterating `chunk_iterable` -- a real
    provider/graph failure, or the `EvaluationBoundaryViolation` this function
    raises itself the instant a forbidden node appears -- the exception
    propagates, but first gets an `ExecutionBoundaryAudit` attached at
    `.boundary_audit_partial`, built from whatever nodes were actually reached
    before the failure. Callers must never treat a raised
    `EvaluationBoundaryViolation` (`.audit.stop_reason ==
    "forbidden_node_reached"`) as an ordinary scored incident.
    """
    accumulated: dict[str, Any] = dict(initial_state)
    reached_nodes: list[str] = []
    decision_status = "not_reached"
    stop_reason: BoundaryStopReason = "unexpected_graph_end"
    interrupt_observed = False
    safety_cap_fired = False
    step_count = 0

    def _build_audit(reason: BoundaryStopReason) -> ExecutionBoundaryAudit:
        forbidden_observed = sorted(set(reached_nodes) & FORBIDDEN_EVALUATION_NODES)
        return ExecutionBoundaryAudit(
            incident_id=incident_id,
            thread_id=thread_id,
            reached_nodes=list(reached_nodes),
            final_observed_node=(reached_nodes[-1] if reached_nodes else None),
            stop_reason=reason,
            interrupt_observed=interrupt_observed,
            stream_step_count=step_count,
            forbidden_nodes_observed=forbidden_observed,
            safety_cap_fired=safety_cap_fired,
        )

    try:
        for step, chunk in enumerate(chunk_iterable):
            step_count = step + 1
            if step >= max_steps:
                safety_cap_fired = True
                stop_reason = "runner_safety_cap"
                break

            if "__interrupt__" in chunk:
                interrupt_observed = True
                decision_status = "action_proposed_pending_approval"
                stop_reason = "human_approval_interrupt"
                break

            stop = False
            for node_name, node_output in chunk.items():
                reached_nodes.append(node_name)
                if node_name in FORBIDDEN_EVALUATION_NODES:
                    stop_reason = "forbidden_node_reached"
                    raise EvaluationBoundaryViolation(
                        f"incident {incident_id!r} (thread {thread_id!r}): forbidden node "
                        f"{node_name!r} was reached at step {step_count} -- the frozen M7 "
                        "execution boundary was violated."
                    )
                if node_output:
                    accumulated.update(node_output)
                if node_name == "propose_action" and not accumulated.get("action_required"):
                    decision_status = "escalated_insufficient_evidence" if accumulated.get("escalation_reason") else "no_action_reported"
                    stop_reason = "no_action_after_propose_action"
                    stop = True
                elif node_name == "define_recovery_criteria" and accumulated.get("recovery_criteria", {}).get("baseline_capture_failed"):
                    decision_status = "baseline_capture_failed"
                    stop_reason = "baseline_capture_failed"
                    stop = True
            if stop:
                break
    except Exception as error:
        reason = stop_reason if stop_reason == "forbidden_node_reached" else "graph_execution_error"
        error.boundary_audit_partial = _build_audit(reason)  # type: ignore[attr-defined]
        raise

    if stop_reason in ("runner_safety_cap", "unexpected_graph_end"):
        fatal = FatalBoundaryOutcomeError(
            f"incident {incident_id!r} (thread {thread_id!r}): stream stopped for reason {stop_reason!r} at step "
            f"{step_count} -- this can never produce an ordinary scored record (see FATAL_BOUNDARY_STOP_REASONS)."
        )
        fatal.boundary_audit_partial = _build_audit(stop_reason)  # type: ignore[attr-defined]
        raise fatal

    return BoundedStreamResult(accumulated=accumulated, decision_status=decision_status, audit=_build_audit(stop_reason))


def validate_boundary_audit_for_terminal_record(
    record: IncidentEvaluationRecord,
    audit: ExecutionBoundaryAudit | None,
    *,
    expected_thread_id: str | None = None,
) -> None:
    """M7 final integrity closure, Fix 3: the single comprehensive gate a
    caller must run, per incident, before ever computing metrics or
    finalizing a run. Supersedes the narrower
    `live_runner.assert_no_boundary_violations()`, which only checked
    forbidden-node names -- that alone is not sufficient (it says nothing
    about a safety-cap/unexpected-end audit paired with a record that looks
    successful, or about incident/thread-ID mismatches).

    Raises `BoundaryValidationError` if:
      * `audit` is `None` (missing boundary audit sidecar).
      * `audit.stop_reason` is in `FATAL_BOUNDARY_STOP_REASONS` -- always
        fatal, regardless of whether `record.evaluation_errors` happens to be
        non-empty already.
      * `record.evaluation_errors` is empty (i.e. the record looks like a
        normal, successfully-scored terminal record) but `audit.stop_reason`
        is not in `SUCCESSFUL_BOUNDARY_STOP_REASONS`.
      * `audit.incident_id != record.incident_id`.
      * `expected_thread_id` is supplied and `audit.thread_id != expected_thread_id`.
      * `audit.forbidden_nodes_observed` is non-empty.
    """
    if audit is None:
        raise BoundaryValidationError(f"incident {record.incident_id!r}: missing boundary audit sidecar -- refusing to finalize.")

    if audit.incident_id != record.incident_id:
        raise BoundaryValidationError(
            f"incident {record.incident_id!r}: boundary audit incident_id {audit.incident_id!r} does not match the record."
        )

    if expected_thread_id is not None and audit.thread_id != expected_thread_id:
        raise BoundaryValidationError(
            f"incident {record.incident_id!r}: boundary audit thread_id {audit.thread_id!r} does not match the "
            f"expected thread_id {expected_thread_id!r}."
        )

    if audit.forbidden_nodes_observed:
        raise BoundaryValidationError(
            f"incident {record.incident_id!r}: boundary audit observed forbidden node(s) {audit.forbidden_nodes_observed}."
        )

    if audit.stop_reason in FATAL_BOUNDARY_STOP_REASONS:
        raise BoundaryValidationError(
            f"incident {record.incident_id!r}: boundary audit stop_reason {audit.stop_reason!r} is always fatal and "
            "must block finalization of the entire run."
        )

    if not record.evaluation_errors and audit.stop_reason not in SUCCESSFUL_BOUNDARY_STOP_REASONS:
        raise BoundaryValidationError(
            f"incident {record.incident_id!r}: record has no evaluation_errors (looks successful) but boundary audit "
            f"stop_reason {audit.stop_reason!r} is not one of {sorted(SUCCESSFUL_BOUNDARY_STOP_REASONS)}."
        )
