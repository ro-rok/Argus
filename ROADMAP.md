# Roadmap — from this notebook to the deployed app

Work through these in order. Each one is scoped to be a single, focused Claude Code
session — don't ask it to "build the whole app," ask it for one milestone at a time
and review before moving on. Paste the prompt under each milestone into Claude Code
once the previous milestone is working.

Reference the full design doc (`argus-capstone-design-doc.md`) alongside all of
these — paste it into Claude Code's context at the start of each session, or keep
it in the repo (e.g. `docs/design-doc.md`) so Claude Code can read it directly.

---

### M1 — Notebook prototype (this scaffold)
Validate the core mechanics: synthetic data, embedding + retrieval, a simplified
3-node LangGraph agent. Done when `01_prototype_agent.ipynb` runs top to bottom
and the agent's hypothesis is at least plausible against the ground truth.

### M2 — Expand the graph to the full design
Still in the notebook — don't scaffold the backend yet, this is still about getting
the AI logic right where iteration is fast.

> **Prompt:** "Using the attached design doc's Agent Design section (§9) as the
> spec, expand the LangGraph graph in `notebooks/01_prototype_agent.ipynb` from
> the current 3-node version to the full graph: Triage → Retrieve Context → Plan
> Investigation → Gather Evidence (with a real tool-calling loop, capped at 3
> iterations) → Hypothesize → Self-Verify → conditional Action-Required branch →
> Human Approval Gate (using `interrupt()`) → Execute/Report → Draft Postmortem →
> Update Knowledge Base. Implement 2-3 of the tools from §10 as mocked Python
> functions returning fake-but-plausible data (metrics query, log search, GitHub
> deploys) so the loop has something real to call. Keep everything in the notebook
> for now."

### M3 — Scaffold the FastAPI backend
Move validated notebook code into a real app structure.

> **Prompt:** "Scaffold a FastAPI backend at `backend/` matching the System
> Architecture (§7) and API Design (§15) sections of the attached design doc.
> Move the LangGraph graph, state schema, and tool functions from
> `notebooks/01_prototype_agent.ipynb` into `backend/app/agent/`. Implement the
> `/alerts/ingest`, `/incidents`, `/incidents/{id}`, and `/incidents/{id}/approve`
> endpoints from §15. For now, run the graph synchronously inside the request
> (no task queue yet — that's the next milestone) so I can test it end to end
> quickly."

### M4 — Async task queue + WebSocket streaming
> **Prompt:** "Add an ARQ-based background task queue so `/alerts/ingest` enqueues
> the investigation instead of running it inline, per §7 of the design doc. Add a
> `/ws/incidents/{id}` WebSocket endpoint that streams each LangGraph node's
> output as it completes, so a client can watch the investigation happen live."

### M5 — Live distributed integration validation (COMPLETE)
**Actual sequence note:** the original plan for M5 was "Real MongoDB Atlas Vector
Search" (see the superseded prompt in source history) and for M6 was a multi-model
Groq fallback router. In practice, the Groq multi-key/model failover router was
already built and validated back in M2.2 (see `docs/progress-notes.md`), well ahead
of this slot — so by the time M4 (async ARQ execution + Mongo persistence) was
done, what actually blocked progress wasn't retrieval quality, it was proving the
M4 architecture (separate API/worker processes, Redis-backed LangGraph checkpoint,
approval resume) actually worked against real infrastructure. M5 was redefined to
that live-validation goal instead.

Validate the existing M4 production topology (FastAPI → MongoDB Atlas → Redis →
ARQ worker → LangGraph → Redis checkpoint → approval resume) against real
infrastructure, with the API and ARQ worker as genuinely separate OS processes.
Done when one INC-001 investigation completes end to end live, including the
worker being terminated before approval to prove the API process resumes from a
checkpoint it did not create. **Result: COMPLETE**, no application-code changes
required — see `docs/progress-notes.md`'s M5 entry.

### M6 — Persistent Atlas hybrid retrieval + trust-gated semantic memory + metric-safe recovery verification (COMPLETE)
Replace the still-process-local retrieval/memory (`POSTMORTEM_CHUNKS`, in-process
cosine similarity) with the real MongoDB Atlas Vector Search + Atlas Search hybrid
retrieval originally scoped for M5, absorbed here — persisted in a `knowledge_chunks`
collection, preserving the exact validated rank-sum RRF fusion algorithm and score
semantics (Atlas supplies the two ranked candidate lists; Python still does the
fusion). Trusted postmortems (gated by the existing, unchanged trust policy) become
persistent, restart-surviving retrievable memory through the same path; untrusted
resolutions are never inserted. Also fixes a real correctness defect the M5 live run
exposed: the deterministic recovery evaluator was comparing numeric observations
against thresholds without ever confirming they shared a metric semantic and unit
(a `latency`-in-`ms` reading was compared against an `error_rate`-in-`%` threshold
purely because both were numbers) — `app/domain/metrics.py` now enforces metric
semantic + unit compatibility (with a small deterministic canonical-unit conversion
table) before any recovery comparison happens, rejecting incompatible candidates
with an explicit, persisted reason instead of guessing. **Result: COMPLETE** — see
`docs/progress-notes.md`'s M6 entry for the live Atlas Hit@2 result (23/25, no
regression from the pre-M6 baseline) and the recovery-provenance regression proof.

### M7 — End-to-end evaluation and confidence calibration (COMPLETE)
**Actual sequence note:** the original plan for M7 was the Next.js frontend (see
the superseded prompt in source history, now deferred rather than deleted — it
will slot in once frontend work resumes, without forcing a renumbering of the
already-complete M8/M9/M10 chaos-testbed/demo/deploy milestones below). In
practice, once M6 landed persistent Atlas retrieval and trust-gated memory, the
highest-value next step was proving the system's actual measured quality with a
frozen benchmark and a real live run, rather than building a UI on top of
unmeasured behavior.

