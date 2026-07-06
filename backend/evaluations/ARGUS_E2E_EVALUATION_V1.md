# Argus E2E Evaluation — Frozen Contract v1 (`ARGUS_E2E_BASELINE_V1`)

**Status: M7.1 (+ correction pass, + alias-tightening correction, + mandatory
concept-group correction) — contract frozen, NOT executed. This document does
not establish a live baseline. No live benchmark run has occurred under this
contract.**

Scope of these passes: inspect the repository, freeze the ground-truth manifest,
the prediction-normalization contracts, the graph execution boundary, and the
contamination-isolation strategy. M7.2/M7.3 build the metric engine and run the
live benchmark against exactly what is frozen here.

This revision corrects five defects found in review of the original M7.1 pass
(see "Correction history" at the end of this document). All five corrections are
folded into the sections below rather than kept as a separate patch log, except
for the summary at the end.

---

## 1. Ground truth: two independent labels, not one

The original M7.1 pass used a single label,
`{service_slug}_{root_cause_category}`, as the primary root-cause metric. That
label is unique across the current 25 incidents, but it only identifies *service +
broad failure category* — it does not distinguish, e.g., the specific INC-001
promo-code/null-pointer defect from some other hypothetical checkout deploy
regression. Using it as "root-cause correctness" would let a merely
category-plausible guess score as correct. **This is corrected: ground truth is
now two independent labels per incident, scored as two independent metrics.**

| Label | Role | State | Source |
|---|---|---|---|
| `expected_root_cause_label` | **PRIMARY** — Root-cause Hit@1 | C | Reviewed human mapping, `root_cause_label_map_v1.json` |
| `expected_category_label` | **SECONDARY** — Category Hit@1 (never called root-cause correctness) | B | Deterministic function of `service` + `root_cause_category` |

### 1.1 Category label (secondary, State B — unchanged mechanism from the original pass)

```
expected_category_label = f"{SERVICE_SLUG[service]}_{root_cause_category}"
```

Same fixed 6-entry service→slug table as before. Verified unique across the 25
incidents as a `(service, root_cause_category)` pair — but uniqueness here is
coincidental to the current 25-incident set, not a structural guarantee, which is
exactly why this can no longer be the primary metric.

### 1.2 Exact root-cause label (primary, State C — new)

- **Path:** `backend/evaluations/root_cause_label_map_v1.json`
- Hand-authored: a human read each incident's `ground_truth_root_cause` and wrote
  one canonical, incident-specific label, plus `source_field`, `source_text` (the
  exact quoted sentence(s) the label is drawn from), and `derivation_note`
  (why the category label alone would not have distinguished this incident).
- **Not** generated algorithmically from free text at runtime — `build_manifest.py`
  only *loads and validates* this file (exactly one entry per golden `incident_id`,
  every label lowercase snake_case, all 25 unique); it never derives a label from
  prose itself.
- Examples: `checkout_promo_code_null_pointer_deploy` (INC-001),
  `payment_payflow_partial_gateway_outage` (INC-002),
  `cart_redis_connection_pool_exhaustion` (INC-003),
  `support_assistant_hallucinated_return_window_despite_correct_retrieval` (INC-021).
- All 25 exact labels are verified distinct from their corresponding category
  label (`test_root_cause_labels_are_not_merely_category_labels`) — if they were
  identical, this correction would not have accomplished anything.

## 2. Manifest

- **Path:** `backend/evaluations/manifests/argus_e2e_manifest_v1.json` (`v1`,
  regenerated for this correction pass — now carries both labels per incident).
- **Generator:** `backend/evaluations/build_manifest.py`. Re-running it against an
  unchanged `data/synthetic/incidents.json` **and** an unchanged
  `root_cause_label_map_v1.json` reproduces the committed manifest byte-for-byte
  (enforced by `backend/tests/test_evaluation_contract.py`).
- `dataset_version`: `argus_golden_incidents_v1-<sha256[:16]>` of
  `data/synthetic/incidents.json`; `root_cause_label_map_sha256` records the map
  file's own hash separately, so a silent edit to either source is independently
  detectable.
