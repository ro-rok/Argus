# ARGUS Known Limitations and Engineering Decisions

Evidence-backed limitations ARGUS knowingly accepts as of Milestone 9 (Showcase Evidence Package). Every entry below cites a real, checked artifact -- this is not a generic AI-disclaimer list.

## 1. Lexical query-vocabulary gap against literal-substring log search

**Limitation:** search_logs matches literal case-insensitive substrings only. Even when the agent constructs fully contract-compliant, single-concept queries, its literal word choice may never intersect the exact vocabulary the underlying log line actually uses, so relevant evidence can go unretrieved without any syntax error or contract violation occurring.

**Evidence:** REAL-INC-003 issued nine valid, single-concept search_logs queries (e.g. 'payment dependency failure', 'connection pool exhausted', 'payment service unavailable') with zero contract rejections, yet connection_failure_evidence_returned=False -- none of the literal phrases matched the fault's actual log vocabulary (e.g. the structured 'connection_error' status_code label).

**Current mitigation:** ARGUS_TOOL_QUERY_CONTRACT_V2 (backend/app/agent/investigation/tool_query_contract.py) deterministically rejects impossible boolean/regex/wildcard/DSL-shaped queries before they reach the provider, eliminating the class of failure where a query is structurally guaranteed to return zero matches (seen in REAL-INC-001/002). It does not and cannot fix vocabulary mismatch on an otherwise-valid literal query.

**Why accepted:** Syntax validation is deterministic and fully solvable; vocabulary grounding is a separate, harder semantic problem that was explicitly out of scope for M8.10 and remains out of scope for M9 (no evaluator/retrieval changes permitted in this milestone).

**Future engineering path:** Query-vocabulary grounding: surface the log schema's known literal tokens (see backend/knowledge/phase_b/runbooks/observability-guide.md) to the agent, or add a log-token suggestion step that proposes a retry query when zero matches are returned for a plausible concept.

**Relevant artifacts:**
- `backend/evaluations/chaos/forensics/REAL-INC-003/report.md`
- `backend/evaluations/chaos/forensics/REAL-INC-003/findings.json`
- `backend/app/agent/investigation/tool_query_contract.py`
- `showcase/incidents/REAL-INC-003/replay.json`

## 2. Structural grounding does not fully prove semantic entailment

**Limitation:** ARGUS_CAUSAL_GROUNDING_V2 only checks that a populated causal assertion cites at least one structurally valid 'supports' evidence ID -- it never checks that the cited evidence's content is semantically relevant to the asserted value. A citation can be structurally grounded and still be a non-sequitur.

**Evidence:** M8.7 (REAL-INC-001): failure_mechanism='Payment dependency timeout' cited list_recent_deploys:obs-2 (a checkout-service promo-code cache deploy, unrelated to payment timeouts) as its 'supports' reference -- structurally valid, semantically irrelevant, yet grounding passed. M8.9 (REAL-INC-002) independently classified the same gap as 'semantic_grounding_gap' in its residual failure taxonomy.

**Current mitigation:** M9.7 built ARGUS_CAUSAL_GROUNDING_V3 (app/agent/investigation/{semantic_grounding,semantic_judge}.py): deterministic evidence-shape guards for failed-tool/query-rejected citations plus a bounded, distinct-model (GPT-5.5) semantic judge for unresolved claim-evidence pairs, additive on top of the completely unmodified ARGUS_CAUSAL_GROUNDING_V2 structural check. Both REAL-INC-001's and REAL-INC-005's original false-positive citations are now correctly detected as `unsupported` when replayed through V3 (see backend/evaluations/semantic_grounding/runs/real-inc-00{1,5}-falsification-v1/report.json), and the frozen 19-case evaluation set measured false_support_rate=0.000. See limitation #16/#17 for what V3 does not yet cover.

**Why accepted:** V2 itself remains completely unmodified (byte-identical, hash-verified) -- this entry documents V2's own known ceiling, which V3 now measurably addresses as an additive, opt-in layer rather than by loosening or replacing V2.

**Future engineering path:** Wire ARGUS_CAUSAL_GROUNDING_V3 into production by default (currently opt-in via Settings.semantic_grounding_v3_enabled, default False, owing to live-judge-call cost/latency) once its false-rejection rate is further characterized against a larger case set -- see limitation #17.

**Relevant artifacts:**
- `backend/evaluations/chaos/forensics/REAL-INC-001/report.md`
- `backend/evaluations/chaos/forensics/REAL-INC-002/findings.json`
- `backend/app/agent/investigation/semantic_grounding.py`
- `backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/report.md`

## 3. The M7 comparison set is a paired engineering comparison, not an unbiased holdout

