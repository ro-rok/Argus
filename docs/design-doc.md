# Argus — AI Incident Investigation Copilot
### Capstone Design Document (v3 — hybrid scope: classic infra incidents + AI-native failure modes)

**Selected from:** 20 candidate ideas, scored across 9 criteria, stress-tested against the "why not just use ChatGPT?" test.
**Final score:** 88/100 (highest of all candidates).
**One-line pitch:** An agentic system that investigates production incidents the way a senior on-call engineer would — correlating live logs, metrics, deploys, and institutional knowledge into a ranked, evidence-grounded root-cause hypothesis, with human-approved remediation and a knowledge base that gets smarter after every incident. Scope now spans both classic infrastructure incidents and AI-native failure modes (hallucination, retrieval degradation, prompt regressions, prompt injection) in an LLM-powered service — because most AI-native failures don't trip a traditional error-rate or latency alert at all, they need a different kind of investigation.

---

## 1. Problem Statement

When a production incident fires, an on-call engineer spends the first 15–45 minutes doing manual correlation work: checking recent deploys, searching logs, comparing metrics dashboards, remembering (or searching Slack for) whether this happened before, and skimming a runbook if one exists. This is exactly the kind of work that's high-value to automate and low-value to do by hand — it's pattern matching and evidence synthesis across heterogeneous systems, not judgment calls that require deep context only a human has. Every minute of MTTR (mean time to resolution) has a direct cost: SLA penalties, revenue loss, customer trust. Existing observability tools (Datadog, Grafana, PagerDuty) surface *data* — they don't *reason* across it. Argus closes that gap: it's the first responder that does the correlation legwork and hands the human engineer a starting hypothesis instead of a blank investigation.

## 2. Target Users

- **On-call SRE / backend engineers** — primary users, receive the triage summary the moment they're paged.
- **Engineering managers** — review auto-drafted postmortems, track systemic issues via the incident dashboard.
- **Platform / DevEx teams** — own and extend the tool integrations (metrics, logs, deploy systems).

## 3. User Stories

- As an on-call engineer, when I'm paged, I want a triage summary correlating the alert with recent deploys, related past incidents, and relevant runbook sections *before* I open a single dashboard.
- As an on-call engineer, I want the system to actively query logs/metrics and propose ranked root-cause hypotheses with confidence scores and cited evidence, not just a generic checklist.
- As an on-call engineer, I want to ask follow-up questions ("did we deploy anything to the payments service in the last hour?") and get answers grounded in real data, not guesses.
- As an engineer, I want a postmortem draft auto-generated from the incident timeline so I'm editing, not writing from scratch.
- As an engineering manager, I want a dashboard of resolved incidents and root-cause categories to spot systemic weaknesses.
- As a platform admin, I want a hard guarantee that the agent never executes a destructive action (restart, rollback, scale-down) without explicit human approval.

## 4. Functional Requirements

- Ingest an incoming alert (webhook payload; simulated for the capstone).
- Retrieve relevant context via RAG over runbooks, architecture docs, and past postmortems.
- Call tools to gather live evidence: metrics query, log search, recent deploys/PRs, incident history.
- Run a multi-step agentic investigation (LangGraph) that can loop back for more evidence when confidence is low.
- Produce a structured hypothesis (Pydantic schema: root cause, confidence, supporting evidence, recommended actions).
- Gate any state-changing action behind explicit human approval.
- Auto-draft a postmortem from the incident timeline.
- Persist conversation memory per incident and write resolved incidents back into the knowledge base.
- Provide an evaluation harness runnable in CI against a golden incident dataset.
- Provide a zero-dependency public demo mode that doesn't require the viewer to run any infrastructure (§17).

## 5. Non-Functional Requirements

- First triage response streamed within ~15s even if the full investigation takes longer.
- Operate within Groq's free-tier limits via caching, hosted/local embedding choice, and request batching (see §20).
- PII/secrets scrubbed from any payload before it reaches the LLM.
- Every agent step traced and auditable (who/what approved which action, when).
- Prompt-injection resistant: retrieved documents and tool outputs are treated as untrusted data, never as instructions.

---

## 6. Data Strategy — Where the Data Actually Comes From

This is a two-phase plan, specifically so the agent's logic gets validated fast before any real infrastructure is built.

**Phase A — Synthetic bootstrap (build this first).** LLM-generate 15–20 incident scenarios plus matching runbooks/postmortems in a consistent structured format (JSON for incidents with a ground-truth root cause attached, markdown for docs). This is enough to build and debug the LangGraph graph, RAG pipeline, prompts, and eval harness end to end without waiting on any infrastructure — and it's completely fine to disclose as synthetic in an interview ("I bootstrapped with LLM-generated scenarios to validate the pipeline before investing in real infra").