- `ground_truth_state` is now a pair: `{"root_cause": "C", "category": "B"}`.
- Never imported by `app.*` (verified by an AST-based import check, not a
  substring search — a comment merely mentioning `backend/evaluations/...` for
  documentation purposes, as in `app/repositories/knowledge.py`'s Fix 3 docstring,
  is not itself a violation; an actual `import evaluations` statement would be).

## 3. Prediction normalization — two separate contracts

The original single normalizer mixed category-broad alias/keyword matching into
what was being used as root-cause scoring. **Corrected: two separate, differently
strict normalizers, each with its own frozen rule file.**

| | `normalize_root_cause_prediction()` | `normalize_category_prediction()` |
|---|---|---|
| Module | `backend/evaluations/normalization.py` | (same module) |
| Rules file | `root_cause_normalization_rules_v1.json` (ruleset `v3`) | `category_normalization_rules_v1.json` (unchanged) |
| Tier 3 (only tier below `structured`) | `deterministic_keyword`: **every** `required_groups` entry satisfied (AND across groups), each satisfied by any one of its OR'd phrases — no alias-first short-circuit exists | `deterministic_alias`: any curated alias phrase present |
| Tier 4 | *(none — retired; see "Mandatory concept groups" below)* | `deterministic_keyword`: at least one `service_tokens` entry **and** at least one `category_keywords` entry (OR within each set, AND across sets) |
| Strictness | Deliberately strict — a single broad word, a bare alias, or one half of a compound cause can never by itself resolve an exact label, because every required concept group must be satisfied simultaneously | Deliberately coarser — this is a secondary signal only |

Tiers 1 (`structured`) and 2 (deterministic mapping from structured evidence)
remain not reachable today for both normalizers, for the same reason as the
original pass: no structured cause identifier or categorical evidence
classification exists anywhere in `HypothesisResult`/`IncidentState`. The
`structured_cause_id` code path is kept live in both functions for forward
compatibility only.

### Matching rules (frozen, both normalizers)

- Case-insensitive **substring containment** only, never fuzzy/semantic.
- Normalization always evaluates the predicted text against the **entire
  25-label space** for that normalizer, not just the label expected for the
  incident under test — `root_cause_correct`/`category_correct` are genuine
  equality checks, not circular.
- Multiple labels matching at any tier → **fail closed to `unresolved`**
  (ambiguous wording never receives the benefit of the doubt). An ambiguous match
  (>1 candidate) and a true zero-match both resolve to the same `unresolved`
  provenance sentinel — deliberately: both mean "no unique label could be
  established," and Fix 2 (below) treats them identically for calibration.
- Provenance is always recorded (`structured` / `deterministic_alias` /
  `deterministic_keyword` / `unresolved`) plus the full `candidate_labels` list.
- No LLM judge, ever. Pure Python string matching against frozen, human-reviewed
  config files.

### Exact alias sufficiency (correction pass, ruleset v2 — superseded below)

**Defect found in review after the correction pass above:** several exact aliases
in `root_cause_normalization_rules_v1.json` were themselves still too broad to
justify the exact label they resolved to — they identified only a broad failure
category, one symptom, an upstream/dependency condition, one half of a compound
cause, or a bare feature name (e.g. `"schema migration"` resolving to INC-010's
specific missing-`variant_group_id`-backfill defect; `"payment-service is down"`
alone resolving to INC-012's compound payment-outage-plus-circuit-breaker-failure
defect; `"smart search"` alone resolving to INC-020's in-process-fuzzy-matching
defect).

This pass tightened the *content* of each label's aliases/`all_of` set but kept
the underlying architecture — alias match evaluated before the `all_of` keyword
check — unchanged. That architecture was itself the residual defect fixed by the
next pass below.

### Mandatory concept groups: the alias-first architecture itself was the defect (final correction pass)

**Defect found in review after the alias-tightening pass above:** even with every
alias content-audited, the *architecture* still let any single retained alias
resolve a label immediately, without ever being required to also satisfy the
label's `all_of` set. A single well-chosen alias could therefore still bypass a
mandatory distinguishing concept — e.g. `"fraud_check_v2"` alone resolved the
full 100%-rollout canary misconfiguration, `"redis client-side pool"` alone
resolved the connection-pool exhaustion, `"omits empathetic acknowledgment"`
alone resolved the prompt-change empathy regression — because each was still a
registered alias, and aliases were checked, and short-circuited, before `all_of`
ever ran.

