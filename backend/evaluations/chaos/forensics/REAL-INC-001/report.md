# ARGUS M8.7 Forensic Report -- REAL-INC-001 (chaos-001)

- **Forensic run ID:** m8-7-forensics-real-inc-001-1
- **Incident:** REAL-INC-001 / scenario chaos-001
- **Real incident run artifact:** run-20260708T095425Z-21c390ec
- **Chaos execution:** chaos-001-20260708T095509Z-2d83d865

This is a read-only forensic decomposition of the M8.5/M8.6 diagnostic miss. No production graph, prompt, confidence weight, retrieval ranking, grounding semantics, or evidence-ID semantics were changed to produce this report, and no existing M8.5/M8.6 artifact was mutated. The live incident was not re-run.

**Data-access note:** the on-disk `run.json` artifact does not persist raw evidence content. This report's Q1/Q2 answers were made possible by one explicit, user-authorized, read-only MongoDB query against the still-persisted REAL-INC-001 incident document (never mutated, never re-run) -- see `evidence_trace.json`'s `source` field.

## Answers

- **connection_refused_present_in_raw_evidence:** `False`
- **connection_refused_reached_hypothesis_input:** `False`
- **affected_component_contract:** `ambiguous`
- **timeout_first_appeared_at:** `retrieved_context`
- **likely_failure_mode:** `schema_ambiguity`

## Q1 -- Was connection-refused/reset/unavailable evidence present in the raw structured logs returned to ARGUS?

**No.** Both `search_logs` calls ARGUS actually made returned zero matching log lines:

- `incident:REAL-INC-001:tool:search_logs:obs-0`: query=`'connection pool exhausted OR payment dependency timeout'`, service=`checkout-service`, match_count=0, raw_line_count_scanned=168, provider_source=`structured`, keyword_hit_in_returned_lines=`False`
- `incident:REAL-INC-001:tool:search_logs:obs-4`: query=`'5xx error'`, service=`checkout-service`, match_count=0, raw_line_count_scanned=170, provider_source=`structured`, keyword_hit_in_returned_lines=`False`

Neither query string ARGUS chose (`connection pool exhausted OR payment dependency timeout`, `5xx error`) is a substring of `connection_error`/`connection refused`/`unavailable`, and `StructuredLogProvider.search_logs()` (`app/providers/observability/logs/structured.py`) does plain, literal, single-substring matching -- it does not parse `OR`/boolean query syntax, so the first query's `" OR "` phrasing guarantees zero matches regardless of log content. Source-code inspection of `testbed/common/observability.py::call_dependency()` shows that a SIGKILL-induced connection failure from checkout-service to payment-service IS designed to log a distinguishing `"status_code": "connection_error"` field (a real `httpx.HTTPError`, not `httpx.TimeoutException` -- the two are logged with different `status_code_label` values) -- but whether that exact line was present among the 168/170 raw lines each call scanned cannot be confirmed: the provider only returns matched entries, the raw unfiltered lines were never persisted anywhere, and the testbed containers from that run no longer exist. **This is an inference from source code, not a direct observation.**

## Q2 -- Did that evidence reach the hypothesis generator's effective input?

**Not applicable in the sense the evidence never existed to forward** -- but the forwarding path itself is clean and fully traceable. `hypothesis_generator_node` (`app/agent/investigation/nodes.py`) builds its prompt via `format_context(state['retrieved_chunks'])` and `format_evidence(state['evidence'])`, both of which join every chunk/evidence entry's FULL text verbatim (`json.dumps(e['result'])` per entry) with no truncation, summarization, or filtering. Since the two `search_logs` results were already empty when `gather_evidence_node` produced them, an empty result is exactly what reached the hypothesis generator's prompt -- confirmed directly: the structured hypothesis cites `search_logs:obs-0` with `relationship="context"` and rationale *"No connection pool exhausted errors or payment dependency timeouts found in logs"*, i.e. the LLM correctly read and reported the empty result it was given.

Full prompt/input capture does not exist as a first-class artifact (no run persists the exact prompt string sent to the LLM) -- this trace instead reconstructs the effective input from the persisted `retrieved_chunks`/`evidence` state plus static reading of `format_context`/`format_evidence`'s deterministic, no-op-on-content behavior. **Smallest future instrumentation recommended:** persist the exact `causal_prompt`/`prompt` string (or a hash + byte length) alongside `structured_causal_hypothesis` in a future run artifact, so this reconstruction step isn't needed.

## Q3 -- What does the production schema/prompt define affected_component to mean?

**Ambiguous.** `causal_schemas.StructuredCausalHypothesis.affected_component` is a bare `CausalAssertion` field with no `Field(description=...)` and no docstring explaining it. `build_causal_hypothesis_prompt()`/`hypothesis_generator_node()` never define whether `affected_component` means the alerting/symptom service, the failed root-cause component, or something else -- and the prompt's own `Service: {state['service']}` line puts the alerting service (`checkout-service`) directly in front of the LLM before any evidence is shown.

