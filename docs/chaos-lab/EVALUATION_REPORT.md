# Evaluation report

Dates: 2026-12-23 to 26. Each case was run once per configuration. These are
observations, not a benchmark.

## Summary

The current code, seven cases, one diagnosis model (`eval-4`):

- **Root-cause service right in 5 of the 6 cases with a fault**: all three real
  captures and two of three simulations. Network latency was missed.
- **The healthy case was a false positive.** It also had the highest stated
  confidence (0.37; the correct answers were 0.11 to 0.26).
- **Being right is not the same as showing it.** The claim audit found cited
  evidence for the root cause in 2 of the 5 correct answers.
- **Explanations are weak.** Of 12 claims about why something happened that went
  to the semantic judge, it accepted 1.

Six cases with a fault, on a four-service testbed, run once, is too few to call
this an accuracy.

## How runs are scored

The named symptom and root-cause services are compared with the injected fault by
exact match. The mechanism is not scored by rule. The claim audit checks whether
cited evidence can support each claim; claims it cannot settle go to
`gpt-6.1-terra`, and to `gpt-6.2-sol` if that is undecided.

## Current code (`eval-4`)

`gpt-oss-120b` for diagnosis, `gpt-oss-20b` for triage, no fallback in any run.

| Case | Source | Truth | Named | Result | Root-cause claim | Judge on why-claims |
|---|---|---|---|---|---|---|
| Payment process killed | capture `4100811c` | payment | payment | right | unsupported | 0 of 1 |
| Catalog CPU pressure | capture `7541bd61` | product-catalog | product-catalog | right | unsupported | 0 of 2 |
| Payment latency | capture `a68d857c` | payment | payment | right | supported | 1 of 2 |
| Dependency failure | simulated | payment | payment | right | supported | 0 of 2 |
| CPU saturation | simulated | product-catalog | product-catalog | right | unsupported | 0 of 2 |
| Network latency | simulated | payment | checkout | wrong | unsupported | 0 of 1 |
| Healthy | simulated | none | checkout | false positive | unsupported | 0 of 2 |

The alerting service was named correctly in all seven. No run proposed an action.
In the healthy case the note explaining that choice called the spike a likely
transient anomaly, while the structured answer still named a service and a cause.
About $0.03 and 10 to 15 minutes a case; most of that time is waiting on Groq's
rate limits.

Reading the stated mechanisms against the injected faults (a reading, not a
score): the three captures describe connection errors, CPU saturation and a call
timeout, which is what was injected. The simulated CPU run again adopted "fuzzy
matching on search requests" from a runbook, with nothing observed to support it.

Why the unsupported verdicts on correct answers: the claim cited a runbook or an
empty search, or a single metric reading with no baseline to compare against.

The simulated dependency case was used while writing the investigation guidance,
so it is a development case. The captures were not, but two of them share its
shape (a fault in `payment-service` seen from checkout), so they are not a
held-out test of that guidance either.

## Earlier runs, simulated cases (`eval-1`)

One tool call per round, no fallback used, triage failing (see below).

| Case | Truth | Named | Result | Judge on open claims |
|---|---|---|---|---|
| Dependency failure | payment | checkout | wrong | unsupported, contradicted |
| Network latency | payment | checkout | wrong | 3 unsupported |
| CPU saturation | product-catalog | product-catalog | right | unsupported |
| Healthy | none | checkout | false positive | 2 unsupported |

The CPU case got the service right and the reason wrong: it took "fuzzy matching
on the catalog" from a runbook, with nothing observed to support it.

About $0.02 and 5 to 6 minutes a case.

## Intermediate runs

| Run | Case | What changed | Result |
|---|---|---|---|
| `groq-routed-1` | Dependency | first routed models | named payment, citing only runbooks, so unsupported |
| `groq-routed-2` | Dependency | second attempt | named checkout |
| `eval-2` | CPU | up to 4 tool calls a round | right service, reason still unsupported; 6 observations instead of 3 |

The dependency case was used while writing the investigation guidance, so it is a
development case and says nothing about generalisation.

## Runs that were discarded or did not happen

**`eval-3` (seven cases).** My rate limiter counted refused requests as used
tokens. It then treated `gpt-oss-120b` as exhausted and handed the final steps to
`qwen/qwen3.8-27b`. The results mix two models, so they are not in the
repository; the delivery archive holds them under `discarded-runs/`. `qwen`
returned long prose values and no evidence references.

**First attempt at `eval-4`.** Every case failed: Groq allows 100 requests a day
per model per organisation on this account, and a diagnosis uses about 20 to 25.
The cases were run again once the quota had refilled.

## Faults found by evaluating

| Fault | Effect | Status |
|---|---|---|
| Prompt named the answer | three recorded results contaminated | new prompt version; results labelled |
| Capture alert said "without CPU pressure" | gave away the fault | stripped and tested; capture redone |
| Sequential model asked only once a round | 3 observations per run | fixed |
| `gpt-oss-20b` forced tool call rejected | triage silently returned defaults in every run above | fixed; triage classified all seven `eval-4` alerts |
| Refused requests counted as tokens | slow runs, unwanted fallback | fixed and tested |
| Prompt over the request limit | no answer on real captures | log lines shortened; all three captures answered in `eval-4` |

## Older recorded investigations

Five records from the earlier system, re-audited from stored output without a new
model call. REAL-INC-002, 003 and 004 used the prompt that named the answer.
REAL-INC-003 is the only recorded pass and is one of them, so **there is no
independent successful evaluation** among the five.

## Cost

Token counts times list prices, from the spend ledger:

| Model | Estimated USD |
|---|---|
| `gpt-oss-120b` | 0.612 |
| `qwen3.8-27b` | 0.154 |
| `gpt-6.1-terra` | 0.048 |
| `gpt-oss-20b` | 0.023 |
| `gpt-6.2-sol` | 0.015 |
| **Total** | **0.852** of the $2.00 authorised |

The OpenAI part (about $0.06) is billed. Groq's error messages describe the
account as the `on_demand` tier with free-tier limits, so its part is probably
not billed; check the dashboard. A few small diagnostic calls are not in the
ledger.

## To run more

About four cases fit per model per organisation per day. From `backend/`, once per
case, with a new run name:

```bash
MONGODB_URI= REDIS_URL= ARGUS_MODEL_DIAGNOSIS_FALLBACK=openai/gpt-oss-120b ARGUS_SPEND_LEDGER="$PWD/evaluations/spend/ledger.jsonl" ARGUS_BUDGET_USD=1.50 ../.venv/bin/python -m argus_lab diagnose ../experiments/sim-network-latency-payment-high-120-23 eval-5
```
