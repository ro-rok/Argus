# Progress Notes — carried over from the design/planning chat

Purpose: Claude Code has no access to the claude.ai conversation this project was
planned in. This file is the distilled record of decisions and results from that
conversation that aren't already captured in `design-doc.md` or `ROADMAP.md` —
paste this into context at the start of a Claude Code session alongside those two.

## Status: Milestone 1 (notebook prototype) — mostly done, one open thread

The 3-node prototype graph (Triage → Retrieve → Hypothesize) in
`notebooks/01_prototype_agent.ipynb` runs end to end against the synthetic
dataset in `data/synthetic/`.

### Decision: `symptoms` must be in agent state, not just `alert_text`
First run of the graph misdiagnosed INC-001 (guessed "payment-service dependency
issue" when the real cause was a checkout-service deploy bug) because
`IncidentState` originally only carried `alert_text` + `service` — the
disambiguating detail lived in `symptoms` and never reached the model. Fixed by
adding `symptoms: List[str]` to state and folding it into both the retrieval
query and the hypothesis prompt. **Lesson for the full Milestone 2 graph:**
audit every node's actual inputs against what data exists on the incident —
this exact bug (rich data in the record, thin data in the prompt) is easy to
reintroduce when the graph grows to 10 nodes.

### Retrieval baseline (pure vector, service-filtered): Hit@2 = 17/20 (85%)
Ran the full golden set (not just spot checks) through `retrieve_relevant_chunks`
(cosine similarity, chunked by `##` section header, filtered by `service` before
ranking). 3 misses:

| Incident | Expected section | What got retrieved instead |
|---|---|---|
| INC-001 | checkout-service: Deploy Rollback | Payment Dependency Timeout Handling; the shared architecture doc |
| INC-010 | product-catalog-service: Schema Migration Compatibility | Cache Layer Failure / Thundering Herd; CDN Cache Staleness |
| INC-017 | checkout-service: A/B Test Config Issues | Payment Dependency Timeout Handling; the shared architecture doc |

**Working hypotheses, not yet confirmed:**
- INC-001 and INC-017 lose to the *same two wrong chunks* both times — not
  random noise. Two suspects: (a) the shared architecture doc is short and
  keyword-dense (just a list of service names), which can make short chunks
  score anomalously high on cosine similarity regardless of true relevance; (b)
  "Payment Dependency Timeout Handling" may be a case of embedding-space
  *hubness* — a chunk that's a frequent nearest-neighbor to many unrelated
  queries by structural accident.
- INC-010 has near-verbatim keyword overlap with the correct section
  ("deserialization error", "legacy records", "missing field" appear in both)
  and still lost — a textbook case for keyword/BM25 catching what dense
  embedding underweighted.
- A hybrid (vector + keyword, reciprocal-rank-fusion) retrieval function was
  written to test this but **has not yet been confirmed to actually fix
  anything** — last test run showed identical results to the pure-vector
  baseline, which strongly suggests the hybrid function wasn't actually wired
  into the eval loop (a Jupyter cell-order issue, not a logic bug, most likely).
  **Next action: confirm the hybrid function is actually being called, re-run
  the full 20-incident Hit@2 eval, and record the real before/after number.**

### Known limitation of this eval, don't over-read it
Retrieval alone getting 85% is partly an artifact of the synthetic data — the
`symptoms` field had to be written as legible prose, which leaks more
diagnostic signal than raw telemetry would. A few incidents (INC-005, INC-012,
INC-016) are deliberately designed to need *live state* (is payment-service
actually down right now, did an index just get dropped 40 minutes ago) that no
static document could contain — those need the Milestone 2 tool-calling loop,
not better retrieval, and it's expected/correct if they stay "misses" for
retrieval-only evaluation.

## Next action
1. Confirm the hybrid retrieval fix actually changes the Hit@2 number (or
   doesn't — either result is worth recording).
2. Then proceed to Milestone 2 in `ROADMAP.md`: expand the graph to the full
   design (§9) — tool-calling evidence-gathering loop, self-verify, human-
   approval interrupt — still inside the notebook, still against this same
   synthetic dataset so the before/after comparison stays meaningful.

## Update: scope decision — hybrid (classic infra + AI-native failures)

A second design doc was proposed (`Argus_AI_Reliability_Architecture.md`) that
reframed Argus around investigating "production AI failures" rather than
classic infra incidents. That's a domain fork, not an additive change, so it
went through an explicit decision rather than being silently merged. Resolution:
**hybrid** — keep the validated 5-service/20-incident infra dataset as-is, add
a 6th service (`support-assistant-service`, an LLM-powered support chatbot)
with 5 new incidents covering AI-native failure modes (hallucination despite
correct retrieval, stale-chunk retrieval degradation, prompt-change quality
regression, unbounded-context cost/latency blowup, prompt injection → unauthorized
tool action). Golden dataset is now 25 incidents, 6 services, 7 runbook/
architecture docs — see `data/synthetic/`, cross-references re-validated.

Design doc (`docs/design-doc.md`) updated in place (now v3): Data Strategy (§6)
explains the scope decision and why AI-native failures need a different
detection/investigation approach (they don't trip traditional error-rate
alerts); Tool Design (§10) gained two tools specific to investigating AI-native
services (Prompt/Model Version History, Groundedness Replay); RAG Design (§11)
now explicitly distinguishes Argus's own investigation knowledge base from
`support-assistant-service`'s internal policy KB (two separate things, easy to
conflate); Evaluation (§13) gained Citation Precision and Tool Success Rate as
metrics, adopted from the other doc, and the golden dataset count was corrected
to 25.

**Not yet applied, but recommended and worth doing before Milestone 2:** the
other doc also proposed splitting the graph's hypothesis step into a distinct
"Evidence Synthesizer" node (consolidate raw tool output before reasoning about
root cause) and separating confidence scoring from hypothesis generation into
its own step (so confidence isn't just a single LLM's self-report, which §13
already flags as often miscalibrated). Both are good ideas independent of the
scope decision above — they haven't been folded into §9's graph or the
notebook yet because that's a real architecture change, not just a data
addition, and deserves its own pass rather than being bundled in silently here.


## Update: 25-incident / 7-doc dataset built, full retrieval eval confirmed

data/synthetic/incidents.json and runbooks.json now actually match what
the design doc and the scope-decision entry above describe (previously they
didn't — see the gap noted above). Confirmed via a real notebook run:


7 runbook/architecture docs loaded (5 service runbooks + shared arch
map + new rb-support-assistant), 25 incidents loaded, 26 chunks
embedded.
Baseline (pure-vector), full 25: 21/25 = 84%.
Hybrid, full 25: 23/25 = 92%.
Two misses remain under hybrid, and they're not the same kind of miss:

INC-001 — still open. Same two wrong chunks (Payment Dependency
Timeout Handling + shared arch doc) beat it every time this has been run.
Item 3 below (investigate why INC-017 responded to hybrid and INC-001
didn't, despite losing to the identical chunks) is still unresolved and
still worth doing.
INC-021 (ai_hallucination — "Groundedness Failures & Hallucination
Despite Correct Retrieval") — this is an expected miss, not a bug.
By construction, a hallucination-despite-correct-retrieval incident means
the retrieved content was already correct; the failure is the model
contradicting good context, which no document-similarity search can
detect from alert text alone. This needs the Groundedness Replay tool
(§10) — re-running retrieval+generation against a known KB state — not
better RAG. Same category as the already-flagged INC-005/012/016 "needs
live state" misses; add INC-021 to that list rather than treating it as
unfinished retrieval work.



The other 4 AI-native incidents (INC-022–025) all hit correctly under both
baseline and hybrid retrieval.


Milestone 1 status: done, including the full 25-incident/7-doc scope.
INC-001's root cause is an open, low-priority investigation thread, not a
blocker — it was already a known miss under the original 20-incident scope
and hybrid retrieval was never expected to be the tool that resolves an
AI-native "needs live state" case like INC-021.

## Update: Milestone 2.1 — architecture review + implementation (code written, NOT yet executed)

A pre-Milestone-3 architecture review was run against the actual Milestone 2
notebook (not just the design doc) via Explore/Plan subagents plus direct
verification of load-bearing claims (confirmed live: `llm.with_structured_output`
works against `llama-3.3-70b-versatile` via ChatGroq; confirmed by reading
source: `retrieve_relevant_chunks_hybrid` discarded its fused-rank score before
returning). The review validated the previously-deferred idea noted above
(splitting hypothesis generation from confidence scoring) as correct but
over-scoped as originally proposed — see the review's final recommendation:
2 LLM nodes (Hypothesis Generator, Evidence Validator) + 3 free deterministic
nodes (Confidence Scorer, Verify Recovery, and the Decision Policy routing
function), not 4-5 new LLM-calling nodes.

**Also surfaced during the review, reconfirmed live**: the M2 `action_required_node`'s
"even at moderate confidence... propose it" language made it flip-flop
non-deterministically on INC-002 (payment-service, vendor-side PayFlow
outage) across two identical reruns — one run correctly declined an action,
a later run of the *same code* proposed rolling back an unrelated SDK-bump
deploy. This became the concrete motivating case for M2.1's `propose_action_node`,
which requires an evidenced causal link, not just temporal proximity.

**Operational finding, unrelated to the architecture itself**: the notebook
file was silently overwritten by the editor's stale in-memory buffer at least
twice during M2/M2.1 work — once losing ~20 cells entirely, once reverting a
prompt fix and flipping a demo's recorded output. Anyone continuing this
notebook should close/reload its editor tab before further tool-driven edits.

**Implementation status: code complete, execution deferred by explicit user
choice this session.** A new "Milestone 2.1" section was added to
`notebooks/01_prototype_agent.ipynb` (14-node graph: `triage` → `retrieve_context`
→ `plan_investigation` → `gather_evidence` [hypothesis-driven loop, in-node
round cap, tool-call dedup, try/except per tool] → `hypothesis_generator` →
`evidence_validator` → `confidence_scorer` [deterministic, zero LLM calls] →
Decision Policy → `propose_action` → `define_recovery_criteria` →
`human_approval` → `execute_report` → `verify_recovery` [deterministic] →
`draft_postmortem` → `update_knowledge_base` [trust-gated]). Milestone 2's
original 11-node graph (`full_graph`) and Milestone 1's cells are untouched,
preserved as historical record. Pydantic schemas (`TriageResult`,
`HypothesisResult` — no confidence field, `EvidenceValidationResult`,
`ActionDecision`, `RecoveryCriteria`) replace `invoke_json` on the M2.1 path,
with a bounded-retry (`invoke_structured`, max 2 attempts) and explicit
degrade-to-safe-default behavior. A minimal `SIMULATED_INFRA_STATE` dict lets
a mocked rollback actually change what `query_metrics` reports afterward, so
`verify_recovery_node` has something real to check. An `INCIDENT_HISTORY` list
now receives postmortems for any non-trusted `resolution_status`, instead of
every investigation writing unconditionally into the live, retrievable
`CHUNKS`.

Static verification performed without running the notebook: re-read the file
from disk after every edit (given the clobbering history above); confirmed
the compiled graph's node/edge structure via `add_node`/`add_edge`/
`add_conditional_edges` calls matches the approved 14-node design exactly,
with no decorative `decision_policy_node`; hand-counted LLM calls per node
from source and confirmed the arithmetic matches the architecture review's
predictions for all four traced cases (7 / 11 / 12 / 14 calls for the
easy / 2-round-action / 3-round-insufficient-evidence / 3-round-action
cases, vs. the M2 graph's real 7/13/13/13).

**Known gaps / judgment calls made without an explicit spec answer:**
- `resolution_status` values `human_confirmed` and `human_corrected` are
  defined in the state's `Literal` type but are not reachable by any node in
  this notebook pass — there is no interactive UI step in a notebook for a
  human to confirm-without-remediation or correct an RCA. Intentional, not an
  oversight (matches the review's own framing: "not modeled by the graph
  itself in M2.1").
- The "sufficient evidence, no remediation needed" terminal path (e.g. an
  INC-002-style conclusion) maps to `resolution_status = "verified_resolution"`
  in `verify_recovery_node` — treating the Evidence Validator's own skeptical
  sufficiency/groundedness check as the closest available proxy for
  independent confirmation, since no approval interrupt fires on this path to
  get real human sign-off. This wasn't explicitly specified and is worth
  revisiting once a real approval UI exists at M3.
- `RecoveryCriteria.comparison = "within_pct"` semantics were underspecified
  (no baseline field to compute a percentage against); implemented as a ±20%
  band around `threshold` as a placeholder — untested, since the LLM is
  steered toward `"lte"`/`"gte"` for the incident types actually exercised.
- `hypothesis_degraded`, `evidence_progress_possible`, and
  `confidence_components` were added to `IncidentState` beyond the originally
  specified field list, as necessary plumbing for safe-degradation handling,
  the no-progress heuristic, and confidence observability — called out
  explicitly in the notebook's own markdown rather than added silently.

**Next action:** run the notebook top-to-bottom (`jupyter nbconvert --execute
--inplace` or interactively) to actually populate outputs and confirm the
five M2.1 test cells pass live (retrieval regression vs. the frozen snapshot,
tool-call dedup, tool-failure handling, the INC-021 insufficient-evidence
escalation, confidence bounds) before treating M2.1 as verified-complete.
Milestone 3 (FastAPI scaffolding) has **not** been started.