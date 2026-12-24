# Handoff

## State

- Branch `dev/chaos-lab-debugger`, pushed to the private repository. `main` is
  unchanged. Nothing is deployed and visibility is unchanged.
- Delivery copy of docs and patches: `ARGUS-CHAOS-LAB-DEBUGGER-DELIVERY.zip`.
- Untracked and deliberately not committed: `design-mockup/`, `recon/`.

## Start here

1. Read `EVALUATION_REPORT.md` and `KNOWN_LIMITATIONS.md`.
2. `cd frontend && pnpm dev`, open `/experiments`.

## Worth doing next, in order

0. **Finish the evaluation** when the Groq quota refills: the command is at the
   end of `EVALUATION_REPORT.md`. Seven cases take about two days on one key.
1. **Make the agent follow the dependency.** In the failures it stops at the
   alerting service or adopts a runbook's cause. Try a rule that, when a service
   errors, its callees are measured and searched before a hypothesis is formed.
   Judge it on new simulator seeds that were not used while writing it.
2. **Repeat runs.** One run per case cannot separate skill from chance.
3. **Sign-in for the live UI**, or keep live investigation API-only and say so.
4. Show a browser-generated simulation's audit without a local run, only if it can
   reuse the Python rules rather than copy them.

## Do not

- Edit the frozen M9 files (`scripts/audit_m9_6_immutable_paths.py` checks).
- Tune prompts on a case and then report that case as a result.
- Commit `.env` or put a key in an artifact.

## Spend

The ledger is `backend/evaluations/spend/ledger.jsonl`. Paid commands require
`ARGUS_SPEND_LEDGER` and stop before `ARGUS_BUDGET_USD`.
