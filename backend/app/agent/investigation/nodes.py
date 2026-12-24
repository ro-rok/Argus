import hashlib
import json
import time

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.types import interrupt

from app.agent.investigation.causal_grounding import (
    GROUNDING_CONTRACT_VERSION,
    collect_evidence_ids,
    validate_causal_grounding,
    validate_causal_grounding_v3,
)
from app.agent.investigation.causal_prompt_v4 import (
    CAUSAL_PROMPT_VERSION,
    StructuredCausalHypothesisV4,
    build_causal_hypothesis_prompt_v4,
)
from app.agent.investigation.causal_schemas import (
    STRUCTURED_CAUSAL_SCHEMA_VERSION,
    STRUCTURED_CAUSAL_SCHEMA_VERSION_V3,
    StructuredCausalContractMetadata,
    StructuredCausalHypothesis,
    StructuredCausalHypothesisV3,
    structured_causal_hypothesis_v3_to_dict,
)
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2, build_tool_evidence_id
from app.agent.investigation.event_payloads import get_event_emitter
from app.agent.investigation.retrieval_router import add_trusted_postmortem, retrieve_context_chunks
from app.agent.investigation.schemas import ActionDecision, EvidenceValidationResult, HypothesisResult, RecoveryCriteria, TriageResult
from app.agent.investigation.semantic_grounding import SEMANTIC_GROUNDING_CONTRACT_VERSION, validate_semantic_grounding_v3
from app.agent.investigation.state import IncidentState
from app.agent.investigation.tool_query_contract import SEARCH_LOGS_QUERY_CONTRACT_TEXT, build_contract_rejection_message, validate_tool_query_contract
from app.agent.investigation.tools import SIMULATED_INFRA_STATE, TOOLS, TOOLS_BY_NAME
from app.core.config import get_settings
from app.domain.confidence import score_confidence
from app.domain.memory_policy import memory_write_policy
from app.domain.observation import EMPTY, FAILED, REJECTED, classify_evidence, classify_tool_evidence, unobserved_claims
from app.domain.recovery import (
    READ_ONLY_VERIFICATION_TOOLS,
    build_metric_observation,
    evaluate_recovery,
    extract_comparable_value,
    resolve_recovery_threshold,
)
from app.providers.llm.groq import llm_client
from app.providers.llm.routing import one_tool_call_per_turn

# M9.7: unsupported/contradicted evidence on either of these two fields must
# never positively justify an automated remediation action -- see
# propose_action_node's fail-closed override and Phase I of the M9.7 spec.
# symptom_component/dependency_or_resource/causal_consequence are secondary:
# a diagnosis can still escalate correctly even if only, say,
# dependency_or_resource is semantically weak, so they do not gate here.
REMEDIATION_GATING_SEMANTIC_FIELDS = ("root_cause_component", "failure_mechanism")

INCIDENT_HISTORY: list[dict] = []


def format_context(chunks: list[dict]) -> str:
    return "\n\n".join(f"[{c['section']}] {c['text']}" for c in chunks) or "(no runbook context retrieved)"


_EVIDENCE_MARKERS = {
    FAILED: " [FAILED - nothing was observed]",
    REJECTED: " [REJECTED - the query never ran]",
    EMPTY: " [NO MATCHING DATA - not evidence that anything happened]",
}

RUNBOOK_LABEL = "Runbook context (general guidance written in advance, not observations of this incident):"


# A search returns up to 50 lines. A few of those in one prompt exceed the size a
# single request may have on Groq's free tier, and the run ends with no answer.
MAX_LOG_LINES_IN_PROMPT = 8


def _prompt_result(result):
    lines = result.get("log_lines") if isinstance(result, dict) else None
    if not lines or len(lines) <= MAX_LOG_LINES_IN_PROMPT:
        return result
    return {
        **result,
        "log_lines": lines[:MAX_LOG_LINES_IN_PROMPT],
        "log_lines_not_shown": len(lines) - MAX_LOG_LINES_IN_PROMPT,
    }


def format_evidence(evidence: list[dict]) -> str:
    if not evidence:
        return "(no tool evidence gathered yet)"
    return "\n".join(
        f"- {e['tool']}({e['args']}) -> {json.dumps(_prompt_result(e['result']))}" + _EVIDENCE_MARKERS.get(classify_tool_evidence(e), "")
        for e in evidence
    )


def invoke_structured(schema, prompt: str, degrade_to: dict, node_name: str = ""):
    last_error = None
    for attempt in range(2):
        message = prompt if attempt == 0 else f"{prompt}\n\nPrevious structured-output validation failed: {last_error}\nRespond again with the required schema."
        try:
            return llm_client.invoke_structured(schema=schema, messages=message), False
        except Exception as error:
            last_error = error
    return schema(**degrade_to), True