**Limitation:** The 25-incident golden dataset and its V1/structured-causal comparison were built and reviewed by the same engineering effort that built ARGUS -- it is well-suited to measuring the effect of a specific change (e.g. free-text vs. structured scoring) but is not an independently sourced, blind holdout set.

**Evidence:** backend/evaluations/manifests/argus_e2e_manifest_v1.json's root_cause_derivation_policy documents 'reviewed_manual_map_v1' -- a human-authored label map reviewed by the same team; backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/ is explicitly documented as a paired re-scoring of the same incidents, not a new independent sample.

**Current mitigation:** Honest labeling throughout (comparison reports explicitly state they are not a replacement/official baseline) and frozen baseline preservation via the errata process (backend/evaluations/errata/), which corrects documentation without ever mutating frozen records.

**Why accepted:** Building an external, independently-sourced holdout is a substantial undertaking outside M9's showcase-evidence charter; the existing set is accurately described as what it is, not miscategorized as an unbiased benchmark.

**Future engineering path:** An external or expanded holdout dataset, sourced or reviewed independently of the implementing team.

**Relevant artifacts:**
- `backend/evaluations/manifests/argus_e2e_manifest_v1.json`
- `backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/comparison_report.md`
- `backend/evaluations/errata/`

## 4. Historical artifact contracts differ across REAL-INC-001, REAL-INC-002, and REAL-INC-003

**Limitation:** REAL-INC-001's run artifact predates per-tool-call evidence-trace/retrieved-context-trace instrumentation; REAL-INC-002/003 carry bounded evidence_trace, retrieved_context_trace, and causal_prompt_trace fields REAL-INC-001 lacks entirely.

**Evidence:** M8.7's forensic report on REAL-INC-001 required one authorized, read-only MongoDB read of the still-persisted incident document to answer questions the on-disk run.json artifact alone could not (no evidence_trace field exists in that schema version); REAL-INC-002/003's forensic reports (M8.9/M8.10) are explicitly 'artifact-only analysis -- no MongoDB lookup was performed or needed'.

**Current mitigation:** The M9.2 replay contract (ARGUS_INVESTIGATION_REPLAY_V1) tags every timeline event with a provenance_class, and uses historical_unavailable with an explicit reason for any node this exporter could not reconstruct at all -- the gap is made visible in the showcase artifact rather than papered over with fabricated events.

**Why accepted:** Retroactively fabricating REAL-INC-001 instrumentation that was never captured would misrepresent an immutable, accepted artifact; M9's rules forbid mutating REAL-INC-001/002/003 in any case.

**Future engineering path:** All future real-incident runs use M8.8+ trace fields (evidence_trace, retrieved_context_trace, causal_prompt_trace) from the outset.

**Relevant artifacts:**
- `backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json`
- `backend/chaos/artifacts/real-incidents/REAL-INC-002/run-20260708T170507Z-4826ef46/run.json`
- `showcase/incidents/REAL-INC-001/replay.json`

## 5. Model-provider latency and rate-limit sensitivity

**Limitation:** Live investigations depend on external LLM provider availability, latency, and rate limits, which are outside ARGUS's control and can vary run to run.

**Evidence:** backend/app/providers/llm/groq.py's GroqFailoverClient implements explicit rate-limit detection, bounded retry, and primary/fallback model + multi-API-key failover -- direct evidence this class of failure is real and was engineered around, not hypothetical.

**Current mitigation:** Multi-model/multi-key failover with bounded retry (GroqFailoverClient), structured skipped-result handling wherever a live call is optional (M9.3), and a fully static, provider-independent replay mode for demo purposes (M9.4's showcase package).

**Why accepted:** Provider variability cannot be eliminated for a system that genuinely calls live LLMs; failover plus a frozen replay fallback is the practical mitigation rather than an unrealistic promise of zero live-call risk.

**Future engineering path:** A dedicated provider circuit breaker with wider cached-demo-artifact coverage.

**Relevant artifacts:**
- `backend/app/providers/llm/groq.py`
- `showcase/`

## 6. Confidence calibration remains bounded by the current evaluation corpus

**Limitation:** Confidence/calibration metrics are only as reliable as the 25-incident golden dataset they are measured against; real chaos incidents to date have not emitted a numeric confidence value at all.

**Evidence:** backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/report.md documents calibration/ECE over the golden set; REAL-INC-001/002/003's structured causal hypotheses all show `uncertainty: null` on every assertion (see showcase/incidents/*/replay.json's causal_hypothesis events).

**Current mitigation:** Calibration bounds and methodology are documented explicitly in the M7 evaluation report rather than presented as a definitive, dataset-independent number.

**Why accepted:** Expanding the calibration dataset is a scope decision outside M9's showcase-evidence charter, which explicitly forbids confidence-weight changes.

**Future engineering path:** A larger, more diverse dataset with continuous calibration monitoring over time.

