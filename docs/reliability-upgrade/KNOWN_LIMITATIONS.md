# Known limitations

## Diagnosis

- The held-out set is 8 simulated cases from the same simulator the rules were
  developed with. It shows behaviour, not accuracy rates, and says nothing about
  other systems or fault types.
- One person designed the cases, the rules and the scorer.
- A confirmed cause still carries the model's own sentence about the mechanism.
  The checks require an observation of the failure among its citations; they
  cannot tell whether the wording (say, a phrase taken from a runbook) follows
  from that observation. Only the optional judge looks at that.
- A fault too small or too brief to pass the baseline thresholds is reported as
  no fault, even if it left a few error lines.
- With no comparison available (live providers without metrics), three different
  failing log lines are treated as a failure. The number is a judgement.
- The scorer's mechanism rule misses some wordings (`ERRATA.md`).
- Latency faults and CPU saturation are hard to tell apart without CPU metrics;
  the gated investigation can name the service and not the reason.
- The gated investigation adds two comparison tools. A against B therefore
  measures the whole design, not the prompt alone.
- The dependency walk relies on the declared topology. A dependency missing from
  it is never compared.
- The thresholds in `ARGUS_BASELINE_V1` were chosen by hand.
- Deterministic checks cannot settle whether a mechanism statement follows from
  its evidence. The optional judge does, and it is from the same vendor as the GPT
  models it judged.
- Triage still calls a model.
- The test suite defaults to the baseline investigation (`tests/conftest.py`),
  because older fixtures script its model calls. The gated path has its own tests.
- A service-level budget also applies to baseline investigations started through
  the service, though not through `argus_lab diagnose`.

## Frontend

- The previews reuse the current header, so "Start Investigation" and "Backend
  Unavailable" appear on them when no backend is running.
- The dependency map has a fixed layout for the four-service testbed.
- A generated sandbox run has no diagnosis, by design.
- Held-out runs are summarised in the workbench; their evidence is not published
  to the site.
- The workbench shows the first held-out set only, recorded before the second
  reliability pass. The second set is in `EVALUATION_REPORT.md`.
- Screen-reader and keyboard behaviour was built in and not audited with
  assistive technology.
- One browser test is timing-sensitive on a cold dev server (`TEST_REPORT.md`).

## Operations

- The limits in `../chaos-lab/SECURITY_AUDIT.md` still apply: one operator token,
  per-process limits, no full script CSP.
- The local `.env` `REDIS_URL` points at a host that no longer resolves.
- A proposed action's recovery check uses the alerting service and the 5xx rate
  when the model leaves those out, even if the action targets another service.
- Execution is simulated and ignores the action's target.
