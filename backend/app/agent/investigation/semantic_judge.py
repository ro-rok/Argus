"""M9.7 Phase D/E: the bounded claim-evidence semantic judge for
`ARGUS_CAUSAL_GROUNDING_V3` (see `semantic_grounding.py`).

Judge-model decision (Phase E)
-------------------------------
Three options were considered:
  1. Production model (Groq/Llama, `app.providers.llm.groq.llm_client`) as
     its own grounding judge.
  2. A distinct frontier model as judge.
  3. Deterministic guards + a distinct-model semantic judge, hybrid.

**Chosen: option 3**, with an OpenAI judge (now `gpt-6.1-terra`, falling back
to `gpt-6.2-sol`; the results discussed below used `gpt-5.5`) as the distinct judge model -- the same provider/model family
`evaluations.model_validation.providers.call_frontier_model` already uses
for M9.3/M9.6's shadow model-comparison rows, reusing the established
`langchain_openai.ChatOpenAI` + `.with_structured_output(...)` call pattern
rather than inventing a second provider stack (this module intentionally
does NOT import from `evaluations.*` -- production must never depend on the
evaluation package -- so the OpenAI call is written directly here, narrowly,
against a grounding-specific structured-output schema).

Why not the production Llama model (option 1): the causal assertion being
judged and the evidence-citation choice were BOTH produced by that same
model (`hypothesis_generator_node`'s own structured-output call). M9.6's
own same-evidence shadow comparison (`docs/progress-notes.md`'s M9.6 entry)
already showed materially different reasoning behavior across model
families on the exact same REAL-INC-004/005 evidence -- using the
diagnosing model to also grade its own citation choice risks a correlated
error: whatever reasoning pattern led it to cite the wrong evidence (e.g.
pattern-matching a retrieved runbook section title, per REAL-INC-005's own
forensic finding) is exactly the pattern most likely to also convince it,
post-hoc, that the citation was fine. A distinct model family/provider
breaks that correlation. GPT-5.5 also has a directly relevant track record
here: M9.6's shadow comparison found it was the only compared model that
explicitly reasoned through REAL-INC-005's missing-CPU-metric gap rather
than adopting the retrieved runbook's mechanism title.

Why hybrid, not judge-everything: the deterministic guards in
`semantic_grounding.py` resolve failed-tool and query-rejected evidence
with no ambiguity and no LLM call -- routing those to an expensive frontier
model would be pure cost/latency waste for a already-certain answer. Only
genuinely unresolved pairs (evidence exists and was actually observed, but
whether its content entails the claim requires reading it) reach this
module. See `semantic_grounding.validate_semantic_grounding_v3`'s
`deterministic_guard_evaluations`/`semantic_judge_calls` counters, reported
by the evaluation runner as "deterministic-guard coverage" /
"semantic-judge invocation rate".

Latency/cost (documented honestly, not claimed infallible): each judge call
is a single frontier-model structured-output request scoped to ONE
assertion field + its own cited evidence only (never the full incident
transcript) -- bounded, but still a real network call with real latency and
real per-token cost, and a frontier model can still misjudge; this module
never claims otherwise. Production integration is opt-in
(`Settings.semantic_grounding_v3_enabled`, default `False` -- see
`app/core/config.py`) precisely because of this cost/latency profile; see
`nodes.hypothesis_generator_node` for the gated call site.

Anti-circularity (Phase D's hard requirement)
-----------------------------------------------
`call_semantic_judge()`'s signature accepts only `assertion_field`,
`assertion_value`, and a list of already-bounded evidence payload dicts
(built by `semantic_grounding.evidence_payload_for_judge`, which itself
only ever reads from an `EvidenceRecord` -- no incident alert text, no
free-text hypothesis, no chaos scenario ground truth, no evaluator-expected
value, no frozen manifest answer is reachable from this call at all). The
judge is asked one narrow question: does this evidence support this
assertion as written -- never "what is the correct root cause",
never asked to rewrite or improve the diagnosis. See
`backend/tests/test_semantic_grounding_anti_circularity.py`.
"""

from __future__ import annotations

import os

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings

# Results recorded before 2026-12-24 used gpt-5.5 and keep that label.
DEFAULT_JUDGE_MODEL_CANDIDATES = ["gpt-6.1-terra", "gpt-6.2-sol"]
MAX_JUDGE_REASON_CHARS = 400


class SemanticJudgeOutput(BaseModel):
    """The judge's entire output surface -- bounded and narrow by
    construction. No field here lets the judge propose a different root
    cause, rewrite the mechanism, or return free-form commentary beyond the
    single bounded `reason` string."""

    model_config = ConfigDict(extra="forbid")

    support_status: str = Field(description="One of: supported, unsupported, contradicted, insufficient_evidence.")
    supported_evidence_ids: list[str] = Field(default_factory=list, description="Cited evidence_ids whose content actually supports the assertion as written.")
    unsupported_evidence_ids: list[str] = Field(default_factory=list, description="Cited evidence_ids that were read but do not establish the assertion.")
    contradicting_evidence_ids: list[str] = Field(default_factory=list, description="Cited evidence_ids whose content actively contradicts the assertion.")
    reason: str = Field(description="One or two sentences explaining the support_status. Never a rewritten diagnosis.")


