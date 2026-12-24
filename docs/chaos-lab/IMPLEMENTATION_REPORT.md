# Implementation report

Branch `dev/chaos-lab-debugger`, based on `main` at `8e67040`. Test results are in
`TEST_REPORT.md`, model results in `EVALUATION_REPORT.md`, gaps in
`KNOWN_LIMITATIONS.md`.

"Verified" means a test or an observed run covers it. It does not mean it has been
deployed: nothing was.

## Implemented and verified

| Area | What | Where |
|---|---|---|
| Leakage repair | New versioned prompt without the answer; old prompt kept; older results labelled as potentially contaminated | `causal_prompt_v4.py`, `frontend/lib/contamination.json` |
| Retrieval | BM25 by default, no key or paid call; OpenAI hybrid is opt-in | `retrieval_router.py` |
| Models | Task routing on Groq, recorded fallbacks, pinned evaluations, limits, spend cap | `providers/llm/routing.py`, `groq.py` |
| Experiment format | `ARGUS_EXPERIMENT_V1` with digests; answer files unreadable by the agent | `argus_lab/bundle.py` |
| Capture | Inject, observe, remove, recover, export, tear down | `argus_lab/capture.py`, `chaos/controller/` |
| CI capture | Keyless, read-only, pinned actions; 3 of 3 scenarios completed | `.github/workflows/chaos-capture.yml` |
| Replay | Metrics, logs and deploys from a bundle, isolated per run, no future data | `argus_lab/replay.py`, `run_context.py` |
| Simulator | Seeded, four scenarios, logs and metrics from the same requests | `frontend/lib/experiments/simulate.ts` |
| Claim audit | Five verdicts; empty, failed and runbook items cannot support a claim | `argus_lab/audit.py` |
| Semantic judge | Local, OpenAI, escalates when undecided | `argus_lab/judge.py` |
| Interface | Overview, library, telemetry with playback, logs, debugger, run comparison, record, chaos lab | `frontend/app/experiments`, `app/chaos`, `components/experiments` |
| API access | Closed unless enabled; operator token; input bounds and submission limits | `api/access.py` |
| Security headers | Frame, content-type, referrer and permissions headers | `frontend/next.config.ts` |
| Dependencies | Next.js 16.5.3 | `frontend/package.json` |

## Implemented, not verified

- The own-key judge in the browser: tested with a stubbed request, never with a
  real key.
- The protected API with real MongoDB and Redis.
- Behaviour on Vercel and Render.
- The fixes for triage, limiter accounting and prompt size: unit tested; the
  agent has not been evaluated with them.

## Proposed, not built

- A rule that makes the agent examine a failing service's callees before forming a
  hypothesis.
- Repeated runs and new simulator seeds as a held-out set.
- Sign-in for live investigation in the interface.
- A drawn evidence graph for experiment runs.

## Blocked or waiting for you

- Evaluating the current code and diagnosing the real captures: blocked by
  Groq's daily request limit.
- Changing repository visibility and deploying: yours to do.
- Git history carries your personal commit email. Changing it needs a history
  rewrite, which was not done.

## Decisions worth knowing

- **One evidence implementation.** The audit exists only in Python. The browser
  shows its output rather than copying the rules.
- **The loader enforces the split.** The agent path cannot open ground truth, so
  a badly written bundle cannot leak it.
- **Recorded by default.** A visitor needs no backend, database or model.
- **A sequential model is asked again.** `gpt-oss` answers one tool call at a
  time; without this each investigation had three observations.
