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
            "Bounded evidence-trace instrumentation (M8.8) plus forensic semantic heuristics (findings.json's "
            "`semantically_relevant_heuristic` field per citation) make the gap visible and auditable after the fact, "
            "without changing the production grounding contract itself."
        ),
        "why_accepted": (
            "M8.7's own forensic report explicitly declined to recommend changing grounding semantics, naming the gap "
            "precisely instead. M9's global rules forbid changing grounding/evaluator semantics; this remains an "
            "honestly documented, unsolved gap rather than a silently loosened check."
        ),
        "future_engineering_path": "Semantic Grounding V3 (a dedicated, separately-scoped milestone), if pursued.",
        "relevant_artifacts": [
            "backend/evaluations/chaos/forensics/REAL-INC-001/report.md",
            "backend/evaluations/chaos/forensics/REAL-INC-002/findings.json",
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
        "title": "Chaos testbed covers controlled scenarios rather than arbitrary production failures",
        "limitation": (
            "All three real-incident investigations exercise a single chaos scenario (chaos-001: payment-service "
            "process failure) against a small, purpose-built four-service testbed -- not an open-ended production "
            "environment."
        ),
        "evidence": "backend/chaos/artifacts/real-incidents/ contains exactly three real-incident runs, all scenario_id=chaos-001, across the checkout/payment/catalog/gateway testbed (testbed/).",
        "current_mitigation": "Controlled reproducibility (the same scenario run three times let M8 isolate specific defects precisely) and honest scope documentation, including this document.",
        "why_accepted": "A small number of controlled, well-understood scenarios is what allowed M8 to isolate and fix specific defects (schema ambiguity, then query syntax) with high confidence; broader coverage would have traded precision for breadth prematurely.",
        "future_engineering_path": "A broader chaos scenario library covering additional fault classes and services.",
        "relevant_artifacts": [
            "backend/chaos/artifacts/real-incidents/",
            "testbed/",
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