**Direct evidence this is genuinely ambiguous, not just a bad LLM guess:** the SAME `hypothesis_generator_node` invocation makes two separate LLM calls from materially the same prompt content -- one for the free-text `HypothesisResult` (`result.root_cause`), one for the structured `StructuredCausalHypothesis`. The free-text hypothesis says *"The root cause of the issue is likely due to the payment-service being degraded or down"*, and `propose_action_node`'s reasoning (built from that same hypothesis) explicitly targets `restart_pod` on `payment-service` -- i.e. the agent's own overall diagnosis correctly points at payment-service. Only the structured output's `affected_component` field says `checkout-service`. This is strong evidence the miss is concentrated in how the bare field NAME `affected_component` was interpreted, not in the agent's general causal reasoning.

Whether `checkout-service` is schema-consistent-but-evaluator-wrong or clearly wrong under the production contract: **schema-consistent-but-evaluator-wrong is the more defensible reading.** Nothing in the schema/prompt forbids reading `affected_component` as "the component whose behavior is affected / that raised the alert", and the separate `dependency_or_resource` field (which the agent DID correctly fill with `payment-service`) gives that reading a coherent home for the actual failed dependency. The M8.6 evaluator's rule is still correct relative to the M8.1 ground truth (which explicitly defines `affected_component` as "payment-service process (container killed via SIGKILL)" -- the failed component, not the alerting one) -- see `do_not_recommend` in `findings.json`.

## Q4 -- Which node first introduced the word/concept "timeout"?

**`retrieved_context`**, specifically `retrieve_context_node` (runs before `plan_investigation`/`gather_evidence`/`hypothesis_generator` in the compiled graph -- see `graph.py`'s `add_edge` sequence). The top-ranked retrieved chunk (score 0.875) is `checkout-service: Payment Dependency Timeout Handling`, a runbook doc whose body discusses circuit-breaker timeouts and "hanging" at length. `plan_investigation_node`'s own `investigation_plan` text (written after retrieval, before any evidence exists) already says it will check for *"payment dependency timeout errors"* -- borrowed near-verbatim from the runbook chunk's title. Neither the real logs (empty results) nor the metrics provider (field named `error_rate`/`latency`, never "timeout") nor the checkout-service dependency-timeout config value (`PAYMENT_DEPENDENCY_TIMEOUT_SECONDS=3.0`, never surfaced to ARGUS as evidence) introduced the word -- it came from retrieved knowledge-base context, then propagated through the plan into the free-text hypothesis (*"leading to the checkout-service hanging instead of failing fast"*) and finally into the structured `failure_mechanism` field.

## Grounding passed despite the diagnostic miss

ARGUS_CAUSAL_GROUNDING_V2 only checks that a populated primary field has at least one structurally valid 'supports' evidence-ID reference (validate_causal_grounding in causal_grounding.py) -- it never checks that the cited evidence's CONTENT is semantically relevant to the asserted value. failure_mechanism='Payment dependency timeout' cites list_recent_deploys:obs-2 (a checkout-service deploy about promo-code cache lookup, unrelated to payment timeouts) as its sole 'supports' reference -- structurally valid, semantically irrelevant. This is a real, honest gap in what 'grounded' currently means; this report does not recommend changing grounding semantics (out of M8.7 scope), only naming the gap precisely.

## Recommended next action

- `no_production_fix_yet_add_trace_instrumentation_first`
- `clarify_affected_component_schema_or_prompt`
- `add_structured_symptom_service_vs_root_cause_component_fields`

The affected_component finding is concrete and reproducible from this incident's own internal disagreement (free-text vs structured) and needs no further live run to act on -- clarifying the schema/prompt (or splitting into explicit symptom_service/root_cause_component fields) is a low-risk, well-scoped M8.8 candidate. The failure_mechanism/missing-evidence finding is real but less certain without seeing the actual raw docker-compose log bytes from the fault window (never captured); recommend adding evidence-trace instrumentation to a future M8.5-style run (persist raw tool evidence, not just summaries, in the run artifact) before deciding whether the fix belongs in query-string prompting, the search_logs provider's matching semantics, or the testbed's log content -- none of which this report recommends changing yet.

## Exact evidence IDs and tools involved

- Evidence IDs: incident:REAL-INC-001:tool:list_recent_deploys:obs-2, incident:REAL-INC-001:tool:list_recent_deploys:obs-5, incident:REAL-INC-001:tool:query_metrics:obs-1, incident:REAL-INC-001:tool:search_logs:obs-0, incident:REAL-INC-001:tool:search_logs:obs-4
- Tool names: list_recent_deploys, query_metrics, search_logs
- Provider source real (not mock): `True`

