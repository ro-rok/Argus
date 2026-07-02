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
