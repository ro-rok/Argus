/**
 * M10.6 Phase A/H: the typed, hand-authored view model behind `/architecture`.
 *
 * This is documentation-derived copy, not a runtime artifact; there is no
 * JSON file to fetch, so (matching `lib/homepage/architecture-teaser.ts`'s
 * precedent) it is a plain typed constant, not `Maybe`-wrapped. Every
 * component below is backed by a real, checked implementation path or
 * accepted runtime artifact; nothing here is a conceptual box invented for
 * the diagram. Sources: `docs/design-doc.md` (SS7-9, 14-15, 18),
 * `docs/progress-notes.md`'s M4/M5/M6/M10.0 entries, `ROADMAP.md`, and
 * `docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md`.
 *
 * Only three tools are real (`backend/app/agent/investigation/tools.py`):
 * `query_metrics`, `search_logs`, `list_recent_deploys`. PagerDuty, Slack,
 * GitHub, WebSockets, CPU telemetry, and authentication are NOT implemented
 * anywhere in this codebase; they appear only in `ARCHITECTURE_FUTURE_WORK`,
 * never in `ARCHITECTURE_COMPONENTS`.
 */

export const ARCHITECTURE_SECTION_IDS = [
  "entry-orchestration",
  "investigation-graph",
  "evidence-retrieval",
  "persistence-delivery",
  "human-control",
  "grounding-safety",
  "memory",
] as const;

export type ArchitectureSectionId = (typeof ARCHITECTURE_SECTION_IDS)[number];

export interface ArchitectureSection {
  id: ArchitectureSectionId;
  order: number;
  title: string;
  storyFraming: string;
}

export interface ArchitectureEvidenceRef {
  label: string;
  path: string;
}

export interface ArchitectureComponent {
  id: string;
  section: ArchitectureSectionId;
  label: string;
  /** Story mode: plain, jargon-light explanation of what this is and why it matters. */
  storySummary: string;
  /** Engineering mode: precise responsibility statement. */
  responsibility: string;
  /** Engineering mode: real repo-relative module or file path. */
  implementationPath: string;
  /** Engineering mode: what runs where, at what boundary. */
  runtimeRole: string;
  /** Engineering mode: what data this component owns/persists. */
  dataOwned: string;
  /** Engineering mode: the contract a caller/consumer must honor. */
  contract: string;
  /** Optional reference into ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md. */
  knownLimitation?: string;
  evidence: ArchitectureEvidenceRef[];
}

export interface ArchitectureFlowStep {
  id: string;
  order: number;
  label: string;
  /** Component id(s) in ARCHITECTURE_COMPONENTS this flow step is backed by. */
  componentIds: string[];
  storyDescription: string;
}

export interface ArchitectureFutureCapability {
  id: string;
  label: string;
  description: string;
  reason: string;
}

export const ARCHITECTURE_SECTIONS: ArchitectureSection[] = [
  {
    id: "entry-orchestration",
    order: 1,
    title: "Entry and orchestration",
    storyFraming: "How an alert becomes a running investigation, off the request path.",
  },
  {
    id: "investigation-graph",
    order: 2,
    title: "Investigation graph",
    storyFraming: "The 14-node LangGraph state machine that actually does the reasoning.",
  },
  {
    id: "evidence-retrieval",
    order: 3,
    title: "Evidence and retrieval",
    storyFraming: "Where ARGUS goes to look for the truth: live tools and the knowledge base.",
  },
  {
    id: "persistence-delivery",
    order: 4,
    title: "Persistence and event delivery",
    storyFraming: "Where investigation history lives, and how the browser finds out what happened.",
  },
  {
    id: "human-control",
    order: 5,
    title: "Human control",
    storyFraming: "Where a person, not the model, makes the final call on anything state-changing.",
  },
  {
    id: "grounding-safety",
    order: 6,
    title: "Grounding and safety",
    storyFraming: "How a claim is checked against its evidence before anyone trusts it.",
  },
  {
    id: "memory",
    order: 7,
    title: "Memory",
    storyFraming: "How a resolved incident becomes something the next investigation can learn from.",
  },
];

