# Argus E2E Evaluation — Frozen Contract v1 (`ARGUS_E2E_BASELINE_V1`)

**Status: M7.1 — contract frozen, NOT executed. This document does not establish a
live baseline. No live benchmark run has occurred under this contract.**

Scope of this pass: inspect the repository, freeze the ground-truth manifest, the
prediction-normalization contract, the graph execution boundary, and the
contamination-isolation strategy. M7.2/M7.3 build the metric engine and run the
live benchmark against exactly what is frozen here.

---

## 1. Ground-truth state: B

The golden dataset (`data/synthetic/incidents.json`, 25 incidents) already carries
two structured fields per incident that are not free text: `service` and
`root_cause_category`. Verified programmatically: the `(service,
root_cause_category)` pair is unique across all 25 incidents. `ground_truth_root_cause`
and `symptoms` remain free text and are **not** used for label derivation — using
them would require per-incident human interpretation, which is a State-C manifest
concern, not a State-B deterministic policy.

This is State B, not A: there is no existing canonical single-field label already
in the dataset (no `root_cause_label` field) — one had to be *derived*, but the
derivation is a pure, reviewable function of two already-structured fields, not an
interpretation of prose.

## 2. Manifest

- **Path:** `backend/evaluations/manifests/argus_e2e_manifest_v1.json`
- **Version:** `v1`
- **Generator (the documented derivation policy):** `backend/evaluations/build_manifest.py`
  — re-running it against an unchanged `data/synthetic/incidents.json` reproduces
  the committed manifest byte-for-byte (enforced by
  `backend/tests/test_evaluation_contract.py`).
- **`dataset_version`:** `argus_golden_incidents_v1-<sha256[:16]>` of
  `data/synthetic/incidents.json` at generation time, with the full sha256 also
  recorded (`source_dataset_sha256`) — any change to the golden dataset changes
  this identifier, so a manifest silently going stale against a changed dataset is
  detectable.
- Never imported by `app.*`. `data/synthetic/incidents.json` itself is already not
  read by the production graph/retrieval/tools (only by offline eval scripts) —
  confirmed by inspection; the manifest adds a second, independent file that is
  even further removed from any production import path.

### 2.1 Canonical-label derivation policy (`service_slug_plus_root_cause_category_v1`)

```
expected_root_cause_label = f"{SERVICE_SLUG[service]}_{root_cause_category}"
```

`SERVICE_SLUG` is a fixed 6-entry lookup table (`checkout-service` → `checkout`,
`payment-service` → `payment`, `cart-service` → `cart`, `shipping-service` →
`shipping`, `product-catalog-service` → `catalog`, `support-assistant-service` →
`support_assistant`). `root_cause_category` is used verbatim (already lowercase
snake_case in the source data). Both source fields are recorded per manifest entry
as `label_source_fields`.

All 25 resulting labels are lowercase, snake_case, machine-safe, and verified
unique. Uniqueness here is a property of the *current* 25-incident set, not a
structural guarantee for all future incidents (a 26th incident could collide) —
`build_manifest.py` raises rather than silently overwriting if that ever happens,
per the frozen-manifest correctness requirement.

Example labels: `checkout_deploy_regression` (INC-001), `payment_dependency_outage`
(INC-002), `cart_resource_exhaustion` (INC-003),
`support_assistant_ai_hallucination` (INC-021).

## 3. Prediction normalization

- **Contract module:** `backend/evaluations/normalization.py`
- **Rules config (reviewable, versioned):** `backend/evaluations/normalization_rules_v1.json`

`HypothesisResult.root_cause` (`backend/app/agent/investigation/schemas.py`) is a
free-text string — there is no structured cause identifier or structured
deployment/error/config/dependency classification anywhere in
`IncidentState`/`IncidentRecord`. Tiers 1 and 2 of the preferred order are
therefore **not reachable today** and are documented as such, not implemented
against invented fields:

| Tier | Mechanism | Status in M7.1 |
|---|---|---|
| 1 | `structured` — existing structured cause identifier | Not available. No such field exists on `HypothesisResult`/`IncidentState`. Code path (`structured_cause_id` kwarg) is present and live in `normalize_prediction()` for forward compatibility only. |
| 2 | deterministic mapping from structured deployment/error/config/dependency/tool evidence | Not available. `evidence` entries are generic `{tool, args, result, status}` records with no categorical cause classification. |
| 3 | `deterministic_alias` — substring match against curated alias phrases | Implemented. |
| 4 | `deterministic_keyword` — service-token AND category-keyword match | Implemented, used only when tier 3 finds zero matches. |
| 5 | `unresolved` | Fires when a tier finds zero or more-than-one matching label. |

