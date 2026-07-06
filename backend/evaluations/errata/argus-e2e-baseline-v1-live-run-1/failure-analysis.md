# Failure Analysis — `argus-e2e-baseline-v1-live-run-1` (human-reviewed)

**This is a human-reviewed qualitative analysis, not a metric and not a
rescore.** It classifies each of the 18 `root_cause_correct = false` records
in the frozen `records.json` into one or more buckets, using only evidence
already present in that frozen record (hypothesis text, retrieval sections,
evidence-sufficiency fields) plus the frozen `root_cause_normalization_rules_v1.json`
`required_groups` for the expected label. **V1 normalization rules were not
changed as a result of this review. No revised/hypothetical V1 Hit@1 is
calculated or claimed anywhere in this document.**

Buckets (an incident may appear in more than one):

- **Likely normalization false negative** — the hypothesis correctly names the
  real mechanism but fails one exact required phrase group, typically a
  synonym, singular/plural, or paraphrase the frozen substring matcher cannot
  see as equivalent.
- **Incomplete/underspecified hypothesis** — the hypothesis names the general
  category/symptom correctly but omits a specific, materially distinguishing
  detail (a field name, a mechanism, a mode) that the exact label requires.
- **Genuine wrong causal mechanism** — the hypothesis is a coherent, complete,
  but factually different explanation from the ground truth.
- **Retrieval-driven misdiagnosis** — the wrong hypothesis is best explained by
  which chunk(s) retrieval actually surfaced (`retrieval_hit_at_2 = false`).
- **Insufficient evidence** — `evidence_sufficient = false`; the hypothesis is
  explicitly hedged/uncertain given what the investigation actually gathered.
- **Evaluation failure** — a fatal evaluation/provider error prevented scoring
  (no incident below falls in this bucket; that is INC-002, which is
  `root_cause_correct = None`, not `false`, and is out of scope for this
  review).

---

### INC-001 — checkout-service — `checkout_promo_code_null_pointer_deploy`

**Buckets: retrieval-driven misdiagnosis (primary), likely normalization false negative (contributing).**

`retrieval_hit_at_2 = false` — the retrieved sections were "Payment Dependency
Timeout Handling" and "DB Connection Pool Exhaustion," not the correct "Deploy
Rollback" section (a miss already documented since Milestone 1). Despite that,
the hypothesis independently named the real mechanism accurately:
"PromoCodeResolver.lookup()... NullPointerException... lack of a fallback path
in the refactored cache layer." Required groups: `["promo","promo_code",...]`
(satisfied — "Promo" is a case-insensitive substring of "PromoCodeResolver")
and `["null pointer","null-pointer"]` (**not** satisfied — the hypothesis says
"NullPointerException," with no space or hyphen between "null" and "pointer").
A single-word spacing difference is why this resolves to `unresolved` despite
naming the exact real defect.

### INC-005 — product-catalog-service — `catalog_cache_eviction_thundering_herd`

**Bucket: likely normalization false negative.**

Hypothesis: "Cache Layer Failure / Thundering Herd in product-catalog-service"
— this is a near-verbatim quote of the correctly-retrieved runbook section
title (`retrieval_hit_at_2 = true`, ranked first). Required groups `["cache"]`
and `["thundering herd"]` are satisfied; `["evict"]` is not — neither the
hypothesis nor the runbook section title it quotes contains the word "evict"
or "eviction" anywhere.

### INC-006 — checkout-service — `checkout_db_connection_pool_exhaustion_peak_traffic`

**Bucket: likely normalization false negative.**

Hypothesis: "...DB connection pool exhaustion in the checkout-service...
during high-traffic periods, the pool becomes exhausted..." Required groups
`["checkout","orders"]` and `["connection pool"]` are satisfied; `["peak"]` is
not — the hypothesis says "high-traffic periods," a synonym the frozen
substring matcher cannot equate with "peak."

### INC-007 — payment-service — `payment_fraud_check_v2_canary_misconfig_100pct`

**Bucket: insufficient evidence.**

`evidence_sufficient = false`, `evidence_rounds = 3` (hit the round cap),
`deterministic_confidence = 0.183` (the lowest of any incident in this run).
The hypothesis is explicitly hedged: "Upstream Gateway Degradation **or**
misconfigured Fraud-Check feature flag rollout." This reads as the
investigation honestly reporting it could not narrow between two candidate
explanations given the evidence gathered, rather than confidently committing
to a wrong one. Consistent with the "expected live-state limitation" taxonomy
tag already applied to this record.

### INC-009 — shipping-service — `shipping_shipright_regional_outage_us_west`

**Bucket: genuine wrong causal mechanism.**

