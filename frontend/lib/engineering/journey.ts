/**
 * M10.6 Phase B/H: the typed, hand-authored view model behind `/engineering`.
 *
 * Documentation-derived copy (not a runtime artifact), matching
 * `lib/architecture/system-map.ts`'s precedent: a plain typed constant,
 * not `Maybe`-wrapped. Every stage is backed by real, checked facts from
 * `docs/progress-notes.md`, `ROADMAP.md`, and
 * `docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md`. No hidden
 * chain-of-thought is reproduced here; only documented findings, source
 * code behavior, evaluation results, and accepted reports.
 */

export interface JourneyMetric {
  label: string;
  value: string;
  /** Optional prior value, for a measurable before/after. */
  previousValue?: string;
}

export interface JourneyEvidenceRef {
  label: string;
  path: string;
}

export interface JourneyStage {
  id: string;
  order: number;
  milestoneLabel: string;
  title: string;
  problem: string;
  failureObserved: string;
  decision: string;
  correction: string;
  outcome: JourneyMetric[];
  evidence: JourneyEvidenceRef[];
}

export const ENGINEERING_JOURNEY: JourneyStage[] = [
  {
    id: "m1",
    order: 1,
    milestoneLabel: "M1",
    title: "Prototype retrieval",
    problem:
      "The very first agent state only carried alert_text and service, not the disambiguating symptoms text, so the model had no way to tell two similar-looking incidents apart.",
    failureObserved:
      "The first graph run misdiagnosed INC-001 as a payment-service dependency issue when the real cause was a checkout-service deploy bug. A full 20-incident retrieval baseline (pure vector, service-filtered) landed at 17/20 (85%) Hit@2, with the same two wrong chunks beating the correct one on two separate incidents.",
    decision:
      "Add symptoms: List[str] to incident state and fold it into both the retrieval query and the hypothesis prompt; build a hybrid (vector + keyword, reciprocal-rank-fusion) retrieval function to test whether keyword search catches what dense embedding underweights.",
    correction:
      "Expanded to the full 25-incident, 7-document corpus and confirmed the hybrid function was actually wired into the eval loop (the first attempt silently wasn't: a notebook cell-order issue).",
    outcome: [
      { label: "Retrieval Hit@2 (baseline, pure vector)", value: "21/25 (84%)" },
      { label: "Retrieval Hit@2 (hybrid RRF)", value: "23/25 (92%)", previousValue: "21/25" },
    ],
    evidence: [
      { label: "Prototype notebook", path: "notebooks/01_prototype_agent.ipynb" },
      { label: "M1 progress notes", path: "docs/progress-notes.md" },
    ],
  },
  {
    id: "m2",
    order: 2,
    milestoneLabel: "M2",
    title: "Full investigation graph",
    problem:
      "The design called for a cyclic, resumable, human-in-the-loop investigation (gather evidence, check confidence, gather more if needed, pause for approval); a plain LCEL chain has no first-class cycles or interrupt/resume.",
    failureObserved:
      "Early hardening passes found real bugs in the deterministic recovery policy: a baseline-capture defect, then (once fixed) a second bug where recovery thresholds weren't actually discriminating between a real recovery and a non-recovery.",
    decision:
      "Build the full 14-node LangGraph state machine per the design doc's SS9 graph, with a 3-iteration cap on the evidence-gathering loop, and add Groq multi-model/multi-key failover as a resilience concern underneath the single agent (not a second agent).",
    correction:
      "M2.2's hardening pass fixed the baseline-capture bug and then the non-discriminating-threshold bug it exposed, before extraction into a real backend began.",
    outcome: [{ label: "Graph topology", value: "14 nodes, capped 3-round evidence loop" }],
    evidence: [
      { label: "Compiled graph", path: "backend/app/agent/investigation/graph.py" },
      { label: "M2.1/M2.2 progress notes", path: "docs/progress-notes.md" },
    ],
  },
  {
    id: "m3",
    order: 3,
    milestoneLabel: "M3",
    title: "FastAPI extraction",
    problem:
      "Moving validated notebook logic into a real backend app structure risks silently losing behavior that had already been proven correct.",
    failureObserved:
      "The extraction regressed four things at once: retrieval fell back to plain lexical overlap (losing the validated hybrid RRF fusion), the Groq provider lost its bounded 429 retry and model-fallback semantics, mocked search_logs returned only one log line per template instead of the full set, and trust-gated memory write-back stopped adding trusted postmortems to retrievable memory.",
    decision:
      "Treat this as a parity problem, not a rewrite: restore the exact M2.2 behavior byte-for-byte rather than re-deriving it, and add deterministic parity tests so this class of regression can't recur silently.",
    correction:
      "Restored hybrid retrieval, full Groq failover behavior, full mocked log templates, and trust-gated write-back; added parity tests for graph topology, retrieval regression, duplicate tool-call skipping, tool-failure recording, confidence bounds, recovery threshold discrimination, and Groq failover.",
    outcome: [
      { label: "Hybrid Hit@2 post-extraction", value: "23/25 (unchanged)" },
      { label: "Backend test count", value: "12 passed", previousValue: "2 passed" },
    ],
    evidence: [
      { label: "Retrieval module", path: "backend/app/agent/investigation/retrieval.py" },
      { label: "M3 extraction parity progress notes", path: "docs/progress-notes.md" },
    ],
  },
  {
    id: "m4-m5",
    order: 4,
    milestoneLabel: "M4 / M5",
    title: "Async execution, persistence, and distributed resume",
    problem:
      "Running the investigation synchronously inside the HTTP request meant a slow tool call or LLM retry blocked the request that was supposed to return in milliseconds.",
    failureObserved:
      "A post-M4 hardening pass found three real API lifecycle bugs: an enqueue failure could leave an incident permanently stuck queued with no job behind it; a misconfigured deployment with no Redis could silently accept an ingest request and return 202 with no real job running; and a duplicate caller-supplied incident_id produced a generic, unhelpful 500 instead of a conflict response.",
    decision:
      "Move investigation execution onto an ARQ background queue with MongoDB persistence, and use LangGraph's official Redis checkpointer specifically because the API and worker are genuinely separate OS processes; an in-memory checkpoint cannot cross that boundary.",
    correction:
      "Wrapped the enqueue call in explicit failure handling that marks the incident failed rather than leaving it stuck; added a request-time guard that rejects ingest when only a Noop queue is configured; added DuplicateIncidentError mapped to 409. Then live-validated the entire topology (M5): posted a real alert, waited for pending_approval, killed the worker process outright, and confirmed the API process alone resumed the graph from the Redis checkpoint the dead worker had written, proven by byte-identical hypothesis and evidence_rounds text before and after the kill.",
    outcome: [
      { label: "M5 production code changes required", value: "None; passed on first live attempt" },
      { label: "Backend test count after M4 hardening", value: "21 passed, 1 skipped" },
    ],
    evidence: [
      { label: "Async lifecycle", path: "backend/app/services/investigation.py" },
      { label: "Live cross-process resume smoke test", path: "backend/scripts/m5_smoke_test.py" },
    ],
  },
  {
    id: "m6",
    order: 5,
    milestoneLabel: "M6",
    title: "Atlas hybrid retrieval and trusted memory",
    problem:
      "Retrieval and long-term memory were still process-local (an in-memory chunk list, in-process cosine similarity); neither survived a restart, and neither was real infrastructure.",
    failureObserved:
      "The M5 live run exposed a real correctness bug in the deterministic recovery evaluator: it compared a numeric observation against a threshold without ever confirming they described the same metric and unit: a latency reading in milliseconds was compared against an error-rate threshold in percent purely because both happened to be numbers.",
    decision:
      "Migrate retrieval and memory onto real MongoDB Atlas Vector Search + Atlas Search hybrid indexes, preserving the already-validated reciprocal-rank-fusion algorithm exactly; make trust gating a two-boundary system so a document can't become retrievable just because some future code path skips the writer.",
    correction:
      "app/domain/metrics.py now enforces metric-semantic and unit compatibility before any recovery comparison, rejecting incompatible candidates with an explicit persisted reason. An adversarial test inserts a trusted=False document directly at the repository boundary and confirms it is absent from every retrieval read path.",
    outcome: [
      { label: "Live Atlas Hit@2", value: "23/25 (no regression from pre-M6 baseline)" },
      { label: "Trust-boundary adversarial test", value: "Untrusted document confirmed unretrievable via direct repository bypass" },
    ],
    evidence: [
      { label: "Knowledge repository", path: "backend/app/repositories/knowledge.py" },
      { label: "Metric-safe recovery policy", path: "backend/app/domain/metrics.py" },
    ],
  },
  {
    id: "m7",
    order: 6,
    milestoneLabel: "M7",
    title: "Frozen evaluation contract and measurement system",
    problem:
      "Without a frozen benchmark and deterministic scoring, \"the system got better\" is not a falsifiable claim; it's a feeling.",
    failureObserved:
      "The frozen 25-incident live baseline measured Root-cause Hit@1 at only 6/24 (25%) against a much healthier Retrieval Hit@2 of 22/24 (91.7%). A follow-up integrity pass then found 23 of 24 scored incidents had all collapsed to the exact same confidence value, 0.55, traced to confidence math matching free-text citation strings against exact section/tool-name strings, a condition real LLM prose essentially never satisfies.",
    decision:
      "Freeze a benchmark manifest with two independent ground-truth labels and deterministic, non-LLM primary scoring before ever running it live; separately, give the agent a production-owned structured causal hypothesis with evidence-ID-linked provenance so confidence can be computed from real references instead of string matching.",
    correction:
      "Rewired confidence's retrieval_support/citation_coverage to derive from evidence-ID-linked references; added deterministic, non-LLM grounding validation. A new paired comparison benchmark measured the structured hypothesis against the same frozen incidents; explicitly labeled a paired engineering comparison, not a new baseline, since it re-scores the same incidents already inspected during development.",
    outcome: [
      { label: "Root-cause Hit@1 (frozen V1, free text)", value: "6/24 (25%)" },
      { label: "Semantic Structured Hit@1 (paired comparison)", value: "9/24 (37.5%)" },
      { label: "Grounded Structured Hit@1", value: "8/24 (33.3%)" },
    ],
    evidence: [
      { label: "Frozen benchmark manifest", path: "backend/evaluations/manifests/argus_e2e_manifest_v1.json" },
      { label: "Confidence wiring fix", path: "backend/app/domain/confidence.py" },
      { label: "Structured causal grounding", path: "backend/app/agent/investigation/causal_grounding.py" },
    ],
  },
  {
    id: "m8",
    order: 7,
    milestoneLabel: "M8",
    title: "Real chaos testbed and real incidents",
    problem:
      "Everything measured so far ran against synthetic or mocked data; ARGUS had never diagnosed a fault it didn't already know the shape of from a static document.",
    failureObserved:
      "REAL-INC-001's structured hypothesis (a real fault, injected into a real 4-service testbed) matched only 2 of 4 ground-truth causal dimensions: it named the affected component checkout-service instead of payment-service (traced to one genuinely ambiguous schema field), and described the failure as a timeout instead of an immediate connection failure (traced to a misleadingly-retrieved runbook chunk). The fix for the first bug then surfaced a second, independent one on REAL-INC-002: the agent issued a boolean-style search_logs query believing OR meant boolean alternation, when the provider only ever does literal substring matching: zero log evidence came back, not because none existed, but because the query itself could never have matched anything.",
    decision:
      "Replace the single ambiguous affected_component field with explicit symptom_component and root_cause_component fields (Causal Contract V3); separately, add a deterministic, syntactic query-contract validator that rejects boolean/regex/DSL-shaped queries before they ever reach the provider.",
    correction:
      "REAL-INC-002 confirmed the schema fix worked, scored independently. REAL-INC-003 then confirmed the query-contract fix worked: the agent never attempted an invalid query at all, issuing nine valid single-concept queries instead, and Causal Contract V3 fully passed for the first time across all five dimensions plus grounding, even though all nine queries still returned zero log matches (a narrower, honestly-disclosed vocabulary gap, not a contract violation).",
    outcome: [
      { label: "REAL-INC-001 causal dimensions matched", value: "2 / 4" },
      { label: "REAL-INC-002 symptom/root-cause component", value: "Both correct, scored independently" },
      { label: "REAL-INC-003 V3 full pass (all 5 dimensions + grounding)", value: "True; first full pass" },
    ],
    evidence: [
      { label: "REAL-INC-001 forensic report", path: "backend/evaluations/chaos/forensics/REAL-INC-001/report.md" },
      { label: "Tool query contract", path: "backend/app/agent/investigation/tool_query_contract.py" },
      { label: "REAL-INC-003 forensic report", path: "backend/evaluations/chaos/forensics/REAL-INC-003/report.md" },
    ],
  },
  {
    id: "m9",
    order: 8,
    milestoneLabel: "M9",
    title: "Showcase package, model validation, and grounding",
    problem:
      "Expanding to three fault classes and five real incidents, and running same-evidence shadow comparisons against other models, surfaced a second, independent instance of a known gap: a structurally valid citation is not the same thing as a relevant one.",
    failureObserved:
      "REAL-INC-001's failure_mechanism field cited a checkout-service promo-code-cache deploy as its supporting evidence for a payment-dependency-timeout claim: structurally a real, valid evidence ID, and semantically a non-sequitur. REAL-INC-005 independently repeated the same pattern with a zero-match log citation used to support a cache-layer-failure diagnosis.",
    decision:
      "Build a second, additive grounding layer that checks whether cited evidence is actually relevant, not just structurally real: deterministic shape guards for the cases structure alone can resolve, plus a bounded semantic judge from a distinct model family (GPT-5.5, chosen specifically to avoid sharing the production Llama model's blind spots) for the rest.",
    correction:
      "Both REAL-INC-001's and REAL-INC-005's original false-positive citations, replayed unmodified through the new semantic layer, are now correctly flagged unsupported. Kept opt-in and off by default in production, since every unresolved claim costs one real frontier-model call.",
    outcome: [
      { label: "False-support rate (frozen 19-case evaluation)", value: "0.000" },
      { label: "REAL-INC-001/005 historical false positives replayed", value: "Both correctly detected as unsupported" },
    ],
    evidence: [
      { label: "Semantic grounding", path: "backend/app/agent/investigation/semantic_grounding.py" },
      { label: "Semantic judge", path: "backend/app/agent/investigation/semantic_judge.py" },
      { label: "Frozen evaluation report", path: "backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/report.md" },
    ],
  },
  {
    id: "m10",
    order: 9,
    milestoneLabel: "M10",
    title: "Durable event stream and inspectable frontend",
    problem:
      "A live investigation had no durable, replayable progress feed a browser could consume, and the frontend didn't exist at all yet.",
    failureObserved:
      "Building the frontend on top of the new event contract surfaced its own real bugs: a Zustand SSR crash from calling a hydration callback at module scope, a missing context provider in generated command-palette scaffolding, a deterministic policy block that had been wired to the human-approval semantic color as if a machine decision were a person's decision, and an Evidence Graph deep link that could leave the UI pointing at a claim that didn't exist.",
    decision:
      "Use a versioned event contract with an atomically-sequenced, gap-tolerant durable event log as the sole source of truth, and a read-only resumable SSE projection over it; never a second live transport. Fix frontend defects as they're found rather than working around them.",
    correction:
      "Fixed the SSR hydration and command-palette bugs directly during M10.1/M10.2. This milestone (M10.6) closes the two remaining deferred defects: the policy block now resolves to the deterministic failed (red) role instead of the human (gold) approval color, and an invalid ?claim= deep link now clears gracefully instead of leaving a misleading selected state.",
    outcome: [
      { label: "Backend test count at M10.0", value: "1811 (up from M9.7's 1748)" },
      { label: "Live distributed resume proof", value: "Worker killed mid-investigation; API process alone completed it" },
    ],
    evidence: [
      { label: "Durable event contract", path: "backend/app/domain/events.py" },
      { label: "Live event-stream smoke test", path: "backend/scripts/m10_0_event_stream_smoke.py" },
      { label: "Frontend event-stream client", path: "frontend/lib/investigation/event-stream.ts" },
    ],
  },
];
