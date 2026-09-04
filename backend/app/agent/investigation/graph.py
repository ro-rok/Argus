import os

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphInterrupt
from langgraph.graph import END, START, StateGraph

from app.agent.investigation.event_payloads import get_event_emitter
from app.agent.investigation.nodes import (
    confidence_scorer_node,
    define_recovery_criteria_node,
    draft_postmortem_node,
    evidence_validator_node,
    execute_report_node,
    gather_evidence_node,
    human_approval_gate_node,
    hypothesis_generator_node,
    plan_investigation_node,
    propose_action_node,
    retrieve_context_node,
    triage_node,
    update_knowledge_base_node,
    verify_recovery_node,
)
from app.agent.investigation.routing import route_after_action_proposal, route_after_confidence, route_after_recovery_criteria
from app.agent.investigation.state import IncidentState

# M10.0: nodes that need `config` forwarded into the node body itself (not
# just the generic instrument_node() wrapper below) because they emit their
# own sub-node events -- gather_evidence emits tool.call.*/evidence.recorded
# for each tool call, retrieve_context emits evidence.recorded for each
# retrieved chunk. See app/agent/investigation/event_payloads.py.
_FORWARD_CONFIG_NODE_NAMES = frozenset({"gather_evidence", "retrieve_context"})


def instrument_node(node_name: str, fn):
    """Wraps a real node function with node.started/node.completed/node.failed
    event emission at the actual execution boundary, without changing the
    node function's own behavior or return value. A no-op (NullEventEmitter)
    when the caller's config carries no event repository -- see
    event_payloads.get_event_emitter()'s byte-identical-by-default guarantee.

    `GraphInterrupt` (raised internally by `langgraph.types.interrupt()`,
    e.g. inside human_approval_gate_node) is explicitly passed through
    WITHOUT emitting node.failed or node.completed -- it is LangGraph's own
    pause-for-approval control flow, not a node failure. On resume,
    LangGraph re-invokes the node function from its start, so node.started
    legitimately fires a second time for a node that was interrupted and
    later resumed; no node.completed/failed is ever emitted for the paused
    attempt. This is documented, honest behavior, not a bug -- see the
    M10.0 entry in docs/progress-notes.md.
    """

    forward_config = node_name in _FORWARD_CONFIG_NODE_NAMES

    def wrapped(state, config=None):
        emitter = get_event_emitter(config)
        emitter.emit_node_started(node_name, state)
        try:
            result = fn(state, config) if forward_config else fn(state)
        except GraphInterrupt:
            raise
        except Exception as error:
            emitter.emit_node_failed(node_name, error)
            raise
        emitter.emit_node_completed(node_name, state, result)
        return result

    wrapped.__name__ = node_name
    return wrapped


def route_after_action_proposal_instrumented(state, config=None):
    """M10.0: route_after_action_proposal (routing.py, unmodified) plus a
    single node.skipped emission for the one meaningful forward branch not
    taken -- define_recovery_criteria is never reached when no remediation
    action is required. route_after_confidence is deliberately NOT
    instrumented this way: its "gather_evidence" branch is a loop-continue
    decision, not a skip (gather_evidence may already have run 1-3 times),
    and emitting node.skipped there would misleadingly imply it never ran."""
    destination = route_after_action_proposal(state)
    if destination == "execute_report":
        get_event_emitter(config).emit_node_skipped("define_recovery_criteria", "action_not_required")
    return destination


def route_after_recovery_criteria_instrumented(state, config=None):
    """M10.0: route_after_recovery_criteria (routing.py, unmodified) plus a
    single node.skipped emission -- human_approval is never reached when the
    recovery baseline/threshold could not be resolved."""
    destination = route_after_recovery_criteria(state)
    if destination == "execute_report":
        get_event_emitter(config).emit_node_skipped("human_approval", "recovery_baseline_capture_failed")
    return destination

_checkpoint_context = None


def build_checkpointer():
    redis_url = os.getenv("REDIS_URL", "")
    if not redis_url:
        return InMemorySaver()

    from langgraph.checkpoint.redis import RedisSaver

    global _checkpoint_context
    _checkpoint_context = RedisSaver.from_conn_string(redis_url)
    saver = _checkpoint_context.__enter__()
    try:
        saver.setup()
    except Exception as error:  # noqa: BLE001
        # saver.setup() creates the RediSearch indexes (checkpoint,
        # checkpoint_blobs, checkpoint_writes). It is meant to be idempotent,
        # but some langgraph-checkpoint-redis versions call
        # FT.CREATE ... (overwrite=False) and re-raise when the index already
        # exists from a prior deploy -- redisvl surfaces this as
        # RedisSearchError "SEARCH_INDEX_EXISTS Index already exists". The
        # indexes are already in place in that case, so treat it as success;
        # anything else is a real connection/config failure and must bubble up.
        if "already exists" not in str(error).lower():
            raise
    return saver