M7.1 froze the benchmark contract (dual-label ground truth, strict deterministic
root-cause normalization, contamination-isolated retrieval modes, calibration
denominator rules, execution boundary) without touching any accepted M1–M6
behavior. M7.2 built and thoroughly tested the offline metric engine (Hit@1,
Hit@2, Brier score, ECE, confidence bands, selective accuracy, failure taxonomy,
immutable atomic artifacts) against synthetic fixtures only — no live provider
call. M7.3 built a narrow live-benchmark runner around the real, unmodified
compiled LangGraph object and ran the full 25-incident frozen manifest against
real Groq, real OpenAI embeddings, and real MongoDB Atlas retrieval, persisting
one immutable record per incident as it completed (safely resumable) and
freezing the result as `ARGUS_E2E_BASELINE_V1`.

**Result: COMPLETE** — 25/25 manifest incidents reached a terminal record (24
scored, 1 explicit Groq provider failure, honestly preserved rather than
retried into the baseline); Root-cause Hit@1 = 6/24 (25%), Retrieval Hit@2 =
22/24 (91.7%, no regression from the accepted 23/25 pre-M7 baseline), Category
Hit@1 = 13/24 (54.2%). See `docs/progress-notes.md`'s M7.3 entry for the full
metric breakdown, calibration results, and the measured recommendation for the
next engineering target (prediction-normalization brittleness against natural
LLM paraphrasing, not retrieval or tool execution, is the dominant bottleneck).

**Corrected by the M7 post-baseline integrity-pass erratum**
(`backend/evaluations/errata/argus-e2e-baseline-v1-live-run-1/ERRATUM.md`):
(1) the one failure (INC-002) is classified `evaluation_failure` in the frozen
taxonomy, not conclusively "Groq provider failure" — the root cause (provider-
side, request-shape, or SDK-related) was never established; (2) `22/24` (the
correct contract metric, scored incidents only) and the historical `23/25`
(all 25 attempted incidents) use different denominators — the raw
attempted-stage diagnostic, directly comparable to the historical figure, is
**23/25 = 92.00%, misses INC-001 and INC-021**, unchanged from the pre-M7
baseline. See `docs/progress-notes.md`'s "M7 post-baseline integrity pass"
entry for the full correction, the human-reviewed failure analysis, and the
hardening added for future runs (execution-boundary auditing, full-content
corpus snapshotting, typed error classification, resume/concurrency
hardening) — none of it changes this frozen baseline.

**M7 final integrity closure + M7.4 (COMPLETE)** — `ARGUS_E2E_BASELINE_V1`
remains frozen and untouched. Closed the four remaining integrity gaps
(provenance clarification + future clean-tree/source-manifest enforcement,
canonical corpus snapshot across every resumed invocation rather than each
invocation's own pre/post pair, fail-closed safety-cap/unexpected-graph-end
handling, atomic whole-attempt retry commits with the actual not
reconstructed thread ID). Added M7.4: a production-owned structured causal
hypothesis (`app/agent/investigation/causal_schemas.py`) with evidence-linked
provenance via stable evidence IDs and deterministic grounding validation
(`causal_grounding.py`, no LLM judge); a deterministic, frozen/hashed
evaluation-only adapter (`evaluations/causal_adapter.py`) mapping it to the
frozen V1 label space, never reading the free-text hypothesis; a confidence
wiring repair (`app/domain/confidence.py`) that traced and fixed the exact
arithmetic cause of the historical 23/24-at-`0.55` collapse (free-text
citation-string matching that real LLM prose essentially never satisfies),
proven via a synthetic strict-ordering contract; and a new paired comparison
benchmark (`ARGUS_E2E_CAUSAL_COMPARISON_V1`,
`argus-e2e-causal-comparison-v1-live-run-1`, `run_mode="live_nonbaseline"`)
reporting V1 and structured metrics side by side in a separate immutable
`evaluations/comparisons/` bundle. See `docs/progress-notes.md`'s "M7 final
integrity closure + M7.4 structured causal comparison" entry for the full
breakdown. **Explicitly not a replacement baseline and not an unbiased
holdout — same 25 incidents, paired engineering comparison only.**

**M7.4 final correctness closure (COMPLETE)** — the frozen baseline and the
completed comparison bundle both remain untouched; no rerun, no live
provider call. Five narrowly-scoped fixes: (1) strict grounding
(`ARGUS_CAUSAL_GROUNDING_V2`) requiring an explicit `supports` reference for
every populated primary causal assertion, future runs only, never applied
retroactively; (2) corrected structured metrics — Semantic Structured Hit@1
stays 9/24 (37.5%), a new Grounded Structured Hit@1 = 8/24 (33.3%) excludes
the one grounding-invalid record (INC-020, preserved as semantically correct
but grounding-invalid, never reclassified); (3) incident-namespaced tool
evidence IDs (`incident:<incident_id>:tool:<tool_name>:obs-<n>`,
`app/agent/investigation/evidence_identity.py`) for future runs, historical
IDs documented honestly as incident-local-by-membership, not globally
unique; (4) a new, separate, hash-bound immutable integrity addendum
(`evaluations/comparison_errata/`) binding all five comparison artifacts,
the source manifest, both corpus snapshots, every boundary audit plus an
aggregate digest, and the adapter-rules hash, with explicit retrospective
chain-of-custody limitations disclosed rather than overstated; (5) a latency
disclosure showing an observed ≈3.15×/≈3.02× (P50/P95) end-to-end regression
and a rise in average evidence rounds (≈1.12 → ≈2.08), explicitly not
attributed to a single factor and deferred to M8+ for decomposition. See
`docs/progress-notes.md`'s "M7.4 final correctness closure" entry.

