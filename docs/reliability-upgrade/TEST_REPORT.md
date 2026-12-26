# Test report

2026-12-26, offline (model keys blank) unless stated.

Backend results are from commit `aba9bf2`, the last to change the backend.
Frontend results are from the commit that made the Showcase the homepage.

| Check | Result |
|---|---|
| Backend `pytest backend/tests` | 1981 passed, 1 skipped (live retrieval parity, needs OpenAI) |
| `argus_lab verify`, all experiment and held-out bundles | pass |
| Frontend `pnpm lint`, `pnpm typecheck` | pass |
| Frontend unit and component (`pnpm test`) | 590 passed, 71 files |
| Production build (showcase-mode tests build first) | pass |
| Browser, full suite, including 14 preview tests | 152 passed |
| Browser, showcase build | 5 passed |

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
- No live investigation through the service with real infrastructure.