**Invariant now enforced:** every successful resolution path must satisfy **all**
mandatory concept groups for that label. Aliases may help satisfy those groups by
being folded in as phrase options, but can never bypass them.

**Rule model replacement (`root_cause_normalization_rules_v1.json`, ruleset
`v3`):** the `aliases` + `all_of` pair is retired as an active matching
mechanism. Each of the 25 exact labels now defines only `required_groups`: a list
of mandatory concept groups, combined with **AND**; each group is a list of
interchangeable phrases, combined with **OR**. A label matches only when at least
one phrase from *every* group is present (case-insensitive substring
containment, still never fuzzy/semantic):

```python
label_matches = all(
    any(phrase.lower() in text for phrase in group)
    for group in required_groups
)
```

`aliases` remains in the rules file per label, purely as human-review
documentation of the incident-specific phrasings the required groups were
derived from — it has zero effect on `normalize_root_cause_prediction()`'s
matching logic.

**Normalizer change:** `normalize_root_cause_prediction()`'s alias-first
short-circuit tier is removed entirely. The function now has exactly three
tiers: (1) `structured_cause_id` if supplied, (2) `required_groups` matching
against the full 25-label space, (3) `unresolved`. Multiple matching labels and
zero matching labels both still fail closed to `unresolved`, exactly as before.
The success provenance value remains the existing frozen `deterministic_keyword`
sentinel — no new provenance value or schema field was needed for this pass.

**Ruleset validator (`normalization.validate_root_cause_rules()`):** deterministic,
structural checks only (no NLP) — fails when a label has no `required_groups`, a
group is empty, a phrase is empty, a label has only one overly broad one-word
group, rule labels don't exactly match the manifest's 25 exact labels, or a
duplicate phrase/group within a label creates accidental ambiguity. Verified
passing against the frozen ruleset by
`test_ruleset_validator_passes_on_the_frozen_ruleset`.

**Audit result:** all 25 exact labels were converted from `aliases`/`all_of` to
`required_groups`, re-deriving each label's mandatory concepts from
`root_cause_label_map_v1.json`'s `source_text` (2–4 groups per label, depending on
how many independently-necessary concepts distinguish that incident from its
category, symptoms, neighboring incidents, and — for INC-012/INC-018/INC-025 —
the other half of its own compound cause).
`backend/evaluations/ROOT_CAUSE_LABEL_REVIEW.md` (v3) records, per incident: the
required concept groups, one accepted complete example, one rejected partial
example, and which specific required group the rejected example is missing.

The normalizer's other architectural properties are unchanged: case-insensitive
substring matching, no fuzzy/semantic matching, full 25-label search space,
multiple/zero matches → `unresolved`, no LLM judge, category normalization
untouched.

### Adversarial verification (see `test_evaluation_contract.py`,
`test_evaluation_exact_normalization_strictness.py`)

- `"checkout deployment regression"` / `"a bad checkout deployment"` /
  `"checkout database deployment bug"` do **not** resolve to INC-001's exact label
  — none contain the required `promo`+`null pointer` combination or a curated
  alias, so they fail closed to `unresolved`.
- `"shipping provider outage"` does not resolve to *any* of the four shipping exact
  labels (config-drift, dependency-outage, resource-exhaustion, deploy-regression)
  — it fails closed rather than guessing among plausible candidates.
- `"resource exhaustion under heavy load"` (generic wording matching the shared
  `resource_exhaustion` category across 5 different services/incidents) does not
  resolve to any of their 5 exact labels.
- The same generic phrase (`"checkout-service deploy regression"`) is proven to
  resolve at the **category** tier (`checkout_deploy_regression`) while
  simultaneously failing to resolve at the **root-cause** tier — this is the
  intended difference in strictness, not an inconsistency.
- One real rule collision was found and fixed during this work: `"hallucinat"` was
  originally a standalone alias for INC-21's exact label, which meant the single
  generic sentence *"The model experienced a hallucination"* would have matched —
  removed from the alias list; `hallucinat` now only fires as half of the `all_of`
  pair (`["hallucinat", "retrieved context"]`), which requires the more specific
  companion phrase.