def triage_node(state: IncidentState) -> dict:
    prompt = f"""You are the triage step of an SRE investigation agent.

Alert: {state['alert_text']}
Service: {state['service']}
Symptoms:
{chr(10).join(f'- {s}' for s in state['symptoms'])}

Classify this incident with severity, alert_type, and key_entities.
"""
    result, _ = invoke_structured(TriageResult, prompt, {"severity": "P2", "alert_type": "unknown", "key_entities": []}, "triage")
    return {"severity": result.severity, "entities": {"alert_type": result.alert_type, "key_entities": result.key_entities}}


def retrieve_context_node(state: IncidentState, config=None) -> dict:
    query = state["alert_text"] + "\n" + "\n".join(state["symptoms"])
    chunks = retrieve_context_chunks(query, service=state["service"], k=3)
    # M7.4B: a stable evidence ID for each retrieved chunk, derived from its
    # already-stable `doc_id` -- survives graph-state serialization, Redis
    # checkpointing, Mongo persistence, and evaluation-record construction,
    # since `doc_id` already does.
    for chunk in chunks:
        chunk["evidence_id"] = f"retrieval:{chunk.get('doc_id', '')}"
    # M10.0: retrieval is a real evidence source alongside tool calls -- each
    # retrieved chunk gets its own evidence.recorded event, a no-op unless
    # `config` carries a real event repository (see get_event_emitter()).
    emitter = get_event_emitter(config)
    for chunk in chunks:
        emitter.emit_evidence_recorded(
            evidence_id=chunk["evidence_id"],
            evidence_kind="retrieval",
            source_name=chunk.get("section", ""),
            status="ok",
            safe_summary=chunk.get("section"),
            node_name="retrieve_context",
        )
    return {"retrieved_chunks": chunks}


MAX_TOOL_CALLS_PER_ROUND = 4
INVESTIGATION_GUIDANCE_VERSION = "ARGUS_INVESTIGATION_GUIDANCE_V2"
INVESTIGATION_GUIDANCE = (
    "Measure before you explain: first use query_metrics for the alerting service and for the services it "
    "calls (error_rate, then latency or utilization). Runbooks describe past incidents, so do not search for "
    "a cause only because a runbook mentions it; search for values the logs actually contain, such as a "
    "status code or `error`. When a search matches nothing, pick your next query from the hints it returned."
)


def plan_investigation_node(state: IncidentState) -> dict:
    # M8.10: tool-use instructions only -- the search_logs query-syntax
    # contract, so the query-generating LLM knows this tool's semantics on
    # every gather_evidence round (this SystemMessage persists in
    # state["messages"] across rounds). Causal-diagnosis instructions
    # (build_causal_hypothesis_prompt/_v3, in hypothesis_generator_node) are
    # a completely separate prompt-construction path and are untouched by
    # this milestone.
    system = SystemMessage(content=(
        "You are Argus, an SRE investigation agent. You have three tools available: "
        "query_metrics, search_logs, and list_recent_deploys. Gather concrete evidence before committing to a root-cause hypothesis.\n\n"
        f"{INVESTIGATION_GUIDANCE}\n\n"
        f"{SEARCH_LOGS_QUERY_CONTRACT_TEXT}"
    ))
    human = HumanMessage(content=f"""Incident under investigation:

Alert: {state['alert_text']}
Service: {state['service']}
Severity: {state.get('severity', 'unknown')}
Symptoms:
{chr(10).join(f'- {s}' for s in state['symptoms'])}

Relevant runbook context:
{format_context(state['retrieved_chunks'])}
""")
    response = llm_client.invoke([system, human, HumanMessage(content="In 2-3 bullet points, name which tools, if any, you plan to call and why.")])
    return {"investigation_plan": response.content, "messages": [system, human]}


def _tool_call_already_run(call: dict, evidence: list[dict]) -> dict | None:
    """The earlier observation of exactly this call, if there is one."""
    normalized_args = json.dumps(call["args"], sort_keys=True)
    return next(
        (e for e in evidence if e["tool"] == call["name"] and json.dumps(e["args"], sort_keys=True) == normalized_args),
        None,
    )


