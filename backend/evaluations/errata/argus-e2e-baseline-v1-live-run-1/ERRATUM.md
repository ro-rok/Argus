# Erratum — `argus-e2e-baseline-v1-live-run-1` (`ARGUS_E2E_BASELINE_V1`)

**Status: this erratum corrects provenance and documentation claims only. It
does not modify, rescore, or reclassify any record in the frozen baseline
directory. `records.json`, `summary.json`, and `report.md` under
`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/` are byte-for-byte unchanged — see the
hashes below, computed both before and after this correction pass.**

## Baseline identity

- Evaluation run ID: `argus-e2e-baseline-v1-live-run-1`
- Evaluator version: `ARGUS_E2E_BASELINE_V1`
- Dataset version: `argus_golden_incidents_v1-bb1713d089e94c0e`
- Manifest version: `v1`
- Corpus identifier: `static-chunks-v1-ba32e6b7294d925d`
- Recorded Git SHA: `7431db9dd18cfe3d682c20bfba8010fbd41e0061`
- Run timestamp: `2026-07-06T12:48:50.601957+00:00`
- Incident count: 25 (scored: 24, evaluation errors: 1)

## Immutable artifact hashes

- `backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/records.json`: `af5329b052b38dbeaba74cfffef9be5d2ee4e748857bb357b146332b92335d2c` (69532 bytes)
- `backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/summary.json`: `9821cacfdad10faa0fe84f95ee756c236a5e1a8efb07b3da73c0a6e273224e8c` (25137 bytes)
- `backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/report.md`: `1a2553ba606739cdab343a2b7a804ed9c4e94bbc17fd73114c05c27cfb77a692` (8318 bytes)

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
- Groq (`groq:llama-3.3-70b-versatile|openai/gpt-oss-120b;embeddings:text-embedding-3-small`), OpenAI embeddings, and
  MongoDB Atlas (`$vectorSearch`/`$search`) were all genuinely exercised.
- Redis was genuinely exercised as the compiled graph's real, already-
  configured `RedisSaver` checkpointer, under an isolated
  `eval-argus-e2e-baseline-v1-live-run-1-*` thread-ID namespace never read by any production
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

`summary.json`'s recorded `git_commit_sha` (`7431db9dd18cfe3d682c20bfba8010fbd41e0061`) —
the M7.2 final correction pass commit — does **not** include
`evaluations/live_runner.py` or `scripts/run_live_benchmark.py` as tracked,
committed files: both existed only as new, uncommitted working-tree files at
the time this baseline was executed. A `git checkout 7431db9dd18cfe3d682c20bfba8010fbd41e0061`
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