### Matching rules (frozen)

- All matching is case-insensitive **substring containment**, never fuzzy or
  semantic similarity — ambiguous wording gets no benefit of the doubt.
- Tier 3 (alias): a label matches if any of its alias phrases appears in the
  predicted text. If exactly one label matches across the full 25-label space →
  resolved (`deterministic_alias`). If more than one label matches → **fail closed
  to `unresolved`**. If zero match → fall through to tier 4.
- Tier 4 (keyword): a label matches if at least one of its `service_tokens`
  **and** at least one of its `category_keywords` both appear in the predicted
  text. Same one-match / zero-or-many → resolved / unresolved rule.
- Normalization always evaluates the predicted text against the **entire
  25-label space**, not just the one label expected for that incident_id — the
  evaluator does not know (or use) the expected label while normalizing, so
  `root_cause_correct` is a genuine equality check (`predicted_root_cause_label
  == expected_root_cause_label`), not circular.
- Provenance is always recorded (`structured` / `deterministic_alias` /
  `deterministic_keyword` / `unresolved`), plus the full `candidate_labels` list
  that triggered the resolution or the ambiguity, for auditability.
- No LLM judge. The primary investigation LLM never grades itself — normalization
  is pure Python string matching against a frozen, human-reviewed config file.

### Freeze rule

**After live predictions have been inspected, modifying the manifest, canonical
labels, aliases, keyword rules, normalization precedence, exclusions, or scoring
behavior constitutes a new evaluator version and cannot overwrite
`ARGUS_E2E_BASELINE_V1`.** M7.1 freezes this contract precisely because no live
prediction has been run against it yet.

## 4. Evaluation execution boundary

The M7 benchmark measures investigation/root-cause quality, not remediation
success. It must never execute destructive/mocked remediation, recovery
verification, postmortem drafting, or a semantic-memory write.

**Mechanism: the existing compiled graph's public `.stream()` API, consumed by an
evaluator-side loop that stops iterating before the boundary — zero production
code changes, zero graph restructuring, zero forked graph, zero bypassed nodes.**
`app.agent.investigation.graph.graph` is a `langgraph` compiled `StateGraph` whose
`.stream(state, config, stream_mode="updates")` method is a Python generator: each
`next()` call executes exactly one more node and yields its output. Because
downstream nodes only execute when the generator is advanced again, simply
`break`-ing out of the consuming loop means every node from that point onward
**never executes** — this is not a special LangGraph feature, it is ordinary
generator semantics, already true of the object as it exists today.

Two paths through the graph, both already handled correctly by this mechanism:

1. **Action-required path (reaches `human_approval`).** `human_approval_gate_node`
   calls `interrupt()`, which LangGraph itself uses to pause the whole invocation
   and persist state via the checkpointer — this already happens today, unrelated
   to evaluation. `graph.stream(...)` yields an interrupt chunk and returns
   control; nothing downstream (`execute_report`, `verify_recovery`,
   `draft_postmortem`, `update_knowledge_base`) has run. This is exactly the
   existing `InvestigationService.run_investigation()` behavior
   (`record.status = "pending_approval"`) — no new code needed for this path at
   all. **Score the persisted pre-approval state**, and never call
   `InvestigationService.approve()` / `POST /incidents/{id}/approve` during
   evaluation.
2. **No-action / baseline-capture-failed path (routes straight to
   `execute_report`).** No `interrupt()` exists on this path, so an unbounded
   `graph.invoke()` would run through `execute_report → verify_recovery →
   draft_postmortem → update_knowledge_base → END` in one call. The evaluator
   must instead consume `graph.stream(...)` and stop **immediately after** the
   `propose_action` chunk if `action_required` is `False`, or immediately after
   the `define_recovery_criteria` chunk if `recovery_criteria.baseline_capture_failed`
   is `True` — both are readable directly off the chunk already yielded, before
   calling `next()` again. This guarantees `execute_report`, `verify_recovery`,
   `draft_postmortem`, and `update_knowledge_base` never run, so no extra LLM call
   (postmortem drafting) is spent and no memory write is even attempted.

