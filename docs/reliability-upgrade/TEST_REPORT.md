# Test report

2026-12-26, offline (model keys blank) unless stated.

Results from 2026-12-27, after the second reliability pass (commit `772e154`
and later documentation).

| Check | Result |
|---|---|
| Backend `pytest backend/tests`, including the recovery-argument fix | 2001 passed, 1 skipped (live retrieval parity, needs OpenAI) |
| Of which `test_gate_adversarial.py` | 16 passed; 10 of them fail on the code before the pass |
| `argus_lab verify`, held-out V2 bundles | pass |
| Frontend `pnpm lint`, `pnpm typecheck` | pass |
| Frontend unit and component (`pnpm test`) | 590 passed, 71 files |
| Browser, full suite, including 14 preview tests | 152 passed |
| Browser, showcase build (runs a production build) | 5 passed |

One browser test of the homepage failed once during this pass: its loose text
match also found the sentence "This incident is simulated telemetry". The match
is now exact, and the preview tests passed three times in a row.

Baseline before the work, at `f674da0`: backend 1943 passed and 1 skipped;
577 unit and 135 browser tests passed. No test was removed or weakened.

## Flaky

`experiments.spec.ts` "a real capture is explored from the library to ground
truth" failed in one earlier full run: the first visit to the experiment page was
still compiling on the dev server after the 5-second wait, and the page shown was
still the library. It passed on immediate rerun and in the run above.

## Test setup to know about

`backend/tests/conftest.py` sets `ARGUS_INVESTIGATION_MODE=baseline`, because
older fixtures script the baseline's model calls. The gated path is covered by
`test_gated_investigation.py`, which sets its own mode.

The backend suite must be run from the repository root; two tests use paths
relative to it.

## Not run

- `live-real-infra-*.spec.ts`: needs a running backend with real MongoDB, Redis
  and model keys.
- No live investigation through Redis, the worker or a running testbed. MongoDB
  was exercised; see `LIVE_CHECK.md`.
