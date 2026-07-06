# Erratum — `argus-e2e-baseline-v1-live-run-1` — provenance clarification (M7 final closure, Fix 1)

**Status: this addendum corrects a residual provenance overstatement in the earlier
`argus-e2e-baseline-v1-live-run-1` erratum. It does not modify, rescore, or reclassify any record in the
frozen baseline directory, and it does not modify the earlier erratum. `records.json`,
`summary.json`, and `report.md` under
`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/`, and every file under
`backend/evaluations/errata/argus-e2e-baseline-v1-live-run-1/`, remain byte-for-byte unchanged.**

## What this addendum corrects

The original erratum's "Git provenance limitation" section already disclosed that
`evaluations/live_runner.py` and `scripts/run_live_benchmark.py` existed only as
uncommitted working-tree files at the time `argus-e2e-baseline-v1-live-run-1` was executed, and that its
`provenance.json` binds both files by SHA-256 hash "instead" of relying on the recorded
Git commit.

That phrasing implicitly overstated what the hash actually proves. Both files have since
been substantially hardened by the M7 post-baseline integrity pass (full corpus
snapshots, execution-boundary sidecars, typed error detail, run locking, invocation
history, retry lineage) and by this M7 final closure pass (canonical cross-invocation
corpus snapshot, boundary-outcome validation, atomic whole-attempt retry commits, source
manifest enforcement). **The hashes recorded below identify the *current*, hardened
descendants of those two files -- not the exact source bytes that actually executed
during the original `argus-e2e-baseline-v1-live-run-1` run.** No committed or content-addressed copy of
the exact original runner source was ever captured, so it cannot be recovered now.

## Corrected, conservative statement

> The exact uncommitted M7.3 runner source bytes that produced the historical baseline were not preserved in a committed or content-addressed form. The existing hashes identify post-baseline hardened descendants of those runner files, not the exact source bytes used during the original execution.

This is **not** a claim that `argus-e2e-baseline-v1-live-run-1`'s measured results are wrong, incomplete,
or invalid -- they remain the frozen, accepted first live measurement under
`ARGUS_E2E_BASELINE_V1`. It is a narrower, more honest claim about exactly which byte-for-byte
source is independently reproducible today, and which is not.

## What remains true

- Metric artifacts (`records.json`, `summary.json`, `report.md`) remain preserved and
  byte-for-byte unmodified.
- The historical baseline remains usable as an empirical measurement of Argus's
  investigation quality at the time it was run.
- Exact runner-source reproducibility for `argus-e2e-baseline-v1-live-run-1` was not recovered in this
  pass, and cannot be recovered after the fact -- no authentic pre-modification copy of
  either file was found.

## Future-run requirement (new in this pass)

Before any new *immutable* live benchmark run starts, `evaluations.source_manifest`
(`capture_and_require_frozen_source()`) now requires:

1. A clean working tree for every load-bearing production and evaluation source path
   (rejects any dirty/modified file).
2. Every load-bearing path to be tracked by git (rejects any untracked file).
3. The current Git SHA to be recorded alongside a SHA-256 hash of every load-bearing
   file.
4. That source manifest to be persisted **before the first incident of the run
   executes** -- exactly once per `evaluation_run_id` -- and every subsequent resumed
   invocation of that same run must reproduce it exactly, or the invocation is refused.

A future run must not be allowed to "recover provenance later" the way this baseline's
runner source was not recoverable after the fact.

## Status

- This addendum corrects a provenance/documentation overstatement only, via a second,
  separate, immutable addendum directory -- it does not edit the original erratum or the
  frozen baseline bundle.
- No live rerun of any incident occurred to produce this addendum.