- Mandatory concept-group pass: the ten regression phrases named in the
  correction brief (`"fraud_check_v2"`, `"checkout-flow-legacy"`, `"redis
  client-side pool"`, `"health checks share the same thread pool"`, `"omits
  empathetic acknowledgment"`, `"payment-service is crash-looping"`,
  `"product-catalog-service is down"`, `"prompt injection occurred"`, `"the
  refund tool executed without approval"`, `"schema migration added
  variant_group_id"`) are each proven to fail closed against their previously
  vulnerable exact label — every one of them satisfies at least one required
  group but not all of them.
- The eight complete descriptions named in the correction brief (e.g. `"the
  cart service exhausted its Redis client connection pool"`,
  `"fraud_check_v2 canary was accidentally rolled out to 100 percent of
  traffic"`, `"payment-service was crash-looping and checkout's circuit
  breaker failed to engage"`) are each proven to resolve to their correct exact
  label, since each satisfies every required group at once.
- For all 25 labels, a per-required-group mutation test proves that omitting
  any single required group's concept from an otherwise-complete phrase makes
  that label stop matching (`test_removing_any_one_required_group_breaks_the_match`,
  74 parametrized cases — one per required group across all 25 labels).

### Freeze rule (unchanged)

**After live predictions have been inspected, modifying either manifest, either
label set, either alias/keyword ruleset, normalization precedence, exclusions, or
scoring behavior constitutes a new evaluator version and cannot overwrite
`ARGUS_E2E_BASELINE_V1`.**

## 4. Calibration denominator rules (Fix 2)

**Original defect:** the first M7.1 pass excluded `unresolved` normalized
predictions from calibration entirely, which silently removed failed predictions
from the denominator and would bias Brier score/ECE optimistic.

**Corrected rule**, implemented as a frozen record-selection/target contract in
`backend/evaluations/calibration.py` (`calibration_target()` — does **not**
compute Brier score or ECE itself; that remains M7.2 metric-engine work):

For every incident with a produced hypothesis, a valid `deterministic_confidence`
in `[0, 1]`, and no fatal evaluation error:

```
p = deterministic_confidence
y = 1  if root_cause_correct
y = 0  if root_cause_correct is False
y = 0  if root_cause_normalization_provenance == "unresolved"   (includes the ambiguous case)
```

**Exclusion is narrow** — an incident is excluded from calibration *only* when:

- a graph/provider/evaluator failure prevented a hypothesis from being produced at
  all (`evaluation_errors` non-empty), or
- `deterministic_confidence` is missing or outside `[0, 1]` (the production
  confidence contract was violated or never produced).

An `unresolved` (or ambiguous) root-cause normalization is **not** one of these
exclusion cases — it is a failed prediction, scored as `y=0`, same as a
resolved-but-wrong prediction.

### Denominator rules by metric (corrected)

- `root_cause_hit_at_1`, `category_hit_at_1`, `retrieval_hit_at_2`: denominator is
  `scored_incident_count` (incidents that completed the bounded run without an
  `evaluation_errors` entry) — an incident that errored before producing a
  hypothesis contributes to `evaluation_error_count`, not to accuracy
  denominators. `unresolved` normalized predictions **do** count in this
  denominator and count as misses (not correct).
- `brier_score` / `expected_calibration_error` / `confidence_band_results` /
  `selective_accuracy_results`: denominator is every record for which
  `calibration_target()` returns non-`None` — i.e. every scored incident with a
  valid confidence, whether its root-cause prediction resolved correctly,
  resolved incorrectly, or failed to resolve at all. **Not** restricted to
  resolved predictions, correcting the original defect.

## 5. Evaluation execution boundary (unchanged from the original M7.1 pass)

The M7 benchmark measures investigation/root-cause quality, not remediation
success, and must never execute destructive/mocked remediation, recovery
verification, postmortem drafting, or a semantic-memory write.

