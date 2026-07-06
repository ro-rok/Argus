# Failure analysis — provenance clarification addendum

## What happened

`argus-e2e-baseline-v1-live-run-1`'s original erratum recorded SHA-256 hashes of
`evaluations/live_runner.py` and `scripts/run_live_benchmark.py` as of the correction
pass that wrote that erratum, and used those hashes to assert the exact evaluator code
was "independently verifiable regardless of commit history." That was true only in the
narrow sense that *a* specific set of bytes was hashed and recorded -- it did not, and
could not, prove those bytes were identical to what actually executed the original
`argus-e2e-baseline-v1-live-run-1` benchmark, because neither file was ever committed or otherwise
content-addressed at the time of that original execution.

Since that erratum was written, both files were further modified by the M7
post-baseline integrity pass and this M7 final closure pass. Re-hashing them now (as
this addendum's `provenance.json` does) can only ever identify the *current* state of
those files -- a hardened descendant of whatever ran the original benchmark, not the
original itself.

## Why this was not caught earlier

The original erratum's own "Git provenance limitation" section already disclosed the
uncommitted-working-tree-file fact plainly. The gap was in the implication carried by
the phrase "binds both files by SHA-256 hash instead" -- a reader could reasonably infer
this hash-binding was equivalent in strength to a git-commit-based provenance guarantee.
It is not: a git commit hash is immutable and dated at commit time; a hash computed
after the fact, against a file that has since been edited, can only describe the file's
state *at the time the hash was computed*, not at the time of the original execution.

## Remediation

1. This addendum states the corrected, narrower claim explicitly, without editing the
   original erratum or the frozen baseline bundle.
2. `evaluations/source_manifest.py` (new in this pass) makes source-manifest capture a
   precondition of starting any future immutable run, with a clean-tree/tracked-file
   enforcement that this baseline run did not have available to it.
3. No live rerun of any incident occurred, and none was required, to produce this
   addendum -- it is a documentation-and-tooling correction only.