export const ARCHITECTURE_COMPONENTS: ArchitectureComponent[] = [
  // Entry and orchestration
  {
    id: "alert-ingest",
    section: "entry-orchestration",
    label: "Alert ingestion",
    storySummary: "An incoming alert is what starts every investigation: a webhook-shaped payload naming a service and a symptom.",
    responsibility: "Validates an incoming alert payload and creates a queued incident record.",
    implementationPath: "backend/app/api/routes/alerts.py",
    runtimeRole: "FastAPI request handler, POST /alerts/ingest, returns 202 Accepted with incident_id.",
    dataOwned: "Nothing persisted here directly; delegates to the incident repository.",
    contract: "Enqueue failure is caught explicitly and the incident is marked failed rather than left permanently queued.",
    evidence: [
      { label: "Route handler", path: "backend/app/api/routes/alerts.py" },
      { label: "M4 hardening pass", path: "docs/progress-notes.md (M4 hardening pass entry)" },
    ],
  },
  {
    id: "fastapi-surface",
    section: "entry-orchestration",
    label: "FastAPI API surface",
    storySummary: "The one HTTP door into ARGUS: listing incidents, reading one, approving an action, and streaming progress.",
    responsibility: "Exposes the complete, real API surface: ingest, list/get incidents, approve, and the durable SSE event stream.",
    implementationPath: "backend/app/api/routes/{alerts,incidents,events}.py, backend/app/main.py",
    runtimeRole: "A single FastAPI process, separate from the ARQ worker process that actually runs investigations.",
    dataOwned: "None; a stateless request layer over the incident/event repositories.",
    contract: "GET /incidents, GET /incidents/{id}, POST /incidents/{id}/approve, GET /incidents/{id}/events, POST /alerts/ingest: the entire real surface. No /chat, /knowledge-base, /evaluations, or /auth endpoints exist.",
    knownLimitation: "The original design doc's WebSocket endpoint (/ws/incidents/{id}) was superseded by the SSE endpoint before any client used it; see the design doc's M10.0 addendum.",
    evidence: [
      { label: "Route registration", path: "backend/app/main.py" },
      { label: "Incidents routes", path: "backend/app/api/routes/incidents.py" },
      { label: "Events (SSE) route", path: "backend/app/api/routes/events.py" },
    ],
  },
  {
    id: "arq-worker",
    section: "entry-orchestration",
    label: "ARQ worker",
    storySummary: "A separate background process that actually runs the investigation, so a slow tool call never blocks the person waiting on the API.",
    responsibility: "Pulls a queued investigation job off Redis and drives the compiled LangGraph object to completion or interrupt.",
    implementationPath: "backend/app/worker.py",
    runtimeRole: "A genuinely separate OS process from the FastAPI API process, live-verified via distinct PIDs (M5) and by killing the worker mid-investigation and having the API process alone resume it.",
    dataOwned: "None persistent; writes through the same incident/event repositories the API reads.",
    contract: "Job id investigation:{incident_id}; ARQ max_tries=1 for M4; failures persist status=failed with a safe, non-exception reason string.",
    evidence: [
      { label: "Worker entrypoint", path: "backend/app/worker.py" },
      { label: "M5 live cross-process resume proof", path: "backend/scripts/m5_smoke_test.py" },
    ],
  },
  {
    id: "redis-queue",
    section: "entry-orchestration",
    label: "Redis (ARQ queue)",
    storySummary: "The durable hand-off point between \"an alert arrived\" and \"a worker actually started investigating it.\"",
    responsibility: "Backs the ARQ job queue between the API and worker processes.",
    implementationPath: "backend/app/services/jobs.py (ArqInvestigationQueue / NoopInvestigationQueue)",
    runtimeRole: "External Redis instance, configured via REDIS_URL; a NoopInvestigationQueue is used only when REDIS_URL is absent, and is guarded at request time so it can never silently accept work.",
    dataOwned: "In-flight job queue state only, not investigation history.",
    contract: "Job id is deterministic (investigation:{incident_id}); a Noop queue raises rather than accepting a real ingest request.",
    evidence: [
      { label: "Queue implementation", path: "backend/app/services/jobs.py" },
      { label: "Noop-queue request-time guard", path: "backend/app/api/dependencies.py" },
    ],
  },

  // Investigation graph
  {
    id: "langgraph-graph",
    section: "investigation-graph",
    label: "LangGraph investigation graph",
    storySummary: "The 14-step reasoning loop: triage the alert, gather evidence, form a hypothesis, check it, and decide whether a human needs to sign off.",
    responsibility: "Compiles and executes the real, unmodified investigation state machine every live and evaluation run drives.",
    implementationPath: "backend/app/agent/investigation/graph.py",
    runtimeRole: "A compiled StateGraph over IncidentState, checkpointed to Redis so it can pause at human_approval and resume in a different process.",
    dataOwned: "The in-flight IncidentState for one investigation thread (thread_id = incident-{incident_id}).",
    contract: "14 nodes in a fixed order: triage, retrieve_context, plan_investigation, gather_evidence (looped, capped at 3 rounds), hypothesis_generator, evidence_validator, confidence_scorer, propose_action, define_recovery_criteria, human_approval, execute_report, verify_recovery, draft_postmortem, update_knowledge_base.",
    evidence: [
      { label: "Graph definition", path: "backend/app/agent/investigation/graph.py" },
      { label: "M2 full-graph expansion", path: "docs/progress-notes.md (M2.1/M2.2 entries)" },
    ],
  },
  {
    id: "gather-evidence-loop",
    section: "investigation-graph",
    label: "Evidence-gathering loop",
    storySummary: "The agent can go back and look for more evidence up to three times before it has to commit to an answer: it isn't allowed to guess forever, but it isn't forced to guess on the first pass either.",
    responsibility: "Runs the tool-calling loop (query_metrics, search_logs, list_recent_deploys) and enforces the tool query contract before any provider call.",
    implementationPath: "backend/app/agent/investigation/nodes.py (gather_evidence_node)",
    runtimeRole: "Capped at 3 iterations; a rejected query never reaches the provider and is recorded as a tool_query_contract_rejected evidence entry with a ToolMessage fed back for retry.",
    dataOwned: "The incident's evidence[] list, with real tool_call.* events emitted per call.",
    contract: "ARGUS_TOOL_QUERY_CONTRACT_V2: deterministic, syntactic rejection of boolean/regex/DSL-shaped queries; never a semantic judgment.",
    knownLimitation: "Syntax validation is fully solved; literal-substring vocabulary mismatch (a valid query that simply never says the words the log line uses) is a separate, still-open gap; see limitation #1.",
    evidence: [
      { label: "Tool query contract", path: "backend/app/agent/investigation/tool_query_contract.py" },
      { label: "REAL-INC-003 forensic report", path: "backend/evaluations/chaos/forensics/REAL-INC-003/report.md" },
    ],
  },
  {
    id: "hypothesis-generator",
    section: "investigation-graph",
    label: "Structured causal hypothesis",
    storySummary: "Instead of a paragraph of prose, ARGUS produces a structured answer: which component broke, what actually failed, and what evidence backs each claim.",
    responsibility: "Generates StructuredCausalHypothesisV3 (symptom_component / root_cause_component / failure_mechanism / dependency_or_resource / causal_consequence), each field citing evidence IDs.",
    implementationPath: "backend/app/agent/investigation/causal_schemas.py",
    runtimeRole: "Runs inside hypothesis_generator_node; makes real V2 and V3 structured-output calls against the production Groq/Llama client.",
    dataOwned: "The incident's structured_causal_hypothesis / structured_causal_hypothesis_v3 fields.",
    contract: "ARGUS_STRUCTURED_CAUSAL_V3: replaced a single ambiguous affected_component field (M8.7's diagnosed defect) with explicit symptom vs. root-cause fields.",
    evidence: [
      { label: "Causal schema", path: "backend/app/agent/investigation/causal_schemas.py" },
      { label: "M8.8 Causal Contract V3", path: "docs/progress-notes.md (M8.8 entry)" },
    ],
  },
  {
    id: "confidence-scorer",
    section: "investigation-graph",
    label: "Confidence and recovery policy",
    storySummary: "A deterministic (not LLM-guessed) check of how well-supported the hypothesis is, plus a deterministic check that recovery actually happened.",
    responsibility: "Computes confidence from evidence-ID-linked citation coverage; compares post-remediation metrics against a threshold with metric-semantic and unit compatibility enforced first.",
    implementationPath: "backend/app/domain/confidence.py, backend/app/domain/metrics.py, backend/app/domain/recovery.py",
    runtimeRole: "Pure deterministic Python policy nodes (confidence_scorer, define_recovery_criteria, verify_recovery), no LLM call.",
    dataOwned: "confidence score and components; recovery_check_result with an explicit rejected_thresholds list.",
    contract: "A threshold candidate whose metric semantic or unit doesn't match the observation is rejected with an explicit reason before any numeric comparison happens.",
    evidence: [
      { label: "Metric-safe recovery policy", path: "backend/app/domain/metrics.py" },
      { label: "M6 recovery-provenance fix", path: "docs/progress-notes.md (M6 entry)" },
    ],
  },

  // Evidence and retrieval
  {
    id: "observability-tools",
    section: "evidence-retrieval",
    label: "Live observability tools",
    storySummary: "Two of ARGUS's three tools hit real running infrastructure: real Prometheus metrics and real structured logs from the chaos testbed, not canned data.",
    responsibility: "query_metrics and search_logs call real provider adapters against the M8.2 testbed; list_recent_deploys remains simulated.",
    implementationPath: "backend/app/agent/investigation/tools.py, backend/app/providers/observability/",
    runtimeRole: "MetricsProvider/LogProvider protocols with Mock* (default) and Prometheus*/Structured* real implementations, selected via METRICS_PROVIDER/LOG_PROVIDER env vars.",
    dataOwned: "None; read-only calls against the testbed's live state.",
    contract: "Tool names/arguments and result-dict shape are unchanged between mock and real providers; providers never construct an evidence ID or know about causal grounding.",
    knownLimitation: "list_recent_deploys has no real CI/CD provider; its evidence_trace provider_source is always null. No real container-CPU exporter exists, so resource-pressure faults are only inferable indirectly via latency.",
    evidence: [
      { label: "Provider adapters", path: "backend/app/providers/observability/" },
      { label: "M8.3 real provider wiring", path: "docs/progress-notes.md (M8.3 entry)" },
    ],
  },
  {
    id: "atlas-hybrid-retrieval",
    section: "evidence-retrieval",
    label: "MongoDB Atlas hybrid retrieval",
    storySummary: "Runbooks and past incident writeups are searched two ways at once, meaning-based and keyword-based, and the two rankings are merged because neither search style alone was good enough.",
    responsibility: "Combines Atlas Vector Search (cosine, HNSW) and Atlas Search (BM25-style) candidate lists via reciprocal rank fusion computed in Python.",
    implementationPath: "backend/app/repositories/knowledge.py",
    runtimeRole: "A live knowledge_chunks collection with knowledge_vector_index_v2 (filterable on service/trusted/source_type) and knowledge_text_index.",
    dataOwned: "knowledge_chunks: doc_id, source_type, service, section, text, embedding, trusted, metadata.",
    contract: "Every read path (candidate_documents, vector_rank, lexical_rank) requires trusted==true AND source_type in {runbook, architecture, trusted_postmortem}, enforced at the query itself, independent of what the writer inserted.",
    evidence: [
      { label: "Knowledge repository", path: "backend/app/repositories/knowledge.py" },
      { label: "M6 hybrid retrieval live result (Hit@2 23/25)", path: "docs/progress-notes.md (M6 entry)" },
    ],
  },

  // Persistence and event delivery
  {
    id: "mongo-incidents",
    section: "persistence-delivery",
    label: "MongoDB Atlas: incidents",
    storySummary: "Every incident's status, alert payload, and final hypothesis live in one durable record that survives a process restart.",
    responsibility: "Persists the IncidentRecord: status, alert payload, structured hypothesis, timeline snapshot fields, thread_id.",
    implementationPath: "backend/app/repositories/incidents.py",
    runtimeRole: "MongoIncidentRepository (production) / InMemoryIncidentRepository (offline tests only).",
    dataOwned: "incidents collection, unique index on incident_id.",
    contract: "A duplicate caller-supplied incident_id returns 409 Conflict via DuplicateIncidentError, never a generic 500.",
    knownLimitation: "The approve endpoint's reason text is accepted but never persisted on the incident record; only has_reason: bool reaches the durable event log. See limitation #23.",
    evidence: [
      { label: "Incident repository", path: "backend/app/repositories/incidents.py" },
      { label: "M4 async persistence", path: "docs/progress-notes.md (M4 entry)" },
    ],
  },
  {
    id: "event-log",
    section: "persistence-delivery",
    label: "Durable investigation event log",
    storySummary: "Every step of an investigation (a node starting, a tool call finishing, a human approving) is written to one durable, ordered log, which is the only place progress actually lives.",
    responsibility: "Appends versioned ARGUS_INVESTIGATION_EVENT_V1 events with an atomically-allocated, strictly increasing, gap-tolerant per-incident sequence.",
    implementationPath: "backend/app/repositories/investigation_events.py, backend/app/domain/events.py",
    runtimeRole: "Both the ARQ worker (running the graph) and the FastAPI process (resuming an approval) write through the same repository; there is no process-local event transport.",
    dataOwned: "investigation_event_sequences (atomic counter) and the per-incident event log itself.",
    contract: "Sequence gaps are explicitly allowed and must never be treated as corruption by a consumer.",
    knownLimitation: "Event granularity is per-node/per-tool-call, not per-LLM-call: hypothesis_generator_node's internal V2/V3/judge calls emit one node.completed summary, not intermediate progress events.",
    evidence: [
      { label: "Event repository", path: "backend/app/repositories/investigation_events.py" },
      { label: "M10.0 live distributed proof", path: "backend/scripts/m10_0_event_stream_smoke.py" },
    ],
  },
  {
    id: "redis-checkpoint",
    section: "persistence-delivery",
    label: "Redis: LangGraph checkpointing",
    storySummary: "When an investigation pauses for a human decision, its exact state is saved somewhere both processes can reach, so the API process can resume work it didn't start.",
    responsibility: "Backs LangGraph's official RedisSaver checkpointer whenever REDIS_URL is configured.",
    implementationPath: "backend/app/agent/investigation/graph.py (build_checkpointer)",
    runtimeRole: "Module-level checkpointer built at import time from REDIS_URL; InMemorySaver only in offline tests, never claimed production-safe across processes.",
    dataOwned: "LangGraph checkpoint state per thread_id.",
    contract: "thread_id = incident-{incident_id}, generated once at creation and persisted; both processes address the same thread deterministically.",
    evidence: [
      { label: "Checkpointer construction", path: "backend/app/agent/investigation/graph.py" },
      { label: "M5 cross-process resume proof (worker killed mid-run)", path: "docs/progress-notes.md (M5 entry)" },
    ],
  },
  {
    id: "sse-projection",
    section: "persistence-delivery",
    label: "SSE event projection",
    storySummary: "The browser watches an investigation happen live over a single, resumable stream, and can pick up exactly where it left off if the connection drops.",
    responsibility: "A read-only, resumable projection over the durable event log: never a second source of truth, never a writer.",
    implementationPath: "backend/app/api/routes/events.py",
    runtimeRole: "GET /incidents/{id}/events, supporting both after_sequence and Last-Event-ID resume.",
    dataOwned: "None; reads the same event log every other consumer reads.",
    contract: "Named SSE events (not onmessage): the frontend event-stream client listens for named event types, since EventSource.onmessage never receives named events.",
    evidence: [
      { label: "SSE route", path: "backend/app/api/routes/events.py" },
      { label: "Frontend event-stream client", path: "frontend/lib/investigation/event-stream.ts" },
    ],
  },
  {
    id: "nextjs-proxy",
    section: "persistence-delivery",
    label: "Next.js same-origin proxy",
    storySummary: "The browser only ever talks to its own origin; the frontend server quietly forwards those requests to the real backend.",
    responsibility: "Forwards ingest/list/get/approve/SSE requests to the FastAPI backend from the same origin the browser is already on.",
    implementationPath: "frontend/app/api/argus/",
    runtimeRole: "Next.js Route Handlers, since the backend has no CORS middleware and a direct cross-origin EventSource/fetch would otherwise fail.",
    dataOwned: "None; a pure forwarding layer, including Last-Event-ID/after_sequence resume headers.",
    contract: "Never fabricates a response when the backend is unreachable; an honest error/unavailable state propagates through.",
    evidence: [
      { label: "Proxy routes", path: "frontend/app/api/argus/" },
      { label: "Proxy layer tests", path: "frontend/tests/api-proxy.test.ts" },
    ],
  },
  {
    id: "investigation-theater",
    section: "persistence-delivery",
    label: "Investigation Theater",
    storySummary: "One browser UI renders both a real live investigation and a replayed historical one, through the same reducer contract, so a viewer can't tell which they're looking at just from the layout.",
    responsibility: "Two independent, pure reducers (one over live SSE events, one over frozen replay transcripts) feed one shared IncidentPresentationProjection.",
    implementationPath: "frontend/lib/investigation/{event-reducer,showcase-reducer}.ts",
    runtimeRole: "Client-side React, no server rendering of live investigation state.",
    dataOwned: "None; a pure, idempotent projection over backend-confirmed data.",
    contract: "Both reducers share one scrub-cursor mechanism (re-running the same reducer over a prefix of the sorted event/timeline array); no component branches on live-vs-replay.",
    evidence: [
      { label: "Live reducer", path: "frontend/lib/investigation/event-reducer.ts" },
      { label: "Replay reducer", path: "frontend/lib/investigation/showcase-reducer.ts" },
    ],
  },

  // Human control
  {
    id: "human-approval-gate",
    section: "human-control",
    label: "Human approval gate",
    storySummary: "Before anything that changes real state happens (a restart, a rollback), ARGUS stops and waits for an explicit yes from a person.",
    responsibility: "Pauses the graph at an interrupt() when a proposed action is state-changing; resumes only via Command(resume=...).",
    implementationPath: "backend/app/agent/investigation/nodes.py (human_approval_gate_node)",
    runtimeRole: "The graph is genuinely paused: its checkpoint is the only thing keeping the investigation alive between the pause and the approval call, potentially across process restarts.",
    dataOwned: "approval_decision, approval_resolved_at on the incident record.",
    contract: "A non-state-changing hypothesis skips this node entirely via conditional branching; approval is never asked for when nothing would execute.",
    evidence: [
      { label: "Approval gate node", path: "backend/app/agent/investigation/nodes.py" },
      { label: "Approve endpoint", path: "backend/app/api/routes/incidents.py" },
    ],
  },
  {
    id: "approve-endpoint",
    section: "human-control",
    label: "POST /incidents/{id}/approve",
    storySummary: "The one real, state-changing button a person actually presses in ARGUS.",
    responsibility: "Resumes the paused graph thread with the human's decision; a real backend mutation, never an optimistic local UI flip.",
    implementationPath: "backend/app/services/investigation.py (InvestigationService.approve)",
    runtimeRole: "Invalidates the frontend's cached incident state only on confirmed backend success.",
    dataOwned: "Writes approval.resolved to the durable event log.",
    contract: "Emits has_reason: bool onto the event log; the reason text itself is accepted but not currently persisted anywhere.",
    knownLimitation: "The ApprovalPanel explicitly discloses that reason text is not exposed by the current API contract, rather than fabricating or guessing it. See limitation #23.",
    evidence: [
      { label: "Approval service", path: "backend/app/services/investigation.py" },
      { label: "Approval panel UI", path: "frontend/components/theater/approval-panel.tsx" },
    ],
  },

  // Grounding and safety
  {
    id: "structural-grounding",
    section: "grounding-safety",
    label: "Structural grounding (V2)",
    storySummary: "Every populated field in the hypothesis has to point at a real piece of evidence: no unsupported claims allowed, even before anyone checks whether that evidence actually makes sense.",
    responsibility: "Deterministically validates that every populated primary causal assertion cites at least one structurally valid supports evidence ID.",
    implementationPath: "backend/app/agent/investigation/causal_grounding.py",
    runtimeRole: "Pure Python validation, no LLM call; runs on every real and evaluated investigation.",
    dataOwned: "grounding_valid and per-field validation results on the structured hypothesis.",
    contract: "ARGUS_CAUSAL_GROUNDING_V2: a citation must be structurally real, but this check alone never verifies the citation is actually relevant to the claim.",
    knownLimitation: "Structural validity does not imply semantic entailment; REAL-INC-001 cited an unrelated deploy as \"supporting\" evidence and still passed V2. See limitation #2.",
    evidence: [
      { label: "Grounding validator", path: "backend/app/agent/investigation/causal_grounding.py" },
      { label: "M8.7 forensic finding", path: "backend/evaluations/chaos/forensics/REAL-INC-001/report.md" },
    ],
  },
  {
    id: "semantic-grounding",
    section: "grounding-safety",
    label: "Semantic grounding (V3, opt-in)",
    storySummary: "A second, independent model reads the cited evidence and the claim it supposedly backs, and judges whether they actually agree, catching the case where a citation is real but irrelevant.",
    responsibility: "Deterministic evidence-shape guards plus a bounded, distinct-model (GPT-5.5) semantic judge for claim-evidence pairs structure alone can't resolve.",
    implementationPath: "backend/app/agent/investigation/{semantic_grounding,semantic_judge}.py",
    runtimeRole: "Additive on top of the completely unmodified V2 structural check; a judge call failure degrades to not_assessable, never silently treated as supported.",
    dataOwned: "structured_semantic_grounding_v3 field, populated only when Settings.semantic_grounding_v3_enabled is true.",
    contract: "ARGUS_CAUSAL_GROUNDING_V3: measured false_support_rate=0.000 on a frozen 19-case evaluation; a fail-closed remediation-safety invariant blocks any unsupported/contradicted root-cause or mechanism assertion from justifying an automated action.",
    knownLimitation: "Opt-in, default off: every unresolved claim costs one real frontier-model call, and no real investigation to date has run with it enabled. Measured false_rejection_rate=0.667 on the same frozen set. See limitations #16-17.",
    evidence: [
      { label: "Semantic judge", path: "backend/app/agent/investigation/semantic_judge.py" },
      { label: "Frozen evaluation report", path: "backend/evaluations/semantic_grounding/runs/semantic-grounding-eval-v1/report.md" },
    ],
  },
  {
    id: "evidence-graph-ui",
    section: "grounding-safety",
    label: "Evidence Graph",
    storySummary: "A visual map from each claim to the evidence behind it, so a reviewer can see, not just be told, whether a diagnosis is actually grounded.",
    responsibility: "Renders claim/evidence topology for both live (degraded, incident-level) and showcase-replay (full claim-level) investigations.",
    implementationPath: "frontend/lib/investigation/evidence-graph-projection.ts, frontend/components/theater/evidence-graph/",
    runtimeRole: "A pure projection builder plus a client-rendered graph view; claim selection is synced one-directionally through the URL.",
    dataOwned: "None; a projection over already-persisted replay/event data.",
    contract: "Live investigations intentionally show incident-level, not claim-level, evidence: current live events do not preserve authoritative per-assertion evidence_ids. This is a documented, correct limitation, not a bug.",
    evidence: [
      { label: "Evidence Graph projection", path: "frontend/lib/investigation/evidence-graph-projection.ts" },
      { label: "Evidence Graph view", path: "frontend/components/theater/evidence-graph/evidence-graph-view.tsx" },
    ],
  },
  {
    id: "remediation-safety-gate",
    section: "grounding-safety",
    label: "Remediation safety gate",
    storySummary: "A deterministic policy check, not a model's opinion, decides whether an unsupported diagnosis is allowed to justify an automated action.",
    responsibility: "Blocks any remediation action from being justified by an unsupported, contradicted, or insufficiently-evidenced root-cause or mechanism assertion, when semantic grounding V3 is enabled.",
    implementationPath: "backend/app/agent/investigation/nodes.py (propose_action_node)",
    runtimeRole: "A deterministic Python policy decision, not a human judgment; rendered in the frontend with the failed (red) semantic role, never the human (gold) approval-boundary color.",
    dataOwned: "The blocked/not-blocked outcome on the incident's remediation-safety evaluation.",
    contract: "This is a machine decision, structurally distinct from the human_approval interrupt; conflating their presentation colors would misrepresent which one is a person's decision.",
    evidence: [
      { label: "Remediation safety override", path: "backend/app/agent/investigation/nodes.py" },
      { label: "Frontend detail panel (this milestone's Phase D fix)", path: "frontend/components/theater/evidence-graph/evidence-graph-detail.tsx" },
    ],
  },

  // Memory
  {
    id: "trust-gated-memory",
    section: "memory",
    label: "Trust-gated memory write",
    storySummary: "Only a resolution ARGUS is actually confident about becomes something future investigations can retrieve; an unresolved or untrusted case is never quietly folded into the knowledge base.",
    responsibility: "Writes a trusted postmortem back into the same knowledge_chunks collection runbooks live in, making it retrievable through the identical hybrid-retrieval path.",
    implementationPath: "backend/app/agent/investigation/nodes.py (update_knowledge_base_node)",
    runtimeRole: "The graph's final node; only calls the persistence boundary when the existing trust policy marks a resolution trusted.",
    dataOwned: "A stable doc_id (postmortem-{incident_id}), unique-indexed so a duplicate write is conflict-detected, not silently duplicated.",
    contract: "Two independent boundaries: the writer only inserts a trusted resolution, AND every retrieval read path independently requires trusted==true and an allowed source_type; a document that skips the writer still cannot surface through production retrieval.",
    evidence: [
      { label: "Knowledge-base write-back", path: "backend/app/agent/investigation/nodes.py" },
      { label: "M6 adversarial trust-boundary test", path: "docs/progress-notes.md (M6 entry)" },
    ],
  },
];