**M7.4 final contract consistency closure (COMPLETE)** — the frozen
baseline, the completed comparison bundle, and its integrity addendum all
remain untouched (hash-verified before/after); no rerun, no live provider
call, no adapter/V1 rule tuning. Four remaining production-contract
inconsistencies: (1) the structured-generation prompt now matches strict
`ARGUS_CAUSAL_GROUNDING_V2` — every populated primary field requires an
explicit `supports` reference, `context` alone no longer instructed as
sufficient, optional fields instructed to be omitted rather than populated
empty; (2) `evidence_identity.validate_evidence_id()` replaces the old
fail-open ownership helper with a typed, explicit-schema-mode result
(`valid_v2_tool`/`valid_v1_tool`/`valid_retrieval` vs. `empty_identifier`/
`malformed`/`unsupported_schema`/`foreign_incident`/
`invalid_observation_index`/`unknown_prefix`) — a malformed or wrong-schema
ID can never pass merely by sitting in the evidence inventory, and
`build_tool_evidence_id()` now rejects `bool`/negative/non-`int` observation
indexes and whitespace-padded IDs; (3) the alternative-hypothesis grounding
rule is frozen to match its own documentation — a populated alternative
needs at least one valid reference of *any* relationship, including a
contradiction alone (primary assertions are unaffected); (4)
`causal_schemas.NonEmptyText` enforces trimmed, non-empty values for every
causal value/evidence ID/rationale/unresolved question, and a new
`StructuredCausalContractMetadata` triple is attached to every freshly-
produced structured hypothesis and threaded through `IncidentState`/
`IncidentEvaluationRecord` so future records are self-describing. A new,
independent `ARGUS_CAUSAL_ADAPTER_V2` (`evaluations/causal_adapter_v2.py`)
enforces this tightened contract for future records — fail-closed on
missing/unsupported contract-version metadata unless the caller explicitly
supplies historical run context — without touching the frozen
`ARGUS_CAUSAL_ADAPTER_V1`. See `docs/progress-notes.md`'s "M7.4 final
contract consistency closure" entry.

**M7.4 historical-freeze + future-provenance closure (COMPLETE)** — the
frozen baseline, comparison bundle, and its integrity addendum remain
untouched (hash-verified). Fixed a real correctness bug the prior pass had
introduced: `ARGUS_CAUSAL_ADAPTER_V1`'s `_reground()` was importing the
*current*, still-evolving production grounding validator, so re-running V1
today silently produced different `grounding_valid` results than the
25-incident comparison's actually-persisted ones (15/24 scored records would
have flipped). New `evaluations/causal_adapter_v1_contract.py` freezes a
byte-for-byte-behavioral port of the grounding code that actually ran
(`git show da75072:.../causal_grounding.py`) — `causal_adapter.py` now
regrounds only through it, never through `app.agent.investigation.*`; a full
replay of all 24 scored records now reproduces every persisted
`grounding_valid`/label/provenance value exactly, INC-020 included. Also:
(2) `validate_evidence_id()` now checks `schema_version` validity *before*
parsing or accepting anything (an unsupported runtime string now rejects
even an otherwise-valid ID) and rejects noncanonical internal whitespace/
control characters inside V2/V1 ID components; (3) `causal_adapter_v2`'s
unverified `legacy_run_context` bypass was removed outright — a
metadata-less record is now unconditionally routed to the frozen V1
contract instead, never accepted here under any caller-supplied flag; (4)
`LOAD_BEARING_SOURCE_PATHS` now covers every file that controls V2
structured-evaluation behavior (`evidence_identity.py`, both new adapter
modules, `evaluations/schemas.py`/`metric_schemas.py`/`artifacts.py`/
`report.py`, the comparison-orchestration modules, `requirements.txt`), and
a new pinned `adapter_v2_rules_sha256()` content-addresses V2's
implementation policy before any live use. See `docs/progress-notes.md`'s
"M7.4 historical-freeze + future-provenance closure" entry.

### M8 — Phase B: real chaos-engineering testbed
This is the one that turns the project from "RAG over documents" into "real
observability + real faults" — see §6 of the design doc.

> **Prompt:** "Set up Google's 'Online Boutique' microservices demo via Docker
> Compose locally, instrument it with Prometheus for metrics, and write a small
> chaos script that can kill a container or inject latency into one service. Wire
> the metrics-query and log-search tools from the agent to hit this real stack
> instead of returning mocked data."

**M8.1 — frozen chaos scenario contract (COMPLETE).** Froze
`ARGUS_CHAOS_SCENARIO_V1` (`backend/chaos/`) — the Pydantic/YAML contract
describing what a real chaos experiment *is* (fault type, injection spec,
ground-truth causal dimensions, recovery spec, agent-visible-alert
projection) — and three initial scenarios, before any real infrastructure
existed. See `docs/progress-notes.md`'s M8.1 entry.

**M8.2 — real microservice testbed (COMPLETE).** Built the smallest useful
real system instead of the full Online Boutique: a purpose-built
gateway → product-catalog-service / checkout-service → payment-service
chain (service names taken verbatim from `ARGUS_CHAOS_SCENARIO_V1`'s closed
`ServiceSlug` vocabulary so M8.3 can target them directly), Docker Compose
deployment with health checks/resource limits/an isolated network,
Prometheus instrumentation, and a lightweight load generator — see
`testbed/README.md` and `docs/progress-notes.md`'s M8.2 entry. No fault
injection and no ARGUS provider integration yet (M8.3).

