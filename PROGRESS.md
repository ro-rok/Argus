# Progress: diagnostic reliability and frontend upgrade

Read this first if you are picking the work up.

- Branch `dev/reliability-design-upgrade`, base `f674da0` (tip of `dev/chaos-lab-debugger`).
- Do not push, deploy, rewrite history or add AI attribution to commits.
- Leave the untracked `design-mockup/` and `recon/` folders alone.

## Commands

Offline backend tests (keys blanked so nothing can be billed):

    env GROQ_API_KEY= GROQ_API_KEY_2= GROQ_API_KEY_3= OPENAI_API_KEY= MONGODB_URI= REDIS_URL= .venv/bin/python -m pytest backend/tests -q -p no:cacheprovider

The `REDIS_URL` in the local `.env` points at a host that no longer resolves, so
anything that imports the graph needs `REDIS_URL=` set empty.

Frontend: in `frontend/`, `pnpm typecheck`, `pnpm lint`, `pnpm test`, `pnpm test:e2e`.

## Baseline at `f674da0`, before any change

Backend 1943 passed, 1 skipped. Frontend 577 unit and 135 browser tests passed.

## Budget

$2.00 authorised in total for API testing. Ledger before this session: $0.8515
(`backend/evaluations/spend/ledger.jsonl`). Run paid commands with
`ARGUS_SPEND_LEDGER` set to that file and `ARGUS_BUDGET_USD=1.90`; the margin
covers calls that earlier sessions did not record. Ask before spending past it.

## Status

| Step | State |
|---|---|
| Verify repo, read reports, run baseline tests | done |
| Freeze held-out set, rules, scorer (commit `23a11f0`) | done |
| Dependency-aware, evidence-gated diagnosis (commit `fb6f7b1`) | done |
| Held-out evaluation: `backend/evaluations/heldout/results/` | done, see `docs/reliability-upgrade/EVALUATION_REPORT.md` |
| Five design previews under `/design-preview` | done; E is the homepage, the old one is at `/recorded-run` |
| Tests and screenshots | see `docs/reliability-upgrade/TEST_REPORT.md` |
| Security recheck, documents, ZIP | see `docs/reliability-upgrade/` |
| Second reliability pass: gate fix, ARGUS_HELDOUT_V2 (`806c068`, `772e154`) | done; scope frozen |
| Live check against MongoDB, Groq and Luna (`docs/reliability-upgrade/LIVE_CHECK.md`) | done; Redis not tested |

Rebuild the published data with `pnpm sync:experiments` after any new run.
Screenshots: `npx playwright test -c playwright.capture.config.ts design-preview-capture`.

## The gated investigation

`ARGUS_INVESTIGATION_MODE=gated` is the default for the service and for
`python -m argus_lab diagnose`; `baseline` is the earlier behaviour and stays the
default of `initial_state()` and `diagnose()`. Backend modules:
`app/domain/topology.py`, `app/domain/baseline.py`, and in
`app/agent/investigation/`: `telemetry_probe.py`, `causal_chain.py`, `gated.py`,
`budget.py`.

Held-out results for both sets (V1, V2) have been seen. Do not change the cases,
the scorer or the gated logic and report against them as held out again.

## Scope

Frozen on 2026-12-27 after the second reliability pass. Fix defects; add no
features. Nothing is public or deployed without the owner's approval.