export const ARCHITECTURE_FLOW: ArchitectureFlowStep[] = [
  { id: "flow-alert", order: 1, label: "Alert", componentIds: ["alert-ingest"], storyDescription: "An alert names a service and a symptom." },
  { id: "flow-fastapi", order: 2, label: "FastAPI ingest", componentIds: ["fastapi-surface", "redis-queue"], storyDescription: "The API validates it and hands it to the queue; the request returns immediately." },
  { id: "flow-worker", order: 3, label: "ARQ worker", componentIds: ["arq-worker"], storyDescription: "A separate process picks up the job and starts the investigation graph." },
  { id: "flow-graph", order: 4, label: "LangGraph investigation", componentIds: ["langgraph-graph"], storyDescription: "Triage, then a loop of gathering evidence and reasoning about it." },
  { id: "flow-evidence", order: 5, label: "Retrieve context and gather live evidence", componentIds: ["atlas-hybrid-retrieval", "observability-tools", "gather-evidence-loop"], storyDescription: "Runbooks are retrieved; real metrics and logs are queried." },
  { id: "flow-hypothesis", order: 6, label: "Generate structured causal hypothesis", componentIds: ["hypothesis-generator"], storyDescription: "A structured answer is produced, every field citing evidence." },
  { id: "flow-validate", order: 7, label: "Validate evidence and confidence", componentIds: ["structural-grounding", "semantic-grounding", "confidence-scorer"], storyDescription: "Citations are checked structurally (always) and semantically (opt-in); confidence is computed deterministically." },
  { id: "flow-approval", order: 8, label: "Human approval when required", componentIds: ["human-approval-gate", "approve-endpoint"], storyDescription: "If the proposed action changes real state, a person has to say yes." },
  { id: "flow-recovery", order: 9, label: "Recovery verification", componentIds: ["confidence-scorer"], storyDescription: "Post-action metrics are checked against a threshold, with metric-semantic and unit compatibility enforced first." },
  { id: "flow-memory", order: 10, label: "Trust gated memory write", componentIds: ["trust-gated-memory"], storyDescription: "A trusted resolution is written back so future investigations can retrieve it." },
];