def gather_evidence_node(state: IncidentState, config=None) -> dict:
    round_num = state.get("evidence_rounds", 0)
    if round_num >= 3:
        return {}
    emitter = get_event_emitter(config)

    new_messages = []
    if round_num == 0:
        new_messages.append(HumanMessage(content=f"Investigation plan:\n{state['investigation_plan']}\n\nCall whichever tools will help confirm or rule out a root cause."))
    else:
        gap_text = "\n".join(f"- {g}" for g in state.get("missing_evidence", [])) or "(none specified)"
        new_messages.append(HumanMessage(content=f"Current missing evidence:\n{gap_text}\n\nSelect tools specifically to close the current evidence gaps."))

    new_evidence = []
    # M7.4B/M7.4 final closure Item 3: stable, monotonic, incident-namespaced
    # evidence IDs -- derived from the running length of the accumulated
    # evidence list (never collide across rounds or retries) plus the
    # incident's own actual state ID (never an LLM response, a prompt field,
    # or a reconstructed default), stored directly inside the
    # already-persisted `evidence` list entries.
    next_observation_index = len(state.get("evidence", []))
    # A model that can only ask for one tool at a time is asked again, so a
    # round gathers as much as it did when one reply could hold several calls.
    turns = MAX_TOOL_CALLS_PER_ROUND if one_tool_call_per_turn() else 1
    for _ in range(turns):
        response = llm_client.invoke_with_tools(messages=state["messages"] + new_messages, tools=TOOLS)
        # A follow-up reply with nothing new in it is dropped, not recorded.
        if new_evidence and all(_tool_call_already_run(call, state.get("evidence", []) + new_evidence) for call in response.tool_calls):
            break
        new_messages.append(response)
        gathered_before = len(new_evidence)
        for call in response.tool_calls:
            duplicate = _tool_call_already_run(call, state.get("evidence", []) + new_evidence)
            if duplicate is not None:
                new_messages.append(ToolMessage(content=f"Duplicate call skipped - prior result: {json.dumps(duplicate['result'])}", tool_call_id=call["id"]))
                continue
            evidence_id = build_tool_evidence_id(state["incident_id"], call["name"], next_observation_index)
            next_observation_index += 1
            emitter.emit_tool_call_started(call["name"], call["args"])

            # M8.10: deterministic ARGUS_TOOL_QUERY_CONTRACT_V2 enforcement,
            # immediately before provider invocation. A syntactically invalid
            # query (e.g. boolean "A OR B" text a literal-substring-only
            # provider can never match -- see REAL-INC-002's forensic finding)
            # is rejected here and never reaches TOOLS_BY_NAME[...].invoke();
            # the provider is never called for it, and no query is ever
            # silently rewritten. The rejection is instead reported back into
            # this same evidence loop so the agent can retry.
            contract_result = validate_tool_query_contract(call["name"], call["args"])
            if not contract_result.valid:
                rejection_result = {
                    "status": "tool_query_contract_rejected",
                    "contract_version": contract_result.contract_version,
                    "tool_name": contract_result.tool_name,
                    "violations": contract_result.violations,
                    # Raw here in memory (never a second persistence path): the
                    # existing bounded/scrubbed evidence-trace builder
                    # (chaos.real_incident.evidence_trace.build_evidence_trace())
                    # already scrubs and truncates this entire `result` dict,
                    # this field included, whenever a completed incident's
                    # evidence is persisted onto a RealIncidentRunArtifact.
                    "bounded_scrubbed_original_args": call["args"],
                    "message": build_contract_rejection_message(contract_result),
                }
                new_evidence.append({
                    "tool": call["name"],
                    "args": call["args"],
                    "result": rejection_result,
                    "status": "tool_query_contract_rejected",
                    "evidence_id": evidence_id,
                })
                new_messages.append(ToolMessage(content=json.dumps(rejection_result), tool_call_id=call["id"]))
                emitter.emit_tool_call_rejected(call["name"], call["args"], contract_result, evidence_id)
                emitter.emit_evidence_recorded(evidence_id, "tool", call["name"], "tool_query_contract_rejected", rejection_result["message"])
                continue

            try:
                result = TOOLS_BY_NAME[call["name"]].invoke(call["args"])
                new_evidence.append({"tool": call["name"], "args": call["args"], "result": result, "status": "ok", "evidence_id": evidence_id})
                new_messages.append(ToolMessage(content=json.dumps(result), tool_call_id=call["id"]))
                emitter.emit_tool_call_completed(call["name"], call["args"], result, evidence_id)
                emitter.emit_evidence_recorded(evidence_id, "tool", call["name"], "ok", f"{call['name']} completed")
            except Exception as error:
                error_result = {"error": str(error)}
                new_evidence.append({"tool": call["name"], "args": call["args"], "result": error_result, "status": "failed", "evidence_id": evidence_id})
                new_messages.append(ToolMessage(content=json.dumps(error_result), tool_call_id=call["id"]))
                emitter.emit_tool_call_failed(call["name"], call["args"], error, evidence_id)
                emitter.emit_evidence_recorded(evidence_id, "tool", call["name"], "failed", str(error))
        if len(response.tool_calls) != 1 or len(new_evidence) == gathered_before:
            break

    return {"messages": new_messages, "evidence": state.get("evidence", []) + new_evidence, "evidence_rounds": round_num + 1}


def invoke_structured_causal_hypothesis(prompt: str) -> tuple[StructuredCausalHypothesis | None, str]:
    """M7.4A bounded-retry structured causal-hypothesis generation. Unlike
    `invoke_structured()`, this never fabricates a degraded default on
    failure -- filling every field with a placeholder would violate the
    fail-closed contract (`StructuredCausalHypothesis` must never contain
    invented values). On failure after retries, returns `(None,
    "generation_failed")` instead."""
    last_error = None
    for attempt in range(2):
        message = prompt if attempt == 0 else f"{prompt}\n\nPrevious structured-output validation failed: {last_error}\nRespond again with the required schema."
        try:
            return llm_client.invoke_structured(schema=StructuredCausalHypothesis, messages=message), "ok"
        except Exception as error:
            last_error = error
    return None, "generation_failed"


