# Evaluation report

Dates: 2026-12-23 and 24. Each case was run once. These are observations, not a
benchmark.

## Summary

- On the four simulated cases, `gpt-oss-120b` named the right root-cause service
  once, named the wrong one twice and blamed a service in the healthy case.
- No claim in those runs about *why* it happened was accepted by the semantic
  judge.
- **The current code has not been measured.** The run that would have done so was
  stopped by Groq's daily request limit.
- **No real capture has a usable diagnosis.**

## How runs are scored

The named symptom and root-cause services are compared with the injected fault by
exact match. The mechanism is not scored by rule. The claim audit checks whether
cited evidence can support each claim; claims it cannot settle go to
`gpt-6.1-terra`, and to `gpt-6.2-sol` if that is undecided.

## Simulated cases, `gpt-oss-120b` (`eval-1`)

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

## Later runs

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
repository; the delivery archive holds them under `discarded-runs/`. What they
showed, without being a score:

- `qwen` returned long prose values and no evidence references.
- Two real captures produced no claims because the prompt was too large.
- The `gpt-oss` tool calls did reach `payment-service` connection errors and
  timeouts that `eval-1` never looked at.

**`eval-4` (seven cases, one model).** Every case failed. Groq allows 100
requests a day per model per organisation on this account, and a diagnosis uses about 20
to 25.

## Faults found by evaluating

| Fault | Effect | Status |
|---|---|---|
| Prompt named the answer | three recorded results contaminated | new prompt version; results labelled |
| Capture alert said "without CPU pressure" | gave away the fault | stripped and tested; capture redone |
| Sequential model asked only once a round | 3 observations per run | fixed |
| `gpt-oss-20b` forced tool call rejected | triage silently returned defaults in every run above | fixed, confirmed by one live call |
| Refused requests counted as tokens | slow runs, unwanted fallback | fixed and tested |
| Prompt over the request limit | no answer on real captures | log lines shortened; not re-run |

## Older recorded investigations

Five records from the earlier system, re-audited from stored output without a new
model call. REAL-INC-002, 003 and 004 used the prompt that named the answer.
REAL-INC-003 is the only recorded pass and is one of them, so **there is no
independent successful evaluation** among the five.

## Cost

Token counts times list prices, from the spend ledger:

| Model | Estimated USD |
|---|---|
| `gpt-oss-120b` | 0.386 |
| `qwen3.8-27b` | 0.154 |
| `gpt-6.1-terra` | 0.023 |
| `gpt-oss-20b` | 0.016 |
| `gpt-6.2-sol` | 0.003 |
| **Total** | **0.582** of the $2.00 authorised |

The OpenAI part (about $0.03) is billed. Groq's error messages describe the
account as the `on_demand` tier with free-tier limits, so its part is probably
not billed; check the dashboard. A few small diagnostic calls are not in the
ledger.

## To finish the evaluation

With a fresh quota, about four cases fit per organisation per day. From
`backend/`, once per case:

```bash
MONGODB_URI= REDIS_URL= ARGUS_MODEL_DIAGNOSIS_FALLBACK=openai/gpt-oss-120b ARGUS_SPEND_LEDGER="$PWD/evaluations/spend/ledger.jsonl" ARGUS_BUDGET_USD=1.50 ../.venv/bin/python -m argus_lab diagnose ../experiments/sim-network-latency-payment-high-120-23 eval-4
```
