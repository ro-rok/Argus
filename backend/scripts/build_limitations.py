"""M9.5: known-limitations document generation.

Single source of truth for ARGUS's evidence-backed limitations (the
`LIMITATIONS` list below). Renders:
  - docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md (reviewer-readable)
  - showcase/limitations.json (frontend-consumable, schema-validated)

Every entry cites a real, checked artifact path -- this script does not
invent evidence; it restates already-accepted M7/M8/M9 findings in a single
consistent structure. Re-running is idempotent: the same LIMITATIONS list
always produces the same two files.

Run with:
    python backend/scripts/build_limitations.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.showcase.limitations_schema import (  # noqa: E402
    LIMITATIONS_CONTRACT_VERSION,
    LimitationEntry,
    LimitationsDocument,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_OUTPUT_PATH = REPO_ROOT / "docs" / "ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md"
JSON_OUTPUT_PATH = REPO_ROOT / "showcase" / "limitations.json"

LIMITATIONS: list[dict] = [
    {
        "id": 1,
        "slug": "lexical-query-vocabulary-gap",
        "title": "Lexical query-vocabulary gap against literal-substring log search",
        "limitation": (
            "search_logs matches literal case-insensitive substrings only. Even when the agent constructs fully "
            "contract-compliant, single-concept queries, its literal word choice may never intersect the exact "
            "vocabulary the underlying log line actually uses, so relevant evidence can go unretrieved without any "
            "syntax error or contract violation occurring."
        ),
        "evidence": (
            "REAL-INC-003 issued nine valid, single-concept search_logs queries (e.g. 'payment dependency failure', "
            "'connection pool exhausted', 'payment service unavailable') with zero contract rejections, yet "
            "connection_failure_evidence_returned=False -- none of the literal phrases matched the fault's actual log "
            "vocabulary (e.g. the structured 'connection_error' status_code label)."
        ),
        "current_mitigation": (
            "ARGUS_TOOL_QUERY_CONTRACT_V2 (backend/app/agent/investigation/tool_query_contract.py) deterministically "
            "rejects impossible boolean/regex/wildcard/DSL-shaped queries before they reach the provider, eliminating "
            "the class of failure where a query is structurally guaranteed to return zero matches (seen in "
            "REAL-INC-001/002). It does not and cannot fix vocabulary mismatch on an otherwise-valid literal query."
        ),
        "why_accepted": (
            "Syntax validation is deterministic and fully solvable; vocabulary grounding is a separate, harder semantic "
            "problem that was explicitly out of scope for M8.10 and remains out of scope for M9 (no evaluator/retrieval "
            "changes permitted in this milestone)."
        ),
        "future_engineering_path": (
            "Query-vocabulary grounding: surface the log schema's known literal tokens (see "
            "backend/knowledge/phase_b/runbooks/observability-guide.md) to the agent, or add a log-token suggestion "
            "step that proposes a retry query when zero matches are returned for a plausible concept."
        ),
        "relevant_artifacts": [
            "backend/evaluations/chaos/forensics/REAL-INC-003/report.md",
            "backend/evaluations/chaos/forensics/REAL-INC-003/findings.json",
            "backend/app/agent/investigation/tool_query_contract.py",
            "showcase/incidents/REAL-INC-003/replay.json",
        ],
    },
    {
        "id": 2,
        "slug": "structural-grounding-not-semantic-entailment",
        "title": "Structural grounding does not fully prove semantic entailment",
        "limitation": (
            "ARGUS_CAUSAL_GROUNDING_V2 only checks that a populated causal assertion cites at least one structurally "
            "valid 'supports' evidence ID -- it never checks that the cited evidence's content is semantically "
            "relevant to the asserted value. A citation can be structurally grounded and still be a non-sequitur."
        ),
        "evidence": (
            "M8.7 (REAL-INC-001): failure_mechanism='Payment dependency timeout' cited list_recent_deploys:obs-2 (a "
            "checkout-service promo-code cache deploy, unrelated to payment timeouts) as its 'supports' reference -- "
            "structurally valid, semantically irrelevant, yet grounding passed. M8.9 (REAL-INC-002) independently "
            "classified the same gap as 'semantic_grounding_gap' in its residual failure taxonomy."
        ),
        "current_mitigation": (
            "M9.7 built ARGUS_CAUSAL_GROUNDING_V3 (app/agent/investigation/{semantic_grounding,semantic_judge}.py): "
            "deterministic evidence-shape guards for failed-tool/query-rejected citations plus a bounded, distinct-"
            "model (GPT-5.5) semantic judge for unresolved claim-evidence pairs, additive on top of the completely "
            "unmodified ARGUS_CAUSAL_GROUNDING_V2 structural check. Both REAL-INC-001's and REAL-INC-005's original "
            "false-positive citations are now correctly detected as `unsupported` when replayed through V3 (see "
            "backend/evaluations/semantic_grounding/runs/real-inc-00{1,5}-falsification-v1/report.json), and the "
            "frozen 19-case evaluation set measured false_support_rate=0.000. See limitation #16/#17 for what V3 "
            "does not yet cover."
        ),
        "why_accepted": (
            "V2 itself remains completely unmodified (byte-identical, hash-verified) -- this entry documents V2's "
            "own known ceiling, which V3 now measurably addresses as an additive, opt-in layer rather than by "
            "loosening or replacing V2."
        ),
        "future_engineering_path": (
            "Wire ARGUS_CAUSAL_GROUNDING_V3 into production by default (currently opt-in via "
            "Settings.semantic_grounding_v3_enabled, default False, owing to live-judge-call cost/latency) once its "
            "false-rejection rate is further characterized against a larger case set -- see limitation #17."
        ),
        "relevant_artifacts": [
            "backend/evaluations/chaos/forensics/REAL-INC-001/report.md",
            "backend/evaluations/chaos/forensics/REAL-INC-002/findings.json",
            "backend/app/agent/investigation/semantic_grounding.py",
            "backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/report.md",
        ],
    },
    {
        "id": 3,
        "slug": "m7-comparison-set-not-unbiased-holdout",
        "title": "The M7 comparison set is a paired engineering comparison, not an unbiased holdout",
        "limitation": (
            "The 25-incident golden dataset and its V1/structured-causal comparison were built and reviewed by the "
            "same engineering effort that built ARGUS -- it is well-suited to measuring the effect of a specific "
            "change (e.g. free-text vs. structured scoring) but is not an independently sourced, blind holdout set."
        ),
        "evidence": (
            "backend/evaluations/manifests/argus_e2e_manifest_v1.json's root_cause_derivation_policy documents "
            "'reviewed_manual_map_v1' -- a human-authored label map reviewed by the same team; "
            "backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/ is explicitly documented as a "
            "paired re-scoring of the same incidents, not a new independent sample."
        ),
        "current_mitigation": (
            "Honest labeling throughout (comparison reports explicitly state they are not a replacement/official "
            "baseline) and frozen baseline preservation via the errata process "
            "(backend/evaluations/errata/), which corrects documentation without ever mutating frozen records."
        ),
        "why_accepted": (
            "Building an external, independently-sourced holdout is a substantial undertaking outside M9's showcase-"
            "evidence charter; the existing set is accurately described as what it is, not miscategorized as an "
            "unbiased benchmark."
        ),
        "future_engineering_path": "An external or expanded holdout dataset, sourced or reviewed independently of the implementing team.",
        "relevant_artifacts": [
            "backend/evaluations/manifests/argus_e2e_manifest_v1.json",
            "backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/comparison_report.md",
            "backend/evaluations/errata/",
        ],
    },
    {
        "id": 4,
        "slug": "historical-artifact-contracts-differ",
        "title": "Historical artifact contracts differ across REAL-INC-001, REAL-INC-002, and REAL-INC-003",
        "limitation": (
            "REAL-INC-001's run artifact predates per-tool-call evidence-trace/retrieved-context-trace "
            "instrumentation; REAL-INC-002/003 carry bounded evidence_trace, retrieved_context_trace, and "
            "causal_prompt_trace fields REAL-INC-001 lacks entirely."
        ),
        "evidence": (
            "M8.7's forensic report on REAL-INC-001 required one authorized, read-only MongoDB read of the "
            "still-persisted incident document to answer questions the on-disk run.json artifact alone could not "
            "(no evidence_trace field exists in that schema version); REAL-INC-002/003's forensic reports "
            "(M8.9/M8.10) are explicitly 'artifact-only analysis -- no MongoDB lookup was performed or needed'."
        ),
        "current_mitigation": (
            "The M9.2 replay contract (ARGUS_INVESTIGATION_REPLAY_V1) tags every timeline event with a "
            "provenance_class, and uses historical_unavailable with an explicit reason for any node this exporter "
            "could not reconstruct at all -- the gap is made visible in the showcase artifact rather than papered "
            "over with fabricated events."
        ),
        "why_accepted": (
            "Retroactively fabricating REAL-INC-001 instrumentation that was never captured would misrepresent an "
            "immutable, accepted artifact; M9's rules forbid mutating REAL-INC-001/002/003 in any case."
        ),
        "future_engineering_path": "All future real-incident runs use M8.8+ trace fields (evidence_trace, retrieved_context_trace, causal_prompt_trace) from the outset.",
        "relevant_artifacts": [
            "backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json",
            "backend/chaos/artifacts/real-incidents/REAL-INC-002/run-20260708T170507Z-4826ef46/run.json",
            "showcase/incidents/REAL-INC-001/replay.json",
        ],
    },
    {
        "id": 5,
        "slug": "model-provider-latency-and-rate-limits",
        "title": "Model-provider latency and rate-limit sensitivity",
        "limitation": (
            "Live investigations depend on external LLM provider availability, latency, and rate limits, which are "
            "outside ARGUS's control and can vary run to run."
        ),
        "evidence": (
            "backend/app/providers/llm/groq.py's GroqFailoverClient implements explicit rate-limit detection, "
            "bounded retry, and primary/fallback model + multi-API-key failover -- direct evidence this class of "
            "failure is real and was engineered around, not hypothetical."
        ),
        "current_mitigation": (
            "Multi-model/multi-key failover with bounded retry (GroqFailoverClient), structured skipped-result "
            "handling wherever a live call is optional (M9.3), and a fully static, provider-independent replay mode "
            "for demo purposes (M9.4's showcase package)."
        ),
        "why_accepted": (
            "Provider variability cannot be eliminated for a system that genuinely calls live LLMs; failover plus a "
            "frozen replay fallback is the practical mitigation rather than an unrealistic promise of zero live-call "
            "risk."
        ),
        "future_engineering_path": "A dedicated provider circuit breaker with wider cached-demo-artifact coverage.",
        "relevant_artifacts": [
            "backend/app/providers/llm/groq.py",
            "showcase/",
        ],
    },
    {
        "id": 6,
        "slug": "confidence-calibration-bounded-by-corpus",
        "title": "Confidence calibration remains bounded by the current evaluation corpus",
        "limitation": (
            "Confidence/calibration metrics are only as reliable as the 25-incident golden dataset they are measured "
            "against; real chaos incidents to date have not emitted a numeric confidence value at all."
        ),
        "evidence": (
            "backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/report.md documents calibration/ECE over the "
            "golden set; REAL-INC-001/002/003's structured causal hypotheses all show `uncertainty: null` on every "
            "assertion (see showcase/incidents/*/replay.json's causal_hypothesis events)."
        ),
        "current_mitigation": "Calibration bounds and methodology are documented explicitly in the M7 evaluation report rather than presented as a definitive, dataset-independent number.",
        "why_accepted": "Expanding the calibration dataset is a scope decision outside M9's showcase-evidence charter, which explicitly forbids confidence-weight changes.",
        "future_engineering_path": "A larger, more diverse dataset with continuous calibration monitoring over time.",
        "relevant_artifacts": [
            "backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/report.md",
            "showcase/incidents/REAL-INC-001/replay.json",
        ],
    },
    {
        "id": 7,
        "slug": "chaos-testbed-scope-is-controlled",
        "title": "Chaos testbed covers three controlled fault classes rather than arbitrary production failures",
        "limitation": (
            "As of M9.6, five real-incident investigations exercise three distinct chaos scenarios -- chaos-001 "
            "(payment-service hard process-termination outage, REAL-INC-001/002/003), chaos-002 (payment-service "
            "downstream latency/timeout degradation, REAL-INC-004), and chaos-003 (bounded CPU resource pressure/"
            "saturation on product-catalog-service, REAL-INC-005) -- against a small, purpose-built four-service "
            "testbed. This is real, meaningful breadth across fault classes, but still not an open-ended production "
            "environment: three scenarios, four services, no arbitrary production topology or failure combination."
        ),
        "evidence": "backend/chaos/artifacts/real-incidents/ contains five real-incident runs across exactly three scenario_ids (chaos-001 x3, chaos-002 x1, chaos-003 x1), all against the checkout/payment/catalog/gateway testbed (testbed/).",
        "current_mitigation": "Controlled reproducibility (chaos-001 run three times let M8 isolate specific defects precisely; chaos-002/003's M9.6 acceptance-signal repairs were each validated by fresh live characterization before use) and honest scope documentation, including this document.",
        "why_accepted": "A small number of controlled, well-understood scenarios is what allowed M8 to isolate and fix specific defects (schema ambiguity, then query syntax) with high confidence, and M9.6 to add breadth deliberately (one new scenario per fault class, not a grab-bag); broader coverage further would trade precision for breadth prematurely.",
        "future_engineering_path": "A broader chaos scenario library covering additional fault classes (e.g. memory pressure, partial/intermittent failures, multi-fault combinations) and services.",
        "relevant_artifacts": [
            "backend/chaos/artifacts/real-incidents/",
            "testbed/",
            "showcase/comparisons/multi_scenario_real_incident_comparison.json",
        ],
    },
    {
        "id": 8,
        "slug": "public-demo-defaults-to-frozen-replay",
        "title": "Public demo may default to frozen replay rather than live fault injection",
        "limitation": "A public-facing demo running live chaos injection against shared infrastructure carries safety, cost, and reliability risk that a showcase/interview context should not assume.",
        "evidence": "The M9 showcase package (showcase/) is explicitly designed to run without MongoDB Atlas, Redis, Groq, OpenAI, the chaos testbed, or a live backend.",
        "current_mitigation": "Immutable, pre-generated replay artifacts (ARGUS_INVESTIGATION_REPLAY_V1) let a reviewer inspect a full investigation without triggering any live system.",
        "why_accepted": "M9 explicitly excludes deployment and frontend work; live fault injection safety gating is deferred to M10/M11 by design, not overlooked.",
        "future_engineering_path": "A gated, rate-limited live-trigger demo mode, added deliberately in a later milestone.",
        "relevant_artifacts": [
            "showcase/manifest.json",
            "showcase/incidents/",
        ],
    },
    {
        "id": 9,
        "slug": "list-recent-deploys-lacks-real-provider",
        "title": "list_recent_deploys still lacks a real external provider",
        "limitation": "list_recent_deploys returns simulated deploy history; it is not backed by a real GitHub/CI/CD integration.",
        "evidence": "backend/app/agent/investigation/tools.py's module docstring states directly: 'list_recent_deploys is untouched -- no real provider exists for it yet'; evidence_trace entries for this tool show provider_source=null (vs 'structured'/'prometheus' for the other two tools).",
        "current_mitigation": "The gap is honestly labeled at the source (null provider_source, explicit docstring) rather than presented as a real integration.",
        "why_accepted": "Building a real CI/CD provider integration is a distinct, separately-scoped engineering effort outside M9's evidence-package charter.",
        "future_engineering_path": "A real GitHub/CI/CD provider integration, following the same real-provider pattern already used for query_metrics (Prometheus) and search_logs (structured logs).",
        "relevant_artifacts": [
            "backend/app/agent/investigation/tools.py",
            "backend/chaos/artifacts/real-incidents/REAL-INC-002/run-20260708T170507Z-4826ef46/run.json",
        ],
    },
    {
        "id": 10,
        "slug": "legacy-vs-v3-evaluator-contracts-differ",
        "title": "Legacy real-incident match summary and V3 causal evaluation use different evaluator contracts",
        "limitation": "run.json's embedded chaos_match_summary (scored against the inherently ambiguous V2 affected_component field) and the forensic reports' V3-based scoring are different, non-comparable evaluator contracts -- they are not expected to agree.",
        "evidence": "REAL-INC-003: chaos_match_summary.overall_real_incident_pass=False (V2, frozen contract) while the M8.10 forensic pass's v3_overall_pass=True (V3) -- both correct under their own contracts, for a diagnosis that is, in substance, fully correct.",
        "current_mitigation": "Separate report fields and explicit contract-version labels throughout (evaluator_contract on every M9.2 replay event; CAUSAL_CONTRACT_V2/CAUSAL_CONTRACT_V3 constants in backend/evaluations/chaos/schemas.py).",
        "why_accepted": "V2 remaining frozen and comparable across all three incidents is what let M8 measure the V3 schema's actual improvement; conflating the two contracts would erase that comparison history.",
        "future_engineering_path": "Continue versioning evaluator contracts explicitly rather than silently replacing one with another.",
        "relevant_artifacts": [
            "backend/evaluations/chaos/scorer.py",
            "backend/evaluations/chaos/scorer_v3.py",
            "showcase/incidents/REAL-INC-003/replay.json",
        ],
    },
    {
        "id": 11,
        "slug": "model-validation-is-shadow-not-baseline",
        "title": "Model-validation notebook is shadow validation, not an official replacement baseline",
        "limitation": "M9.3's model/embedding comparison study answers a provider/model-boundary question; it must never be read as a new, official ARGUS_E2E_BASELINE_V1-equivalent quality benchmark.",
        "evidence": "M9.3 artifacts are written under backend/evaluations/model_validation/, a separate path from the frozen backend/evaluations/runs/ baseline, and every output row is labeled 'Model validation shadow result -- not a new M7 baseline.'",
        "current_mitigation": "Separate artifact path, explicit labeling on every output, and a hard cap on comparison-case count (at most 3 real incidents + 5 golden incidents, 8 cases/model max) so the study cannot be mistaken for a full re-benchmark.",
        "why_accepted": "M9's global rules explicitly forbid creating a new correctness milestone; a bounded, clearly-labeled shadow study answers the model-boundary question without that risk.",
        "future_engineering_path": "A formal new benchmark, only if separately scoped and explicitly approved as such.",
        "relevant_artifacts": [
            "backend/evaluations/model_validation/",
        ],
    },
    {
        "id": 12,
        "slug": "gpt-oss-frontier-depend-on-provider-availability",
        "title": "gpt-oss/frontier comparisons depend on configured provider availability",
        "limitation": "Frontier and gpt-oss model rows in the M9.3 comparison can only be populated when an already-configured provider path can actually serve that model; a configured model name alone does not prove availability.",
        "evidence": "M9.3's model_validation_results.json records provider/model_id/model_family/availability_status/skip_reason for every row; unavailable models are recorded as status=skipped with a real reason, never silently substituted for a different model family.",
        "current_mitigation": "Explicit skipped-status rows with real provider error reasons (never a fabricated 'unavailable' when the true cause is unconfirmed), and a hard rule against adding a new hosted provider solely to guarantee gpt-oss availability.",
        "why_accepted": "M9 explicitly forbids adding new hosted providers or downloading multi-GB local model weights solely to backfill a comparison row; honest skips preserve the comparison's integrity better than a disguised substitution would.",
        "future_engineering_path": "Stable hosted endpoints for the missing model family, or a supported local-inference runtime path, added deliberately in a later milestone.",
        "relevant_artifacts": [
            "backend/evaluations/model_validation/model_validation_results.json",
        ],
    },
    {
        "id": 13,
        "slug": "chaos-testbed-lacks-cpu-utilization-metric",
        "title": "Chaos testbed has no real CPU-utilization Prometheus metric",
        "limitation": (
            "The resource-pressure/saturation fault class (chaos-003) has no direct CPU-utilization signal "
            "available to the agent -- query_metrics's 'utilization' semantic has never had real data behind it in "
            "this testbed (no cAdvisor or equivalent container-CPU exporter), so the agent can only infer resource "
            "pressure indirectly, via elevated latency."
        ),
        "evidence": (
            "REAL-INC-005: the agent explicitly attempted query_metrics with metric names 'cache hit rate', 'CPU "
            "utilization', and 'utilization' -- all three failed at the provider level ('Prometheus provider does "
            "not support metric_semantic=None' / no data for the 'utilization' semantic). "
            "app/providers/observability/metrics/prometheus.py's own docstring already documented this gap "
            "(M8.3) as a known, deliberate honesty choice rather than a fabricated signal."
        ),
        "current_mitigation": "The provider raises an explicit, typed error rather than fabricating a CPU reading; the M9.6 forensic report for REAL-INC-005 documents the agent's own correct attempt to query CPU evidence and the infrastructure's inability to supply it.",
        "why_accepted": "Adding a real container-CPU exporter (cAdvisor or equivalent) is a distinct, separately-scoped infrastructure effort outside M9.6's scenario-contract-repair charter, which explicitly favored a heavier concurrent-load profile over a new metric source for chaos-003's acceptance signal.",
        "future_engineering_path": "A real cAdvisor (or equivalent) container-CPU exporter wired into query_metrics's 'utilization' semantic, giving the agent direct resource-saturation evidence instead of only an indirect latency proxy.",
        "relevant_artifacts": [
            "backend/app/providers/observability/metrics/prometheus.py",
            "backend/evaluations/chaos/forensics/REAL-INC-005/findings.json",
            "showcase/incidents/REAL-INC-005/replay.json",
        ],
    },
    {
        "id": 14,
        "slug": "gpt-oss-live-mode-experimental",
        "title": "Full live gpt-oss-120b investigations are experimental, not a production route",
        "limitation": "gpt-oss-120b is not the configured production model; a full live ARGUS investigation using it as the primary model path is an explicitly experimental, one-off exercise, not a supported or continuously-validated route.",
        "evidence": "REAL-INC-006-EXPERIMENTAL (M9.6) ran ARGUS's real production graph with GROQ_PRIMARY_MODEL/GROQ_FALLBACK_MODEL both set to openai/gpt-oss-120b for that process only, never touching the default configuration; the incident_id itself is marked EXPERIMENTAL and its artifact is separate from REAL-INC-004/005's production-Llama artifacts.",
        "current_mitigation": "Clearly experimental incident-ID naming, a standalone one-off script (backend/scripts/m9_6_real_incident_006_experimental_gpt_oss_smoke.py) never wired into the production default path, and honest reporting of the outcome (whether it succeeds or fails) rather than silently retrying as Llama.",
        "why_accepted": "M9.6 explicitly scopes this as 'at most one optional experimental' run -- a full continuously-supported gpt-oss production route is a distinct, separately-scoped decision (provider cost, structured-output reliability across the whole graph, rate limits) outside this milestone's charter.",
        "future_engineering_path": "A deliberate provider/model-selection feature (if ever pursued), with its own reliability validation across the full LangGraph investigation path, not just the single-shot shadow-comparison harness M9.3/M9.6 use.",
        "relevant_artifacts": [
            "backend/scripts/m9_6_real_incident_006_experimental_gpt_oss_smoke.py",
            "backend/chaos/artifacts/real-incidents/REAL-INC-006-EXPERIMENTAL/",
        ],
    },
    {
        "id": 15,
        "slug": "gpt-5-5-shadow-only",
        "title": "GPT-5.5 is never a production causal-diagnosis route",
        "limitation": "GPT-5.5 (OpenAI) is used in two bounded, non-diagnosis roles only -- the M9.6 model-validation shadow harness, and (M9.7) the ARGUS_CAUSAL_GROUNDING_V3 semantic judge -- it has never been wired into, and is not planned to be wired into, ARGUS's actual production causal-hypothesis-generation path.",
        "evidence": "M9.6's run_model_validation_m9_6.py labels every GPT-5.5 row 'Model validation shadow result -- not a new M7 baseline'. M9.7's app/agent/investigation/semantic_judge.py calls GPT-5.5 directly (a separate call path from call_frontier_model()) but ONLY to judge whether already-cited evidence supports an already-generated assertion -- it never proposes a diagnosis, root cause, or mechanism, and hypothesis_generator_node's own structured-output calls remain on the unchanged Groq/Llama production client.",
        "current_mitigation": "Explicit shadow labeling on model-validation output rows; the semantic judge's own bounded, narrow SemanticJudgeOutput schema structurally cannot return a causal diagnosis (no root_cause/mechanism field exists on it); Settings.semantic_grounding_v3_enabled defaults to False.",
        "why_accepted": "A frontier-model comparison and a frontier-model evidence-grounding judge both answer bounded capability questions, not a production-diagnosis-readiness one; deliberately kept out of the diagnosis path to avoid conflating 'judges evidence' with 'investigates incidents'.",
        "future_engineering_path": "A deliberately-scoped decision (cost, latency, provider dependency) if GPT-5.5 or a similar frontier model were ever proposed as a production diagnosis or fallback route.",
        "relevant_artifacts": [
            "backend/evaluations/model_validation/m9_6_shadow_results.json",
            "backend/evaluations/model_validation/m9_6_shadow_report.md",
            "backend/app/agent/investigation/semantic_judge.py",
        ],
    },
    {
        "id": 16,
        "slug": "semantic-grounding-v3-opt-in-only",
        "title": "ARGUS_CAUSAL_GROUNDING_V3 is opt-in, not yet the production default",
        "limitation": (
            "Semantic claim-evidence grounding (M9.7) is computed only when Settings.semantic_grounding_v3_enabled "
            "is explicitly set True (default False). Every real investigation to date (REAL-INC-001 through 005) "
            "was produced under structural-only ARGUS_CAUSAL_GROUNDING_V2; none has yet been produced with V3 live "
            "in the loop."
        ),
        "evidence": (
            "app/core/config.py's semantic_grounding_v3_enabled defaults to os.getenv('SEMANTIC_GROUNDING_V3_ENABLED', "
            "'false'); nodes.hypothesis_generator_node only calls validate_semantic_grounding_v3() when that flag is "
            "True, and propose_action_node's remediation-safety override only ever fires when the resulting "
            "structured_semantic_grounding_v3 state field is populated."
        ),
        "current_mitigation": (
            "The full contract, deterministic guards, semantic judge, remediation-safety invariant, and evaluation "
            "harness are implemented, tested (63 offline tests), and validated against real historical evidence "
            "(the REAL-INC-001/005 falsification tests both PASS) -- the feature is production-ready code sitting "
            "behind a default-off flag, not unfinished code."
        ),
        "why_accepted": (
            "Every unresolved claim-evidence pair costs one real live frontier-model call per assertion field "
            "(observed ~0.9 judge calls/case in the frozen evaluation set) -- enabling this by default for every "
            "production investigation is a deliberate cost/latency tradeoff decision this milestone leaves to an "
            "operator, not a defect. M9.7's own charter is the isolated contract + evaluation, not forced production "
            "rollout."
        ),
        "future_engineering_path": (
            "Enable by default once cost/latency at production investigation volume is characterized, or narrow the "
            "judge call to only the two remediation-gating fields (root_cause_component/failure_mechanism) instead "
            "of all five primary fields to reduce call volume."
        ),
        "relevant_artifacts": [
            "backend/app/core/config.py",
            "backend/app/agent/investigation/nodes.py",
            "backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/report.md",
        ],
    },
    {
        "id": 17,
        "slug": "semantic-judge-false-rejection-and-provider-dependency",
        "title": "Semantic judge is measurably conservative and depends on OpenAI availability",
        "limitation": (
            "The frozen 19-case ARGUS_CAUSAL_GROUNDING_V3 evaluation measured a false_rejection_rate of 0.667 "
            "(4 of 6 genuinely-supported cases judged unsupported/contradicted) alongside a false_support_rate of "
            "0.000. The judge is also a single external provider (OpenAI) with no configured fallback judge model."
        ),
        "evidence": (
            "backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/summary.json; all 4 false "
            "rejections trace to the same real cause -- query_metrics values whose `unit` label does not visibly "
            "match the magnitude a 'high'/'elevated' rationale claims, which the judge correctly declines to trust "
            "on the rationale's word alone. semantic_judge.py's call_semantic_judge() has no non-OpenAI fallback "
            "candidate list (unlike the production Groq client's primary/fallback model failover)."
        ),
        "current_mitigation": (
            "The asymmetry is the deliberately accepted direction (false_support_rate is the primary metric this "
            "milestone targets, and it is zero); a judge call failure degrades to `not_assessable` (fail-closed, "
            "never silently treated as supported) rather than raising or crashing the investigation."
        ),
        "why_accepted": (
            "M9.7's own rules forbid judge ensembles/majority voting/second-order validators; a single, distinct-"
            "provider judge with fail-closed degradation is the bounded design this milestone specifies. Chasing the "
            "false-rejection cases further by prompt-tuning against this exact frozen set risks overfitting rather "
            "than genuine improvement -- see the evaluation report's own iteration-note disclosure."
        ),
        "future_engineering_path": (
            "A larger, more diverse frozen case set to characterize false-rejection rate with tighter confidence; "
            "a fallback judge model/provider (mirroring GroqFailoverClient's pattern) if OpenAI availability becomes "
            "a real operational blocker; and/or fixing the underlying query_metrics unit-magnitude inconsistency "
            "(app/domain/metrics.py, out of M9.7's own scope) that caused most measured false rejections."
        ),
        "relevant_artifacts": [
            "backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/report.md",
            "backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/summary.json",
            "backend/app/agent/investigation/semantic_judge.py",
        ],
    },
]


def render_markdown(entries: list[LimitationEntry]) -> str:
    lines = [
        "# ARGUS Known Limitations and Engineering Decisions",
        "",
        "Evidence-backed limitations ARGUS knowingly accepts as of Milestone 9 (Showcase Evidence Package). "
        "Every entry below cites a real, checked artifact -- this is not a generic AI-disclaimer list.",
        "",
    ]
    for entry in entries:
        lines.append(f"## {entry.id}. {entry.title}")
        lines.append("")
        lines.append(f"**Limitation:** {entry.limitation}")
        lines.append("")
        lines.append(f"**Evidence:** {entry.evidence}")
        lines.append("")
        lines.append(f"**Current mitigation:** {entry.current_mitigation}")
        lines.append("")
        lines.append(f"**Why accepted:** {entry.why_accepted}")
        lines.append("")
        lines.append(f"**Future engineering path:** {entry.future_engineering_path}")
        lines.append("")
        lines.append("**Relevant artifacts:**")
        for artifact in entry.relevant_artifacts:
            lines.append(f"- `{artifact}`")
        lines.append("")
    return "\n".join(lines)


def build_limitations_document() -> LimitationsDocument:
    entries = [LimitationEntry.model_validate(item) for item in LIMITATIONS]
    return LimitationsDocument(
        contract_version=LIMITATIONS_CONTRACT_VERSION,
        limitation_count=len(entries),
        limitations=entries,
    )


def main() -> None:
    document = build_limitations_document()
    DOC_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_OUTPUT_PATH.write_text(render_markdown(document.limitations), encoding="utf-8")
    JSON_OUTPUT_PATH.write_text(json.dumps(document.model_dump(mode="json"), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {DOC_OUTPUT_PATH.relative_to(REPO_ROOT)}")
    print(f"Wrote {JSON_OUTPUT_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