**Relevant artifacts:**
- `backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/report.md`
- `showcase/incidents/REAL-INC-001/replay.json`

## 7. Chaos testbed covers three controlled fault classes rather than arbitrary production failures

**Limitation:** As of M9.6, five real-incident investigations exercise three distinct chaos scenarios -- chaos-001 (payment-service hard process-termination outage, REAL-INC-001/002/003), chaos-002 (payment-service downstream latency/timeout degradation, REAL-INC-004), and chaos-003 (bounded CPU resource pressure/saturation on product-catalog-service, REAL-INC-005) -- against a small, purpose-built four-service testbed. This is real, meaningful breadth across fault classes, but still not an open-ended production environment: three scenarios, four services, no arbitrary production topology or failure combination.

**Evidence:** backend/chaos/artifacts/real-incidents/ contains five real-incident runs across exactly three scenario_ids (chaos-001 x3, chaos-002 x1, chaos-003 x1), all against the checkout/payment/catalog/gateway testbed (testbed/).

**Current mitigation:** Controlled reproducibility (chaos-001 run three times let M8 isolate specific defects precisely; chaos-002/003's M9.6 acceptance-signal repairs were each validated by fresh live characterization before use) and honest scope documentation, including this document.

**Why accepted:** A small number of controlled, well-understood scenarios is what allowed M8 to isolate and fix specific defects (schema ambiguity, then query syntax) with high confidence, and M9.6 to add breadth deliberately (one new scenario per fault class, not a grab-bag); broader coverage further would trade precision for breadth prematurely.

**Future engineering path:** A broader chaos scenario library covering additional fault classes (e.g. memory pressure, partial/intermittent failures, multi-fault combinations) and services.

**Relevant artifacts:**
- `backend/chaos/artifacts/real-incidents/`
- `testbed/`
- `showcase/comparisons/multi_scenario_real_incident_comparison.json`

## 8. Public demo may default to frozen replay rather than live fault injection

**Limitation:** A public-facing demo running live chaos injection against shared infrastructure carries safety, cost, and reliability risk that a showcase/interview context should not assume.

**Evidence:** The M9 showcase package (showcase/) is explicitly designed to run without MongoDB Atlas, Redis, Groq, OpenAI, the chaos testbed, or a live backend.

**Current mitigation:** Immutable, pre-generated replay artifacts (ARGUS_INVESTIGATION_REPLAY_V1) let a reviewer inspect a full investigation without triggering any live system.

**Why accepted:** M9 explicitly excludes deployment and frontend work; live fault injection safety gating is deferred to M10/M11 by design, not overlooked.

**Future engineering path:** A gated, rate-limited live-trigger demo mode, added deliberately in a later milestone.

**Relevant artifacts:**
- `showcase/manifest.json`
- `showcase/incidents/`

## 9. list_recent_deploys still lacks a real external provider

**Limitation:** list_recent_deploys returns simulated deploy history; it is not backed by a real GitHub/CI/CD integration.

**Evidence:** backend/app/agent/investigation/tools.py's module docstring states directly: 'list_recent_deploys is untouched -- no real provider exists for it yet'; evidence_trace entries for this tool show provider_source=null (vs 'structured'/'prometheus' for the other two tools).

**Current mitigation:** The gap is honestly labeled at the source (null provider_source, explicit docstring) rather than presented as a real integration.

**Why accepted:** Building a real CI/CD provider integration is a distinct, separately-scoped engineering effort outside M9's evidence-package charter.

**Future engineering path:** A real GitHub/CI/CD provider integration, following the same real-provider pattern already used for query_metrics (Prometheus) and search_logs (structured logs).

**Relevant artifacts:**
- `backend/app/agent/investigation/tools.py`
- `backend/chaos/artifacts/real-incidents/REAL-INC-002/run-20260708T170507Z-4826ef46/run.json`

## 10. Legacy real-incident match summary and V3 causal evaluation use different evaluator contracts

**Limitation:** run.json's embedded chaos_match_summary (scored against the inherently ambiguous V2 affected_component field) and the forensic reports' V3-based scoring are different, non-comparable evaluator contracts -- they are not expected to agree.

**Evidence:** REAL-INC-003: chaos_match_summary.overall_real_incident_pass=False (V2, frozen contract) while the M8.10 forensic pass's v3_overall_pass=True (V3) -- both correct under their own contracts, for a diagnosis that is, in substance, fully correct.

**Current mitigation:** Separate report fields and explicit contract-version labels throughout (evaluator_contract on every M9.2 replay event; CAUSAL_CONTRACT_V2/CAUSAL_CONTRACT_V3 constants in backend/evaluations/chaos/schemas.py).

**Why accepted:** V2 remaining frozen and comparable across all three incidents is what let M8 measure the V3 schema's actual improvement; conflating the two contracts would erase that comparison history.

**Future engineering path:** Continue versioning evaluator contracts explicitly rather than silently replacing one with another.

**Relevant artifacts:**
- `backend/evaluations/chaos/scorer.py`
- `backend/evaluations/chaos/scorer_v3.py`
- `showcase/incidents/REAL-INC-003/replay.json`

## 11. Model-validation notebook is shadow validation, not an official replacement baseline

**Limitation:** M9.3's model/embedding comparison study answers a provider/model-boundary question; it must never be read as a new, official ARGUS_E2E_BASELINE_V1-equivalent quality benchmark.

**Evidence:** M9.3 artifacts are written under backend/evaluations/model_validation/, a separate path from the frozen backend/evaluations/runs/ baseline, and every output row is labeled 'Model validation shadow result -- not a new M7 baseline.'

**Current mitigation:** Separate artifact path, explicit labeling on every output, and a hard cap on comparison-case count (at most 3 real incidents + 5 golden incidents, 8 cases/model max) so the study cannot be mistaken for a full re-benchmark.

**Why accepted:** M9's global rules explicitly forbid creating a new correctness milestone; a bounded, clearly-labeled shadow study answers the model-boundary question without that risk.

**Future engineering path:** A formal new benchmark, only if separately scoped and explicitly approved as such.

**Relevant artifacts:**
- `backend/evaluations/model_validation/`

## 12. gpt-oss/frontier comparisons depend on configured provider availability

**Limitation:** Frontier and gpt-oss model rows in the M9.3 comparison can only be populated when an already-configured provider path can actually serve that model; a configured model name alone does not prove availability.

**Evidence:** M9.3's model_validation_results.json records provider/model_id/model_family/availability_status/skip_reason for every row; unavailable models are recorded as status=skipped with a real reason, never silently substituted for a different model family.

**Current mitigation:** Explicit skipped-status rows with real provider error reasons (never a fabricated 'unavailable' when the true cause is unconfirmed), and a hard rule against adding a new hosted provider solely to guarantee gpt-oss availability.

**Why accepted:** M9 explicitly forbids adding new hosted providers or downloading multi-GB local model weights solely to backfill a comparison row; honest skips preserve the comparison's integrity better than a disguised substitution would.

**Future engineering path:** Stable hosted endpoints for the missing model family, or a supported local-inference runtime path, added deliberately in a later milestone.

**Relevant artifacts:**
- `backend/evaluations/model_validation/model_validation_results.json`

## 13. Chaos testbed has no real CPU-utilization Prometheus metric

**Limitation:** The resource-pressure/saturation fault class (chaos-003) has no direct CPU-utilization signal available to the agent -- query_metrics's 'utilization' semantic has never had real data behind it in this testbed (no cAdvisor or equivalent container-CPU exporter), so the agent can only infer resource pressure indirectly, via elevated latency.

**Evidence:** REAL-INC-005: the agent explicitly attempted query_metrics with metric names 'cache hit rate', 'CPU utilization', and 'utilization' -- all three failed at the provider level ('Prometheus provider does not support metric_semantic=None' / no data for the 'utilization' semantic). app/providers/observability/metrics/prometheus.py's own docstring already documented this gap (M8.3) as a known, deliberate honesty choice rather than a fabricated signal.

**Current mitigation:** The provider raises an explicit, typed error rather than fabricating a CPU reading; the M9.6 forensic report for REAL-INC-005 documents the agent's own correct attempt to query CPU evidence and the infrastructure's inability to supply it.

**Why accepted:** Adding a real container-CPU exporter (cAdvisor or equivalent) is a distinct, separately-scoped infrastructure effort outside M9.6's scenario-contract-repair charter, which explicitly favored a heavier concurrent-load profile over a new metric source for chaos-003's acceptance signal.

**Future engineering path:** A real cAdvisor (or equivalent) container-CPU exporter wired into query_metrics's 'utilization' semantic, giving the agent direct resource-saturation evidence instead of only an indirect latency proxy.

**Relevant artifacts:**
- `backend/app/providers/observability/metrics/prometheus.py`
- `backend/evaluations/chaos/forensics/REAL-INC-005/findings.json`
- `showcase/incidents/REAL-INC-005/replay.json`

## 14. Full live gpt-oss-120b investigations are experimental, not a production route

**Limitation:** gpt-oss-120b is not the configured production model; a full live ARGUS investigation using it as the primary model path is an explicitly experimental, one-off exercise, not a supported or continuously-validated route.

**Evidence:** REAL-INC-006-EXPERIMENTAL (M9.6) ran ARGUS's real production graph with GROQ_PRIMARY_MODEL/GROQ_FALLBACK_MODEL both set to openai/gpt-oss-120b for that process only, never touching the default configuration; the incident_id itself is marked EXPERIMENTAL and its artifact is separate from REAL-INC-004/005's production-Llama artifacts.

**Current mitigation:** Clearly experimental incident-ID naming, a standalone one-off script (backend/scripts/m9_6_real_incident_006_experimental_gpt_oss_smoke.py) never wired into the production default path, and honest reporting of the outcome (whether it succeeds or fails) rather than silently retrying as Llama.

**Why accepted:** M9.6 explicitly scopes this as 'at most one optional experimental' run -- a full continuously-supported gpt-oss production route is a distinct, separately-scoped decision (provider cost, structured-output reliability across the whole graph, rate limits) outside this milestone's charter.

**Future engineering path:** A deliberate provider/model-selection feature (if ever pursued), with its own reliability validation across the full LangGraph investigation path, not just the single-shot shadow-comparison harness M9.3/M9.6 use.

**Relevant artifacts:**
- `backend/scripts/m9_6_real_incident_006_experimental_gpt_oss_smoke.py`
- `backend/chaos/artifacts/real-incidents/REAL-INC-006-EXPERIMENTAL/`

## 15. GPT-5.5 is never a production causal-diagnosis route

**Limitation:** GPT-5.5 (OpenAI) is used in two bounded, non-diagnosis roles only -- the M9.6 model-validation shadow harness, and (M9.7) the ARGUS_CAUSAL_GROUNDING_V3 semantic judge -- it has never been wired into, and is not planned to be wired into, ARGUS's actual production causal-hypothesis-generation path.

**Evidence:** M9.6's run_model_validation_m9_6.py labels every GPT-5.5 row 'Model validation shadow result -- not a new M7 baseline'. M9.7's app/agent/investigation/semantic_judge.py calls GPT-5.5 directly (a separate call path from call_frontier_model()) but ONLY to judge whether already-cited evidence supports an already-generated assertion -- it never proposes a diagnosis, root cause, or mechanism, and hypothesis_generator_node's own structured-output calls remain on the unchanged Groq/Llama production client.

**Current mitigation:** Explicit shadow labeling on model-validation output rows; the semantic judge's own bounded, narrow SemanticJudgeOutput schema structurally cannot return a causal diagnosis (no root_cause/mechanism field exists on it); Settings.semantic_grounding_v3_enabled defaults to False.

**Why accepted:** A frontier-model comparison and a frontier-model evidence-grounding judge both answer bounded capability questions, not a production-diagnosis-readiness one; deliberately kept out of the diagnosis path to avoid conflating 'judges evidence' with 'investigates incidents'.

**Future engineering path:** A deliberately-scoped decision (cost, latency, provider dependency) if GPT-5.5 or a similar frontier model were ever proposed as a production diagnosis or fallback route.

**Relevant artifacts:**
- `backend/evaluations/model_validation/m9_6_shadow_results.json`
- `backend/evaluations/model_validation/m9_6_shadow_report.md`
- `backend/app/agent/investigation/semantic_judge.py`

## 16. ARGUS_CAUSAL_GROUNDING_V3 is opt-in, not yet the production default

**Limitation:** Semantic claim-evidence grounding (M9.7) is computed only when Settings.semantic_grounding_v3_enabled is explicitly set True (default False). Every real investigation to date (REAL-INC-001 through 005) was produced under structural-only ARGUS_CAUSAL_GROUNDING_V2; none has yet been produced with V3 live in the loop.

**Evidence:** app/core/config.py's semantic_grounding_v3_enabled defaults to os.getenv('SEMANTIC_GROUNDING_V3_ENABLED', 'false'); nodes.hypothesis_generator_node only calls validate_semantic_grounding_v3() when that flag is True, and propose_action_node's remediation-safety override only ever fires when the resulting structured_semantic_grounding_v3 state field is populated.

**Current mitigation:** The full contract, deterministic guards, semantic judge, remediation-safety invariant, and evaluation harness are implemented, tested (63 offline tests), and validated against real historical evidence (the REAL-INC-001/005 falsification tests both PASS) -- the feature is production-ready code sitting behind a default-off flag, not unfinished code.

**Why accepted:** Every unresolved claim-evidence pair costs one real live frontier-model call per assertion field (observed ~0.9 judge calls/case in the frozen evaluation set) -- enabling this by default for every production investigation is a deliberate cost/latency tradeoff decision this milestone leaves to an operator, not a defect. M9.7's own charter is the isolated contract + evaluation, not forced production rollout.

**Future engineering path:** Enable by default once cost/latency at production investigation volume is characterized, or narrow the judge call to only the two remediation-gating fields (root_cause_component/failure_mechanism) instead of all five primary fields to reduce call volume.

**Relevant artifacts:**
- `backend/app/core/config.py`
- `backend/app/agent/investigation/nodes.py`
- `backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/report.md`

## 17. Semantic judge is measurably conservative and depends on OpenAI availability

**Limitation:** The frozen 19-case ARGUS_CAUSAL_GROUNDING_V3 evaluation measured a false_rejection_rate of 0.667 (4 of 6 genuinely-supported cases judged unsupported/contradicted) alongside a false_support_rate of 0.000. The judge is also a single external provider (OpenAI) with no configured fallback judge model.

**Evidence:** backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/summary.json; all 4 false rejections trace to the same real cause -- query_metrics values whose `unit` label does not visibly match the magnitude a 'high'/'elevated' rationale claims, which the judge correctly declines to trust on the rationale's word alone. semantic_judge.py's call_semantic_judge() has no non-OpenAI fallback candidate list (unlike the production Groq client's primary/fallback model failover).

**Current mitigation:** The asymmetry is the deliberately accepted direction (false_support_rate is the primary metric this milestone targets, and it is zero); a judge call failure degrades to `not_assessable` (fail-closed, never silently treated as supported) rather than raising or crashing the investigation.

**Why accepted:** M9.7's own rules forbid judge ensembles/majority voting/second-order validators; a single, distinct-provider judge with fail-closed degradation is the bounded design this milestone specifies. Chasing the false-rejection cases further by prompt-tuning against this exact frozen set risks overfitting rather than genuine improvement -- see the evaluation report's own iteration-note disclosure.

**Future engineering path:** A larger, more diverse frozen case set to characterize false-rejection rate with tighter confidence; a fallback judge model/provider (mirroring GroqFailoverClient's pattern) if OpenAI availability becomes a real operational blocker; and/or fixing the underlying query_metrics unit-magnitude inconsistency (app/domain/metrics.py, out of M9.7's own scope) that caused most measured false rejections.

**Relevant artifacts:**
- `backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/report.md`
- `backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/summary.json`
- `backend/app/agent/investigation/semantic_judge.py`

## 18. Investigation-event granularity is per-node/per-tool-call, not per-LLM-call

**Limitation:** `hypothesis_generator_node` makes up to four real LLM calls internally (V2 structured causal hypothesis, V3 structured causal hypothesis, an optional semantic-grounding judge call per unresolved assertion field) but emits exactly one `node.started`/`node.completed` pair. A live Investigation Theater cannot show "generating V3 hypothesis..." as a distinct sub-step from the single `node.completed` event's bounded summary.

**Evidence:** `app/agent/investigation/graph.py`'s `instrument_node()` wraps whole node functions only; `nodes.hypothesis_generator_node()` (`backend/app/agent/investigation/nodes.py`) makes its V2/V3/semantic-grounding calls internally between the wrapper's single started/completed pair, with no intermediate event emission.

**Current mitigation:** `node.completed`'s bounded summary for `hypothesis_generator` (`event_payloads._hypothesis_generator_summary()`) surfaces `structured_causal_status`/`structured_causal_status_v3`/grounding-error counts as a single post-hoc snapshot, so the eventual outcome is fully observable even though the intermediate sub-calls are not.

**Why accepted:** M10.0's own Law 3 explicitly forbids manufacturing a new event type/node per intermediate LLM call without a proven frontend need (`causal_hypothesis.generated`, `grounding.completed`, etc. are named directly as examples NOT to add speculatively). The node-boundary granularity this milestone ships is the minimum sufficient surface; finer-grained sub-node timing is deferred until a real M10.2 frontend need is demonstrated.

**Future engineering path:** If M10.2's Investigation Theater genuinely needs sub-node progress indication, add a narrowly-scoped intermediate event (e.g. `node.progress`) at that specific call site only, following the same bounded-payload discipline -- not a blanket per-LLM-call instrumentation pass.

**Relevant artifacts:**
- `backend/app/agent/investigation/graph.py`
- `backend/app/agent/investigation/nodes.py`
- `backend/app/agent/investigation/event_payloads.py`

## 19. Recovery-baseline and post-execution verification tool calls are not tool.call.*-instrumented

**Limitation:** `tool.call.started/completed/failed/rejected` and the tool-sourced `evidence.recorded` events are emitted only inside `gather_evidence_node`'s LLM-driven tool-calling loop. The read-only metric calls `define_recovery_criteria_node` and `verify_recovery_node` make directly against `TOOLS_BY_NAME[...]` (baseline capture, post-execution recovery check) are visible only through those two nodes' own `node.completed` bounded summaries (`tool_name`/`comparison`/`baseline_capture_failed`, and `outcome`/`resolution_status`/`trust_level` respectively) -- not as discrete tool-call events.

**Evidence:** `backend/app/agent/investigation/nodes.py::define_recovery_criteria_node()`/`verify_recovery_node()` call `TOOLS_BY_NAME[...].invoke(...)` directly, with no `get_event_emitter()`/`config` plumbing at those call sites (unlike `gather_evidence_node`, which received `config` specifically for this purpose -- see Phase G/H of the M10.0 spec).

**Why accepted:** These two calls are deterministic, single, read-only, non-agent-chosen observations (the tool/args are fixed by `RecoveryCriteria`/the incident's own recorded criteria, not selected by the LLM in a loop) -- the M10.0 spec's own event-vocabulary discipline (Law 3) reserves `tool.call.*` for the agentic tool-selection loop it was designed to make observable, not every internal tool invocation in the codebase.

**Future engineering path:** If a future milestone's frontend wants to show the live recovery-verification poll as its own timeline entry, extend `define_recovery_criteria_node`/`verify_recovery_node` with the same `config`-forwarding pattern `gather_evidence_node` already uses -- a small, mechanical, additive change.

**Relevant artifacts:**
- `backend/app/agent/investigation/nodes.py`
- `backend/app/agent/investigation/event_payloads.py`

## 20. Sequence gaps are a designed property, not yet observed in a live run

**Limitation:** `InvestigationEventRepository` explicitly allows and documents permanent sequence gaps (a process can allocate a sequence and crash before inserting the event). The M10.0 live distributed smoke test (`backend/scripts/m10_0_event_stream_smoke.py`) exercised producer-process termination but not a crash mid-allocation, so a real gap has been proven possible by design and by targeted offline/concurrency tests, not observed end-to-end against live MongoDB Atlas.

**Evidence:** `backend/app/repositories/investigation_events.py`'s module docstring; `backend/tests/test_investigation_event_repository.py::test_mongo_repository_gap_is_representable_and_tolerated` simulates the crash window directly against a fake Mongo boundary, not real Atlas.

**Current mitigation:** The contract (`app/domain/events.py`) is explicit that gaps are valid and must never be treated as corruption by a consumer; `list_events()`/the SSE projection never assume contiguity.

**Why accepted:** Deliberately forcing a real mid-allocation process crash against production Atlas to observe a live gap is itself a risky, low-value action (per the M10.0 spec's own chaos-testing non-goals, this milestone does not rerun/extend chaos scenarios) -- the offline concurrency/gap tests plus the honest documented crash window are sufficient evidence of correctness without deliberately corrupting a live run.

**Future engineering path:** If gap frequency in production ever needs measuring, add a lightweight counter/metric comparing `get_latest_sequence()` to `len(list_events())` per incident -- no schema change required.

**Relevant artifacts:**
- `backend/app/repositories/investigation_events.py`

## 21. Live SSE/approval flow is validated by mocked tests, not a real running backend

**Limitation:** M10.2's Investigation Theater consumes the real `GET /incidents/{id}/events` SSE stream and the real `POST /incidents/{id}/approve` mutation, but this was verified with a fake `EventSource` double, a stubbed `fetch`, and a `next start` production-build smoke test run with NO backend process present (confirming honest "backend unavailable" states) -- not against a real, credentialed, running FastAPI+ARQ+Mongo+Redis+Groq/OpenAI backend end to end.

**Evidence:** The sandboxed environment this milestone was built in has no installed Python backend dependencies (`ModuleNotFoundError: No module named 'fastapi'`) and no Groq/OpenAI/MongoDB/Redis credentials configured.

**Current mitigation:** `frontend/tests/event-stream.test.ts` exercises every connection-state transition (`unavailable`/`connecting`/`open`/`error`/`closed`) and malformed-event rejection against a realistic fake `EventSource`; `frontend/tests/api-proxy.test.ts` proves the same-origin proxy layer forwards `Last-Event-ID`/`after_sequence` correctly and never fabricates a response when the backend is unreachable.

**Why accepted:** Reproducing M5/M8.5/M10.0's own live-distributed-validation standard requires real provider credentials and a running Mongo/Redis/backend topology this session does not have -- reporting the gap honestly is preferable to claiming an unverified live pass.

**Future engineering path:** Run `backend/scripts/m10_0_event_stream_smoke.py`-style validation with the frontend proxy layer in front of it: submit a real alert, watch the SSE stream populate the Theater live, approve through the real UI control, and confirm the completion panel reflects the real terminal event -- ideally with the worker process killed mid-investigation, mirroring M10.0's own resume proof.

**Relevant artifacts:**
- `frontend/lib/investigation/event-stream.ts`
- `frontend/lib/api/proxy.ts`
- `backend/scripts/m10_0_event_stream_smoke.py`

## 22. Bundled showcase assets are a synced copy, not a build-time-generated artifact

**Limitation:** `frontend/public/showcase/` is populated by manually running `pnpm sync:showcase` (`frontend/scripts/sync-showcase-assets.mjs`), a byte-for-byte copy of the backend-generated, hash-verified `showcase/` package. `next build` does not run this script automatically, so a future regeneration of `showcase/` (e.g. a new REAL-INC-006) will not appear in the frontend until someone re-runs the sync script and commits the result.

**Evidence:** `frontend/scripts/sync-showcase-assets.mjs`'s own docstring; `package.json`'s `sync:showcase` script is a manual step, not wired into `build`/`predev`.

**Current mitigation:** The copy is byte-for-byte, never transformed, so `backend/scripts/validate_showcase_package.py`'s hash checks against the canonical `showcase/` directory remain the source of truth for whether the backend package itself is intact; a stale frontend copy is a sync problem, not a corruption problem, and is always detectable by diffing against `showcase/manifest.json`.

**Why accepted:** Wiring the sync into the Next.js build pipeline would couple a frontend build to the presence of the sibling `showcase/` source directory (not guaranteed in every deployment checkout, e.g. a frontend-only Vercel deploy from a monorepo subpath) -- a manual, documented sync step is simpler and more robust for a rarely-changing, already-frozen asset set.

**Future engineering path:** If showcase incidents start changing frequently, add a CI check that fails the build when `frontend/public/showcase/manifest.json`'s hashes don't match `showcase/manifest.json`'s, rather than silently drifting.

**Relevant artifacts:**
- `frontend/scripts/sync-showcase-assets.mjs`
- `backend/scripts/validate_showcase_package.py`

## 23. Human-approval reason text is not recoverable from the current API contract

**Limitation:** `POST /incidents/{id}/approve`'s `reason` field is real user input, but `InvestigationService.approve()` only ever emits `has_reason: bool` onto the durable event log (`approval.resolved`'s payload), and `IncidentRecord`/`incident_to_dict()` never persists the reason text at all. The Investigation Theater's `ApprovalPanel` therefore can never display WHY a human approved or rejected an action, even immediately after they typed it in the same session, unless the browser tab that submitted it is still open.

**Evidence:** `backend/app/services/investigation.py::approve()`'s `_emit(..., payload={"decision": decision, "has_reason": bool(reason)})`; `IncidentRecord` (`backend/app/repositories/incidents.py`) has no `approval_reason`-equivalent field alongside `approval_decision`.

**Current mitigation:** `ApprovalPanel` renders an explicit "Reason text is not exposed by the current API contract" message rather than silently omitting the field or showing a stale/guessed value.

**Why accepted:** This is a real, pre-existing backend contract gap M10.2's instructions explicitly forbid closing unilaterally ("keep them additive... explain why the frontend cannot reasonably avoid the change" -- here the frontend CAN reasonably avoid it, by being honest about the gap, so no backend change was made).

**Future engineering path:** If a future milestone wants reason text surfaced, add an `approval_reason: str` field to `IncidentRecord`/`incident_to_dict()` (mirroring the existing `escalation_reason` field's pattern) and include it (bounded) in the `approval.resolved` event payload -- a small, additive backend change with an obvious frontend consumer already built to receive it.

**Relevant artifacts:**
- `backend/app/services/investigation.py`
- `frontend/components/theater/approval-panel.tsx`

## 24. Per-node execution status is unavailable for showcase replay by design

**Limitation:** The Investigation Theater's execution-graph panel (`NodeGraphPanel`) shows the real 14-node lifecycle for live investigations, but always renders an explicit unavailable state for the five REAL-INC-001..005 showcase incidents -- there is no node-by-node view for replayed history, only the curated timeline.

**Evidence:** `ARGUS_INVESTIGATION_REPLAY_V1`'s `ReplayEvent.phase` vocabulary (`backend/evaluations/replay/contract.py`) does not map 1:1 onto the real 14-node graph order (e.g. a `tool_result` phase entry could belong to any of up to three `gather_evidence` rounds, and several phases like `forensic_result` have no corresponding graph node at all).

**Current mitigation:** `lib/investigation/showcase-reducer.ts` returns `nodes: unavailable(...)` unconditionally rather than guessing a per-node status list from the phase timeline.

**Why accepted:** Inferring node-by-node status from a curated narrative timeline is exactly the "synthesize historical transitions" this milestone's instructions forbid -- an honest, visible fidelity gap between the two sources is preferable to a plausible-looking but unverifiable reconstruction.

**Future engineering path:** None planned -- this is a structural property of the two different backend contracts (event log vs. curated transcript), not a defect. It would only be closable by re-running these five historical incidents through the M10.0 event-emission path, which is out of scope (they are frozen, hash-anchored historical artifacts).

**Relevant artifacts:**
- `frontend/lib/investigation/showcase-reducer.ts`
- `backend/evaluations/replay/contract.py`
- `backend/tests/test_investigation_event_repository.py`
- `backend/scripts/m10_0_event_stream_smoke.py`