**M8.3 — real observability provider adapters (COMPLETE).** Wired the
existing `query_metrics`/`search_logs` tools to the real M8.2 stack without
replacing the deterministic mock: new `MetricsProvider`/`LogProvider`
protocols (`backend/app/providers/observability/`) with `Mock*`
(byte-for-byte relocation of the pre-M8.3 logic, still the default) and
`PrometheusMetricsProvider`/`StructuredLogProvider` implementations,
selected via `METRICS_PROVIDER`/`LOG_PROVIDER` (default `mock`/`mock`, zero
external calls). Tool names/arguments and the historical result-dict shape
are unchanged; providers never construct an evidence ID or know anything
about causal grounding/chaos ground truth (AST-enforced, mirroring
`test_chaos_isolation.py`). See `docs/progress-notes.md`'s M8.3 entry for
the full contract, the 38 new offline tests, and the live smoke-test
result against the running M8.2 stack. No fault injection, no chaos
controller yet (M8.4).

**M8.4 — deterministic chaos controller (COMPLETE).** Built the real,
bounded, automatically-reversible fault-injection controller
(`backend/chaos/controller/`, `backend/chaos/cli.py`) that drives the three
frozen M8.1 scenarios against the real M8.2 testbed, observed through the
real M8.3 providers. A closed-command `DockerClient` (no `run_arbitrary()`,
container-name and exec-program allowlists enforced before every call), a
hardcoded target/action safety allowlist independent of scenario-file
content, a typed 10-phase lifecycle with restoration always run from a
`finally` block, and a typed `ExecutionRecord` persisted per run
(`backend/chaos/artifacts/<execution_id>/execution.json`) whose
`agent_visible_alert` field is always built through the existing M8.1
`to_agent_visible_alert()` projection, never hand-assembled. 72 new offline
tests (fake Docker/provider doubles, fake clock, zero real sleeps) plus the
existing 1149-test suite all pass. Live-validated against the real running
M8.2 stack: all three scenarios dry-run cleanly (zero Docker calls);
chaos-001 (payment-service `SIGKILL`) reproduced its exact frozen threshold
via real Prometheus data and fully auto-restored; chaos-002/003 safely
injected and fully auto-restored with the real underlying causal signal
confirmed by direct measurement (dependency-call duration/error-rate spike
for chaos-002, a real bounded `stress-ng` process for chaos-003), but each
scenario's single literal `expected_observable_signals` threshold (8000ms
endpoint latency / 1500ms endpoint latency) was not reached by this
testbed's lightweight ~1req/s load pattern against non-blocking, no-I/O
endpoints -- reported as a real, undecided blocker rather than silently
tuned. No ARGUS invocation, no `/alerts/ingest` call, no M8.5 live-incident
artifacts. See `docs/progress-notes.md`'s M8.4 entry for the full write-up.

**M8.5 — first real live-incident acceptance run (COMPLETE).** Ran one real
ARGUS investigation (`REAL-INC-001`) end to end against the real chaos-001
fault, with the API and ARQ worker as genuinely separate OS processes, real
Prometheus metrics, real structured testbed logs, and a real Groq/OpenAI
tool-calling path -- the M8 equivalent of M5's live distributed validation.
Deliberately used chaos-001 only, per M8.4's own finding: chaos-002/003's
literal latency thresholds are still an unresolved blocker
(`backend/chaos/real_incident/guard.py` refuses them as a first-acceptance
scenario). A small, additive `on_alert_ready` hook was added to
`ChaosController.run()` (`backend/chaos/controller/runner.py`) -- the only
way to run ARGUS against a chaos fault that is still genuinely live, since
restoration always fires from the controller's own `finally` block
immediately after the fault's expected signal is reached. A new leaf
package, `backend/chaos/real_incident/`, builds the agent-visible alert
from the M8.1 safe projection only (never chaos-001/SIGKILL/injection
vocabulary -- structurally and substring-enforced), and validates the
completed incident's real evidence (`provider_source`, V2 evidence IDs,
`ARGUS_CAUSAL_GROUNDING_V2`) plus a narrow, pre-registered chaos-001-only
keyword match against its frozen ground truth (explicitly not the general
M8.6 evaluator). 56 new offline tests plus the existing 1149-test suite all
pass (1205 total, zero regressions). Live result: the investigation
completed with zero mock evidence, valid V2 evidence IDs, and valid
`ARGUS_CAUSAL_GROUNDING_V2` grounding, but the agent's structured hypothesis
only matched chaos-001's ground truth on 2 of 4 causal dimensions
(correctly named `payment-service` as the dependency and the
checkout-service error-rate consequence, but called the affected component
"checkout-service" rather than "payment-service" and described the failure
mechanism as a "timeout" rather than an immediate connection failure) -- a
real, honestly reported diagnostic-accuracy finding, not an infrastructure
failure. A second real finding: the chaos controller's own post-restore
recovery-verification polling window (150s) expired about 30 seconds before
the sustained-recovery threshold would have been met, because the new
`on_alert_ready` hook itself consumes part of that budget; an independent
post-run testbed preflight confirmed the system had in fact recovered, so
this is a polling-window edge case rather than a genuine recovery failure,
and the timeout was reported rather than silently widened. See
`docs/progress-notes.md`'s M8.5 entry for the full write-up, including the
persisted run artifact path and the exact structured hypothesis produced.

