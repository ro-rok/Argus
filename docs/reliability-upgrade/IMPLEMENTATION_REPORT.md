# Reliability and design upgrade: what changed

Branch `dev/reliability-design-upgrade`, from `f674da0` (tip of `dev/chaos-lab-debugger`).

## Diagnosis

The earlier investigation named the alerting service as the root cause and always
named one. A second, evidence-gated investigation now runs by default in the
service (`ARGUS_INVESTIGATION_MODE=baseline` restores the old one). Both are kept,
so they can be compared. The graph has the same nodes; the gated path changes what
they do.

| Step | Gated behaviour |
|---|---|
| Plan | No model call. |
| Gather | Compares the alerting service and each dependency on the path with its pre-fault baseline, using the service topology. Then up to 3 model-chosen calls. A second round, if needed, is deterministic and asks only for what is missing. |
| Hypothesis | One structured call. Every assertion (symptom, root, mechanism, dependency, consequence) must cite evidence. Unknown ids, or a component that is not exactly one service name, get one retry and then no answer. |
| Validation | No model call. Each causal link is checked against observations. |
| Outcome | Confirmed cause, plausible hypothesis, insufficient evidence, contradictory evidence, or no fault established. Missing evidence and recommended observations are listed. |
| Remediation | Proposed only for a confirmed cause. Still simulated and still needs human approval. |
| Postmortem | Written from the record, no model call. |

Rules that hold: a runbook or a deploy is not the incident; an empty or failed
call supports nothing; one reading is not a degradation; a baseline that was not
recorded is reported as unavailable.

**No future data.** The agent reads the bundle only up to its observation point.
Before/during/after analysis uses the fault times and lives only in the frontend
(`lib/experiments/retrospective.ts`), shown after ground truth is revealed.

**Bounds** per gated investigation: 2 rounds, 20 tool calls, 14 model calls,
90,000 input and 24,000 output tokens, 900 seconds, and no repeated query.

**Models.** `gpt-6-luna` and `gpt-6.1-terra` are in the registry for local
evaluation by explicit pin only; they cannot be set as a route, and the public
site calls no model. Qwen's answers without evidence references came from an
optional field; references are now required.

Versions: `ARGUS_GATED_V1`, `ARGUS_GATED_DIAGNOSIS_V1`, `ARGUS_GATED_PROMPT_V1`,
`ARGUS_BASELINE_V1`, `ARGUS_DEPENDENCY_PROBE_V1`, `ARGUS_CAUSAL_CHAIN_V1`,
`ARGUS_DIAGNOSIS_OUTCOME_V1`, `ARGUS_INVESTIGATION_BUDGET_V1`,
`ARGUS_HELDOUT_V1`, `ARGUS_HELDOUT_SCORE_V1`. Earlier contracts and recorded
runs are unchanged.

## Second reliability pass (2026-12-27)

Attack tests against the gate (`backend/tests/test_gate_adversarial.py`) found
three ways to get more than the observations allowed. All are fixed in the
deterministic checks; no prompt changed.

| Weakness | Now |
|---|---|
| Two 500s in a log **confirmed** a fault on a service whose baseline comparison was normal, which would allow remediation on a healthy system | Failing log lines add to a measured failure, are ignored against a normal measurement, and count alone only with 3 different lines where nothing was measured |
| A confirmed mechanism could be cited from a runbook, an empty or failed search, or a healthy reading | The mechanism needs an observation of the failure in its citations, else the cause is only plausible |
| One unrelated log line from a dependency counted as having observed it, letting the alerting service be confirmed | Only a comparison or a recorded call counts |

Already in place and unchanged: abstention, dependency tracing, and the rule that
runbooks, empty searches and failed calls establish no causal link.

**Feature scope is frozen after this pass.**

## Frontend

Five previews under `/design-preview`, plus `/design-preview/failures`. They share
`lib/design-preview/` (data and logic) and `components/design-preview/` (shell
and parts). E, the Engineering Showcase, is the homepage
(chosen 2026-12-27); the earlier homepage is at `/recorded-run`. See `DESIGN_COMPARISON.md`.

Two visible changes to the current pages:

- Three published experiments each gain a run, `b-gpt-6-luna-1`. The run shown
  by default there is unchanged (`eval-4`).
- The service map accepts written marks. It shows none unless given some.

In showcase mode `/design-preview` is redirected like the other hidden pages; only
the Showcase is public, at `/`.

## Not done

- Only E replaced a current page, on your decision. The rest stay previews.
- The gated investigation has run against real MongoDB (`LIVE_CHECK.md`), not
  against real Redis or a running testbed.
