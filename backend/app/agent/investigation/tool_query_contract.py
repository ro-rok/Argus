"""M8.10: ARGUS_TOOL_QUERY_CONTRACT_V2 -- a versioned, explicit contract
describing how each agent tool's arguments are interpreted, plus a
deterministic (no LLM, no semantic classifier) pre-invocation validator.

Motivation (see backend/evaluations/chaos/forensics/REAL-INC-002/report.md
and ROADMAP.md's M8.10 entry): REAL-INC-002's agent called
`search_logs(query="payment dependency failures OR circuit breaker
activations OR connection pool exhausted")`, believing "OR" would be
interpreted as boolean alternation. `StructuredLogProvider.search_logs()`
(app/providers/observability/logs/structured.py, NOT modified by this
module) has always done -- and continues to do -- plain, case-insensitive
literal substring matching on the exact query string. This is an agent-tool
interface contract failure, not a provider weakness: the agent did not know
the query language of the tool it was calling.

This module fixes evidence ACQUISITION only. It validates query SYNTAX
deterministically before a tool is ever invoked, and has no opinion on the
semantic relevance of whatever evidence a valid query returns (Semantic
Grounding is explicitly out of scope for this milestone). An invalid query
is rejected outright -- never silently rewritten into multiple calls, never
partially executed, never repaired on the caller's behalf. The agent must
retry through the existing evidence loop with a corrected call.

Only `search_logs` has real constraints today: it is the one tool whose
free-text `query` argument an LLM might mistake for a query DSL.
`query_metrics`/`list_recent_deploys` have no such argument and are always
contract-valid -- this module never adds constraints for them, and never
touches `StructuredLogProvider.search_logs()`'s own matching behavior.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

TOOL_QUERY_CONTRACT_VERSION = "ARGUS_TOOL_QUERY_CONTRACT_V2"

# Deterministic violation codes. Every one is a syntactic pattern check over
# the literal query string, never a semantic/LLM judgment -- see the
# module docstring and ROADMAP.md's M8.10 entry for the exact invalid/valid
# example lists this was calibrated against.
VIOLATION_BOOLEAN_OPERATOR = "boolean_operator_not_supported"
VIOLATION_REGEX_OR_PIPE = "regex_or_pipe_not_supported"
VIOLATION_PARENTHESES = "parentheses_not_supported"
VIOLATION_WILDCARD = "wildcard_not_supported"
VIOLATION_QUERY_DSL = "query_dsl_not_supported"
VIOLATION_EMPTY_QUERY = "empty_literal_query"

# The single source of truth for the search_logs query contract's LLM-facing
# wording -- imported by both exposure points (the tool's own description,
# app.agent.investigation.tools.search_logs, and the tool-use instructions
# in app.agent.investigation.nodes.plan_investigation_node) so the two can
# never drift out of sync. Never imported by, or duplicated into, the
# causal-diagnosis prompt builders (build_causal_hypothesis_prompt/_v3) --
# those are separate functions this milestone does not touch.
SEARCH_LOGS_QUERY_CONTRACT_TEXT = (
    "search_logs query contract (ARGUS_TOOL_QUERY_CONTRACT_V2): The `query` argument is "
    "interpreted as a case-insensitive literal substring. It does not support OR, AND, regex, "
    "parentheses, wildcards, or query DSL syntax. Search exactly one literal concept per call. "
    "If multiple alternative log phrases are relevant, issue separate `search_logs` calls."
)

# Word-boundary-aware so "coordinator"/"android" never false-positive on a
# bare substring match of "or"/"and": \b only matches at a transition
# between a word char ([A-Za-z0-9_]) and a non-word char, so the "or" inside
# "coordinator" (preceded by the word char "t") and the "and" inside
# "android" (followed by the word char "r") never match.
_BOOLEAN_OPERATOR_PATTERN = re.compile(r"\b(OR|AND)\b", re.IGNORECASE)
# A bare `field:value`-shaped token -- the query-DSL smell this contract
# forbids (e.g. "service:payment"). Deliberately narrow: one word
# immediately followed by ':' and a non-space token, not any colon anywhere.
_QUERY_DSL_FIELD_VALUE_PATTERN = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*:\S")


class ToolQueryContractResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = TOOL_QUERY_CONTRACT_VERSION
    tool_name: str
    valid: bool
    violations: list[str] = Field(default_factory=list)
    normalized_metadata: dict = Field(default_factory=dict)


_VIOLATION_DESCRIPTIONS: dict[str, str] = {
    VIOLATION_BOOLEAN_OPERATOR: "Boolean operator 'OR'/'AND' is unsupported.",
    VIOLATION_REGEX_OR_PIPE: "Regex/pipe syntax ('|') is unsupported.",
    VIOLATION_PARENTHESES: "Parentheses for grouping are unsupported.",
    VIOLATION_WILDCARD: "Wildcard syntax ('*') is unsupported.",
    VIOLATION_QUERY_DSL: "Query-language/DSL syntax (e.g. 'field:value') is unsupported.",
    VIOLATION_EMPTY_QUERY: "The query was empty.",
}


def _validate_search_logs_query(args: dict) -> ToolQueryContractResult:
    raw_query = args.get("query", "")
    query = raw_query.strip() if isinstance(raw_query, str) else ""
    violations: list[str] = []

    if not query:
        violations.append(VIOLATION_EMPTY_QUERY)
    else:
        if _BOOLEAN_OPERATOR_PATTERN.search(query):
            violations.append(VIOLATION_BOOLEAN_OPERATOR)
        if "|" in query:
            violations.append(VIOLATION_REGEX_OR_PIPE)
        if "(" in query or ")" in query:
            violations.append(VIOLATION_PARENTHESES)
        if "*" in query:
            violations.append(VIOLATION_WILDCARD)
        if _QUERY_DSL_FIELD_VALUE_PATTERN.search(query):
            violations.append(VIOLATION_QUERY_DSL)

    return ToolQueryContractResult(
        tool_name="search_logs",
        valid=not violations,
        violations=violations,
        normalized_metadata={"query": query},
    )


# tool_name -> validator. A tool absent from this registry has no
# query-syntax constraints under this contract and is always reported
# valid -- this module must never invent constraints for query_metrics/
# list_recent_deploys, neither of which has a free-text query argument.
_VALIDATORS = {"search_logs": _validate_search_logs_query}


def validate_tool_query_contract(tool_name: str, args: dict) -> ToolQueryContractResult:
    """Deterministic, syntax-only pre-invocation validation -- no LLM call,
    no semantic classifier (see module docstring). Call this immediately
    before `TOOLS_BY_NAME[tool_name].invoke(args)`; on an invalid result,
    the provider must never be invoked for this call."""
    validator = _VALIDATORS.get(tool_name)
    if validator is None:
        return ToolQueryContractResult(tool_name=tool_name, valid=True, violations=[], normalized_metadata={})
    return validator(args or {})


def describe_violation(code: str) -> str:
    return _VIOLATION_DESCRIPTIONS.get(code, code)


def build_contract_rejection_message(result: ToolQueryContractResult) -> str:
    """Human-readable ToolMessage content explaining exactly why a tool call
    was rejected and how to retry correctly -- fed back into the existing
    evidence loop so the agent can self-correct (see
    nodes.gather_evidence_node). Never auto-rewrites the query itself."""
    reasons = " ".join(describe_violation(code) for code in result.violations)
    return (
        f"`{result.tool_name}` uses case-insensitive literal substring matching. {reasons} "
        f"Issue separate `{result.tool_name}` calls for separate literal concepts."
    )