Note for Phase 8/assessability: because `resolution_status`/`trust_level` are only
ever decided by `verify_recovery_node`, which sits outside this boundary on *every*
scored path, those two fields on `IncidentEvaluationRecord` always carry the
sentinel `not_reached_within_evaluation_boundary` — never the production value
`"unresolved"`, which would misleadingly imply the graph made that determination.

**Defense-in-depth, not reliance:** even without this stream-based boundary,
today's `memory_write_policy()` happens to make a write on the no-action path a
structural no-op (`update_knowledge_base_node` only calls
`add_trusted_postmortem_chunk` when `resolution_status` is trusted, and nothing on
the no-action/baseline-failed path can reach a trusted `resolution_status` within
a single un-resumed invocation). The stream-based boundary is still the frozen
mechanism because relying on that policy invariant instead of a hard execution
boundary is exactly the pattern M6 already rejected for retrieval trust
enforcement ("retrieval does not rely solely on the writer behaving correctly") —
the same principle applies here.

**No production code changes were required to define or implement this
boundary.** It is implementable entirely as an evaluator-side loop over the
existing public `graph` object. M7.1 documents the contract; it does not run it.

## 5. Benchmark contamination isolation

**Risk:** stopping before `update_knowledge_base` prevents *new* writes during the
benchmark, but does not isolate retrieval from trusted postmortems that may
already exist in the live Atlas `knowledge_chunks` collection from real
development runs (M5/M6 smoke tests, manual investigations).

**Chosen strategy: evaluation-only read-only repository over the frozen static
corpus.** `app.repositories.knowledge.InMemoryKnowledgeRepository` already exists,
already implements the same `KnowledgeRepository` protocol as the Mongo-backed
production repository, and already reproduces the identical hybrid RRF fusion
algorithm and score semantics offline (this is the same repository the offline
test suite and CI already run against — it is not a new eval-only construct). A
**freshly constructed instance** (`InMemoryKnowledgeRepository()`) loads only the
static chunks from `data/synthetic/runbooks.json` on first access and starts with
zero trusted-postmortem documents — it has no way to see anything ever written to
the live Atlas collection, by construction, not by a filter that could be
bypassed.

Why this is safe and comparable:
- **Isolation:** a fresh instance never touches Mongo/Atlas at all, so prior
  trusted postmortems (from real dev/M5/M6 runs) are structurally unreachable —
  not filtered out, never candidates in the first place.
- **No cross-incident leakage within a run:** combined with the Phase 4 execution
  boundary (which never reaches `update_knowledge_base`), a fresh
  `InMemoryKnowledgeRepository` used for an entire benchmark run cannot accumulate
  trusted postmortems from incident N into incident N+1's candidate set either,
  since no incident ever gets far enough to write one.
- **Comparability to the accepted baseline:** per `docs/design-doc.md`'s M6 entry,
  Atlas's `$vectorSearch`/`$search` are documented as a "drop-in replacement" for
  the in-process cosine/keyword computation — "the fusion algorithm and score
  semantics are byte-for-byte the same code." The M6/M3 hardening history in
  `docs/progress-notes.md` already shows the offline (in-memory) and Atlas-backed
  paths producing identical Hit@2 (23/25, same misses) — this is the same
  equivalence the M7 benchmark's retrieval scoring relies on, not a new claim.

