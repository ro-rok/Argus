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
| Dependency-aware, evidence-gated diagnosis | written, offline tests passing |
| Model compatibility checks and held-out evaluation | not started |
| Five design previews under `/design-preview` | not started |
| Full test pass and screenshots | not started |
| Security recheck, documents, ZIP | not started |

## The gated investigation

`ARGUS_INVESTIGATION_MODE=gated` is the default for the service and for
`python -m argus_lab diagnose`; `baseline` is the earlier behaviour and stays the
default of `initial_state()` and `diagnose()`. Backend modules:
`app/domain/topology.py`, `app/domain/baseline.py`, and in
`app/agent/investigation/`: `telemetry_probe.py`, `causal_chain.py`, `gated.py`,
`budget.py`.

Do not run the probe or a model on `backend/evaluations/heldout/` until the logic
is final, and do not change cases or rules after seeing a result.