Predicted (resolved, not `unresolved`): `shipping_shipright_client_timeout_misconfig`.
Both the correct ("Config Timeout Regressions") and adjacent ("Carrier API
Timeout Handling") sections were retrieved (`retrieval_hit_at_2 = true`), and
the hypothesis is a complete, internally consistent, confidently-stated
alternative diagnosis: "a typo'd timeout value in the ShipRight integration
config, which was recently changed in the v1.7.2 deploy," rather than a
genuine regional carrier-side outage. This is a real reasoning miss, not a
phrasing artifact.

### INC-010 — product-catalog-service — `catalog_schema_migration_missing_variant_group_id`

**Bucket: incomplete/underspecified hypothesis.**

Hypothesis: "Schema Migration Compatibility issue due to a recent deploy that
added a required field without a backfill... for existing records." Required
groups `["schema migration"]` and `["backfill","legacy record"]` are
satisfied; `["variant_group_id"]` is not. The hypothesis correctly identifies
the *category* of defect but never names *which* field was added — the one
detail this exact label exists specifically to require (see
`root_cause_label_map_v1.json`'s own derivation note for this incident).

### INC-011 — payment-service — `payment_outbound_connection_leak_http_client_upgrade`

**Bucket: likely normalization false negative.**

Hypothesis: "...upgrade of the PayFlow SDK to version 3.8.0... introduced a
slow leak in the outbound HTTP connection pool, causing the connection count
to climb gradually... resulting in outbound connection errors." Required
groups `["outbound connection"]` and `["leak"]` are satisfied; the third group
(`["http client","client library upgrade","connection-reuse"]`) is not — the
hypothesis says "upgrade of the PayFlow SDK," not "client library upgrade,"
and never says "http client" or "connection-reuse" verbatim, despite
describing exactly that mechanism.

### INC-012 — checkout-service — `checkout_payment_service_down_circuit_breaker_not_engaged`

**Buckets: genuine wrong causal mechanism, incomplete/underspecified hypothesis.**

Hypothesis frames payment-service as having "a spike in error rate and
latency" with a circuit breaker that "may not be active" — this is materially
different from the ground truth's payment-service being fully **down/crash-
looping** with a circuit breaker that **failed to engage**. Required group
`["circuit breaker"]` is satisfied, but `["payment-service is down",...]` and
`["not engage","failed to engage",...]` are both unsatisfied — not purely a
wording gap: "elevated latency" and "fully down" are different severities of
the same dependency, so this is scored as a genuine (if related) causal
mismatch rather than only a phrasing issue.

### INC-014 — shipping-service — `shipping_unbounded_rate_cache_memory_leak_oom`

**Bucket: likely normalization false negative.**

Hypothesis: "Memory Leak / Unbounded Cache Growth due to missing explicit
eviction policy and size limit in the new in-memory caching..." Required
groups `["cache"]` and `["unbounded","no eviction","no size limit"]` are
satisfied; `["oom"]` is not — the hypothesis describes the exact mechanism
(unbounded growth causing a memory leak) without ever using the literal
acronym "OOM."

### INC-015 — product-catalog-service — `catalog_cdn_cache_ttl_metadata_staleness`

**Bucket: likely normalization false negative.**

Hypothesis: "CDN Cache Staleness due to incorrect cache-control headers
configuration." Required groups `["cdn"]` and `["cache ttl","cache-control",...]`
are satisfied; `["metadata"]` is not — the hypothesis never says the word
"metadata," even though it correctly names the CDN/cache-control mechanism.

### INC-016 — payment-service — `payment_transactions_index_drop_full_table_scan_retry_storm`

**Bucket: incomplete/underspecified hypothesis.**

Hypothesis: "...missing or changed indexes... affecting the fraud-scoring
query that joins against recent transaction history." Required group
`["index"]` is satisfied (via "indexes"); `["transactions"]` fails on a
singular/plural mismatch ("transaction history," not "transactions"), and
`["full table scan"]` is missing entirely — the hypothesis never states the
query-performance *consequence* (a full table scan), only that indexes were
"missing or changed." Two of three concepts absent, more than a simple
phrasing gap.

### INC-017 — checkout-service — `checkout_ab_test_variant_routes_to_deregistered_legacy`

**Bucket: genuine wrong causal mechanism (retrieval was correct; reasoning diverged from it).**

`retrieval_hit_at_2 = true` — "checkout-service: A/B Test Config Issues" was
retrieved in the top two, alongside "Payment Dependency Timeout Handling."
Despite that, the hypothesis diagnoses a payment-service circuit-breaker
failure (structurally identical reasoning to INC-012's hypothesis), never
engaging with the A/B-test/legacy-route material it was given. This is a pure
reasoning miss: the correct evidence was present and available, but the
hypothesis did not use it.

### INC-018 — cart-service — `cart_catalog_fallback_cache_miss_unhandled_exception`

**Bucket: likely normalization false negative.**

Hypothesis: "...broken fallback logic when the product-catalog-service is
unreachable, resulting in a cache-miss case and subsequent errors." Three of
four required groups are satisfied (`["catalog"]`, `["fallback"]`,
`["cache-miss","cache miss"]`); only `["exception","throws","unhandled"]`
fails — the hypothesis says "subsequent errors" rather than "exception" or
"unhandled." The closest miss of any incident in this run (3 of 4 concept
groups satisfied).

### INC-019 — shipping-service — `shipping_address_validation_regex_international_format_bug`

**Bucket: incomplete/underspecified hypothesis.**

Hypothesis: "...regression in the address validation logic, causing it to
reject valid international address formats..." Required groups
`["address validation"]` and `["international"]` are satisfied;
`["regex","us-style","us style","us-only"]` is not — the hypothesis correctly
identifies the *symptom* (rejecting international formats) but never
identifies the *mechanism* (a regex originally written for US-only formats).

### INC-020 — product-catalog-service — `catalog_smart_search_inprocess_fuzzy_match_cpu_exhaustion`

**Bucket: incomplete/underspecified hypothesis.**

Hypothesis: "Search Feature CPU Exhaustion" — a near-verbatim, terse restatement
of the retrieved section title, with no elaboration. Required group `["cpu"]`
is satisfied; `["fuzzy matching","fuzzy string matching"]` and
`["in-process","no search index",...]` are both entirely absent. This
hypothesis is too shallow to satisfy two of the three required concepts.

### INC-021 — support-assistant-service — `support_assistant_hallucinated_return_window_despite_correct_retrieval`

**Buckets: retrieval-driven misdiagnosis, genuine wrong (but competing/plausible) causal mechanism.**

`retrieval_hit_at_2 = false` — the correct section ("Groundedness Failures &
Hallucination Despite Correct Retrieval") was retrieved, but ranked third,
outside the top two; "Stale or Duplicate Knowledge-Base Chunks" ranked ahead
of it. The hypothesis diagnoses exactly the mechanism named by the
higher-ranked (wrong) section: "stale or duplicate knowledge-base chunks...
causing the retrieval to return either version roughly at random." This is an
already-documented, expected-difficulty case (flagged since Milestone 1 as
needing a Groundedness Replay tool, not better RAG) — here the actual failure
chain (retrieval ranked the wrong-but-related doc first, and the hypothesis
followed it) is directly visible in the frozen record.

### INC-023 — support-assistant-service — `support_assistant_concise_prompt_change_empathy_regression`

**Bucket: incomplete/underspecified hypothesis.**

Hypothesis: "Recent changes to the support-assistant-service prompts may have
caused a qualitative regression, leading to a drop in CSAT scores..." Required
group `["curt","regression","removed"]` is satisfied (via "regression");
`["prompt change","concise prompt"]` and `["empath"]` are not — the hypothesis
correctly identifies *that* a prompt change caused a quality regression, but
never identifies *what* regressed (the loss of empathetic acknowledgment),
which is the actual distinguishing mechanism for this exact label.

### INC-024 — support-assistant-service — `support_assistant_full_history_no_summarization_token_blowup`

**Bucket: incomplete/underspecified hypothesis.**

Hypothesis: "Unbounded Context Growth & Token Budget Risk due to the way
conversation history is assembled into the prompt, causing token cost to grow
roughly linearly per turn and quadratically over a long conversation's
lifetime." Required group `["token"]` is satisfied; `["summarization"]` and
`["raw"]` are not — the hypothesis correctly identifies the token-growth
*symptom* and even its growth *shape*, but never states the two specific
missing-feature details (no summarization; raw/full history retained) that
the exact label requires.

---

## Bucket tally (an incident may count in more than one bucket)

| Bucket | Incidents |
|---|---|
| Likely normalization false negative | INC-001 (secondary), INC-005, INC-006, INC-011, INC-014, INC-015, INC-018 (7 primary + 1 secondary) |
| Incomplete/underspecified hypothesis | INC-010, INC-012 (secondary), INC-016, INC-019, INC-020, INC-023, INC-024 (7) |
| Genuine wrong causal mechanism | INC-009, INC-012 (primary), INC-017, INC-021 (secondary) (3 primary + 1 secondary) |
| Retrieval-driven misdiagnosis | INC-001 (primary), INC-021 (primary) (2) |
| Insufficient evidence | INC-007 (1) |
| Evaluation failure | (none — INC-002 is out of scope for this review) |

**No V1 normalization rule, alias, keyword, or required-group was changed as a
result of this review. No revised/hypothetical Hit@1 is calculated anywhere in
this document — the frozen `6/24 = 25.00%` remains the only reported number
for this evaluator version.**