checkpointer = build_checkpointer()

APPROVED_NODES = [
    "triage",
    "retrieve_context",
    "plan_investigation",
    "gather_evidence",
    "hypothesis_generator",
    "evidence_validator",
    "confidence_scorer",
    "propose_action",
    "define_recovery_criteria",
    "human_approval",
    "execute_report",
    "verify_recovery",
    "draft_postmortem",
    "update_knowledge_base",
]

APPROVED_EDGES = [
    ("__start__", "triage"),
    ("triage", "retrieve_context"),
    ("retrieve_context", "plan_investigation"),
    ("plan_investigation", "gather_evidence"),
    ("gather_evidence", "hypothesis_generator"),
    ("hypothesis_generator", "evidence_validator"),
    ("evidence_validator", "confidence_scorer"),
    ("human_approval", "execute_report"),
    ("execute_report", "verify_recovery"),
    ("verify_recovery", "draft_postmortem"),
    ("draft_postmortem", "update_knowledge_base"),
    ("update_knowledge_base", "__end__"),
]

APPROVED_CONDITIONAL_EDGES = {
    "confidence_scorer": {"gather_evidence": "gather_evidence", "propose_action": "propose_action"},
    "propose_action": {"define_recovery_criteria": "define_recovery_criteria", "execute_report": "execute_report"},
    "define_recovery_criteria": {"human_approval": "human_approval", "execute_report": "execute_report"},
}


def build_graph():
    builder = StateGraph(IncidentState)
    builder.add_node("triage", instrument_node("triage", triage_node))
    builder.add_node("retrieve_context", instrument_node("retrieve_context", retrieve_context_node))
    builder.add_node("plan_investigation", instrument_node("plan_investigation", plan_investigation_node))
    builder.add_node("gather_evidence", instrument_node("gather_evidence", gather_evidence_node))
    builder.add_node("hypothesis_generator", instrument_node("hypothesis_generator", hypothesis_generator_node))
    builder.add_node("evidence_validator", instrument_node("evidence_validator", evidence_validator_node))
    builder.add_node("confidence_scorer", instrument_node("confidence_scorer", confidence_scorer_node))
    builder.add_node("propose_action", instrument_node("propose_action", propose_action_node))
    builder.add_node("define_recovery_criteria", instrument_node("define_recovery_criteria", define_recovery_criteria_node))
    builder.add_node("human_approval", instrument_node("human_approval", human_approval_gate_node))
    builder.add_node("execute_report", instrument_node("execute_report", execute_report_node))
    builder.add_node("verify_recovery", instrument_node("verify_recovery", verify_recovery_node))
    builder.add_node("draft_postmortem", instrument_node("draft_postmortem", draft_postmortem_node))
    builder.add_node("update_knowledge_base", instrument_node("update_knowledge_base", update_knowledge_base_node))

    builder.add_edge(START, "triage")
    builder.add_edge("triage", "retrieve_context")
    builder.add_edge("retrieve_context", "plan_investigation")
    builder.add_edge("plan_investigation", "gather_evidence")
    builder.add_edge("gather_evidence", "hypothesis_generator")
    builder.add_edge("hypothesis_generator", "evidence_validator")
    builder.add_edge("evidence_validator", "confidence_scorer")
    builder.add_conditional_edges("confidence_scorer", route_after_confidence, {"gather_evidence": "gather_evidence", "propose_action": "propose_action"})
    builder.add_conditional_edges(
        "propose_action", route_after_action_proposal_instrumented, {"define_recovery_criteria": "define_recovery_criteria", "execute_report": "execute_report"}
    )
    builder.add_conditional_edges(
        "define_recovery_criteria", route_after_recovery_criteria_instrumented, {"human_approval": "human_approval", "execute_report": "execute_report"}
    )
    builder.add_edge("human_approval", "execute_report")
    builder.add_edge("execute_report", "verify_recovery")
    builder.add_edge("verify_recovery", "draft_postmortem")
    builder.add_edge("draft_postmortem", "update_knowledge_base")
    builder.add_edge("update_knowledge_base", END)
    return builder.compile(checkpointer=checkpointer)


graph = build_graph()
