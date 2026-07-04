import os

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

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

_checkpoint_context = None


def build_checkpointer():
    redis_url = os.getenv("REDIS_URL", "")
    if not redis_url:
        return InMemorySaver()

    from langgraph.checkpoint.redis import RedisSaver

    global _checkpoint_context
    _checkpoint_context = RedisSaver.from_conn_string(redis_url)
    saver = _checkpoint_context.__enter__()
    saver.setup()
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
    builder.add_node("triage", triage_node)
    builder.add_node("retrieve_context", retrieve_context_node)
    builder.add_node("plan_investigation", plan_investigation_node)
    builder.add_node("gather_evidence", gather_evidence_node)
    builder.add_node("hypothesis_generator", hypothesis_generator_node)
    builder.add_node("evidence_validator", evidence_validator_node)
    builder.add_node("confidence_scorer", confidence_scorer_node)
    builder.add_node("propose_action", propose_action_node)
    builder.add_node("define_recovery_criteria", define_recovery_criteria_node)
    builder.add_node("human_approval", human_approval_gate_node)
    builder.add_node("execute_report", execute_report_node)
    builder.add_node("verify_recovery", verify_recovery_node)
    builder.add_node("draft_postmortem", draft_postmortem_node)
    builder.add_node("update_knowledge_base", update_knowledge_base_node)

    builder.add_edge(START, "triage")
    builder.add_edge("triage", "retrieve_context")
    builder.add_edge("retrieve_context", "plan_investigation")
    builder.add_edge("plan_investigation", "gather_evidence")
    builder.add_edge("gather_evidence", "hypothesis_generator")
    builder.add_edge("hypothesis_generator", "evidence_validator")
    builder.add_edge("evidence_validator", "confidence_scorer")
    builder.add_conditional_edges("confidence_scorer", route_after_confidence, {"gather_evidence": "gather_evidence", "propose_action": "propose_action"})
    builder.add_conditional_edges("propose_action", route_after_action_proposal, {"define_recovery_criteria": "define_recovery_criteria", "execute_report": "execute_report"})
    builder.add_conditional_edges("define_recovery_criteria", route_after_recovery_criteria, {"human_approval": "human_approval", "execute_report": "execute_report"})
    builder.add_edge("human_approval", "execute_report")
    builder.add_edge("execute_report", "verify_recovery")
    builder.add_edge("verify_recovery", "draft_postmortem")
    builder.add_edge("draft_postmortem", "update_knowledge_base")
    builder.add_edge("update_knowledge_base", END)
    return builder.compile(checkpointer=checkpointer)


graph = build_graph()