**M8.6 — general chaos real-incident evaluator (COMPLETE).** Built the
reusable evaluator/scorer/report system M8.5 deliberately deferred: a new
leaf package, `backend/evaluations/chaos/` (`schemas.py`, `rules.py`,
`loader.py`, `adapter.py`, `scorer.py`, `report.py`, `cli.py`), scores
ARGUS's structured causal hypothesis against any M8.1 `ChaosScenario`'s
frozen ground truth across ten independent dimensions plus four derived
summary booleans (`infrastructure_valid`, `evidence_pipeline_valid`,
`causal_diagnosis_valid`, `overall_real_incident_pass`), using deterministic,
evaluator-owned per-scenario keyword rules -- no LLM judge, and (AST-proven)
zero imports from `backend/app/` at all, since every field it needs is
already computed and persisted on the M8.5 `RealIncidentRunArtifact`.
Separate from the frozen M7 baseline/comparison and from M8.5's own narrow
`chaos.real_incident.chaos_match` (kept unmodified). chaos-002/chaos-003 are
represented as `blocked_not_live_validated` (mirroring `chaos.real_incident.
guard.BLOCKED_SCENARIO_IDS`'s unresolved threshold blockers), never silently
scored as a failed agent diagnosis. Evaluated against the real, on-disk M8.5
artifact (read-only, no rerun): `infrastructure_valid=true`,
`evidence_pipeline_valid=true`, `causal_diagnosis_valid=false` -- confirming
M8.5's honest finding with a general, reusable tool rather than the
one-off M8.5 comparison. 64 new offline tests; full suite 1250 passed, 1
skipped, zero regressions. See `docs/progress-notes.md`'s M8.6 entry for the
full dimension/taxonomy breakdown and report artifact paths.

**M8.7 — forensic decomposition of the REAL-INC-001 diagnostic miss
(COMPLETE).** Pure forensic investigation, no production change. New leaf
submodule `backend/evaluations/chaos/forensics/` with deterministic trace-
analysis helpers and a one-off read-only report generator, producing
`backend/evaluations/chaos/forensics/REAL-INC-001/{report.md,findings.json,
evidence_trace.json}`. Discovered the on-disk M8.5 artifact never persisted
raw tool-evidence content, so answering the forensic questions required
reading the still-live MongoDB Atlas incident document from the original
run -- flagged as out of the task's originally-scoped inputs and put to the
user explicitly rather than worked around; one read-only, user-authorized
`find_one()` followed, never a write or a rerun. Findings: (1) both
`search_logs` calls returned zero matching log lines, largely because the
LLM's own query phrasing (`"X OR Y"`) can never match the log provider's
plain-substring-only semantics; (2) the empty evidence was faithfully (not
truncated/filtered) forwarded to the hypothesis generator; (3)
`affected_component` is genuinely ambiguous in the production schema/prompt
-- proven directly by the same node's free-text hypothesis correctly naming
payment-service while only the structured field said checkout-service; (4)
"timeout" originates in a misleadingly-retrieved runbook chunk (`retrieve_
context_node`), not the logs, metrics, or config; (5) grounding passed
because `ARGUS_CAUSAL_GROUNDING_V2` checks reference structure, never
content relevance. Concluded `likely_failure_mode=schema_ambiguity`
(primary) with `failure_mechanism` separately attributed to `llm_reasoning_
error`+`missing_evidence`; explicitly not `evaluator_rule_mismatch` -- the
M8.6 evaluator rule is correct against the M8.1 ground truth and was not
loosened. 25 new offline tests; full suite 1275 passed, 1 skipped, zero
regressions. See `docs/progress-notes.md`'s M8.7 entry for the full
breakdown and the exact live-database-access provenance statement.

**M8.8 — Causal Contract V3 + real-run traceability (COMPLETE).** Fixed the
`affected_component` ambiguity M8.7 found and made future real-run
diagnostic failures fully auditable without a database lookup. A real
production change (unlike M8.6/M8.7's evaluation-only scope) but strictly
additive -- every V2/M7-era path is byte-identical (git-diff-verified).
Part A: new `StructuredCausalHypothesisV3`
(`ARGUS_STRUCTURED_CAUSAL_V3`) replaces the single ambiguous
`affected_component` with explicitly-described `symptom_component`/
`root_cause_component` fields, a new V3 prompt with worked dependency- and
self-contained-failure examples, and a new `validate_causal_grounding_v3()`
enforcing the identical `ARGUS_CAUSAL_GROUNDING_V2` rule via the same
private helpers V2 uses. `hypothesis_generator_node` now makes a second,
additive structured-output call (V3 alongside, never instead of, V2); a
backward-compatible `affected_component` alias is programmatically derived
from `root_cause_component` so any V2-era reader (including a future M8.6
evaluator run) gets the corrected value automatically. Part B: new
`chaos.real_incident.evidence_trace` module persists bounded, scrubbed
`search_logs`/`query_metrics`/retrieved-context excerpts plus prompt
hash+length (never the raw prompt) on `RealIncidentRunArtifact`, with
deterministic truncation and structure-safe secret scrubbing (MongoDB/Redis
URIs, Bearer tokens, key:value credentials). 112 new offline tests,
including an end-to-end replay of the real REAL-INC-001 hypothesis through
the unmodified M8.6 scorer proving `affected_component_correct` still
fails (not loosened) and a SHA-256 checksum proving the frozen artifact was
never mutated. Full suite: 1350 passed, 1 skipped, zero regressions.
REAL-INC-001 was not rerun. See `docs/progress-notes.md`'s M8.8 entry for
the full breakdown.

**M8.9 — REAL-INC-002 V3 causal diagnosis validation (COMPLETE).** Ran the
same accepted chaos-001 scenario again under M8.8's additive Causal
Contract V3 (new incident ID `REAL-INC-002`, a standalone sibling script,
never touching REAL-INC-001) to MEASURE whether the schema clarification
fixed the real diagnostic miss, rather than assume it. New additive V3-
aware scoring path (`evaluations/chaos/scorer_v3.py`, zero edits to the
frozen V2 `scorer.py`) scores `symptom_component`/`root_cause_component`
independently, with a `causal_contract_scored`/`scoring_fallback_reason`
selection rule and a full V2-vs-V3 comparison report -- never renamed the
new dimension to `affected_component_correct`. **Result: the ambiguity was
resolved.** `symptom_component_correct=true` (checkout-service),
`root_cause_component_correct=true` (payment-service), scored
independently and neither influencing the other; V2 scored on the SAME run
still misses `affected_component_correct` (checkout-service again),
confirming the M8.7 finding was a real, reproducible schema defect.
`failure_mechanism_correct=false` on both, but for different, more precise
reasons than REAL-INC-001's literal "timeout" mistake -- neither answer
said "timeout" this run. Artifact-only forensics (no MongoDB lookup
needed, the direct payoff of M8.8's bounded-trace investment) found:
`search_logs` again used a boolean-style `"A OR B"` query against a
literal-substring-only matcher (zero matches, zero connection-failure
evidence returned); the misleading "Timeout Handling" runbook chunk was
retrieved again but the model did NOT follow it into timeout language this
time; and a new, more precise finding -- `failure_mechanism`'s sole
`supports` reference cites a `3.01ms` "latency" reading the model's own
rationale calls "high," which is structurally valid but semantically
unsupported. Per the milestone's own trigger logic, computed from the
measured results: **recommend M8.10 -- Agent Tool Query Contract V2**. 73
new offline tests (including an end-to-end regression proving the V2
evaluator was not loosened, and a SHA-256 proof REAL-INC-001 was never
mutated); full suite 1406 passed, 1 skipped, zero regressions. Explicit
methodology note: M8.8 added a real per-node LLM-call-count increase in
`hypothesis_generator_node`; every V2/V3 comparison here is a **paired
same-state, independent-generation comparison**, not a controlled same-
generation field ablation, and M8.9 itself added no additional LLM call.
See `docs/progress-notes.md`'s M8.9 entry and `backend/evaluations/chaos/
forensics/REAL-INC-002/report.md` for the full breakdown.

**M8.10 — Agent Tool Query Contract V2 + REAL-INC-003 (COMPLETE -- Milestone
8 CLOSED).** Fixed the exact mechanism M8.9's forensics identified:
REAL-INC-002's agent called `search_logs(query="A OR B OR C")` believing
"OR" meant boolean alternation, when `StructuredLogProvider.search_logs()`
(unchanged) has always done plain case-insensitive literal substring
matching -- an agent-tool interface contract failure. New `app/agent/
investigation/tool_query_contract.py` defines a versioned, explicit
`ARGUS_TOOL_QUERY_CONTRACT_V2`: a typed `ToolQueryContractResult` and a
purely syntactic, deterministic validator (no LLM, no semantic classifier)
rejecting boolean operators/regex-pipe/parentheses/wildcards/query-DSL
syntax/empty queries, word-boundary-aware so "coordinator"/"android" never
false-trigger on a bare "or"/"and" substring. Enforcement sits in
`gather_evidence_node`, immediately before `TOOLS_BY_NAME[...].invoke()` --
an invalid call never reaches the provider, is recorded as a
`tool_query_contract_rejected`-status evidence entry through the SAME
bounded/scrubbed evidence-trace path every other tool call already uses (no
second raw-argument persistence path), and a `ToolMessage` explaining the
rejection is fed back into the existing evidence loop for the agent to
retry -- never auto-rewritten. Prompt exposure is two-fold from one shared
text constant: `search_logs`'s own `@tool` description (LangChain sends
this in the function-calling schema every call) and `plan_investigation_
node`'s `SystemMessage` (persists across every `gather_evidence` round).
Both are tool-use-instruction-only; the causal-diagnosis prompts
(`build_causal_hypothesis_prompt`/`_v3`, in `hypothesis_generator_node`)
are a completely separate prompt-construction path, byte-for-byte
unchanged. 78 new offline tests (contract module, `gather_evidence_node`
integration proving an invalid query never reaches
`TOOLS_BY_NAME["search_logs"].invoke()` while a valid one does, new Phase F
artifact-only observability helpers, the real REAL-INC-003 artifact/report)
plus a real bug fixed along the way: M8.9's own `bounded_search_logs_
keyword_hits()` forensic helper substring-searched the whole bounded result
blob (which echoes back the agent's own query text) rather than only the
actually-returned `log_lines`, producing a false positive on REAL-INC-003
(invisible on REAL-INC-002, whose one query's text never happened to
overlap the keyword list) -- fixed with two new regression tests, zero
change to either frozen evaluator. Full suite: 1484 passed, 1 skipped, zero
regressions (up from M8.9's 1406).

Live result (`REAL-INC-003`, `run-20260708T180708Z-0e354a2e`, same
chaos-001 scenario, same testbed, same provider/retrieval/grounding/
confidence behavior): **Path A -- prompt-level compliance, the cleanest
possible outcome.** The agent never attempted a single boolean/DSL-style
query this run at all -- instead issuing nine separate, valid,
single-concept `search_logs` calls (`"payment dependency failure"`,
`"circuit breaker activation"`, `"payment service unavailable"`, etc.). The
runtime rejection-and-retry path was proven correct and ready by the
offline suite alone; this run simply never needed it. All nine queries
still returned zero matches -- reading the real testbed source
(`testbed/common/observability.py::call_dependency()`) shows the actual
log token is the literal `connection_error` (itself one of this
milestone's own documented valid examples), which the agent never tried,
guessing plausible English phrases instead: a narrow **query-vocabulary
gap, not a contract-syntax gap** (every query was contract-valid; diagnosis
category "retry query still wrong", explicitly not "agent failed to
retry" -- it tried nine times). Despite that miss, **V3 fully passed for
the first time across REAL-INC-001/002/003** (`symptom_component_correct`,
`root_cause_component_correct`, `failure_mechanism_correct`,
`dependency_or_resource_correct`, `causal_consequence_correct`, and
grounding all `true`) -- the model triangulated the correct, fully-grounded
diagnosis through Prometheus metrics, deploy history, and retrieved runbook
context instead of log keyword hits. V2 (frozen, ambiguous `affected_
component` field, unrelated to this fix) still misses, unchanged and
expected.

**Milestone 8 closure decision: CLOSE.** Three of four primary success
criteria are unambiguously met (root_cause_component correct;
failure_mechanism correct, not merely improved; no invalid boolean/DSL
query ever invoked against the provider -- in fact never even attempted).
The fourth (connection-failure evidence returned) is technically false but
precisely diagnosed as a narrow vocabulary gap that did not block a
correct diagnosis this run -- chasing it further would mean touching
forbidden surfaces (provider matching) or expanding into semantic/lexical
grounding territory, deferred as optional future work (not a required
M8.11) since it blocks neither the demo nor the replay's accuracy. No file
under `backend/app/providers/observability/*`, `backend/app/agent/
investigation/{retrieval,causal_grounding,causal_schemas,routing,
graph}.py`, `backend/app/domain/confidence.py`,
`backend/evaluations/chaos/{scorer,scorer_v3,rules}.py`, any runbook
content, or any REAL-INC-001/M8.5-M8.9 artifact changed (git-diff/SHA-256-
verified). Neither the M8.6 V2 nor the M8.9 V3 evaluator was loosened.
REAL-INC-001 and REAL-INC-002 were not rerun. See `docs/progress-notes.md`'s
M8.10 entry and `backend/evaluations/chaos/forensics/REAL-INC-003/report.md`
for the full breakdown.

**Milestone 8 (Phase B: real chaos-engineering testbed) is now COMPLETE**,
end to end: a real microservice testbed (M8.2), real observability
providers (M8.3), a real deterministic chaos controller (M8.4), three real
live-incident acceptance runs against the same accepted chaos-001 scenario
(M8.5/M8.9/M8.10's REAL-INC-001/002/003) tracing a genuine diagnostic-
accuracy arc from a schema ambiguity (M8.7/M8.8) through a tool-contract
mismatch (M8.9/M8.10) to a fully-passing, fully-grounded V3 causal
diagnosis with zero contract violations. Next: M9 or M10, per current
roadmap preference.

### M9 — Demo & Showcase mode
> **Prompt:** "Implement the Demo & Showcase architecture from §17: capture 3-5
> real investigation runs from the Phase B chaos experiments as JSON transcripts,
> bundle them as static frontend assets, and build a 'Guided Replay' view that
> replays a transcript through the same Incident Detail timeline component with
> realistic per-step timing, with zero backend calls. Then add an opt-in 'Live
> Trigger' button, rate-limited per session, that runs a real investigation
> instead."

**M9.6 — Multi-Scenario Real Chaos Expansion + Model Comparison Overlays
(COMPLETE).** Expanded from one real chaos scenario to three fault classes
(chaos-001/002/003, five real incidents REAL-INC-001–005) and ran
same-evidence shadow comparisons against gpt-oss-120b and GPT-5.5. Surfaced,
independently, a second real instance of a known correctness gap: structural
citation validity does not imply semantic entailment (REAL-INC-001's
unrelated-deploy citation, REAL-INC-005's zero-match-log citation for a
"Cache Layer Failure / Thundering Herd" diagnosis). See `docs/progress-
notes.md`'s M9.6 entry for the full breakdown.

**M9.7 — Semantic Grounding V3: Claim–Evidence Entailment Validation
(COMPLETE — narrow correctness milestone, final one before M10).** Built
`ARGUS_CAUSAL_GROUNDING_V3` (`backend/app/agent/investigation/{semantic_
grounding,semantic_judge}.py`): deterministic evidence-shape guards (a
failed tool call or a query-contract-rejected call can never positively
support a claim; a zero-match log search is deliberately left unresolved,
not globally declared useless, since it can genuinely support an explicitly
negative assertion) plus a bounded, distinct-model (GPT-5.5, chosen to avoid
correlated error with the production Llama diagnosis model) semantic judge
for evidence unresolved by structure alone — strictly additive on top of
the completely unmodified `ARGUS_CAUSAL_GROUNDING_V2` structural contract.
A frozen 19-case evaluation set (`backend/evaluations/semantic_grounding/`)
measured **false_support_rate=0.000** (the primary metric this milestone
targets) at overall_accuracy=68.4%. Both REAL-INC-001's and REAL-INC-005's
original false-positive citations, replayed unmodified through V3, are
correctly detected as `unsupported` (historical falsification: PASS on
both, byte-identical source artifacts verified before/after). Production
integration is additive and **opt-in** (`Settings.semantic_grounding_v3_
enabled`, default `False`, owing to live-judge-call cost/latency) with a
fail-closed remediation-safety invariant: an unsupported/contradicted/
insufficiently-evidenced root-cause or mechanism assertion can never
positively justify an automated remediation action when the feature is
enabled. 65 new offline tests (zero live-provider calls); full suite 1748
passed, 1 pre-existing skip, zero regressions. No REAL-INC-001–005 artifact,
frozen M7 baseline, or existing evaluator/scorer was touched (hash-verified,
79 protected sources). See `docs/progress-notes.md`'s M9.7 entry for the
full breakdown, including the two real defects found and fixed during
evaluation (a missing `service` field in the judge's bounded evidence view,
and an under-specified judge prompt rule) before the frozen numbers above.

**Milestone 9 (Demo & Showcase + the backend/AI-correctness track) is now
CLOSED.** Next: M10 (frontend + deployment).

**M10.0 -- Durable Investigation Event Stream + SSE Backend Readiness
(COMPLETE).** Backend-readiness infrastructure for the M10 frontend, built
before any UI work: a versioned event contract
(`ARGUS_INVESTIGATION_EVENT_V1`, `backend/app/domain/events.py`), a durable
per-incident event log (`InvestigationEventRepository`, Mongo + in-memory,
`backend/app/repositories/investigation_events.py`) with atomic per-incident
sequence allocation (a dedicated `investigation_event_sequences` counter
collection, `find_one_and_update($inc)`) and explicitly-allowed sequence
gaps, real emission at actual LangGraph node/tool/evidence/approval/terminal
execution boundaries (a generic `instrument_node()` wrapper in `graph.py`
plus narrow tool-runtime instrumentation inside `gather_evidence_node`/
`retrieve_context_node`), and a resumable, read-only SSE projection
(`GET /incidents/{incident_id}/events`) supporting both `after_sequence` and
`Last-Event-ID` resume. Zero process-local event transport -- the durable
Mongo/in-memory log is the sole source of truth; the SSE endpoint never
appends. Live-validated against real MongoDB Atlas/Redis/Groq/OpenAI with
the API and ARQ worker as genuinely separate OS processes, including
terminating the worker mid-investigation and proving the durable event
history survives and the API process alone completes the approval-resume
path. 63 new offline tests (1811 total, up from M9.7's 1748, zero
regressions); all three protected-artifact audits (M9/M9.6/M9.7) still
PASS. No frontend, no new AI-correctness work, Semantic Grounding V3
untouched. See `docs/progress-notes.md`'s M10.0 entry for the full
breakdown.

### M10 — Deploy
> **Prompt:** "Set up deployment per §18 of the design doc: a `render.yaml`
> Blueprint defining the FastAPI web service and the ARQ background worker, a
> Vercel config for the Next.js frontend, a GitHub Actions workflow that runs
> lint + tests + the eval suite on every PR and deploys on merge to main, and a
> checklist of environment variables to set in the Render/Vercel dashboards."

**M10.1 -- Frontend Foundation + Visual System + Product Shell
(COMPLETE).** The ARGUS frontend now exists (`frontend/`, Next.js 16 App
Router + TypeScript + Tailwind v4, pnpm), built before any real incident
data flows through it: a complete dark-theme design-token system with a
centralized seven-role semantic color vocabulary
(`lib/design/semantics.ts`, cyan/violet/emerald/amber/red/gold/gray, each
meaning exactly one thing), a typography system, the application shell and
canonical navigation, Story/Engineering mode (Zustand, an explicit
`skipHydration` + mount-time-rehydration strategy so server and first
client paint are byte-identical), a global `Cmd/Ctrl+K` command palette, a
non-blocking same-origin backend health probe (no backend/CORS change
needed), reusable evidence-card/status/motion/loading-empty-error-
unavailable primitives that structurally enforce "never invent fabricated
precision," and a development-only `/foundation` component gallery
(`notFound()`-gated in production, build-verified). Two real bugs in the
generated shadcn/Base UI scaffolding were found and fixed (a missing cmdk
context provider in `CommandDialog`; a zustand SSR crash from calling
`.persist.onFinishHydration()` at module scope). 56 new frontend tests
(Vitest + React Testing Library); typecheck/lint/build all clean. No
replay engine, no `IncidentPresentationEvent`, no SSE consumption, no live
investigation submission, and zero backend files touched. See
`docs/progress-notes.md`'s M10.1 entry for the full breakdown.

**M10.2 -- Investigation Theater (COMPLETE).** Built the real Investigation
Theater on top of M10.1's foundation and M10.0's event contract: a
canonical `IncidentPresentationProjection` view-model fed by two
independent, backend-confirmed sources -- a deterministic reducer over the
real `ARGUS_INVESTIGATION_EVENT_V1` SSE stream for live investigations
(`GET/POST /alerts/ingest`, `/incidents/{id}`, `/incidents/{id}/approve`,
`/incidents/{id}/events`), and a second reducer over the already-built,
hash-verified `ARGUS_INVESTIGATION_REPLAY_V1` transcripts for the five
REAL-INC-001..005 demo incidents, bundled as static assets
(`frontend/public/showcase/`, zero backend calls, per the original M9 "Demo
& Showcase" architecture). Both reducers are pure and idempotent, share one
scrub-cursor mechanism (re-running the same reducer over a prefix of the
sorted event/timeline array), and feed the same Theater
components -- timeline, execution graph, evidence (M10.1's `EvidenceCard`
reused, not duplicated), reasoning/hypothesis, human approval, and
completion/outcome panels -- so no component branches on live-vs-replay.
Zero backend files touched: a same-origin Next.js proxy layer
(`app/api/argus/*`) extends M10.1's own health-check CORS-avoidance
pattern to the five additional backend endpoints M10.2 needed (list/get/
approve/ingest/SSE), since the backend has no CORS middleware and a direct
cross-origin `EventSource`/`fetch` would otherwise fail in any real
deployment. Human approval is a real backend mutation (`useApproveIncident`
invalidates React Query state on confirmed success only, no optimistic
local flip); showcase replay renders approval read-only with an explicit
"mutation not available" message. 75 new frontend tests (131 total, up
from M10.1's 56), including reducer determinism/idempotency proofs against
both synthetic live-event fixtures and the real bundled REAL-INC-001
transcript (which caught and fixed a real hypothesis-derivation bug: an
evaluator-verdict event sharing a `phase` with the agent's own hypothesis
was briefly conflated with it). Typecheck/lint/tests/production build all
clean; `next start` smoke-verified against all new routes with no backend
running, confirming honest "backend unavailable"/"loading" states rather
than fabricated data. See `docs/progress-notes.md`'s M10.2 entry for the
full architecture decision, the transport-model audit, and known
limitations.

---

After M10, the eval harness (§13) and the resume-bullet placeholders (§23 of the
design doc) are the last things worth doing before calling this resume-ready —
you need real numbers from real eval runs, not estimates.
