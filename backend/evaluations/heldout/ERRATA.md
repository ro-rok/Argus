# Held-out errata

The cases, scoring rules and scorer are unchanged since commit 23a11f0.

## 1. Configuration A was run under configuration B's budget (2026-12-26)

The diagnosis command applied the new per-investigation budget (14 model calls)
to both configurations. The earlier investigation never had that limit. It
stopped `heldout-08` in configuration A (`a-gpt-6-luna-1`, `BudgetExhausted:
model_call_limit`), which is kept in `results/failures.jsonl`.

The command now applies the budget to the gated investigation only, and that one
case was run again. The seven configuration A runs that had already finished
used 9 model calls each, under the limit, so it could not have changed them.

## 2. The mechanism rule misses some wordings (found 2026-12-26, not changed)

`score.py` classes a mechanism by frozen word patterns. These correct answers
use wording no pattern matches, so they are counted as wrong mechanisms:

| Run | Case fault | Mechanism written |
|---|---|---|
| `b-gpt-6-luna-1` heldout-03 | network latency | "Gateway calls to product-catalog-service are timing out after 5000 ms." |
| `b-gpt-6-luna-2` heldout-02 | network latency | "Payment-service calls are timing out after approximately 3000 ms." |
| `b-gpt-6.1-terra-1` heldout-01 | dependency failure | "Intermittent connection failures on checkout-service calls to payment-service." |
| `b-gpt-6.1-terra-1` heldout-07 | dependency failure | "Gateway could not establish successful connections to checkout-service." |

Published counts are those of the frozen rule. This list is a reading by hand,
not a rescore. A later protocol version should widen the patterns.