**Wiring mechanism (documented for M7.2, not implemented in M7.1):**
`app/agent/investigation/retrieval.py` binds the module-level singleton via `from
app.repositories.knowledge import KnowledgeDocument, knowledge_repository` at
import time, so an evaluator substitutes a frozen instance by patching the name
*inside `app.agent.investigation.retrieval`* (not just
`app.repositories.knowledge.knowledge_repository`, which is already bound by
value into `retrieval`'s namespace). This is the same monkeypatch-based
substitution pattern `backend/tests/conftest.py` already uses for
`nodes.llm_client` — not a new technique introduced for M7. No production code
change is required for M7.2 to do this; if a cleaner injection seam
(`set_knowledge_repository()`) is wanted instead of monkeypatching, that is a
one-function, additive, backward-compatible change — a candidate for M7.2, not
required to freeze this contract now.

### Static corpus identity

- **Helper:** `backend/evaluations/corpus.py` → `compute_static_corpus_identity()`
- **Source:** `data/synthetic/runbooks.json` (7 documents, unchanged by this pass)
- **Identity:** `static-runbooks-v1-<sha256[:16]>`, full sha256 and doc count also
  recorded — a future evaluator run records this identity in
  `EvaluationRunSummary.corpus_identifier` so a corpus drift is detectable, not
  silently absorbed into a changed benchmark result.

Live Atlas isolation itself (actually constructing/seeding a dedicated Atlas
namespace) is explicitly **not implemented** in M7.1, per scope — the in-memory
repository is already sufficient and requires no live infrastructure at all.

## 6. Assessability (Phase 8)

| Concept | Status | Why |
|---|---|---|
| Root-cause correctness | Assessable | manifest label vs. normalized prediction |
| Deterministic confidence + components | Assessable | `score_confidence()` output already on state |
| Evidence sufficiency, rounds, supported/contradicted/missing counts | Assessable | direct `IncidentState` fields |
| Tool success/failure counts, tools executed | Assessable | derived from `evidence` list |
| Tools *planned* (structured) | Not available | `plan_investigation_node` returns free-text prose only |
| Retrieval hit@2, retrieved chunk ids/sections | Assessable | `retrieved_chunks` already carries `doc_id`/`section`/`score` |
| Decision/escalation status | Assessable | derived from `action_required`/`escalation_reason`/`recovery_criteria` |
| `resolution_status` / `trust_level` | Not reached within boundary | only decided by `verify_recovery_node`, outside the M7 boundary on every path |
| Investigation latency | Assessable, evaluator-measured only | wall-clock around the bounded `.stream()` call; no per-node production timing exists |
| Provider/model metadata | Not available | `LLM_FAILOVER_EVENTS` is process-global with no `incident_id` correlation field |
| Token usage / cost | Not available | never captured/retained anywhere in the current code |
| Evidence-reference validity (claim → evidence provenance) | Not assessable | `supported_claims`/`contradicted_claims` are free-text strings, no stable claim↔evidence identifiers |
| Numeric provenance (`MetricObservation`) | Not assessable within boundary | the contract exists (`app/domain/metrics.py`) but only exercised by recovery verification, outside the M7 boundary |
| `wrong_tool_selection` | Not assessed | no objective expected-tool contract exists in the golden dataset |
| `correct_hypothesis_bad_action` | Not assessed | no objective expected-action contract exists in the golden dataset |

None of these were made assessable by adding fields to production schemas —
per scope, M7.1 does not modify `IncidentState`, `HypothesisResult`,
`EvidenceValidationResult`, or any repository/document schema.

### Denominator rules (for M7.2)

- `root_cause_hit_at_1`, `retrieval_hit_at_2`: denominator is `scored_incident_count`
  (incidents that completed the bounded run without an `evaluation_errors` entry),
  not `incident_count` — an incident that errored before producing a hypothesis
  contributes to `evaluation_error_count`, not to accuracy denominators.
- `confidence_band_results` / calibration metrics: only computed over incidents
  with a non-null `deterministic_confidence` and a resolved (non-`unresolved`)
  `predicted_root_cause_label` — an `unresolved` prediction has no correctness
  signal to calibrate confidence against.

### Confidence threshold source

`deterministic_confidence` is `app.domain.confidence.score_confidence()`'s output,
unchanged. M7 does not introduce a separate "pass/fail" confidence threshold of
its own — `route_after_confidence`'s existing production behavior (loop vs.
propose_action) is observed, not re-implemented or re-thresholded by the
evaluator.

## 7. Evaluator version

`ARGUS_E2E_BASELINE_V1` — not yet established as a live baseline. This version
identifier is reserved for the first actual live run under this frozen contract
(M7.2/M7.3). **M7.1 does not establish a live baseline.**

## 8. Files

- `backend/evaluations/manifest.py` — manifest schema + loader
- `backend/evaluations/manifests/argus_e2e_manifest_v1.json` — frozen manifest
- `backend/evaluations/build_manifest.py` — deterministic manifest generator (the
  documented derivation policy, re-runnable as a drift check)
- `backend/evaluations/normalization.py` — prediction normalization contract
- `backend/evaluations/normalization_rules_v1.json` — frozen alias/keyword rules
- `backend/evaluations/corpus.py` — static-corpus identity helper
- `backend/evaluations/schemas.py` — `IncidentEvaluationRecord`, `EvaluationRunSummary`
- `backend/evaluations/ARGUS_E2E_EVALUATION_V1.md` — this document