_JUDGE_SYSTEM_PROMPT = (
    "You are a narrow evidence-grounding checker for an incident-investigation system. "
    "You are given exactly ONE causal claim (a field name and its asserted value) and the "
    "evidence items that were cited as supporting it. Your only job is to decide whether the "
    "CONTENT of the cited evidence actually supports the claim AS WRITTEN.\n\n"
    "Rules:\n"
    "- Judge each cited evidence item on its own merits against the claim text. Do not assume "
    "any evidence supports the claim merely because it was cited -- citation is not proof.\n"
    "- A log search that matched zero lines is real evidence of absence. It can positively "
    "support an explicitly negative claim (e.g. 'no X errors were observed') if the query topic "
    "matches the claim. It does NOT support an affirmative claim that the thing occurred, and it "
    "does not support a claim about a different topic than what was searched for.\n"
    "- A retrieved runbook/documentation excerpt that describes a POSSIBLE mechanism in general "
    "terms does not, by itself, prove that mechanism actually occurred in this incident -- mark "
    "it unsupported (or insufficient_evidence, if it truly says nothing about this incident) "
    "unless it also reports a specific observation.\n"
    "- A metric or log reading that is genuinely about a different topic/component than the "
    "claim is unsupported, even if it is a real, successfully-observed value.\n"
    "- CRITICAL: evidence being ABOUT the right service/component name is necessary but never "
    "sufficient on its own. The evidence's content must establish the SPECIFIC fact or "
    "relationship the claim asserts, not merely mention the same entity. Example: a deploy "
    "record for 'payment-service' does not support a claim that 'payment-service is a upstream "
    "dependency' or that 'the alert was raised for payment-service' -- a deploy record only ever "
    "shows that a deploy happened. Ask yourself: if I only knew this evidence's content (ignore "
    "that it happens to name the right service), would it actually establish the claim? If not, "
    "mark it unsupported even when the service name matches.\n"
    "- If cited evidence directly contradicts the claim (the observed value or content is "
    "inconsistent with what is asserted), mark it as a contradiction, not merely unsupported.\n"
    "- Never propose a different root cause, mechanism, or component. Never say what you think "
    "actually happened. Only judge the claim exactly as given against the evidence exactly as "
    "given.\n"
    "- You are NOT told the expected/correct answer, the original incident alert, or any other "
    "context beyond what is given below. Do not assume additional facts."
)


def _build_judge_prompt(assertion_field: str, assertion_value: str, evidence_payload: list[dict]) -> str:
    import json

    evidence_block = json.dumps(evidence_payload, indent=2, sort_keys=True)
    return (
        f"{_JUDGE_SYSTEM_PROMPT}\n\n"
        f"Claim field: {assertion_field}\n"
        f"Claim value (as written by the investigator): {assertion_value!r}\n\n"
        f"Cited evidence items (only ones marked relationship=supports reach you):\n{evidence_block}\n\n"
        "Return a support_status for the claim as a whole, plus which of the above evidence_ids "
        "(use the exact evidence_id strings, never invent new ones) belong in "
        "supported_evidence_ids / unsupported_evidence_ids / contradicting_evidence_ids."
    )


def _candidate_models() -> list[str]:
    override = os.getenv("SEMANTIC_GROUNDING_JUDGE_MODEL")
    return [override] if override else list(DEFAULT_JUDGE_MODEL_CANDIDATES)


def call_semantic_judge(*, assertion_field: str, assertion_value: str, evidence_payload: list[dict]) -> tuple[SemanticJudgeOutput | None, str]:
    """Returns `(output, model_id_or_status)`. `output is None` means the
    judge could not be reached/could not produce a valid structured
    response after trying every configured candidate -- callers must treat
    this as `not_assessable`, never as either support or non-support (see
    `semantic_grounding.validate_semantic_grounding_v3`'s fail-closed
    handling). Never raises -- every provider/schema failure is caught and
    reported through the returned status string instead."""
    settings = get_settings()
    if not settings.openai_api_key:
        return None, "no_configured_provider_path"

    prompt = _build_judge_prompt(assertion_field, assertion_value, evidence_payload)
    attempts: list[str] = []
    for candidate in _candidate_models():
        try:
            from langchain_openai import ChatOpenAI

            client = ChatOpenAI(model=candidate, api_key=settings.openai_api_key)
            output = client.with_structured_output(SemanticJudgeOutput).invoke(prompt)
            if output.support_status not in ("supported", "unsupported", "contradicted", "insufficient_evidence"):
                attempts.append(f"{candidate}: invalid support_status {output.support_status!r}")
                continue
            if len(output.reason) > MAX_JUDGE_REASON_CHARS:
                output = output.model_copy(update={"reason": output.reason[:MAX_JUDGE_REASON_CHARS] + "...[truncated]"})
            return output, candidate
        except Exception as error:  # noqa: BLE001 -- provider/schema failures must degrade safely, never raise into the graph
            attempts.append(f"{candidate}: {type(error).__name__}: {error}"[:300])
            continue

    return None, "judge_call_failed: " + " | ".join(attempts)
