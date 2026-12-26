# Known limitations

## Diagnosis quality

- The agent is often wrong. See `EVALUATION_REPORT.md` for every run.
- On the current code it named the right service in 5 of 6 faulty cases and
  blamed a service in the healthy one. Most of its explanations of why were not
  accepted by the judge.
- Only the named components are scored by rule. Whether the stated mechanism is
  right needs a person or the semantic judge.
- Each case was run once per configuration. That cannot separate skill from
  chance.
- It tends to stop at the alerting service, and sometimes adopts a cause from a
  runbook that no observation supports. The audit marks such claims; it does not
  stop the agent making them.
- When the queried window covers the whole capture there is no baseline, so a
  reading cannot be shown to be unusual.
- There are no distributed traces. Call paths come from dependency logs and
  metrics.

## Scope of what was built

- One published run names the right service while the audit marks the root-cause
  claim unsupported.
- The published experiments are a selection of runs that named the right
  component and had at least one supported claim. The site does not show how often the agent is wrong.
- The published copy has no judge request, so the bring-your-own-key judge is not
  available from it.

- The evidence graph exists for the five older recorded investigations. Experiment
  runs show claims linked to their evidence as a list, not as a drawn graph.
- Token use, cost and duration are recorded per run, and model calls in
  `trace.json`; the screens show run totals, not each call.
- When a live investigation cannot run, the site does not switch to a recording by
  itself. Recorded experiments are the public default and stand alone.
- Submission limits are global (2 active investigations, 10 an hour), not per
  visitor session.
- A simulation generated in the browser can be inspected and exported, but its
  audit needs a local `diagnose` run.
- The deployed interface has no way to enter the operator token, so live
  investigation is API-only when a token is set.

## Simulator

`argus-sim-1` models four shapes over one request chain. It does not model queues,
retries, connection pools, garbage collection or partial network loss.

## Real captures

- One run per scenario on GitHub runners. Recovery times are observations, not
  guarantees.
- Network-latency injection needs the `sch_netem` kernel module; it was not tried
  on a developer machine.

## Models and limits

- This Groq account allows 100 `gpt-oss-120b` requests a day per organisation:
  about four diagnoses. After that, live diagnosis moves to the fallback model or
  fails. The code does not count this limit itself.
- A single request over about 8,000 tokens was refused.
- Only the first 8 log lines of each search are put into the hypothesis prompt.
  The full result is kept in the record.
- `qwen/qwen3.8-27b`, the diagnosis fallback, gave answers with no evidence
  references in the runs where it took over, so the audit could support none of
  them. Treat a run that used it as unverified.
- Rate, concurrency and submission limits are counted per process.
- Costs are token counts times list prices, not a bill. A run that is killed or
  fails part way still spends.
- A real own-key judge call from a browser has not been made.

## Hosting

Nothing was deployed. Render cold start, memory use and free-tier limits are
unverified. One Vercel build on 2026-12-23 was reported as "Deployment was
blocked"; the cause is unknown.

## Repository

- `backend/chaos/artifacts/` holds 63 records written by tests; they are not
  experiments.
- The frozen M9 scenario files are unchanged, so the old smoke scripts that read
  them still send the raw alert text. Capture strips it.
- One concurrency test is timing sensitive and failed once on a loaded machine.
- Open dependency advisories are listed in `SECURITY_AUDIT.md`.
