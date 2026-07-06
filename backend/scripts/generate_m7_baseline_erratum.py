"""M7 post-baseline integrity pass, Part 2 + Part 3 + Part 9: generates the
immutable external erratum package for `ARGUS_E2E_BASELINE_V1`
(`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/`).

This script makes NO live Groq/OpenAI/MongoDB Atlas/Redis/ARQ call. It only
reads already-persisted local files (the frozen baseline artifacts, the
evaluator source files, `git status`/`git rev-parse`) and writes a new,
separate, atomically-committed directory under
`backend/evaluations/errata/<evaluation_run_id>/`. It never opens, modifies,
or rewrites anything inside the frozen baseline directory itself.

Run with:
    .venv\\Scripts\\python.exe backend/scripts/generate_m7_baseline_erratum.py
"""

import hashlib
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from evaluations.errata import (
    BaselineProvenance,
    FileHash,
    capture_git_provenance,
    capture_runtime_provenance,
    hash_files,
    write_erratum_package,
)

RUN_ID = "argus-e2e-baseline-v1-live-run-1"
RUN_DIR = BACKEND_DIR / "evaluations" / "runs" / RUN_ID
RECORDED_HEAD_SHA = "7431db9dd18cfe3d682c20bfba8010fbd41e0061"


def _sha256_and_size(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def _load_summary_metadata() -> dict:
    doc = json.loads((RUN_DIR / "summary.json").read_text(encoding="utf-8"))
    return doc["metadata"], doc["summary"]


EVALUATOR_INPUT_PATHS = [
    BACKEND_DIR / "evaluations" / "manifests" / "argus_e2e_manifest_v1.json",
    BACKEND_DIR / "evaluations" / "root_cause_label_map_v1.json",
    BACKEND_DIR / "evaluations" / "root_cause_normalization_rules_v1.json",
    BACKEND_DIR / "evaluations" / "category_normalization_rules_v1.json",
    BACKEND_DIR / "evaluations" / "normalization.py",
    BACKEND_DIR / "evaluations" / "scoring.py",
    BACKEND_DIR / "evaluations" / "engine.py",
    BACKEND_DIR / "evaluations" / "metrics.py",
    BACKEND_DIR / "evaluations" / "calibration.py",
    BACKEND_DIR / "evaluations" / "calibration_metrics.py",
    BACKEND_DIR / "evaluations" / "failure_taxonomy.py",
    BACKEND_DIR / "evaluations" / "schemas.py",
    BACKEND_DIR / "evaluations" / "metric_schemas.py",
    BACKEND_DIR / "evaluations" / "corpus.py",
    BACKEND_DIR / "evaluations" / "live_retrieval.py",
    BACKEND_DIR / "evaluations" / "artifacts.py",
    BACKEND_DIR / "evaluations" / "report.py",
    # Defect 2 fix: bind the two M7.3 runner files the recorded Git SHA does
    # not itself include (they were added to the working tree after that
    # commit, and were never separately committed before the live run).
    BACKEND_DIR / "evaluations" / "live_runner.py",
    BACKEND_DIR / "scripts" / "run_live_benchmark.py",
    # Production modules the benchmark actually exercised.
    BACKEND_DIR / "app" / "agent" / "investigation" / "graph.py",
    BACKEND_DIR / "app" / "agent" / "investigation" / "nodes.py",
    BACKEND_DIR / "app" / "domain" / "confidence.py",
    BACKEND_DIR / "app" / "agent" / "investigation" / "retrieval.py",
    BACKEND_DIR / "app" / "repositories" / "knowledge.py",
    # Golden dataset.
    REPO_ROOT / "data" / "synthetic" / "incidents.json",
    REPO_ROOT / "data" / "synthetic" / "runbooks.json",
    # Environment/dependency snapshot.
    REPO_ROOT / "requirements.txt",
    BACKEND_DIR / "requirements.txt",
    REPO_ROOT / "uv.lock",
]


def build_erratum_markdown(*, metadata: dict, summary: dict, artifact_hashes: list[FileHash]) -> str:
    hash_lines = "\n".join(f"- `{h.path}`: `{h.sha256}` ({h.size_bytes} bytes)" for h in artifact_hashes)
    return f"""# Erratum — `{RUN_ID}` (`{metadata['evaluator_version']}`)

**Status: this erratum corrects provenance and documentation claims only. It
does not modify, rescore, or reclassify any record in the frozen baseline
directory. `records.json`, `summary.json`, and `report.md` under
`backend/evaluations/runs/{RUN_ID}/` are byte-for-byte unchanged — see the
hashes below, computed both before and after this correction pass.**

## Baseline identity

- Evaluation run ID: `{metadata['evaluation_run_id']}`
- Evaluator version: `{metadata['evaluator_version']}`
- Dataset version: `{metadata['dataset_version']}`
- Manifest version: `{metadata['manifest_version']}`
- Corpus identifier: `{metadata['corpus_identifier']}`
- Recorded Git SHA: `{metadata['git_commit_sha']}`
- Run timestamp: `{summary['timestamp']}`
- Incident count: {summary['incident_count']} (scored: {summary['scored_incident_count']}, evaluation errors: {summary['evaluation_error_count']})

## Immutable artifact hashes

{hash_lines}

These three files were read to compute the hashes above and were not written
to by this erratum in any way.

## Superseded report statements

The locked `report.md`'s **Limitations** section (unchanged, still reads
exactly as originally persisted) states:

> This report reflects the offline M7.2 evaluation engine exercised against a
> frozen fixture/record set. It is **not** a live Argus benchmark run and does
> **not** establish `ARGUS_E2E_BASELINE_V1`.
>
> No Groq, OpenAI, MongoDB Atlas, Redis, or ARQ call was made to produce this
> report.

**These two sentences are false for this run and are superseded by this
erratum.** The actual facts:

- This **was** a live benchmark run of the real, unmodified compiled
  `app.agent.investigation.graph.graph`, driven through its public
  `.stream(..., stream_mode="updates")` API.
- It **did** establish `ARGUS_E2E_BASELINE_V1` — `summary.json` correctly
  records `is_baseline: true`, `baseline_locked: true`, and this is the
  genuine first frozen baseline under the ARGUS_E2E_EVALUATION_V1.md contract.
- Groq (`{metadata['model_provider_identifier']}`), OpenAI embeddings, and
  MongoDB Atlas (`$vectorSearch`/`$search`) were all genuinely exercised.
- Redis was genuinely exercised as the compiled graph's real, already-
  configured `RedisSaver` checkpointer, under an isolated
  `eval-{RUN_ID}-*` thread-ID namespace never read by any production
  approval-resume flow.
- ARQ was **not** required or exercised by the direct benchmark runner
  (`evaluations.live_runner` invokes the compiled graph object directly, not
  through the ARQ-backed `InvestigationService`/worker path) — this has not
  been independently re-verified beyond code inspection in this pass, and no
  live check was performed to prove ARQ's absence at runtime.

This defect (the report renderer's Limitations section was an unconditional,
hardcoded paragraph written before any live run had ever occurred) is fixed
for *future* runs in `evaluations.report` (see `EvaluationExecutionMetadata`
in `evaluations.artifacts`) — the fix does not, and cannot, retroactively
change this already-persisted, immutable `report.md`.

## INC-002 correction

The frozen record correctly preserves:

```
graph_execution_error: RuntimeError: Invalid LLM request for tool_calling;
credential rotation will not fix this request.
```

and the frozen failure taxonomy correctly tags it `evaluation_failure` (not
`provider_failure`) — that taxonomy tagging is accurate and is **not**
corrected by this erratum. What is corrected is a documentation-layer
overstatement in `docs/progress-notes.md`'s M7.3 entry, which described this
as conclusively a "Groq-side hiccup." The accurate, conservative statement:

> INC-002 experienced one non-retriable invalid-request graph evaluation
> failure during tool-calling. The frozen evidence does not establish whether
> the root cause was provider-side, request-shape-related, SDK-related, or
> another integration condition. It remains classified as `evaluation_failure`,
> not `provider_failure`.

INC-002 was **not** retried, reclassified, or rescored as part of this
correction pass.

## Retrieval denominator clarification

`report.md`'s contract headline metric (unchanged, still the correct primary
number to cite for this evaluator version) is:

> Retrieval Hit@2 = 22 / 24 scored incidents = 91.67%

This is scored over the 24 incidents that produced a terminal, non-fatal
record (INC-002 excluded, since it never reached `retrieve_context` scoring
under a fatal evaluation error). A separate, non-contract diagnostic — the
raw retrieval-stage outcome across all 25 *attempted* incidents, including
INC-002's actual `retrieve_context` output before its later fatal failure —
is:

> Retrieval Hit@2 (raw, attempted-stage diagnostic) = 23 / 25 = 92.00%
> Misses: INC-001, INC-021

Both numbers describe genuinely different denominators and are not
interchangeable. The contract metric (`22/24`) remains the number to report
as Argus's measured retrieval quality under `ARGUS_E2E_BASELINE_V1`; the raw
25-incident figure is reported here only for direct comparability against the
pre-M7 accepted baseline (`23/25`, misses `INC-001`/`INC-021`), which used a
25-incident denominator throughout.

## Corpus-proof limitation

The M7.3 baseline run's `verify_live_corpus_matches_contract()` compared only
the live `knowledge_chunks` collection's static (`runbook`/`architecture`)
`doc_id` set and `trusted` flag against the frozen corpus's expected records —
it did **not** compare `text`, `section`, `service`, `source_type`, metadata,
or embeddings, and it ran only once, before the benchmark, never again after.
**This erratum does not retroactively claim byte-for-byte corpus verification
occurred for this run** — that claim in `docs/progress-notes.md` is corrected
by this erratum to describe the check's actual, partial scope.

A genuine byte-for-byte, pre/post-verified full-content and embedding snapshot
mechanism (`evaluations.corpus.compute_full_corpus_snapshot()` /
`assert_snapshots_match()`, `evaluations.live_runner.capture_full_corpus_snapshot()`)
is implemented and tested (offline, against fixture documents only) as part of
this same correction pass, for use by *future* runs. It was not run live
against Atlas in this pass, and it does not, and cannot, retroactively verify
`ARGUS_E2E_BASELINE_V1`'s corpus beyond what was actually checked at the time.

## Git provenance limitation

`summary.json`'s recorded `git_commit_sha` (`{metadata['git_commit_sha']}`) —
the M7.2 final correction pass commit — does **not** include
`evaluations/live_runner.py` or `scripts/run_live_benchmark.py` as tracked,
committed files: both existed only as new, uncommitted working-tree files at
the time this baseline was executed. A `git checkout {metadata['git_commit_sha']}`
alone cannot reproduce the exact evaluator code that actually ran this
benchmark. `provenance.json` (this erratum) binds both files by SHA-256 hash
instead, so the exact executed evaluator code is independently verifiable
regardless of commit history.

## Status

- Measured baseline results (Root-cause Hit@1 = 6/24, Retrieval Hit@2 =
  22/24, Category Hit@1 = 13/24, and every calibration/taxonomy figure in
  `report.md`) remain valid as the frozen first live run under
  `ARGUS_E2E_BASELINE_V1`.
- The provenance and documentation limitations described above are corrected
  by this external addendum, not by editing the original artifact.
- The original immutable bundle (`records.json`, `summary.json`, `report.md`)
  remains preserved, byte-for-byte, exactly as originally committed.
- No live rerun of any incident occurred to produce this erratum.
"""


def build_failure_analysis_markdown() -> str:
    return """# Failure Analysis — `argus-e2e-baseline-v1-live-run-1` (human-reviewed)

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
"""


def main() -> int:
    metadata, summary = _load_summary_metadata()

    artifact_hashes = []
    for name in ("records.json", "summary.json", "report.md"):
        sha, size = _sha256_and_size(RUN_DIR / name)
        artifact_hashes.append(FileHash(path=f"backend/evaluations/runs/{RUN_ID}/{name}", sha256=sha, size_bytes=size))

    evaluator_input_hashes = hash_files(EVALUATOR_INPUT_PATHS)
    print(f"Hashed {len(evaluator_input_hashes)}/{len(EVALUATOR_INPUT_PATHS)} declared load-bearing input files (missing ones are skipped, never fabricated).")

    git_provenance = capture_git_provenance(REPO_ROOT, recorded_head_sha=RECORDED_HEAD_SHA)
    runtime_provenance = capture_runtime_provenance(REPO_ROOT, command="backend/scripts/generate_m7_baseline_erratum.py")

    provenance = BaselineProvenance(
        evaluation_run_id=RUN_ID,
        evaluator_version=metadata["evaluator_version"],
        artifact_hashes=artifact_hashes,
        evaluator_input_hashes=evaluator_input_hashes,
        git=git_provenance,
        runtime=runtime_provenance,
        corpus_identifier=metadata["corpus_identifier"],
        limitations=[
            "report.md's Limitations section contains stale M7.2-era boilerplate claiming this was an offline fixture run; see ERRATUM.md.",
            "The original corpus verification checked only doc_id membership and the trusted flag, not full byte-for-byte content or embeddings; see ERRATUM.md.",
            "The recorded git_commit_sha does not include evaluations/live_runner.py or scripts/run_live_benchmark.py as committed files; both are bound here by SHA-256 instead.",
            "INC-002's root cause (provider-side vs. request-shape vs. SDK-related) was never conclusively established; it remains classified as evaluation_failure, not provider_failure.",
            "Retrieval Hit@2 is reported under two different denominators (22/24 contract metric vs. 23/25 raw attempted-stage diagnostic); see ERRATUM.md for the distinction.",
        ],
    )

    erratum_markdown = build_erratum_markdown(metadata=metadata, summary=summary, artifact_hashes=artifact_hashes)
    failure_analysis_markdown = build_failure_analysis_markdown()

    errata_dir = BACKEND_DIR / "evaluations" / "errata"
    paths = write_erratum_package(
        errata_dir, run_id=RUN_ID, erratum_markdown=erratum_markdown,
        provenance=provenance, failure_analysis_markdown=failure_analysis_markdown,
    )
    for name, path in paths.items():
        print(f"Wrote {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