**Mechanism: the existing compiled graph's public `.stream()` API, consumed by an
evaluator-side loop that stops iterating before the boundary — zero production
code changes to the graph, zero graph restructuring, zero forked graph, zero
bypassed nodes.** `app.agent.investigation.graph.graph.stream(state, config,
stream_mode="updates")` is a Python generator: each `next()` call executes exactly
one more node and yields its output. Simply `break`-ing out of the consuming loop
means every node from that point onward never executes — ordinary generator
semantics, already true of the object as it exists today.

1. **Action-required path (reaches `human_approval`).** Already pauses today via
   `interrupt()` in `human_approval_gate_node`; `graph.stream(...)` yields an
   interrupt chunk and returns control before `execute_report` /
   `verify_recovery` / `draft_postmortem` / `update_knowledge_base` run. **Score
   the persisted pre-approval state**; never call `InvestigationService.approve()`
   / `POST /incidents/{id}/approve` during evaluation.
2. **No-action / baseline-capture-failed path.** No `interrupt()` exists on this
   path. The evaluator must stop consuming the stream immediately after the
   `propose_action` chunk if `action_required` is `False`, or immediately after
   `define_recovery_criteria` if `recovery_criteria.baseline_capture_failed` is
   `True` — both readable directly off the chunk already yielded, before calling
   `next()` again.

`resolution_status`/`trust_level` on `IncidentEvaluationRecord` are only ever
decided by `verify_recovery_node`, which sits outside this boundary on every
scored path — both fields carry the sentinel `not_reached_within_evaluation_boundary`,
never the production value `"unresolved"`.

**Defense-in-depth, not reliance:** even without this stream-based boundary,
`memory_write_policy()` makes a write on the no-action path a structural no-op
today. The stream-based boundary is still the frozen mechanism, for the same
reason M6 rejected relying on the writer alone for retrieval trust enforcement.

**No production code changes were required to define or implement this
boundary.** Documented, not implemented as a runnable script, in both M7.1 passes.

## 6. Benchmark contamination isolation (Fix 3: two retrieval modes)

**Original defect:** the first M7.1 pass selected `InMemoryKnowledgeRepository`
unconditionally for the benchmark. That is correct for CI-safe offline regression,
but the eventual M7.3 headline/live baseline must exercise the accepted
*production* Atlas retrieval boundary (real `$vectorSearch`/`$search`, the
validated Python RRF fusion) — not the in-memory approximation — while still
excluding `trusted_postmortem` documents already present in the live corpus from
real dev/M5/M6 runs.

**Corrected: two explicit, dependency-injected retrieval modes.**

### 6.1 Offline regression mode (M7.2, CI-safe)

`backend/evaluations/live_retrieval.py::build_offline_regression_repository()` — a
fresh `InMemoryKnowledgeRepository(retrievable_source_types=("runbook",
"architecture"))`. Loads only the static chunks from `data/synthetic/runbooks.json`,
starts with zero trusted-postmortem documents, makes zero external calls. Used by
the default test suite.

### 6.2 Live baseline mode (M7.3, not run in this pass)

`backend/evaluations/live_retrieval.py::build_live_static_knowledge_repository(database)`
— a `MongoKnowledgeRepository(database, retrievable_source_types=("runbook",
"architecture"))` against the real, already-seeded `knowledge_chunks` collection,
using the real `knowledge_vector_index_v2` / `knowledge_text_index` Atlas indexes
and the real RRF fusion in `retrieval.py` — but with `trusted_postmortem` excluded
from candidacy by construction, regardless of what already exists in the live
collection. Recorded index names and source-type restriction via
`record_retrieval_mode_metadata()`.

**Implementation choice (Option A from the correction brief):** rather than a
dedicated Atlas collection/namespace (Option B), both `MongoKnowledgeRepository`
and `InMemoryKnowledgeRepository` (`backend/app/repositories/knowledge.py`) gained
an additive, optional `retrievable_source_types` constructor parameter, defaulting
to the unchanged production 3-tuple `("runbook", "architecture",
"trusted_postmortem")`. `_eligibility_query()`, `vector_rank()`, and
`lexical_rank()` (which delegates to `_eligibility_query()`) now read
`self.retrievable_source_types` instead of the module-level constant.
`build_knowledge_repository()` — the factory that constructs the production
module-level singleton — passes no argument, so **every existing production call
site is behaviorally unchanged**; this is confirmed by
`test_evaluation_retrieval_isolation.py`, which constructs a default-argument
instance after eval-mode instances have been built elsewhere in the same process
and confirms the production 3-tuple is still what it gets.