**Phase B — Real signal layer (once the agent works).** Deploy a small open-source microservices demo (Google's "Online Boutique" — roughly 10 services: cart, checkout, payment, product catalog, etc.) via Docker Compose, instrument it with Prometheus for metrics and structured JSON logs written to Mongo (a full ELK stack is overkill at this scale). Use a chaos-engineering approach — kill a container, inject latency, ship a deliberately broken config — to generate real incidents whose logs and metrics actually reflect them. Because you're the one causing each incident, you know its ground-truth root cause for free, which is exactly what a golden eval dataset needs — every chaos experiment becomes one real, verifiable eval case as a side effect of building the demo, not a separate synthetic-data effort.

**The knowledge base (runbooks, architecture docs) stays LLM-assisted even in Phase B.** A brand-new toy system has no five-year incident history, so writing a handful by hand to set the format and LLM-drafting the rest — grounded in the real architecture — is the honest, normal approach. What matters for the "why not just ChatGPT" test isn't whether the documents were typed by hand; it's whether the agent can retrieve and reason over them under time pressure, correlated with real signals it had to go fetch itself.

**Scope decision: hybrid (classic infra + AI-native).** The original 5 services (cart, checkout, payment, product-catalog, shipping) and their 20 incidents cover classic infrastructure failure modes: deploy regressions, resource exhaustion, dependency outages, config drift, cascading failures. A 6th service, **`support-assistant-service`** — an LLM-powered customer-support chatbot (RAG over policy docs, tool calls to look up orders, a gated refund action) — adds 5 more incidents covering failure modes that are structurally different: hallucination despite correct retrieval, retrieval degradation from stale knowledge-base chunks, prompt-change quality regressions, unbounded-context cost/latency blowups, and prompt injection leading to an unauthorized tool action.

The reason this is a genuine addition and not scope creep for its own sake: **most AI-native failures don't trip a traditional alert.** A hallucinated return policy returns `200 OK` — nothing about it looks like an error to monitoring built around error rates and latency. Classic infra monitoring and AI-quality monitoring are watching for structurally different signals, which is exactly why an investigation agent that only knows how to correlate error rates and deploy timestamps would miss this entire category. Demonstrating both — and being explicit about why they need different detection and investigation approaches — is the actual differentiator, not just "more incidents."

Golden dataset is now 25 incidents across 6 services: the original 20 balanced across 5 classic root-cause categories, plus 5 new ones (one per AI-native category: `ai_hallucination`, `ai_retrieval_degradation`, `ai_prompt_regression`, `ai_cost_latency`, `ai_prompt_injection`) for `support-assistant-service`. Notably, 2 of these 5 were discovered via human escalation rather than an automated alert (vs. 3 of 20 for the classic incidents) — a higher proportion, consistent with the point above.

---

## 7. System Architecture

```
┌───────────────────────┐         HTTPS/WS        ┌────────────────────────────┐
│   Next.js Frontend     │◀────────────────────────▶│      FastAPI Backend        │
│   (Vercel)             │                          │      (Render)               │
│  - Dashboard            │                          │  - REST + WebSocket API     │
│  - Incident Detail      │                          │  - JWT auth + RBAC          │
│  - KB Browser/Upload    │                          │  - Rate limiter             │
│  - Postmortem Editor    │                          └──────────────┬─────────────┘
│  - Eval Dashboard        │                                        │
│  - Demo Replay (static,  │                                        │
│    no backend needed)    │                                        │
└───────────────────────┘                                        │
                                    ┌───────────────────────────────┼────────────────────────────────┐
                                    │                               │                                │
                                    ▼                               ▼                                ▼
                        ┌─────────────────────┐        ┌─────────────────────┐        ┌─────────────────────┐
                        │  LangGraph Agent      │        │  Async Task Queue    │        │  Cache Layer          │
                        │  Orchestrator         │        │  (ARQ + Redis)        │        │  (Redis: semantic +   │
                        │  (checkpointed state) │◀──────▶│  runs investigations  │        │  exact response cache)│
                        └──────────┬────────────┘        │  off the request path │        └───────────┬───────────┘
                                    │                     └─────────────────────┘                    │
              ┌─────────────────────┼─────────────────────┐                                          │
              ▼                     ▼                     ▼                                          │
   ┌────────────────────┐   ┌───────────────────────┐  ┌────────────────────────┐                     │
   │  Model Router        │   │  Embedding + Reranking │  │  Tool Layer              │◀────────────────────┘
   │  Groq model A → B → C │   │  (text-embedding-3-    │  │  - metrics query          │
   │  → OpenAI (judge/     │   │  small by default;      │  │  - log search              │
   │  last resort only)    │   │  local fastembed option)│  │  - GitHub (deploys/PRs)    │
   └────────────────────┘   └───────────┬───────────┘  │  - incident history query  │
                                    │                │  - Slack notify             │
                                    ▼                │  - PagerDuty escalate       │
                        ┌─────────────────────┐    │  - remediation (gated)      │
                        │   MongoDB Atlas       │◀───│  - external status pages    │
                        │  - incidents          │    └────────────────────────┘
                        │  - conversations       │
                        │  - knowledge_base_docs │
                        │  - chunks (vector idx) │
                        │  - tool_call_logs       │
                        │  - evaluations          │
                        └─────────────────────┘
```

**Why this shape:** the agent orchestrator and the request path are decoupled via a task queue — investigations run as background jobs with a WebSocket streaming updates back to the frontend, so a slow tool call or an LLM retry never blocks the HTTP request. The model router sits underneath the single agent (not as a second agent) and tries Groq models in sequence before ever reaching OpenAI, which is the single biggest lever for staying inside the free tier (see §20).

**M10.0 addendum (durable event log, actual implementation):** live progress is not streamed directly from the LangGraph orchestrator to a transport layer. Both the ARQ worker (running the graph) and the FastAPI process (resuming an approval) write bounded, versioned `ARGUS_INVESTIGATION_EVENT_V1` events through a shared `InvestigationEventRepository` into a durable per-incident event log (MongoDB) with an atomically-allocated, strictly increasing, gap-tolerant sequence. `GET /incidents/{id}/events` (§15) is a read-only, resumable SSE projection over that log, not a second source of truth — see `docs/progress-notes.md`'s M10.0 entry for the full design and `docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md` for its known limitations.

---

## 8. AI Pipeline

`Alert received → PII/secret scrub → Entity extraction (service, severity, timestamp) → RAG retrieval (hybrid vector+keyword, metadata-filtered by service_name) → Reranking (top 20 → top 5) → Prompt construction (system role + tool schemas + token-budgeted context) → LangGraph agentic loop (tool calls interleaved with reasoning) → Structured output parsing (Pydantic schema validation) → Grounding check (every claim traceable to a citation) → Semantic cache write → Streamed response`

Each stage matters for a specific failure mode:
- **PII scrub before anything touches the LLM** — non-negotiable given a third-party API.
- **Metadata filtering before vector search** — cuts search space and token usage simultaneously; a `service_name` filter alone often eliminates 80%+ of irrelevant docs.
- **Reranking** — a cross-encoder reranker meaningfully improves precision over raw cosine similarity.
- **Grounding check as a distinct step** — the agent must cite which retrieved chunk or tool output backs each claim in its hypothesis; anything uncited gets flagged, not silently trusted.

---

## 9. Agent Design — Single Agent, Multi-Tool, LangGraph (not a simple chain)

**Why LangGraph and not plain LangChain/LCEL:** this workflow is inherently *cyclic* (gather evidence → check confidence → gather more evidence if needed), needs *persistent, resumable state* (the investigation must pause for human approval and resume exactly where it left off, potentially minutes or hours later), and needs *conditional branching* (skip the approval gate entirely if no state-changing action is proposed). LCEL chains are DAGs — no cycles, no first-class interrupt/resume. That's precisely the case LangGraph is built for. A single well-orchestrated agent is the right call here (not multi-agent) because the sub-tasks are sequential and share one coherent state object — splitting into a supervisor + specialist agents would add coordination overhead without a corresponding benefit at this scale (multi-agent decomposition is listed under Future Improvements, §22, once tool surface area grows).

**Important distinction:** falling back across multiple Groq models (or, rarely, to OpenAI) when one is rate-limited is a *resilience/routing* concern, not a multi-agent one — it's a thin router underneath the single agent's LLM calls, not a second decision-making agent. See §20 for the fallback chain.

```
                    ┌──────────┐
                    │  START    │
                    └────┬─────┘
                          ▼
                    ┌──────────┐
                    │  Triage   │  classify severity, extract service/entities
                    └────┬─────┘
                          ▼
              ┌────────────────────┐
              │  Retrieve Context    │  RAG: runbooks, past incidents, arch docs
              └────────┬────────────┘
                          ▼
              ┌────────────────────┐
              │  Plan Investigation  │  decide which tools are relevant
              └────────┬────────────┘
                          ▼
              ┌────────────────────┐◀────────────────┐
              │  Gather Evidence      │                  │
              │  (tool calls: logs,    │                  │  loop back — max 3
              │  metrics, deploys,     │                  │  iterations, then
              │  incident history)     │                  │  force a decision
              └────────┬────────────┘                  │
                          ▼                             │
              ┌────────────────────┐                  │
              │    Hypothesize        │                  │
              └────────┬────────────┘                  │
                          ▼                             │
              ┌────────────────────┐                  │
              │   Self-Verify (critic) │──low confidence──┘
              │   grounding + confidence│
              └────────┬────────────┘
                          │ confidence sufficient
                          ▼
              ┌────────────────────┐
              │  Action Required?      │──No───────┐
              └────────┬────────────┘             │
                    Yes │                          │
                          ▼                         │
              ┌────────────────────┐             │
              │  Human Approval Gate  │             │
              │  (interrupt(), waits   │             │
              │  for /approve call)    │             │
              └────────┬────────────┘             │
                          ▼                         │
              ┌────────────────────┐             │
              │  Execute / Report      │◀────────────┘
              └────────┬────────────┘
                          ▼
              ┌────────────────────┐
              │  Draft Postmortem      │
              └────────┬────────────┘
                          ▼
              ┌────────────────────┐
              │  Update Knowledge Base │  write resolved incident back as
              │  (write-back)           │  a new retrievable document
              └────────┬────────────┘
                          ▼
                    ┌──────────┐
                    │   END     │
                    └──────────┘
```

The evidence-gathering cycle is capped at 3 iterations before the graph is forced to either commit to its best hypothesis at reduced confidence or explicitly report "insufficient evidence" — an unbounded loop is both a cost risk and a UX failure (the engineer is waiting).

---

## 10. Tool Design

| Tool | Purpose | Why it exists |
|---|---|---|
| **Metrics Query** (mock Prometheus/Datadog) | Fetch time series for a service | Grounds the agent in actual system state instead of inferring from the alert text alone |
| **Log Search** (mock Elasticsearch/Loki) | Search logs by service/time range/keyword | Primary evidence source for most root causes |
| **GitHub Tool** | List recent deploys/PRs/commits for a service | Deploy-induced regressions are the single most common root cause class — this closes that loop directly |
| **Knowledge Base Search** | Agent-directed retrieval (agentic RAG, not just a fixed pre-fetch) | Lets the agent decide *when* it needs more context rather than front-loading everything |
| **Incident History Query** | Structured query over past incidents by service+severity | Complements semantic RAG with exact filtering ("has this service had a P1 in the last 30 days?") |
| **Calculator/Stats Tool** | Compute error-rate deltas, percentile changes | Offloads arithmetic from the LLM — LLMs are unreliable calculators and every hallucinated number erodes trust |
| **Slack Notify** (mock) | Post status updates to a channel | Keeps humans in the loop passively, not just at the approval gate |
| **PagerDuty Escalate** (mock) | Escalate to a human on-call | Explicit fallback when the agent's confidence stays low after max evidence-gathering iterations |
| **External Status Page Check** (web search) | Check AWS/GCP/third-party status pages | Catches the "it's not us, it's a vendor" case, which wastes enormous engineer time when missed |
| **Remediation Action** (gated) | Restart pod / rollback deploy | The one tool with real side effects — always behind the human approval node, never auto-executed |
| **Prompt/Model Version History** | Look up which system prompt and model version was active on an AI-powered service at a given time | Analogous to the GitHub-deploys tool, but for AI-native services: prompt and model-version changes often ship independently of the code deploy pipeline, and are the most common root cause of a quality regression with no corresponding code deploy (see INC-021, INC-023) |
| **Groundedness Replay** | Re-run a flagged conversation's retrieval + generation step against the current (or a specified historical) knowledge-base state | Distinguishes "the knowledge base was wrong at the time" from "the knowledge base was right but the model contradicted it" — the difference between a retrieval bug and a hallucination, which need entirely different fixes (see INC-021 vs. INC-022) |

---

## 11. RAG Design

- **Chunking:** recursive/semantic chunking of runbooks and postmortems at ~450 tokens with 15% overlap, preserving section headers as metadata (a runbook's "Rollback Steps" section should be independently retrievable from its "Symptoms" section).
- **Embedding model — hosted by default, local as a documented alternative.** OpenAI's `text-embedding-3-small` ($0.02 per million tokens) is the default. At the corpus size below, this is a rounding error: embedding the entire knowledge base costs a fraction of a cent, and re-embedding it dozens of times during development stays under a dollar. The reason to pick hosted here isn't cost — it's reliability. Render's free and cheapest paid web-service tiers cap at 512MB RAM, and that's the one process that has to stay up for a public demo; loading a local transformer model into it is an avoidable OOM risk on the machine that most needs to not crash. The provider is abstracted behind a config flag (`EMBEDDING_PROVIDER=openai|local`), and a local path via `fastembed` (ONNX runtime, not full PyTorch — a much lighter footprint than `sentence-transformers`) is implemented and documented as the cost-control option for a self-hosted or high-volume deployment where the cost math flips. That's a deliberate infra tradeoff to be able to explain, not a shortcut.
- **Corpus inventory (concrete, not abstract):** ~10–15 runbooks (one per service in the Phase B demo microservices app, now including `support-assistant-service`), ~5 architecture/dependency docs, and a growing set of postmortems — one per chaos-engineering incident, in a consistent Summary/Timeline/Root-Cause/Impact/Action-Items format, which is also exactly what Argus auto-drafts after each investigation (the "Update Knowledge Base" node in §9). Realistic total: 30–60 documents, a few hundred chunks. Worth being upfront in interviews that at this scale, the retrieval pipeline's rigor (hybrid search, reranking, metadata filtering) matters more for demonstrating the technique correctly than because the corpus strictly needs it — that's an honest framing, not a weakness to hide.
- **Important distinction, easy to get confused: two separate knowledge bases exist.** Argus's own RAG corpus (above) is *investigation* knowledge — runbooks and postmortems about how to debug each service, including `support-assistant-service`. This is entirely separate from `support-assistant-service`'s *own* knowledge base (its return-policy docs, FAQ, etc.) — the data that service uses to answer customer questions. Argus does not ingest that KB into its own vector store; when investigating an incident there, Argus inspects it as an external system via the Groundedness Replay tool (§10), the same way it inspects any other service's logs or metrics — not by RAGing over it directly.
- **Retriever:** hybrid — MongoDB Atlas Vector Search (cosine, HNSW) combined with an Atlas Search (BM25-style) text index, merged via reciprocal rank fusion. Pure vector search alone under-performs on exact-match cases (a specific error code, a specific service name) that keyword search nails immediately.
- **Implemented (M6):** this is no longer aspirational — `backend/app/repositories/knowledge.py`'s `MongoKnowledgeRepository` persists chunks/postmortems in a real `knowledge_chunks` collection with a live Atlas Vector Search index (`knowledge_vector_index_v2`, cosine, 1536-dim `text-embedding-3-small`) and a live Atlas Search text index (`knowledge_text_index`). Atlas produces the two ranked candidate lists (`$vectorSearch`, `$search`); the RRF fusion (rank-sum, normalized fused-rank score) stays in Python exactly as validated pre-M6 — Atlas's per-modality ranking is a drop-in replacement for the old in-process cosine/keyword computation, not a new fusion algorithm. Validated on the live cluster: Hit@2 = 23/25, identical misses (INC-001, INC-021) to the pre-M6 in-process baseline. Offline tests (no `MONGODB_URI`) fall back to an equivalent in-memory repository that reproduces the same algorithm without a live Atlas dependency.
- **M6 final-correctness patch:** retrieval is trust-gated independently at the repository boundary, not just at the graph-writer boundary — every read path (`candidate_documents`, `vector_rank`, `lexical_rank`) requires `trusted == true` and `source_type` in `{runbook, architecture, trusted_postmortem}`, enforced via a `$vectorSearch.filter`/`$match` clause in Mongo and an equivalent in-memory check offline. Because Atlas Vector Search filter fields are fixed at index creation, adding `trusted`/`source_type` as filter fields required a **versioned index name** (`knowledge_vector_index_v2`) rather than assuming the pre-existing `knowledge_vector_index` (declaring only `service`) could be silently reused — the old index is orphaned, not deleted. The Atlas Search text index needed no migration (its `dynamic: true` mapping already covers arbitrary filter fields).
- **Metadata filtering:** `service_name`, `doc_type` (runbook/postmortem/architecture), `severity`, `incident_date` — applied *before* the vector search, not after, to shrink the candidate set and reduce noise.
- **Reranking:** a cross-encoder reranker (still local/CPU — small enough that it doesn't carry the same memory risk as a full embedding model) narrows the top ~20 hybrid candidates to the top 5 that actually go into the prompt.
- **Context window optimization:** a fixed token budget (e.g., ~3K tokens) allocated to retrieved context; overlapping chunks deduplicated; every chunk included in the prompt carries a citation ID so the grounding-check step can verify claims against it.

---

## 12. Memory Design

| Memory type | Scope | Why it's needed |
|---|---|---|
| **Short-term / working memory** | Within one LangGraph run | Evidence gathered and hypotheses tried during a single investigation — needs to survive an interrupt (human approval) and resume exactly where it paused, so it's backed by a LangGraph checkpointer persisted to MongoDB, not just in-process state |
| **Conversation memory** | Per-incident chat thread | Follow-up Q&A with the engineer during/after the incident; recent-turn buffer, summarized once it grows long |
| **Long-term / semantic memory** | Across all incidents | Resolved incidents get embedded and written into the knowledge base as new retrievable documents — this is the system's actual learning mechanism: it gets measurably better at correlating future incidents the more incidents it resolves, which is a strong interview story ("the system improves without retraining the model") |

**Implemented (M6): trust-gated, persistent, and process-independent, enforced at two independent boundaries.** `update_knowledge_base` only calls the persistence boundary when the existing trust policy (`unresolved`/`untrusted`/insufficient-evidence/partial-recovery resolutions are never trusted) marks a resolution trusted — that's the first boundary, at the graph writer. A trusted postmortem gets a stable `doc_id` (`postmortem-{incident_id}`), is embedded once, and is written to the same `knowledge_chunks` collection runbooks live in — so it becomes retrievable through the identical hybrid retrieval path, survives API/worker process restarts, and a duplicate write for the same incident is conflict-detected (unique index on `doc_id`) rather than silently duplicating memory. Live-validated: a trusted document inserted by one process was retrievable (both by direct lookup and through hybrid retrieval) by an unrelated, freshly-started process. **Retrieval does not rely solely on the writer behaving correctly.** A second, independent boundary lives in the repository itself: every read path (`candidate_documents`, `vector_rank`, `lexical_rank`) requires `trusted == true` and `source_type` in `{runbook, architecture, trusted_postmortem}`, enforced in the query/filter itself (Mongo `$vectorSearch.filter`/`$match`, and the equivalent in-memory check offline) — not just checked before insertion. A document that is malformed, migrated in from elsewhere, manually inserted, or written by some future code path that doesn't go through `update_knowledge_base` still cannot surface through production retrieval unless it independently satisfies `trusted == true` and an allowed `source_type`. This is validated by an adversarial test that inserts a `trusted=False` document directly at the repository/storage boundary (bypassing the graph writer entirely) and confirms it is absent from candidate retrieval, vector ranking, lexical ranking, and full hybrid retrieval.

**Recovery metric/unit semantic provenance (M6 correctness fix).** The M5 live run exposed a real defect: the deterministic recovery evaluator compared a tool's numeric observation against a narrative-extracted threshold without ever establishing they described the same metric and unit (a `latency` observation in `ms` was compared against an `error_rate` threshold in `%`, purely because both happened to be numbers). `app/domain/metrics.py` now defines a small canonical metric/unit vocabulary (`error_rate`→percent, `latency`→milliseconds, `utilization`→percent, `error_count`→count) and a `MetricObservation`/`ThresholdCandidate` contract; `app/domain/recovery.py` rejects (`metric_semantic_mismatch` / `unit_mismatch`, recorded in `rejected_thresholds`) any threshold candidate whose metric semantic or unit doesn't match the observation before any numeric comparison happens, for both the direct-threshold and relative-improvement-fallback paths. This is deterministic Python policy, not an LLM judgment call.

---

## 13. Evaluation

- **Golden dataset:** 25 incident scenarios — 20 classic infra incidents across 5 services and 5 root-cause categories, plus 5 AI-native incidents for `support-assistant-service` across hallucination, retrieval degradation, prompt regression, cost/latency, and prompt injection (§6) — plus every real chaos-engineering incident added in Phase B, each with a ground-truth root cause and the runbook section that should be retrieved.
- **Retrieval metrics:** Recall@5 and MRR against the golden dataset — did the pipeline surface the right runbook/postmortem at all? Plus **Citation Precision**: of the citations a hypothesis actually makes, what fraction are genuinely accurate/relevant — a sharper, complementary signal to the binary groundedness check below (a response can cite *something* real and still misrepresent what it says).
- **Generation metrics:** LLM-as-judge scoring on root-cause correctness against the golden answer, plus a groundedness check — deliberately using a model from a *different family* than the one being evaluated (a cheap OpenAI tier judging Groq's output) specifically to avoid the judge sharing the primary model's blind spots.
- **End-to-end:** Hit@1 (did the top hypothesis match ground truth?) and confidence calibration — does a stated 90% confidence actually correspond to ~90% correctness across the eval set, or is the model systematically over/under-confident?
- **Latency:** P50/P95 end-to-end and per-node, tracked via tracing.
- **Cost:** tokens consumed per investigation, tracked against Groq's TPM/RPM/RPD budget so a regression in prompt size shows up before it causes a production rate-limit incident.
- **Hallucination rate:** % of claims in the final hypothesis not traceable to a retrieved doc or tool output.
- **Tool Success Rate:** % of tool calls that returned usable data vs. errored/timed out — an operational signal distinct from the reasoning-quality metrics above, and useful for distinguishing "the agent reasoned badly" from "the agent reasoned fine on bad/missing data."
- **Failure analysis:** every eval failure gets bucketed (wrong tool call, retrieval miss, hallucinated number, timeout, confidently-wrong) and tracked over time as a regression suite — the same way you'd track flaky vs. genuinely-broken tests.

### 13.1 M7 — frozen benchmark, deterministic scoring, and the live `ARGUS_E2E_BASELINE_V1` baseline

M7 (M7.1–M7.3) implemented and executed a live version of the eval harness described above, as a genuinely separate `backend/evaluations/` package that production code (`backend/app/`) never imports (enforced by an AST-based test, not a substring grep):

- **Frozen benchmark manifest** (`evaluations/manifests/argus_e2e_manifest_v1.json`, `build_manifest.py`): two independent ground-truth labels per incident — a PRIMARY exact `expected_root_cause_label` (hand-reviewed per incident, `root_cause_label_map_v1.json`) and a SECONDARY, coarser `expected_category_label` (a deterministic function of `service` + `root_cause_category`) — so a category-plausible-but-wrong guess can never score as root-cause-correct.
- **Deterministic primary scoring** (`evaluations/normalization.py`): case-insensitive substring matching only, no fuzzy/semantic matching, no LLM judge. The exact-label normalizer requires every one of a label's mandatory `required_groups` concepts to be present (AND across groups, OR within a group) — a single alias or partial phrase can never resolve a label by itself. Multiple or zero matches both fail closed to `unresolved`.
- **Prediction-normalization boundary:** scoring only ever reads the graph's existing free-text `hypothesis` output; nothing was added to `HypothesisResult` or any prompt to make scoring easier.
- **Benchmark corpus isolation** (`evaluations/corpus.py`, `evaluations/live_retrieval.py`): an additive `retrievable_source_types` constructor parameter on both knowledge-repository implementations restricts the live benchmark's retrieval to the frozen static `runbook`/`architecture` chunks only — `trusted_postmortem` documents are structurally excluded from candidacy regardless of what exists in the live Atlas collection. Corpus identity is a sha256 over the actual per-chunk records the real chunking pipeline produces (not just the source JSON). **Corrected by the M7 post-baseline integrity-pass erratum:** the `ARGUS_E2E_BASELINE_V1` run itself verified only the live collection's `doc_id` set and `trusted` flag, once, before the run — not full byte-for-byte content/embeddings, and not again afterward. A genuine full-content + embedding snapshot mechanism with pre/post drift blocking (`compute_full_corpus_snapshot()`/`assert_snapshots_match()`) now exists for future runs (offline-tested only; see `backend/evaluations/errata/argus-e2e-baseline-v1-live-run-1/ERRATUM.md`).
- **Execution boundary:** the benchmark drives the real, unmodified compiled LangGraph object through its public `.stream(state, config, stream_mode="updates")` generator, stopping consumption (ordinary Python `break`, no graph changes) at the existing `human_approval` `interrupt()` or immediately after `propose_action`/`define_recovery_criteria` signal no further state-changing work — so remediation, recovery verification, postmortem drafting, and semantic-memory writes never execute during evaluation.
- **Confidence calibration** (`evaluations/calibration.py`, `calibration_metrics.py`): Brier score, 10-bin Expected Calibration Error, confidence bands, and selective accuracy at five fixed cutoffs, all computed over the exact `(deterministic_confidence, root_cause_correct)` pairs the frozen calibration-target contract selects — an `unresolved` prediction counts as a wrong answer (`y=0`), never silently excluded.
- **Structural provenance evaluation** (`evaluations/provenance.py`): reports `not_assessable`/`not_available` explicitly wherever the current typed record genuinely cannot support a check (e.g. no stable claim-to-evidence identifier exists), rather than fabricating a number.
- **Immutable evaluation artifacts** (`evaluations/artifacts.py`): a completed run is staged in a private sibling directory, cross-validated (schema re-parse, run-ID/version/count consistency, report/summary identity agreement), and only then atomically renamed into `backend/evaluations/runs/<evaluation_run_id>/` — a directory that can never be overwritten once it exists. `ARGUS_E2E_BASELINE_V1`, the first live 25-incident run under this contract, is frozen at `backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/`.

The live baseline result (24/25 incidents scored; 1 non-retriable evaluation failure, INC-002 — the frozen taxonomy classifies this `evaluation_failure`, not conclusively a provider-side fault, per the erratum's INC-002 correction) found Root-cause Hit@1 = 25% (6/24) against a much healthier Retrieval Hit@2 = 91.67% (22/24 contract metric; 23/25 raw attempted-stage diagnostic, unchanged from the pre-M7 baseline) and Category Hit@1 = 54.2% (13/24) — see `docs/progress-notes.md`'s M7.3 entry and its "M7 post-baseline integrity pass" follow-up for the full metric breakdown, the human-reviewed failure analysis, and the measured next-engineering-target recommendation (prediction-normalization brittleness, not retrieval or tool execution, is the dominant bottleneck).

### 13.2 M7 final integrity closure + M7.4 — structured causal hypothesis, evidence-linked provenance, and paired comparison

`ARGUS_E2E_BASELINE_V1` remains the frozen historical baseline throughout this pass — never modified, rescored, replaced, or relabeled. Two ordered pieces of work:

**Phase 1 (integrity closure)** fixed four residual gaps in the earlier M7 post-baseline integrity pass: a provenance overstatement (a second, separate erratum addendum now states plainly that the exact M7.3 runner source bytes were never preserved in committed/content-addressed form, and `evaluations/source_manifest.py` requires a clean, fully-tracked git tree plus a frozen source manifest before any future immutable run); a per-invocation-only corpus check (`evaluations/corpus.py`'s `require_canonical_corpus_snapshot()` now enforces one canonical snapshot across *every* resumed invocation of a run, not just each invocation's own start/end); a safety-cap/unexpected-graph-end path that could previously produce an ordinary scored record (`consume_bounded_stream()` now raises a typed `FatalBoundaryOutcomeError` for both, and `validate_boundary_audit_for_terminal_record()` is the single comprehensive per-incident gate before any metric is computed); and a retry-lineage bug recording a reconstructed (not the actual) thread ID with non-atomic writes (`evaluations/attempts.py` now commits each retry attempt as one whole, atomically-renamed unit, with the real `outcome.audit.thread_id` preserved).

**M7.4** adds a production-owned, benchmark-agnostic structured causal hypothesis alongside the existing free-text one: `app/agent/investigation/causal_schemas.py`'s `StructuredCausalHypothesis` (affected component, failure mechanism, optional trigger/dependency, causal consequence, alternatives) with per-field `evidence_references` pointing at stable evidence IDs (`retrieval:<doc_id>`, `tool:<tool_name>:obs-<n>`) assigned at the source inside the already-persisted `retrieved_chunks`/`evidence` state. `app/agent/investigation/causal_grounding.py` deterministically validates that every populated assertion cites real, non-contradicting evidence for that incident — no LLM judge, no new production state surface beyond the additive fields themselves. A new, entirely evaluation-only, deterministic adapter (`evaluations/causal_adapter.py`) maps the structured semantic text (never the free-text hypothesis) through the existing, unmodified V1 normalizer to the frozen label space, with its own frozen, hashed rule version — coexisting with, never replacing, the V1 free-text scorer.

This same pass finally repaired the confidence-collapse defect the M7 post-baseline integrity pass had already flagged but not yet fixed (§13.1's "23 of 24 scored incidents landed at exactly `confidence=0.55`"): `app/domain/confidence.py`'s `retrieval_support`/`citation_coverage` had been matching free-text citation strings against exact `section`/tool-name strings, a condition real LLM prose essentially never satisfies. They now derive from the evidence-ID-linked `evidence_references` instead, with explicit non-positive `missing_fields_penalty`/`ambiguity_penalty`/`grounding_penalty` terms — proven, via a synthetic ordering contract, to separate `strong_grounded > correct_weak_support > ambiguous > unsupported > insufficient_evidence`, not just stay within `[0, 1]`. Routing (`route_after_confidence()`) is unchanged.

A new **paired comparison benchmark** — evaluator version `ARGUS_E2E_CAUSAL_COMPARISON_V1`, run ID `argus-e2e-causal-comparison-v1-live-run-1`, `run_mode="live_nonbaseline"` — runs the same 25 incidents through both scorers and reports V1-compatible and structured-adapter metrics side by side, plus a per-incident paired classification, in a new immutable `evaluations/comparisons/<run_id>/` bundle (never `runs/`/`errata/`). **This is explicitly a paired engineering comparison against the same 25 incidents already inspected during V1's development, not an unbiased holdout estimate — the report refuses to persist without saying so, and adapter rules must not be tuned after inspecting these results.**

### 13.3 M7.4 final correctness closure — strict grounding, corrected metric semantics, namespaced evidence IDs, integrity addendum, latency disclosure

A narrowly-scoped follow-up after the live comparison run, with no rerun and no live provider call. `ARGUS_E2E_BASELINE_V1` and the completed `argus-e2e-causal-comparison-v1-live-run-1` comparison bundle both remain frozen and untouched throughout.

`app/agent/investigation/causal_grounding.py`'s grounding contract was tightened for future runs only: `ARGUS_CAUSAL_GROUNDING_V1` (a populated assertion was grounded by any non-contradicting reference, `context` included) → `ARGUS_CAUSAL_GROUNDING_V2` (every populated *primary* assertion — `affected_component`/`failure_mechanism`/a populated `triggering_change_or_condition`/`dependency_or_resource`/`causal_consequence` — now requires an explicit `supports` reference; `alternative_hypotheses` keep the original weaker rule, since an alternative legitimately cites `contradicts`/`context` evidence to explain why it was deprioritized). `evaluations.causal_adapter` re-runs the identical function rather than trusting a record's cached status. The version bump is never applied retroactively — the comparison run's frozen `grounding_valid` values, computed under V1, are read as historical fact, not recomputed.

Verified directly against the frozen bundle: **Semantic Structured Hit@1 stays 9/24 (37.50%)**; a new, purely-derived **Grounded Structured Hit@1 = 8/24 (33.33%)** excludes the one grounding-invalid record. **INC-020** is the flagship case — its structured prediction exactly matches its expected label (`semantically_correct=true`) while its evidence-link contract fails (`grounding_valid=false`) — preserved exactly, never reclassified as "wrong."

New `app/agent/investigation/evidence_identity.py` gives future tool evidence IDs an explicit incident namespace (`incident:<incident_id>:tool:<tool_name>:obs-<n>`, built only from actual state, never an LLM response or reconstructed default) so a reference's ownership is verifiable by parsing the string alone, not merely by set membership as the historical `tool:<tool_name>:obs-<n>` form required — historical IDs are documented as incident-local-by-membership, not globally unique, and remain readable unchanged.

A new, separate `backend/evaluations/comparison_errata/argus-e2e-causal-comparison-v1-live-run-1/` (same stage-validate-atomic-rename discipline) hash-binds all five comparison artifacts, the preserved source manifest, both corpus snapshots (confirmed equal), every boundary audit plus one deterministic aggregate digest, and the adapter-rules hash — while explicitly distinguishing what is provably unchanged now from what cannot be retroactively proven about files that had no contemporaneous hash at execution time. It also discloses, without single-factor attribution, an observed ≈3.15×/≈3.02× (P50/P95) end-to-end latency regression alongside a rise in average evidence rounds (≈1.12 → ≈2.08), deferring decomposition to M8 or a later dedicated performance milestone.

### 13.4 M7.4 final contract consistency closure — prompt/validator alignment, fail-closed evidence identity, frozen alternative-hypothesis rule, self-describing contract metadata

A narrowly-scoped follow-up closing four remaining production-contract inconsistencies, with no rerun and no live provider call. `ARGUS_E2E_BASELINE_V1`, the completed `argus-e2e-causal-comparison-v1-live-run-1` comparison bundle, and its `comparison_errata/` integrity addendum all remain frozen and untouched (hash-verified identical before and after this pass).

**Prompt/validator alignment.** The structured-causal portion of the hypothesis-generation prompt still told the model a populated field could cite either `"supports"` or `"context"`, even though `ARGUS_CAUSAL_GROUNDING_V2` (introduced in §13.3) already required an explicit `supports` reference — the model was being taught the superseded rule and routinely produced objects the validator then rejected. Extracted into a pure, directly-testable `nodes.build_causal_hypothesis_prompt()`: every populated primary field now requires `supports` (`context` may supplement, never ground alone; `contradicts` never grounds a primary field); optional fields must be omitted rather than populated empty; evidence IDs must come verbatim from the supplied inventory.

**Fail-closed evidence identity.** `evidence_identity.evidence_id_belongs_to_incident()` used to return `True` for anything it failed to parse — a malformed ID already sitting in an incident's own evidence inventory could pass ownership. Replaced entirely by a typed `validate_evidence_id(evidence_id, *, current_incident_id, schema_version)` returning an `EvidenceIdValidationResult` with an explicit status (`valid_v2_tool`/`valid_v1_tool`/`valid_retrieval` vs. `empty_identifier`/`malformed`/`unsupported_schema`/`foreign_incident`/`invalid_observation_index`/`unknown_prefix`) — there is no silent default schema mode; production (`nodes.py`) always validates under strict V2-only, while the frozen `ARGUS_CAUSAL_ADAPTER_V1` explicitly requests V1-compatibility to keep re-validating the historical comparison bundle's own V1-format IDs identically to before. `causal_grounding._validate_references()` now runs shape/schema/ownership validation *before* inventory-membership and duplicate checks, so a malformed or unknown-prefix ID present in `available_evidence_ids` still fails. `build_tool_evidence_id()` now rejects a `bool` observation index (despite being an `int` subclass), a negative or non-`int` index, and whitespace-padded incident IDs/tool names.

**Alternative-hypothesis rule frozen.** Documentation always described an alternative hypothesis as legitimately citing supporting, contextual, or contradictory evidence (the last explaining why it was deprioritized), but the implementation required `supports`/`context` and rejected a contradiction-only alternative. The documented rule is now what the code enforces: a populated alternative needs at least one valid reference of *any* relationship, including `contradicts` alone — not reinterpreted as support for the alternative, only as a traceable link to the evidence explaining its disposition. Primary assertions are unaffected.

**Non-empty values + self-describing contract metadata.** `causal_schemas.NonEmptyText` (trimmed, `min_length=1`) gates `CausalAssertion.value`, `EvidenceReference.evidence_id`/`rationale`, and every `unresolved_questions` entry, so a populated-but-empty optional field fails Pydantic validation rather than being silently coerced to `None`. A new `StructuredCausalContractMetadata` (`structured_causal_schema_version`, `grounding_contract_version`, `evidence_id_schema_version`) is attached by `hypothesis_generator_node` alongside every freshly-produced structured hypothesis, threaded through a new additive/optional `IncidentState`/`IncidentEvaluationRecord` field so future persisted records are self-describing — absent (never retroactively populated) on any record from before this closure pass.

A new, independent, evaluation-only `evaluations.causal_adapter_v2` (`ARGUS_CAUSAL_ADAPTER_V2`) enforces this tightened contract for future records — strict V2-only evidence-ID identity, the frozen any-relationship alternative rule, real Pydantic reconstruction (so empty/malformed values fail closed), and contract-version compatibility, failing closed on missing/unsupported version metadata unless the caller explicitly supplies `legacy_run_context` (tracked, never silently relabeled V2). It reuses the frozen V1 adapter's pure semantic-field extraction and the unmodified normalization rules; it is not run against any live incident in this pass. `evaluations.causal_adapter` (`ARGUS_CAUSAL_ADAPTER_V1`) is otherwise untouched — its `_reground()` gained only the one keyword argument the shared `validate_causal_grounding()` now requires from every caller, preserving its exact historical behavior; `ADAPTER_RULES_VERSION`/`adapter_rules_sha256()` are unaffected.

No V1 manifest, label, normalization rule, confidence weight, retrieval ranking, or graph topology changed; no frozen artifact or addendum file was rewritten.

### 13.5 M7.4 historical-freeze + future-provenance closure — frozen historical V1 grounding, fail-closed schema validation, no legacy escape hatch, expanded source-manifest coverage

A follow-up closing one real correctness bug the §13.4 pass had introduced, plus three provenance-hardening gaps. No rerun, no live provider call. `ARGUS_E2E_BASELINE_V1`, the completed comparison bundle, and its integrity addendum remain frozen (hash-verified before/after).

**The bug:** `evaluations.causal_adapter`'s `_reground()` imported the *current, mutable* production `app.agent.investigation.causal_schemas`/`causal_grounding` to re-verify the historical comparison's grounding — but production's primary-assertion rule had since tightened to require an explicit `supports` reference, so passing `EVIDENCE_ID_SCHEMA_V1` preserved only evidence-ID-format compatibility, not grounding-rule compatibility. Measured directly: re-running V1 today would have silently flipped 15 of the 24 scored frozen records' `grounding_valid` from `True` to `False`.

**The fix:** new `evaluations/causal_adapter_v1_contract.py` is a byte-for-byte-behavioral port of the grounding code that actually produced the comparison, recovered via `git show da75072:backend/app/agent/investigation/causal_grounding.py` (the commit that generated `records.json`) — a single rule applied uniformly to every assertion, primary or alternative alike: any non-contradicting reference (`supports` or `context`) grounds it, `contradicts`-only or zero references fails it, and evidence-ID ownership is pure set-membership with no incident-namespace concept (which didn't exist yet at that commit). `causal_adapter.py`'s `_reground()` now imports only this frozen module. `ADAPTER_RULES_VERSION`/`adapter_rules_sha256()` are unchanged (they only ever bound semantic extraction + normalization rules, never grounding); a new, separate `historical_v1_contract_sha256()` pins the historical grounding contract itself. `test_evaluation_causal_adapter_v1_contract.py`'s full-replay regression test loads every scored record from the frozen `records.json` and asserts identical predicted label, provenance, and `grounding_valid` against `paired_analysis.json` — including INC-020, whose sole alternative-hypothesis reference was `contradicts`-only and is therefore still correctly grounding-invalid.

**Fail-closed schema validation:** `EvidenceIdSchema` is only a static `Literal` type hint; a Python caller can still pass an arbitrary runtime string. `validate_evidence_id()` now checks `schema_version` membership in the supported set *before* parsing or accepting a retrieval ID, a V2 tool ID, a V1 tool ID, or even an empty string — an unsupported value now universally returns `unsupported_schema`. It also now rejects noncanonical V2/V1 identifiers whose captured `incident_id`/`tool_name`/retrieval-doc-id component carries leading/trailing whitespace or a tab/newline/carriage-return (a character class like `[^:]` matches those too) — only strings the canonical `build_tool_evidence_id()` could actually have produced now validate.

**No legacy-context escape hatch:** `causal_adapter_v2.map_to_v2_label()`/`classify_contract_metadata()` used to accept a metadata-less record whenever the caller passed any non-`None` `legacy_run_context` string — explicit, but not trustworthy, since any caller could invent a run name. That parameter is removed outright; passing it is a hard `TypeError`. The separation is now structural: a metadata-less record is unconditionally `contract_compatible=False` in `causal_adapter_v2` and must instead be routed through `evaluations.causal_adapter`/`causal_adapter_v1_contract`.

**Expanded source-manifest coverage:** `evaluations.live_runner.LOAD_BEARING_SOURCE_PATHS` now includes `evidence_identity.py`, both new adapter modules, `evaluations/schemas.py`/`metric_schemas.py`/`artifacts.py`/`report.py`, the comparison-orchestration modules (`comparison_engine.py`/`comparisons.py`/`comparison_report.py`), and the root `requirements.txt`. A new, deterministic `causal_adapter_v2.adapter_v2_rules_sha256()` binds V2's semantic-extraction policy, its accepted contract-version triple, and the reused normalization-rules bytes — pinned by a frozen-hash test before any live use.

No V1 manifest, label, normalization rule, confidence weight, retrieval ranking, graph topology, structured prompt, or production grounding semantic changed.

---

## 14. Database Design (MongoDB Atlas)

**Collections:**
- `incidents` — `incident_id`, alert payload, status, embedded `timeline[]` (events + tool calls), `final_hypothesis` (structured), `service_name`, `created_at`, `resolved_at`
- `knowledge_base_docs` — `doc_id`, `doc_type`, `title`, `content`, `service_name`, `tags[]`, `created_at`
- `chunks` — `chunk_id`, `doc_id`, `text`, `embedding` (vector index), metadata (`service_name`, `doc_type`, `severity`, `section_header`)
- **Implemented as `knowledge_chunks` (M6):** `doc_id` (stable, sha256-derived for static chunks; `postmortem-{incident_id}` for trusted memory — unique index), `source_type` (`runbook` | `architecture` | `trusted_postmortem`), `source_doc_id`, `service`, `section`, `text`, `embedding`, `trusted`, `created_at`, `metadata`. A document is retrieval-eligible only when `trusted == true` **and** `source_type` is one of `{runbook, architecture, trusted_postmortem}` — this is not merely a guarantee of what the graph writer inserts, it's an independent filter applied at every retrieval read path (`candidate_documents`, `vector_rank`, `lexical_rank`), so the collection is not assumed to be retrievable by construction. The graph write gate (§12) remains the first boundary; this repository-level filter is the second, independent one.
- `conversations` — `conversation_id`, `incident_id`, `messages[]`, `created_at`
- `evaluations` — `eval_run_id`, `golden_case_id`, `predicted`, `expected`, `scores`, `timestamp`
- `tool_call_logs` — `tool_name`, `input`, `output`, `latency_ms`, `incident_id` (audit trail)
- `users` — auth info, role (`on_call_engineer` / `admin`)
- `demo_transcripts` — `scenario_id`, `title`, ordered `steps[]` (node name, output, tool calls, relative timestamp) — the captured real runs powering Guided Replay (§17); can also ship as a static bundled asset instead of a live query, since replay mode is designed to need zero backend calls

**Indexes:** Atlas Vector Search index on `chunks.embedding` (cosine similarity, HNSW); Atlas Search text index on `chunks.text` for the keyword half of hybrid search; compound index on `(service_name, doc_type)` for metadata pre-filtering; compound index on `(status, created_at)` on `incidents` for the dashboard's "active incidents" query. **Implemented (M6):** the active production vector index is `knowledge_vector_index_v2` (Atlas Vector Search, cosine, 1536-dim, filter fields `service`/`trusted`/`source_type`) and `knowledge_text_index` (Atlas Search, dynamic mapping) on `knowledge_chunks`, plus b-tree indexes on `doc_id` (unique), `service`, `source_type`. Seeded/verified idempotently via `backend/scripts/seed_knowledge_base.py`. The earlier `knowledge_vector_index` (`service`-only filter field, predating the M6 final correctness patch) is unused/orphaned, not deleted — Atlas Vector Search filter fields are fixed at index creation, so adding `trusted`/`source_type` required a versioned index rather than altering or assuming the old one.

**Note on the free tier:** an M0 cluster (512MB storage, shared RAM/vCPU, ~500 max connections) supports Atlas Search and Vector Search with limited index capacity — genuinely enough to build and demo this capstone. Backups aren't included on M0, so treat the cluster as disposable/re-seedable during development; production would move to M10+.

---

## 15. API Design (FastAPI)

```
POST   /alerts/ingest                  # receive alert, kick off investigation (enqueues background job)
GET    /incidents                      # list/filter incidents
GET    /incidents/{id}                 # get incident status + timeline
POST   /incidents/{id}/approve         # human approval for a gated action
POST   /incidents/{id}/chat            # follow-up Q&A during/after incident
WS     /ws/incidents/{id}              # (superseded -- see M10.0 below) stream live investigation updates
GET    /incidents/{id}/events          # M10.0: resumable SSE stream of durable ARGUS_INVESTIGATION_EVENT_V1
                                        # events (after_sequence / Last-Event-ID resume). Chosen over the
                                        # WebSocket line above -- one-way server push is all a durable,
                                        # replayable event log needs; see docs/progress-notes.md's M10.0 entry.
POST   /knowledge-base/upload          # ingest a new runbook/postmortem
GET    /knowledge-base/search          # direct retrieval debug endpoint
GET    /evaluations/run                # trigger the eval suite (admin only)
GET    /demo/scenarios                 # list curated Guided Replay scenarios
POST   /demo/live/{scenario_id}        # rate-limited: trigger a real Live investigation
POST   /auth/login
GET    /auth/me
```

Auth: JWT, role-based (`on_call_engineer` vs `admin`); per-user rate limiting on top of the org-level Groq rate limiting; `/demo/live` additionally rate-limited per session/IP (§17).

---

## 16. Frontend (Next.js)

- **Dashboard** — active + past incidents, filterable by service/severity.
- **Incident Detail** — live streamed investigation timeline (collapsible "agent reasoning" trace), evidence panel, hypothesis + confidence, approve/reject buttons for gated actions. This same component renders both a real live investigation and a replayed demo transcript (§17) — one UI, two data sources.
- **Knowledge Base Browser/Upload** — view and add runbooks/postmortems.
- **Postmortem Viewer/Editor** — auto-drafted, human-editable.
- **Evaluation Dashboard** — accuracy trend over time, failure-category breakdown.

---

## 17. Demo & Showcase Architecture

A recruiter clicking a portfolio link will not run Docker, will not trigger a chaos experiment, and will not patiently wait through a cold start with no feedback — the demo has to deliver its "wow" moment in the first few seconds, reliably, on a free-tier backend that spins down after 15 minutes of inactivity. That constraint shapes the design directly: two modes, sharing one frontend component.

**Guided Replay (default, loads instantly).** 3–5 curated investigations — real runs of the actual agent against the actual chaos-engineering incidents from Phase B, not scripted or faked — captured as a JSON transcript (each node's output, tool calls, and relative timestamps) and bundled as a static asset. On page load, the frontend replays that transcript with the same relative timing the real investigation took (compressed to a sensible max, e.g. 2s/step), through the identical timeline UI a live investigation uses. This requires zero backend calls — it works even if Render is fully asleep, costs nothing, and can never fail mid-demo, which matters more for a portfolio piece than "technically live" does.

**Live Trigger (opt-in, rate-limited).** A "Run a live investigation" button that actually invokes the real backend and streams the real LangGraph execution over WebSocket, for anyone who wants to see it run for real. Rate-limited per session/IP (e.g. 1–2 runs/hour) to protect the shared Groq free-tier budget from being exhausted by demo traffic instead of your own development work. Shows an honest loading state on cold start ("waking up the free-tier backend — up to ~60s") rather than a silent spinner, and if capacity is genuinely unavailable, degrades gracefully to "here's a replay of this same scenario" instead of an error page.

Both modes render through the same Incident Detail timeline component, so a recruiter watching either one sees the identical "agent reasoning as it happens" experience that's the actual point of the project — a genuinely live agent, not a chat box with better copy.

---

## 18. Deployment

- **Frontend:** Vercel, auto-deploy from `main`; Guided Replay transcripts ship as static assets, so the landing-page demo has no dependency on the backend at all.
- **Backend:** Render web service (FastAPI) + a separate Render background worker for the ARQ/Celery task queue running investigations off the request path.
- **Database:** MongoDB Atlas M0 free cluster with Vector Search enabled.
- **Secrets:** `GROQ_API_KEY`, `OPENAI_API_KEY`, `MONGODB_URI`, `JWT_SECRET`, `REDIS_URL` via Render/Vercel environment variable managers — never committed.
- **CI/CD:** GitHub Actions runs lint + unit tests + the eval regression suite on every PR; merge to `main` triggers Render/Vercel auto-deploy.

---

## 19. Scalability — 100 → 1,000 → 10,000 users

| Scale | What changes |
|---|---|
| **100 users** | Current architecture as-is: single Render instance, M0 Mongo, in-memory/Redis cache. |
| **1,000 users** | Upgrade to M10+ Mongo for real vector search performance; add dedicated Redis for caching, rate limiting, and the task queue broker; horizontally scale FastAPI behind a load balancer; move background agent execution fully onto the queue (never inline); evaluate the Groq Developer tier (adding a card unlocks materially higher limits and a per-token discount) as the natural next step once free-tier ceilings are hit regularly. |
| **10,000 users** | Sharded Mongo; dedicated Atlas Search Nodes decoupled from the primary cluster; multi-region deployment; a dedicated embedding/reranking microservice doing batch processing; full observability stack; model routing (small model for triage, larger model reserved for final hypothesis generation); aggressive semantic caching; likely a self-hosted or paid-tier LLM to control cost/latency instead of relying on any free tier at all. |

---

## 20. Cost Optimization — Designing Around Groq's Free Tier (with OpenAI as a narrow, deliberate exception)

Groq's free tier requires no credit card and applies rate limits at the **organization** level — creating more API keys does not multiply your quota. Limits are enforced **per model** across four dimensions — requests/minute, tokens/minute, requests/day, tokens/day — and whichever threshold is hit first triggers an HTTP 429. As of mid-2026, a representative flagship model like Llama 3.3 70B sits around 30 RPM and roughly 1,000 requests/day, with a tighter TPM ceiling than most people expect. Smaller models generally get materially higher daily request caps. Because limits are enforced per model rather than as one shared bucket, calling a *different* Groq model is a genuinely separate quota — this is the basis of the fallback chain below. These exact numbers move over time, so the system reads them from the live rate-limit response headers rather than hardcoding them.

- **Multi-model fallback within Groq (primary defense).** A thin router tries `llama-3.3-70b-versatile` first, then falls back to a second and third Groq model (e.g. a different 70B-class model, then an 8B model) on a 429 before ever leaving Groq — since each model has its own quota bucket, this meaningfully multiplies effective free headroom at zero cost. Implemented as a small wrapper (or via a library like LiteLLM, which supports fallback lists across providers out of the box) sitting underneath the single LangGraph agent — a routing decision, not a second agent.
- **OpenAI reserved for two narrow roles, never the main investigation path:** (1) the LLM-as-judge in the eval harness, deliberately a different model family than the one being judged, to avoid the well-known bias of a model grading its own outputs (§13); (2) an absolute last-resort fallback if every model in the Groq chain is simultaneously rate-limited. Both use the cheapest capable tier (GPT-5.4 nano or mini). At realistic development volume this totals a few dollars, not a budget concern.
- **Hosted embeddings** (§11) — `text-embedding-3-small` at $0.02/M tokens, chosen for Render's memory-constrained free tier rather than for cost; a local `fastembed` path is implemented and documented as the alternative once that tradeoff flips (self-hosted, high volume).
- **Semantic response caching** — cache by alert fingerprint + normalized query with an embedding-similarity threshold, so near-duplicate alerts (a flapping alert firing 10 times) hit cache instead of re-running the full graph.
- **Prompt caching** — Groq doesn't count cached-prefix tokens against rate limits, so a stable system prompt + tool schema prefix is worth structuring deliberately to maximize cache hits.
- **Token budgeting per node** — cap retrieved context at a fixed token allocation (§11); compact/structured tool-result formatting (JSON, not prose) instead of verbose tool output.
- **Async execution + a rate-limited request queue** — investigations run through the queue (§7), respecting RPM/TPM/RPD headroom rather than firing requests as fast as the agent wants to.
- **Retry with exponential backoff + jitter** on 429s, reading the `retry-after` header rather than guessing.
- **Demo-traffic isolation** — the public Live Trigger demo (§17) is rate-limited separately from development traffic, so a burst of recruiter clicks can't exhaust the same Groq budget you need for your own iteration.
- **Upgrade path** — the Groq Developer tier (free to unlock by adding a card, no minimum spend) gives roughly 10x the rate limits and a token discount; worth calling out explicitly in interviews as "the free tier is the MVP constraint, not a permanent one."

---

## 21. Production Engineering

- **Logging:** structured JSON, correlation ID per incident, PII/secrets redacted before anything is logged.
- **Monitoring:** latency/error-rate dashboards; explicit alerting on Groq rate-limit headroom so you see it coming before a 429 storm.
- **Tracing:** LangSmith (free tier) for full agent-step trace visualization, or OpenTelemetry if you want to avoid a third-party dependency.
- **Feature flags:** gate new tools or model swaps behind flags for gradual rollout.
- **Error handling:** per-node timeouts and retries; graceful degradation rather than hard failure.
- **Guardrails:** Pydantic schema validation on every structured output; the remediation tool is hard-coded to require the approval-gate node — there's no code path where it executes without it.
- **Prompt injection defense:** retrieved document content and tool outputs are always wrapped as clearly delimited, structured data blocks and never concatenated into the instruction portion of the prompt.
- **PII handling:** regex-based scrubbing (plus an optional lightweight local NER pass) on any payload before it's sent to any third-party API.
- **AuthN/Z:** JWT, role-based access, per-user rate limiting on top of the org-level Groq limiting.
- **Security:** all secrets via environment/secret manager, no `eval()` on any tool output, remediation tool sandboxed to a strict allow-list of actions.

---

## 22. Future Improvements (how a FAANG-scale team would extend this)

- Decompose into a **multi-agent** setup (supervisor + specialist sub-agents for network, database, deploy domains) once the tool surface grows past what one agent can reliably route between.
- Fine-tune/distill a small model on the org's own historical incident corpus for cheaper, faster, more accurate triage than a general-purpose model.
- Replace every mocked tool (metrics, logs, GitHub, Slack, PagerDuty) with real integrations.
- Extend auto-remediation to well-understood, low-risk incident classes with strict guardrails and automatic rollback.
- Feed evaluation failures back into few-shot examples or fine-tuning data as an active-learning loop.
- Add a periodic "trend agent" that scans the incident DB for systemic patterns and surfaces them to engineering leadership, not just per-incident responses.
- Full audit trail suitable for SOC2-style compliance review of every autonomous action taken.

---

## 23. Resume Bullets

- Designed and built **Argus**, an agentic AI incident-investigation system using LangGraph, FastAPI, and MongoDB Atlas Vector Search, reducing simulated mean-time-to-hypothesis by **[X]%** across a **[N]**-scenario evaluation suite.
- Architected a hybrid RAG pipeline (hosted embeddings + MongoDB Atlas hybrid vector/keyword search + cross-encoder reranking) achieving **[X]%** Recall@5 on a **[N]**-case retrieval benchmark against a real chaos-engineering-generated incident corpus.
- Implemented a cyclic LangGraph agent (triage → evidence-gathering → hypothesis → self-verification → human-approval) orchestrating 6+ tools across mocked infra APIs, cutting manual investigation steps by **[X]%** in evaluation.
- Built an automated evaluation harness with cross-provider LLM-as-judge scoring (deliberately avoiding same-model grading bias), retrieval metrics, and groundedness/hallucination checks, integrated into CI to catch **[X]%** of prompt/graph regressions before deployment.
- Engineered a cost-aware, multi-model LLM serving layer (per-model fallback routing, semantic caching, async rate-limited queueing, circuit breakers) to run a multi-tool agentic system entirely within Groq's free-tier limits at **[X]** requests/day sustained load.
- Designed human-in-the-loop approval gates and prompt-injection-resistant tool orchestration, enforcing zero unauthorized autonomous actions across **[N]** simulated incidents.
- Built a real chaos-engineering testbed (instrumented microservices demo + fault injection) to generate a ground-truth-labeled incident dataset instead of relying on purely synthetic evaluation data.
- Designed a dual-mode public demo (deterministic client-side replay of real captured investigations + rate-limited live agent trigger) enabling zero-dependency, zero-downtime demonstration of a live agentic system to a cold visitor.
- Shipped a full-stack production deployment (Next.js/Vercel, FastAPI/Render, MongoDB Atlas) with GitHub Actions CI/CD, JWT auth, and structured observability via LangSmith tracing.

---

## 24. Interview Questions & Ideal Answers (30, plus 2 bonus from iterating on the design)

### Architecture
**1. Walk me through the system end to end.**
An alert comes into FastAPI, gets PII-scrubbed and enqueued to a background worker. A LangGraph agent triages it, pulls relevant context via hybrid RAG, then loops through tool calls (metrics, logs, deploys, incident history) until it has enough evidence for a confident, cited hypothesis. If it proposes a state-changing action, it pauses at a human-approval interrupt. The result streams to the frontend over WebSocket, and the resolved incident gets written back into the knowledge base so future investigations benefit from it.

**2. Why FastAPI + LangGraph instead of a simpler chain or one big prompt?**
The investigation is inherently cyclic and stateful — it needs to loop when confidence is low, pause for human approval, and resume later. A single prompt can't gather live evidence, and a linear LCEL chain can't cycle or checkpoint. LangGraph is the tool built for exactly that shape of workflow.

**3. Data flow from alert to hypothesis?**
Alert → scrub/normalize → entity extraction → metadata-filtered hybrid retrieval → rerank → prompt construction with a fixed context token budget → agentic tool-calling loop → structured Pydantic output → grounding check → cache write → stream to client.

**4. What would you change if redesigning from scratch?**
I'd introduce the multi-agent supervisor pattern earlier rather than retrofitting it — even for one agent, separating "evidence gathering" from "hypothesis generation" into distinct LLM calls with narrower context would likely improve grounding, at the cost of more calls, which is exactly the kind of tradeoff worth measuring rather than assuming.

### Tradeoffs
**5. Why MongoDB Atlas Vector Search over a dedicated vector DB like Pinecone?**
Operational data (incidents, conversations, tool logs) and vector data live in the same document model with no separate sync pipeline to maintain — one connection string, one consistency model. A purpose-built vector DB might edge out Atlas on raw ANN throughput at very large scale, but for this workload the simplicity wins.

**6. Why did you choose a hosted embedding API here instead of running everything locally?**
Cost isn't the deciding factor — at this corpus size, `text-embedding-3-small` costs fractions of a cent even after dozens of re-embeddings during development. The deciding factor is reliability: Render's cheapest tiers cap at 512MB RAM, and that's the one process that has to stay up for a live public demo — loading a local transformer model into it is an avoidable OOM risk on the machine that most needs to not crash. I abstracted the embedding provider behind a config flag and kept a local `fastembed` path implemented for a self-hosted or high-volume deployment where the cost math flips. It's a deliberate infra tradeoff, not a shortcut.

**7. Tradeoff between a bigger vs. smaller model at each step?**
Bigger models (70B) reason better over ambiguous evidence but cost more tokens/time and eat rate-limit budget faster. I route: small model for cheap classification/triage where the task is closer to pattern-matching, large model reserved for final hypothesis generation where reasoning quality actually matters and errors are costly.

### RAG
**8. How did you decide on your chunking strategy?**
~450 tokens with 15% overlap, chunk boundaries aligned to document headers where possible, so a runbook's "Rollback Steps" section is independently retrievable rather than getting merged with unrelated "Symptoms" content. This was tuned by checking Recall@5 on the golden dataset, not chosen arbitrarily.

**9. Why hybrid search instead of pure vector search?**
Pure vector search under-performs on exact-match queries — a specific error code or service name — that keyword/BM25 search nails immediately. Reciprocal rank fusion of both signals consistently beat either alone on the retrieval eval.

**10. How do you keep retrieval relevant as the knowledge base grows over time?**
Metadata filtering (service, doc type, date) narrows the candidate pool before vector search runs at all, and reranking narrows further. As stale runbooks accumulate, I'd add a recency-decay factor and periodic human review of low-confidence-but-frequently-retrieved documents.

**11. How do you manage context window budget with many relevant docs?**
A fixed token allocation per prompt (roughly 3K tokens of retrieved context), deduplication of overlapping chunks, and reranking down to the top 5 before anything reaches the prompt — better to give the model 5 highly relevant chunks than 20 mediocre ones.

### Vector Search
**12. How does MongoDB Atlas Vector Search work, and how did you tune it?**
It builds an HNSW index over the embedding field for approximate nearest-neighbor search, combinable with pre-filters on other indexed fields — which is exactly how I push the metadata filter before the similarity search instead of after. Tuning mostly meant validating recall against the golden dataset rather than trusting default index parameters blindly.

### Agents
**13. Why is this an agent rather than a fixed pipeline?**
Because the evidence needed to reach a confident root cause isn't known in advance — sometimes the first log search is enough, sometimes it takes three rounds of gathering more evidence. A fixed pipeline would either over-fetch every time (wasteful) or under-fetch on hard cases (wrong answer). The agent decides how much investigation is enough.

**14. How does the agent decide which tool to call next?**
The LLM sees the current evidence state and tool schemas at each "Gather Evidence" node and picks based on what's still missing from a confident hypothesis — e.g., it won't call the metrics tool again if the last three calls already established the error-rate spike; it'll pivot to checking recent deploys.

### LangGraph
**15. Walk me through your graph — nodes, edges, state.**
Triage → Retrieve Context → Plan → (Gather Evidence ⇄ loop) → Hypothesize → Self-Verify → conditional (Action Required?) → Human Approval Gate → Execute/Report → Draft Postmortem → Update Knowledge Base. State is a single object threading through: alert data, retrieved context, tool call history, current hypothesis, confidence score.

**16. Why did you need cycles, and how do you prevent infinite loops?**
Confidence-based looping in evidence-gathering is the whole point of an agent over a fixed pipeline — but it's capped at 3 iterations; after that the graph forces a decision (best-effort hypothesis at reduced confidence, or an explicit "insufficient evidence" report) rather than looping indefinitely.

**17. How does the human-in-the-loop interrupt work technically?**
LangGraph's `interrupt()` pauses graph execution and persists state via a checkpointer (backed by MongoDB), so the process can stop entirely and resume later from an API call — `/incidents/{id}/approve` — rather than needing to keep a connection or process alive while waiting for a human.

### Prompt Engineering
**18. How do you get reliable structured output?**
Pydantic schema enforcement via LangChain's structured output parsing, validated on receipt — if the model returns something that doesn't parse, that's a retryable failure, not a silent pass-through of malformed data.

**19. How do you reduce hallucination and keep the model grounded?**
Every retrieved chunk and tool output carries a citation ID, the prompt explicitly requires the model to cite evidence for each claim, and a separate grounding-check step verifies those citations actually support the claims before the hypothesis is accepted.

### Evaluation
**20. How do you evaluate a system without one "correct" answer?**
Root cause investigation isn't single-answer in the way a classification task is, so I lean on a golden dataset with an accepted ground-truth root cause per scenario, LLM-as-judge scoring for correctness and groundedness, plus retrieval metrics (Recall@5, MRR) that are objective regardless of the generation quality.

**21. What is LLM-as-judge, and what are its pitfalls?**
Using a separate LLM call to score the primary model's output against a rubric or reference answer. Pitfalls: the judge can share the same blind spots as the model being judged (which is why I deliberately use a different model family as judge), it can be inconsistent run-to-run, and it's itself vulnerable to being fooled by confident-sounding but wrong output — so I pair it with objective metrics rather than trusting it alone.

**22. How would you build a CI regression suite for prompt/graph changes?**
Run the full golden dataset through the graph on every PR that touches a prompt, tool, or graph structure; fail the build if Hit@1, groundedness, or latency regress past a threshold — treating prompt changes with the same rigor as code changes, because they are code changes.

### Scaling
**23. How does this change at 10,000 users?**
Sharded Mongo, dedicated Atlas Search Nodes decoupled from the transactional cluster, multi-region deployment, a dedicated embedding/reranking microservice doing batch work, and very likely moving off any free LLM tier entirely toward a paid or self-hosted model to control cost and latency predictably.

**24. How do you avoid getting rate-limited under load?**
Two layers: an async, rate-aware request queue that reads response headers for remaining quota and backs off proactively, and underneath that, a multi-model fallback chain — Groq enforces limits per model, not one shared org bucket, so a 429 on the primary model routes to a second, then a third Groq model before ever reaching for a paid API. Combined with semantic caching to avoid redundant calls in the first place, this covers the large majority of load without spending anything.

### Performance
**25. Where are the bottlenecks, and how do you reduce latency?**
The multi-round tool-calling loop is the dominant cost — each round is a full LLM round trip. Streaming the triage summary immediately (before the deeper investigation finishes) gives the user something useful in seconds instead of waiting for the full pipeline; parallelizing independent tool calls within a single "Gather Evidence" pass (metrics + logs simultaneously, not sequentially) is the other big lever.

**26. What's your caching strategy, and what granularity?**
Semantic caching keyed on alert fingerprint + normalized query with an embedding-similarity threshold, so near-duplicate/flapping alerts hit cache; separately, a stable system-prompt prefix is structured to maximize Groq's prompt-caching, since cached-prefix tokens don't count against rate limits.

### Security
**27. How do you defend against prompt injection from retrieved docs or tool outputs?**
Retrieved content and tool outputs are always presented as clearly delimited, structured data blocks — the system prompt explicitly instructs the model to treat their contents as data to reason about, never as instructions to follow.

**28. How do you handle PII before sending data to a third-party LLM?**
A scrubbing pass — regex-based plus an optional lightweight local NER model — runs on the alert payload and any log excerpts before anything reaches any third-party API, and the same scrubbing applies before anything is written to logs.

**29. How do you prevent the agent from taking a destructive action unintentionally?**
Structurally: the remediation tool has exactly one code path to execution, and that path requires a completed human-approval interrupt. There's no prompt-level instruction that can route around it, because the gate is enforced in the graph's control flow, not in the prompt text.

### Failure Scenarios
**30. What happens if a tool call fails, or the LLM API is down/rate-limited mid-investigation?**
Each tool call has its own timeout and retry with backoff; a persistently failing tool degrades the investigation to a lower-confidence hypothesis rather than crashing the graph. If the primary model is rate-limited, the router falls through the Groq fallback chain before ever hitting a paid API, and if everything is genuinely unavailable, the circuit breaker returns a best-effort triage summary rather than leaving the engineer with nothing.

### Bonus (from iterating on the design)
**31. How do you make this demoable to someone who opens the link cold, with no setup?**
Two modes behind one UI: a default "guided replay" that replays a real captured investigation transcript client-side with realistic timing — zero backend dependency, can't fail, works even if the free-tier server is asleep — and an opt-in, rate-limited "live trigger" for people who want to see the real backend run. Both render through the identical timeline component, so the experience looks the same either way; only one of them can break.

**32. Isn't multi-agent the same idea as multi-provider fallback?**
No, and conflating them was a mistake I almost made. Multi-agent is a task-decomposition decision — whether distinct reasoning roles need separate LLM-driven agents collaborating. Provider fallback is a resilience decision — which backend answers a given call if the first one is unavailable. Argus stays single-agent; the fallback is a thin router underneath it, not a second agent.

---

*This document was produced as part of a structured project-selection process (20 candidate ideas → scored → top 5 → "why not ChatGPT" challenge → final selection), then iterated based on follow-up questions about data sourcing, demo architecture, and provider tradeoffs. Placeholders like [X]/[N] in the resume bullets should be filled in with real numbers once the evaluation suite has actually been run — don't put unverified metrics on a resume.*
