# Model usage and cost

Source: `backend/evaluations/spend/ledger.jsonl`, one line per call, retries and
fallbacks included. **All figures are estimates at list prices. Actual billing
was not checked** and is not visible from this machine. Groq calls were made on
the free tier.

| | USD (estimated) |
|---|---|
| Authorised in total | 2.00 |
| Ledger before this work | 0.8515 |
| This work | 0.6630 |
| **Ledger total** | **1.5145** |
| Unused | 0.4855 |

Earlier sessions reported a few diagnostic calls that the ledger did not record,
so treat the unused amount as smaller than shown. A working cap of $1.90 was
enforced in code.

## This work, by model (calls dated 2026-12-26)

| Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|
| `gpt-6.1-terra` (evaluation and judge) | 150 | 208,286 | 45,164 | 0.4341 |
| `openai/gpt-oss-120b` | 134 | 310,120 | 81,312 | 0.1601 |
| `gpt-6-luna` | 178 | 268,336 | 82,999 | 0.0683 |
| `gpt-6.2-sol` (judge escalation) | 5 | 5,392 | 675 | 0.0175 |
| `qwen/qwen3.8-27b` (compatibility check) | 4 | 5,100 | 1,415 | 0.0097 |
| `openai/gpt-oss-20b` | 1 | 279 | 1,049 | 0.0004 |

The date filter can include a few calls made earlier the same day, so the rows
add to slightly more than "this work".

## Prices used

Luna $0.10 in and $0.50 out, Terra $1 and $5, per million tokens, from
third-party listings. Check them against OpenAI's page before relying on them.

No public page calls a model on the owner's account.