**Why this is safe:**

- Trust filtering itself is not weakened — `trusted == True` is still required in
  both modes; only the *set of allowed source types* is configurable, and the
  production default set is a strict superset of the eval-only set.
- No production trusted memory is deleted, modified, or bypassed — a
  `trusted_postmortem` document remains fully retrievable through the default
  (production) repository configuration; it is only excluded when a caller
  explicitly opts into the eval-only restricted set.
- No benchmark postmortem can enter the evaluation corpus regardless: the
  execution boundary (§5) never reaches `update_knowledge_base`, and even if it
  somehow did, live mode's restricted source-type set would still exclude it from
  candidacy.
- Incident N cannot affect incident N+1 within a run, for the same two reasons.
- Comparability to the accepted `23/25` baseline is preserved — the M6 history
  already documents Atlas's `$vectorSearch`/`$search` as a "drop-in replacement"
  for the in-process computation with byte-for-byte identical fusion/score
  semantics; restricting source types to exclude postmortems does not change this,
  since every currently-seeded static chunk already has `source_type` in
  `{runbook, architecture}`.

**Not implemented in this pass:** actually running a query against a live Atlas
cluster with the new restricted filter. `test_mongo_static_mode_eligibility_query_excludes_trusted_postmortem`
and `test_mongo_repository_constructor_defaults_to_production_source_types`
construct `MongoKnowledgeRepository` against a fake dict-like `database` object
(no network I/O — `__init__` only does `database["knowledge_chunks"]`) to prove
the query shape offline. A genuine one-query Atlas smoke test, if wanted before
M7.3, belongs in a separate manual script (like the existing
`backend/scripts/m6_atlas_retrieval_eval.py`), not the default suite. **No such
script was added or run in this pass.**

### Static corpus identity (Fix 5: chunk-level, not source-file-level)

**Original defect:** corpus identity hashed only `data/synthetic/runbooks.json`.
A chunking-code change (chunk boundaries, stable chunk IDs, section titles, service
metadata, source-type assignment) could alter the actual retrievable corpus
without changing that file at all — invisible to a source-file hash.