def build_causal_hypothesis_prompt(prompt: str, available_evidence_ids: set[str]) -> str:
    """M7.4 final contract consistency closure, Item 1: the structured-causal
    portion of the hypothesis-generation prompt, aligned with the strict
    `ARGUS_CAUSAL_GROUNDING_V2` validator (`causal_grounding.py`) -- a
    populated primary assertion requires an explicit "supports" reference;
    "context" alone (the old, now-incorrect instruction) can never ground one.
    Extracted as a pure function so its exact contract wording can be tested
    directly, without invoking any LLM."""
    return f"""{prompt}
Available evidence IDs you may cite in evidence_references (use exactly these strings -- never invent new ones):
{sorted(available_evidence_ids)}

Populate a structured causal hypothesis. affected_component, failure_mechanism, and causal_consequence are
required; triggering_change_or_condition and dependency_or_resource are optional -- omit a field entirely
(do not include it with an empty value) when no supporting evidence exists for it.

For every populated primary causal field (affected_component, failure_mechanism, a populated
triggering_change_or_condition, a populated dependency_or_resource, causal_consequence), include at least
one evidence reference from the list above whose relationship is "supports". A "context" reference may
supplement support but cannot ground the field by itself, and a "contradicts" reference never counts as
support for a primary field.

Each alternative hypothesis must cite at least one known evidence reference. A "contradicts" reference is
allowed there when it explains why that alternative was deprioritized -- it does not mean the contradicted
alternative is the chosen root cause.

Use only the exact evidence IDs listed above. Never invent an evidence ID.
"""


def build_causal_hypothesis_prompt_v3(prompt: str, available_evidence_ids: set[str]) -> str:
    """M8.8 Causal Contract V3 prompt (see `causal_schemas.py`'s V3 section
    docstring for the M8.7 REAL-INC-001 motivation) -- explicitly defines
    `symptom_component` vs `root_cause_component`, with one worked
    dependency-failure example and one worked self-contained-failure example,
    replacing the single, undefined `affected_component` V2 asks for. Every
    evidence-reference/grounding instruction below is preserved verbatim from
    `build_causal_hypothesis_prompt()` (V2, unmodified) -- same "supports"
    requirement, same alternative-hypothesis rule, same "never invent an
    evidence ID" rule: grounding semantics are unchanged, only the causal
    field ontology is clarified. Extracted as a pure function, exactly like
    its V2 sibling, so its exact wording is directly testable without
    invoking an LLM."""
    return f"""{prompt}
Available evidence IDs you may cite in evidence_references (use exactly these strings -- never invent new ones):
{sorted(available_evidence_ids)}

Populate a structured causal hypothesis using TWO DISTINCT component fields -- do not conflate them
and do not overload either one with the other's meaning:

- symptom_component: the service/component that raised the alert or shows the
  user-visible symptoms (often the service named in "Service:" above). This may or may not
  be the service that actually failed.
- root_cause_component: the service/component/resource believed to be the actual
  failed or degraded cause of the incident. Do NOT place the alerting/symptom service
  here unless it is itself the actual failed component -- name the real downstream
  cause when the evidence points to one.

Example (dependency failure): checkout-service alerts on a 5xx spike, but the
evidence shows payment-service is unreachable or erroring while checkout-service's
own code and infrastructure are healthy. Here symptom_component=checkout-service,
root_cause_component=payment-service, and dependency_or_resource describes
checkout-service's dependency on payment-service.

Example (self-contained failure): a service alerts on its own resource exhaustion
with no downstream dependency involved at all. Here symptom_component and
root_cause_component are the SAME service.

symptom_component, root_cause_component, failure_mechanism, and causal_consequence are
required; triggering_change_or_condition and dependency_or_resource are optional --
omit a field entirely (do not include it with an empty value) when no supporting
evidence exists for it.

For every populated primary causal field (symptom_component, root_cause_component,
failure_mechanism, a populated triggering_change_or_condition, a populated
dependency_or_resource, causal_consequence), include at least one evidence reference
from the list above whose relationship is "supports". A "context" reference may
supplement support but cannot ground the field by itself, and a "contradicts"
reference never counts as support for a primary field.

Each alternative hypothesis must cite at least one known evidence reference. A
"contradicts" reference is allowed there when it explains why that alternative was
deprioritized -- it does not mean the contradicted alternative is the chosen root
cause.

Use only the exact evidence IDs listed above. Never invent an evidence ID.
"""