export const ARCHITECTURE_FUTURE_WORK: ArchitectureFutureCapability[] = [
  {
    id: "future-pagerduty-slack",
    label: "PagerDuty / Slack notifications",
    description: "Named in the original design doc's tool table, never implemented: no code path calls either service.",
    reason: "Out of scope for every milestone shipped so far; the only real tools are query_metrics, search_logs, and list_recent_deploys.",
  },
  {
    id: "future-github-deploys",
    label: "Real GitHub/CI-CD deploy provider",
    description: "list_recent_deploys currently returns simulated deploy history; evidence_trace entries show provider_source=null for this tool alone.",
    reason: "A real CI/CD integration is a distinct, separately-scoped engineering effort. See limitation #9.",
  },
  {
    id: "future-cpu-telemetry",
    label: "Real container CPU-utilization metric",
    description: "The resource-pressure fault class has no direct CPU signal; no cAdvisor or equivalent exporter exists in the testbed.",
    reason: "Adding a real container-CPU exporter is a distinct infrastructure effort outside the scenario-repair milestone that touched this fault class. See limitation #13.",
  },
  {
    id: "future-auth",
    label: "Authentication and RBAC",
    description: "JWT auth and role-based access control were specified in the original design doc; no auth middleware or /auth routes exist in the implemented API surface.",
    reason: "Never scoped into any shipped milestone; the current API surface is unauthenticated by design for the showcase/demo use case.",
  },
  {
    id: "future-semantic-grounding-default",
    label: "Semantic grounding V3 enabled by default",
    description: "The full V3 contract is implemented, tested, and validated, but sits behind Settings.semantic_grounding_v3_enabled, default False.",
    reason: "Cost/latency at production investigation volume has not yet been characterized; this is a deliberate operator decision, not an unfinished feature. See limitation #16.",
  },
];