**Corrected:** `backend/evaluations/corpus.py::compute_static_corpus_identity()`
builds the real per-chunk records through the actual accepted chunking pipeline
(`app.agent.investigation.retrieval.chunk_by_section` +
`.stable_chunk_id` — pure, side-effect-free functions, no embedding/network calls;
`evaluations` reading these two pure utilities from `app.*` is a deliberate,
one-directional exception to isolation: production must never import
`evaluations`, but `evaluations` describing production output faithfully requires
reading production's own pure helpers). Each chunk record's `doc_id`,
`source_doc_id`, `service`, `section`, `source_type`, `trusted`, and `text` are
sorted deterministically (by `doc_id`) and hashed via `sha256(json.dumps(...,
sort_keys=True))`. **Embeddings are deliberately excluded from the hash** — they
are provider/model-specific serialization detail, not part of the textual
retrieval corpus's identity; `embedding_model_identifier` and
`expected_vector_dimensions` are recorded as separate metadata instead.

Verified against the real dataset: **7 source documents, 26 static chunks**
(matching the accepted M6 baseline exactly), `chunking_policy_id =
"section_header_split_v1"`, `embedding_model_identifier = "text-embedding-3-small"`,
`expected_vector_dimensions = 1536`. `corpus_id = "static-chunks-v1-<hash[:16]>"`.

Drift detection is proven with a synthetic fixture (not by mutating the real
dataset): reordering source documents does not change identity; changing one
chunk's text, section, stable ID, source_type, or trust flag each independently
changes identity; changing chunk count changes identity; embeddings do not affect
identity (`test_evaluation_corpus.py`).

## 7. High-confidence threshold (Fix 4)

Inspected `app.domain.confidence.score_confidence()` and
`app.agent.investigation.routing.route_after_confidence()` /
`nodes.propose_action_node()` before choosing a value — **no explicit production
threshold exists to adopt**:

- `score_confidence()` computes a weighted `[0, 1]` score and never compares it to
  anything internally.
- `route_after_confidence()` branches on `state["verification_sufficient"]` (an
  LLM/evidence-validator judgment call) and the evidence-round cap
  (`evidence_rounds >= 3`) — it never reads `state["confidence"]`.
- `propose_action_node()` surfaces `state['confidence']` to the action-decision LLM
  prompt as context only; no Python branch depends on it.

`backend/evaluations/thresholds.py` defines
`HIGH_CONFIDENCE_THRESHOLD = 0.80` as a frozen, **evaluation-only analysis
constant**, chosen before any live prediction is inspected under this contract.
It is not fed back into `score_confidence()`, `route_after_confidence()`, or any
node — production confidence routing is unchanged and empirically verified
unchanged by `test_evaluation_threshold.py` (calling `route_after_confidence()`
with `confidence=0.01` vs. `confidence=0.99`, all else equal, and confirming
identical routing). It exists solely so a future evaluator version can compute
analysis metrics like "confidently wrong" / "high-confidence error rate" — it is
recorded on `EvaluationRunSummary.high_confidence_threshold` /
`.high_confidence_threshold_source`, not silently assumed.

## 8. Assessability (unchanged from the original pass except where noted)

| Concept | Status | Why |
|---|---|---|
| Root-cause correctness (PRIMARY) | Assessable | `root_cause_label_map_v1.json` vs. `normalize_root_cause_prediction()` |
| Category correctness (SECONDARY) | Assessable | manifest category label vs. `normalize_category_prediction()` |
| Deterministic confidence + components | Assessable | `score_confidence()` output already on state |
| Evidence sufficiency, rounds, supported/contradicted/missing counts | Assessable | direct `IncidentState` fields |
| Tool success/failure counts, tools executed | Assessable | derived from `evidence` list |
| Tools *planned* (structured) | Not available | `plan_investigation_node` returns free-text prose only |
| Retrieval hit@2, retrieved chunk ids/sections | Assessable | `retrieved_chunks` already carries `doc_id`/`section`/`score` |
| Decision/escalation status | Assessable | derived from `action_required`/`escalation_reason`/`recovery_criteria` |
| `resolution_status` / `trust_level` | Not reached within boundary | only decided by `verify_recovery_node`, outside the M7 boundary |
| Investigation latency | Assessable, evaluator-measured only | wall-clock around the bounded `.stream()` call |
| Provider/model metadata | Not available | `LLM_FAILOVER_EVENTS` has no `incident_id` correlation |
| Token usage / cost | Not available | never captured/retained anywhere |
| Evidence-reference validity | Not assessable | no stable claim↔evidence identifiers |
| Numeric provenance (`MetricObservation`) | Not assessable within boundary | only exercised by recovery verification, outside the boundary |
| `wrong_tool_selection` | Not assessed | no objective expected-tool contract in the golden dataset |
| `correct_hypothesis_bad_action` | Not assessed | no objective expected-action contract in the golden dataset |

None of these were made assessable by adding fields to production schemas beyond
the one additive, backward-compatible `retrievable_source_types` repository
constructor parameter (Fix 3).

## 9. Evaluator version

`ARGUS_E2E_BASELINE_V1` — reserved for the first actual live run under this frozen
(now corrected) contract. **Neither the original M7.1 pass nor this correction
pass establishes a live baseline.**

## 10. Files

- `backend/evaluations/manifest.py` — manifest schema + loader (dual-label)
- `backend/evaluations/manifests/argus_e2e_manifest_v1.json` — frozen manifest
- `backend/evaluations/build_manifest.py` — deterministic manifest generator
- `backend/evaluations/root_cause_label_map_v1.json` — reviewed exact-label map
- `backend/evaluations/normalization.py` — both normalization contracts
- `backend/evaluations/root_cause_normalization_rules_v1.json` — strict exact rules (ruleset `v3`, mandatory `required_groups`)
- `backend/evaluations/category_normalization_rules_v1.json` — coarser category rules
- `backend/evaluations/calibration.py` — calibration record-selection/target contract
- `backend/evaluations/thresholds.py` — frozen high-confidence analysis threshold
- `backend/evaluations/corpus.py` — chunk-level static-corpus identity
- `backend/evaluations/live_retrieval.py` — offline vs. live retrieval mode selection
- `backend/evaluations/schemas.py` — `IncidentEvaluationRecord`, `EvaluationRunSummary`
- `backend/evaluations/ARGUS_E2E_EVALUATION_V1.md` — this document
- `backend/evaluations/ROOT_CAUSE_LABEL_REVIEW.md` — human-review table for all 25 labels

---

## Correction history

**M7.1 correction pass** (this revision) fixed five defects found in review of the
original M7.1 pass, without reopening any accepted M1–M6 behavior:

1. Split the single `{service}_{category}` label into PRIMARY exact root-cause
   (State C, reviewed map) and SECONDARY category (State B, unchanged formula).
2. Corrected calibration to include unresolved/ambiguous predictions as `y=0`
   instead of excluding them from the denominator.
3. Added two explicit, dependency-injected retrieval modes (offline in-memory for
   M7.2, Atlas-backed static-source-only for the eventual M7.3 live baseline) via
   one additive, backward-compatible repository constructor parameter.
4. Froze an evaluation-only high-confidence analysis threshold (`0.80`), having
   confirmed no production threshold exists to adopt instead.
5. Rebuilt corpus identity from the actual chunk-level output of the accepted
   chunking pipeline instead of only the source JSON file's hash.

No live prediction has been inspected under either version of this contract, so
none of these corrections required a new evaluator version — `ARGUS_E2E_BASELINE_V1`
remains reserved for the first real run.

**M7.1 alias-tightening correction pass** fixed a sixth defect found in review of
the correction pass above: several exact-normalization aliases were still broad
enough to award a specific, incident-specific label for a prediction that only
named a category, symptom, feature, dependency, or one half of a compound cause.
All 25 exact labels' aliases/`all_of` sets were re-audited against
`root_cause_label_map_v1.json`'s source text; insufficient phrases were removed or
replaced with precise or compound requirements, `root_cause_normalization_rules_v1.json`
was bumped to ruleset `v2`, and 74 new tests were added proving both retained
positive coverage and rejected negative phrases across all 25 incidents. No
exact/category expected labels, manifest mappings, calibration rules, the
high-confidence threshold, corpus identity, retrieval isolation, or any production
code changed in this pass. No live prediction has been inspected, so this again
did not require a new evaluator version.

**M7.1 mandatory concept-group correction pass** (this revision) fixed a seventh
defect found in review of the alias-tightening pass above: tightening alias
*content* had not fixed the underlying *architecture* — a single retained alias
could still resolve a full exact label on its own, without ever being checked
against the label's other required concepts, because alias matching ran and
short-circuited before the `all_of` keyword check ever executed. The
`aliases` + `all_of` matching model is retired; each of the 25 exact labels now
defines `required_groups` (mandatory concept groups, AND across groups, OR within
a group), and `normalize_root_cause_prediction()`'s alias-first tier is removed
entirely — a curated alias is now, at most, one OR-option folded into whichever
group it documents, never an independent success path.
`root_cause_normalization_rules_v1.json` was bumped to ruleset `v3`. A
deterministic, structural ruleset validator
(`normalization.validate_root_cause_rules()`) was added. 195 tests in
`test_evaluation_exact_normalization_strictness.py` now cover: the ruleset
validator itself, a complete positive phrase and a partial negative phrase for
all 25 labels, 74 per-required-group mutation tests (one per required group
across all 25 labels, proving removing any single group's concept breaks the
match), the ten explicit regression phrases and eight explicit complete
descriptions named in the correction brief, and the unchanged separation from
category normalization. `normalize_category_prediction()` and
`category_normalization_rules_v1.json` were not touched. No exact/category
expected labels, manifest mappings, calibration rules, the high-confidence
threshold, corpus identity, retrieval isolation, or any production code changed
in this pass. No live prediction has been inspected, so this again did not
require a new evaluator version. Full offline suite: 305 passed, 1 skipped in
5.71s (`.\.venv\Scripts\python.exe -m pytest backend/tests -q`).