def invoke_structured_causal_hypothesis_v3(
    prompt: str, schema: type[StructuredCausalHypothesisV3] = StructuredCausalHypothesisV3
) -> tuple[StructuredCausalHypothesisV3 | None, str]:
    """M8.8: additive sibling of `invoke_structured_causal_hypothesis()` (V2,
    unmodified) -- identical bounded-retry, fail-closed contract (never
    fabricates a degraded default; returns `(None, "generation_failed")`
    after retries instead), targeting the V3 schema."""
    last_error = None
    for attempt in range(2):
        message = prompt if attempt == 0 else f"{prompt}\n\nPrevious structured-output validation failed: {last_error}\nRespond again with the required schema."
        try:
            return llm_client.invoke_structured(schema=schema, messages=message), "ok"
        except Exception as error:
            last_error = error
    return None, "generation_failed"


def _prompt_trace(schema_version: str, prompt_text: str) -> dict:
    """M8.8 Part B: captures a prompt's identity (schema version, SHA-256
    hash, character/byte length) WITHOUT ever persisting the prompt text
    itself -- see `chaos.real_incident.evidence_trace`'s module docstring for
    the "never persist unbounded raw prompts" requirement this exists to
    satisfy. Pure function, no I/O."""
    encoded = prompt_text.encode("utf-8")
    return {
        "schema_version": schema_version,
        "prompt_sha256": hashlib.sha256(encoded).hexdigest(),
        "prompt_length_chars": len(prompt_text),
        "prompt_length_bytes": len(encoded),
    }


