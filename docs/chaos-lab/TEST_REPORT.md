# Test report

Date: 2026-12-24. Run on macOS with Python 3.13 and Node; CI runs on Linux.

## Results

| Check | Result |
|---|---|
| Backend tests (offline, keys blank) | 1943 passed, 1 skipped |
| Frontend unit and component tests | 574 passed, 70 files |
| Browser tests (Playwright, Chromium) | 135 passed |
| Typecheck, lint, production build | pass |
| Frozen-file audit | 34 protected files byte-identical |
| Bundle integrity | all 12 bundles verify |
| Real captures | 3 of 3 complete (GitHub Actions) |

The skipped test is a live retrieval parity check that needs OpenAI.

## What the new tests cover

- **Leakage**: prompts, alert text and the agent view do not contain the answer;
  private bundle files are never opened on the agent path.
- **Replay and bundles**: deterministic results, no future data, traversal,
  symlink, digest and unknown-field rejection.
- **Audit**: empty searches, failed calls and runbook text cannot support a claim;
  references resolve.
- **Simulator**: same seed gives identical output, severity changes the telemetry,
  the healthy case is distinguishable, ground truth is not in agent files.
- **Models**: routing, pinned evaluations, limits, bounded retry, spend cap.
  Refused requests release their tokens; the structured-output method follows
  the model; long log searches are shortened in prompts.
- **Tool calls**: up to four per round for a sequential model, one request for a
  model that batches.
- **API access**: every route refused when disabled or without the token;
  input bounds and submission limits.
- **UI**: recorded exploration makes no `/api/argus` or external request; export,
  reset, phone width; own-key panel never stores the key.

## Failures seen during the work

- One concurrency test (`test_chaos_m9_6_supplemental_load`) failed once while
  the machine was loaded and passed alone and in later full runs. It is timing
  sensitive.
- One browser run failed many specs that passed on the next run with no change;
  the cause was not established.
- Real failures caught by the browser suite: a header change had hidden the mode
  toggle and backend status at common widths. Fixed.

## Not tested

- Any deployment, Render cold start or memory use.
- A live investigation through the newly protected API with real MongoDB and Redis.
- `live-real-infra-*.spec.ts` (needs real services; now also needs
  `ARGUS_LIVE_API_ENABLED=true`).
- A real own-key judge call from a browser.
- Network-latency injection on a developer machine (it ran on GitHub runners).

## Reproduce

```bash
.venv/bin/python -m pytest backend/tests -q
```

```bash
cd frontend && pnpm typecheck && pnpm lint && pnpm test && pnpm build && pnpm test:e2e
```

```bash
.venv/bin/python backend/scripts/audit_m9_6_immutable_paths.py
```
