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