def hypothesis_generator_node(state: IncidentState) -> dict:
    prompt = f"""Propose the root-cause explanation that best fits the context and evidence.

Alert: {state['alert_text']}
Service: {state['service']}
{RUNBOOK_LABEL}
{format_context(state['retrieved_chunks'])}
Tool evidence:
{format_evidence(state['evidence'])}
"""
    degrade = {"root_cause": "Investigation could not produce a structured hypothesis after retries; manual review required.", "supporting_evidence": []}
    result, degraded = invoke_structured(HypothesisResult, prompt, degrade, "hypothesis_generator")
    history_entry = {"round": state.get("evidence_rounds", 0), "hypothesis": result.root_cause}

    available_evidence_ids = collect_evidence_ids(state)
    causal_prompt = build_causal_hypothesis_prompt(prompt, available_evidence_ids)
    structured_hypothesis, structured_status = invoke_structured_causal_hypothesis(causal_prompt)
    grounding_errors: list[str] = []
    contract_metadata = StructuredCausalContractMetadata(
        structured_causal_schema_version=STRUCTURED_CAUSAL_SCHEMA_VERSION,
        grounding_contract_version=GROUNDING_CONTRACT_VERSION,
        evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    if structured_hypothesis is not None:
        grounding_errors = validate_causal_grounding(
            structured_hypothesis, available_evidence_ids=available_evidence_ids, incident_id=state.get("incident_id", ""),
            evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
        )
        if grounding_errors:
            structured_status = "grounding_invalid"

    # M8.8 Part A: additive Causal Contract V3 generation -- a second,
    # parallel structured-output call, never a replacement for the V2 call
    # above (which is completely unmodified up to this point). See
    # `causal_schemas.py`'s V3 section docstring for the M8.7 motivation.
    # V4 wording on the V3 field set: see causal_prompt_v4.
    causal_prompt_v3 = build_causal_hypothesis_prompt_v4(prompt, available_evidence_ids)
    structured_hypothesis_v3, structured_status_v3 = invoke_structured_causal_hypothesis_v3(
        causal_prompt_v3, StructuredCausalHypothesisV4
    )
    grounding_errors_v3: list[str] = []
    contract_metadata_v3 = StructuredCausalContractMetadata(
        structured_causal_schema_version=STRUCTURED_CAUSAL_SCHEMA_VERSION_V3,
        grounding_contract_version=GROUNDING_CONTRACT_VERSION,
        evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    structured_hypothesis_v3_dict = None
    if structured_hypothesis_v3 is not None:
        grounding_errors_v3 = validate_causal_grounding_v3(
            structured_hypothesis_v3, available_evidence_ids=available_evidence_ids, incident_id=state.get("incident_id", ""),
            evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
        )
        if grounding_errors_v3:
            structured_status_v3 = "grounding_invalid"
        structured_hypothesis_v3_dict = structured_causal_hypothesis_v3_to_dict(structured_hypothesis_v3)

    # M9.7: ARGUS_CAUSAL_GROUNDING_V3 (semantic claim-evidence support) --
    # additive, opt-in (Settings.semantic_grounding_v3_enabled, default
    # False), computed alongside (never instead of) the structural V2/V3
    # grounding above. Every existing caller/test that does not explicitly
    # enable this flag sees byte-identical behavior -- this block is a
    # no-op unless the operator opts in.
    semantic_grounding_v3 = None
    semantic_grounding_status_v3 = "skipped_disabled"
    if structured_hypothesis_v3 is not None:
        if get_settings().semantic_grounding_v3_enabled:
            semantic_grounding_result = validate_semantic_grounding_v3(
                structured_hypothesis_v3, evidence=state.get("evidence", []), retrieved_chunks=state.get("retrieved_chunks", []),
                incident_id=state.get("incident_id", ""), available_evidence_ids=available_evidence_ids,
                evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2, judge_enabled=True,
            )
            semantic_grounding_v3 = semantic_grounding_result.model_dump(mode="json")
            semantic_grounding_status_v3 = "ok"
    else:
        semantic_grounding_status_v3 = "skipped_no_v3_hypothesis"

    # M8.8 Part B: prompt identity (hash/length only, never the prompt text
    # itself) for both contract versions, so a future run artifact can prove
    # exactly what was sent without persisting an unbounded raw prompt.
    causal_prompt_trace = {
        "v2": _prompt_trace(STRUCTURED_CAUSAL_SCHEMA_VERSION, causal_prompt),
        "v3": {**_prompt_trace(STRUCTURED_CAUSAL_SCHEMA_VERSION_V3, causal_prompt_v3), "prompt_version": CAUSAL_PROMPT_VERSION},
    }

    return {
        "hypothesis": result.root_cause,
        "citations": result.supporting_evidence,
        "hypothesis_history": state.get("hypothesis_history", []) + [history_entry],
        "hypothesis_degraded": degraded,
        "structured_causal_hypothesis": structured_hypothesis.model_dump(mode="json") if structured_hypothesis is not None else None,
        "structured_causal_status": structured_status,
        "structured_causal_grounding_errors": grounding_errors,
        "structured_causal_contract_metadata": contract_metadata.model_dump(mode="json"),
        # M8.8 additive: Causal Contract V3, generated and validated
        # alongside (never instead of) the V2 fields above.
        "structured_causal_hypothesis_v3": structured_hypothesis_v3_dict,
        "structured_causal_status_v3": structured_status_v3,
        "structured_causal_grounding_errors_v3": grounding_errors_v3,
        "structured_causal_contract_metadata_v3": contract_metadata_v3.model_dump(mode="json"),
        "causal_prompt_trace": causal_prompt_trace,
        "unobserved_claims": unobserved_claims(
            structured_hypothesis_v3_dict,
            classify_evidence(state.get("evidence", []), state.get("retrieved_chunks", [])),
        ),
        # M9.7 additive: ARGUS_CAUSAL_GROUNDING_V3 semantic result, None/
        # "skipped_disabled" unless Settings.semantic_grounding_v3_enabled.
        "structured_semantic_grounding_v3": semantic_grounding_v3,
        "structured_semantic_grounding_status_v3": semantic_grounding_status_v3,
    }


def evidence_validator_node(state: IncidentState) -> dict:
    previous_missing = set(state.get("missing_evidence", []))
    prompt = f"""Validate the hypothesis skeptically.

Hypothesis: {state['hypothesis']}
Citations: {state.get('citations', [])}
{RUNBOOK_LABEL}
{format_context(state['retrieved_chunks'])}
Tool evidence:
{format_evidence(state['evidence'])}
"""
    degrade = {
        "grounded": False,
        "sufficient": False,
        "supported_claims": [],
        "contradicted_claims": [],
        "missing_evidence": ["structured validation failed after retries - treating as insufficient"],
        "feedback": "Evidence validator structured output failed after retries; defaulting to insufficient.",
    }
    result, _ = invoke_structured(EvidenceValidationResult, prompt, degrade, "evidence_validator")
    new_missing = set(result.missing_evidence)
    progress_possible = state.get("evidence_rounds", 0) <= 1 or new_missing != previous_missing
    return {
        "grounded": result.grounded,
        "verification_feedback": result.feedback,
        "verification_sufficient": bool(result.sufficient and result.grounded),
        "supported_claims": result.supported_claims,
        "contradicted_claims": result.contradicted_claims,
        "missing_evidence": result.missing_evidence,
        "evidence_progress_possible": progress_possible,
    }


def confidence_scorer_node(state: IncidentState) -> dict:
    confidence, components = score_confidence(state)
    return {"confidence": confidence, "confidence_components": components}


def semantic_grounding_remediation_block_reason(state: IncidentState) -> str | None:
    """M9.7 Phase I remediation-safety invariant: an unsupported or
    contradicted `root_cause_component`/`failure_mechanism` assertion must
    never positively justify an automated remediation action. Returns a
    human-readable reason to force `action_required=False` when this
    incident's own `ARGUS_CAUSAL_GROUNDING_V3` result (computed by
    `hypothesis_generator_node`, only when `Settings.semantic_grounding_v3_
    enabled`) marks either gating field as anything other than `supported`
    -- `unsupported`, `contradicted`, `insufficient_evidence`, and
    `not_assessable` are ALL treated conservatively here (a validator
    failure must never be read as tacit approval). Returns `None` (no
    override) when semantic grounding was not computed for this run at
    all -- the existing `ActionDecision` LLM call remains the sole gate,
    exactly as before this milestone, so a run with the feature disabled is
    byte-identical to pre-M9.7 behavior."""
    grounding = state.get("structured_semantic_grounding_v3")
    if not grounding:
        return None
    for assertion in grounding.get("assertions", []):
        if assertion.get("assertion_field") not in REMEDIATION_GATING_SEMANTIC_FIELDS:
            continue
        status = assertion.get("semantic_support_status")
        if status != "supported":
            return (
                f"{SEMANTIC_GROUNDING_CONTRACT_VERSION}: {assertion['assertion_field']} is "
                f"'{status}' (not 'supported') -- an unsupported/contradicted/insufficiently-"
                "evidenced root cause or mechanism cannot positively justify automated remediation."
            )
    return None


def unobserved_claim_block_reason(state: IncidentState) -> str | None:
    """No automated action on a root cause or mechanism that only cites failed
    calls, empty searches or runbook text."""
    missing = state.get("unobserved_claims") or []
    if not missing:
        return None
    return f"No observed evidence supports: {', '.join(missing)}. Manual investigation required."


def propose_action_node(state: IncidentState) -> dict:
    if not state["verification_sufficient"] or state.get("hypothesis_degraded"):
        gaps = "; ".join(state.get("missing_evidence", [])) or "no further tool-derived progress possible"
        reason = "hypothesis generation degraded" if state.get("hypothesis_degraded") else f"insufficient evidence after {state['evidence_rounds']} round(s): {gaps}"
        return {"action_required": False, "proposed_action": {"type": "none", "target": "", "reasoning": ""}, "escalation_reason": reason}

    prompt = f"""Given this incident hypothesis and evidence, decide whether a concrete state-changing remediation is warranted.

Hypothesis: {state['hypothesis']}
Confidence: {state['confidence']}
Tool evidence:
{format_evidence(state['evidence'])}
"""
    degrade = {"action_required": False, "action_type": "none", "action_target": None, "reasoning": "structured output degraded - defaulting to no action."}
    result, _ = invoke_structured(ActionDecision, prompt, degrade, "propose_action")

    block_reason = None
    if result.action_required:
        block_reason = unobserved_claim_block_reason(state) or semantic_grounding_remediation_block_reason(state)
    if block_reason:
        return {"action_required": False, "proposed_action": {"type": "none", "target": "", "reasoning": ""}, "escalation_reason": block_reason}

    return {
        "action_required": result.action_required,
        "proposed_action": {"type": result.action_type, "target": result.action_target or "", "reasoning": result.reasoning},
        "escalation_reason": "",
    }


def define_recovery_criteria_node(state: IncidentState) -> dict:
    prior_metric_calls = [e for e in state["evidence"] if e["tool"] == "query_metrics" and e.get("status") != "failed"]
    prior_text = "\n".join(f"- query_metrics({e['args']}) -> {e['result']}" for e in prior_metric_calls) or "(no prior query_metrics calls)"
    prompt = f"""Define a recovery-verification observation before executing the proposed action.

Service: {state['service']}
Proposed action: {state['proposed_action']}
Hypothesis: {state['hypothesis']}
Prior metrics:
{prior_text}
"""
    degrade = {
        "tool_name": "query_metrics",
        "tool_args": {"service": state["service"], "metric": "5xx_error_rate", "minutes_back": 15},
        "comparison": "lte",
        "rationale": "Default fallback recovery observation.",
    }
    result, _ = invoke_structured(RecoveryCriteria, prompt, degrade, "define_recovery_criteria")
    criteria = result.model_dump()
    if criteria["tool_name"] not in READ_ONLY_VERIFICATION_TOOLS or criteria["tool_name"] not in TOOLS_BY_NAME:
        criteria["baseline_capture_failed"] = True
        criteria["baseline_capture_error"] = f"Recovery tool {criteria['tool_name']!r} is not permitted."
        return {"recovery_criteria": criteria}

    try:
        baseline_result = TOOLS_BY_NAME[criteria["tool_name"]].invoke(criteria["tool_args"])
        criteria["baseline_result"] = baseline_result
        criteria["baseline_value"] = extract_comparable_value(baseline_result)
        criteria["baseline_capture_failed"] = False
    except Exception as error:
        criteria["baseline_capture_failed"] = True
        criteria["baseline_capture_error"] = str(error)
        return {"recovery_criteria": criteria}

    baseline_observation = build_metric_observation(criteria["tool_name"], criteria["tool_args"], baseline_result)
    criteria["baseline_metric_semantic"] = baseline_observation.metric_semantic if baseline_observation else None
    criteria["baseline_unit"] = baseline_observation.unit if baseline_observation else ""
    resolved = resolve_recovery_threshold(state, criteria["comparison"], baseline_observation)
    criteria.update(resolved)
    if criteria["threshold"] is None:
        criteria["baseline_capture_failed"] = True
        criteria["baseline_capture_error"] = "No reliable recovery threshold could be resolved."
    return {"recovery_criteria": criteria}


def human_approval_gate_node(state: IncidentState) -> dict:
    decision = interrupt({
        "question": "Approve the proposed remediation action?",
        "hypothesis": state["hypothesis"],
        "confidence": state["confidence"],
        "proposed_action": state["proposed_action"],
        "recovery_criteria": state["recovery_criteria"],
    })
    raw_decision = decision.get("decision", "rejected")
    if raw_decision not in ("approved", "rejected"):
        raw_decision = "rejected"
    return {"approval_decision": raw_decision, "approval_reason": decision.get("reason", "")}


def execute_report_node(state: IncidentState) -> dict:
    if state.get("recovery_criteria", {}).get("baseline_capture_failed"):
        return {"execution_result": {"status": "execution_failed", "detail": f"Unable to resolve a recovery baseline/threshold: {state['recovery_criteria'].get('baseline_capture_error', 'unknown error')}."}}
    if not state.get("action_required"):
        status = "escalated_insufficient_evidence" if state.get("escalation_reason") else "reported_only"
        detail = state["escalation_reason"] if state.get("escalation_reason") else "No state-changing action required; hypothesis reported to on-call."
        return {"execution_result": {"status": status, "detail": detail}}
    if state.get("approval_decision") != "approved":
        return {"execution_result": {"status": "skipped", "detail": f"Proposed action not approved: {state.get('approval_reason', '(no reason given)')}"}}

    action = state["proposed_action"]
    if action["type"] in ("rollback_deploy", "restart_pod") and state["service"] in SIMULATED_INFRA_STATE:
        SIMULATED_INFRA_STATE[state["service"]]["rolled_back"] = True
    return {"execution_result": {"status": "executed_pending_verification", "action": action, "detail": f"Executed {action['type']} on {action['target']} (mocked) - recovery not yet verified."}}


def verify_recovery_node(state: IncidentState) -> dict:
    if state["execution_result"].get("status") != "executed_pending_verification":
        return {
            "recovery_check_result": {"outcome": "not_verified", "reason": "No state-changing action was executed and no explicit confirmation exists."},
            "resolution_status": "unresolved",
            "trust_level": "untrusted",
        }
    criteria = state["recovery_criteria"]
    try:
        post_result = TOOLS_BY_NAME[criteria["tool_name"]].invoke(criteria["tool_args"])
    except Exception as error:
        return {"recovery_check_result": {"outcome": "unverified", "error": str(error)}, "resolution_status": "unresolved", "trust_level": "untrusted"}

    post_observation = build_metric_observation(criteria["tool_name"], criteria["tool_args"], post_result)
    outcome, recovery_result = evaluate_recovery(criteria, post_observation)
    resolution_status, trust_level = {"verified_resolution": ("verified_resolution", "high")}.get(outcome, ("unresolved", "untrusted"))
    return {"recovery_check_result": recovery_result, "resolution_status": resolution_status, "trust_level": trust_level}


def draft_postmortem_node(state: IncidentState) -> dict:
    prompt = f"""Draft a concise postmortem.

Alert: {state['alert_text']}
Service: {state['service']}
Root cause hypothesis: {state['hypothesis']}
Action taken: {json.dumps(state['execution_result'])}
Recovery check: {json.dumps(state.get('recovery_check_result', {}))}
Resolution status: {state.get('resolution_status', 'unresolved')}
"""
    response = llm_client.invoke(prompt)
    return {"postmortem": response.content}


def update_knowledge_base_node(state: IncidentState) -> dict:
    trusted, trust_level = memory_write_policy(state.get("resolution_status", "unresolved"))
    entry = {
        "incident_service": state["service"],
        "hypothesis": state["hypothesis"],
        "postmortem": state["postmortem"],
        "resolution_status": state.get("resolution_status", "unresolved"),
        "trust_level": state.get("trust_level", trust_level),
    }
    INCIDENT_HISTORY.append(entry)
    if not trusted:
        return {"kb_doc_id": ""}
    incident_id = state.get("incident_id") or f"{state['service']}-{int(time.time())}"
    doc_id = f"postmortem-{incident_id}"
    add_trusted_postmortem({
        "doc_id": doc_id,
        "service": state["service"],
        "section": f"{state['service']}: Postmortem - {state['hypothesis'][:60]}",
        "text": state["postmortem"],
        "trust_level": state.get("trust_level", trust_level),
    })
    # Idempotent by doc_id: a duplicate insert for the same incident is safely
    # conflict-detected by the repository and does not overwrite the original entry,
    # but the postmortem is still known to exist in the knowledge base under this ID.
    return {"kb_doc_id": doc_id}
