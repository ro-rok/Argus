# Models, limits and cost

Code: `backend/app/providers/llm/routing.py`.

## Routes

| Task | Model | Fallback |
|---|---|---|
| Diagnosis (tools, hypothesis, validation) | `openai/gpt-oss-120b` | `qwen/qwen3.8-27b` |
| Light (triage, planning text, postmortem) | `openai/gpt-oss-20b` | `openai/gpt-oss-120b` |
| Semantic judge, local only | `gpt-6.1-terra` | escalates to `gpt-6.2-sol` when undecided |

Override with `ARGUS_MODEL_DIAGNOSIS`, `ARGUS_MODEL_DIAGNOSIS_FALLBACK`,
`ARGUS_MODEL_LIGHT`, `ARGUS_MODEL_LIGHT_FALLBACK`. A model not in the registry is
refused. The previous default, `llama-3.3-70b-versatile`, is gone from active
configuration and kept in historical run metadata.

The proprietary OpenAI models are **called from** a local machine. They do not run
on it.

## Behaviour

- A fallback is recorded as an event with its reason.
- A pinned model (evaluations, `diagnose --model`) has no fallback, so another
  model can never answer in its place.
- Per model: requests per minute, tokens per minute and per day. The defaults are
  10 requests and 8,000 tokens a minute, 200,000 tokens a day, taken from Groq's
  pages. Raise with `ARGUS_MODEL_LIMITS` on a paid tier.
- **The account's binding limit is one the code does not count:** Groq refused
  `gpt-oss-120b` at 100 requests a day per organisation (observed 2026-12-24),
  refilling at one every 14 minutes. A diagnosis uses 20 to 25, so about four a
  day. Groq's 429 is what enforces it.
- `ARGUS_LLM_MAX_CONCURRENCY` (2) and `ARGUS_LLM_MAX_WAIT_SECONDS` (120).
- A request the provider refuses (429 or 413) counts as a request, not as tokens.
- For a comparison that must use one model, set
  `ARGUS_MODEL_DIAGNOSIS_FALLBACK` to the primary, or pin with `--model`.
- `gpt-oss-20b` is asked for a JSON schema; its forced tool calls are rejected.
- Limits are **per process**. They do not protect an organisation quota shared by
  several processes; Groq's own 429 is the backstop.
- `ARGUS_SPEND_LEDGER` + `ARGUS_BUDGET_USD` stop paid calls before the cap.
- Each diagnosis records model calls, tokens and estimated cost.

`gpt-oss` returns one tool call per reply; the agent asks again within a round, up
to four calls.

## List prices used (USD per million tokens, checked 2026-12-24)

| Model | Input | Output |
|---|---|---|
| `openai/gpt-oss-120b` | 0.33 | 0.71 |
| `openai/gpt-oss-20b` | 0.17 | 0.36 |
| `qwen/qwen3.8-27b` (preview) | 0.80 | 4.00 |
| `gpt-6.1-terra` | 1.00 | 5.00 |
| `gpt-6.2-sol` | 2.00 | 10.00 |

Costs in this repository are token counts times these prices. They are estimates,
not invoices; check the provider dashboards for billed amounts.

## Retrieval

`ARGUS_RETRIEVAL_MODE=lexical` (default) is BM25 over the runbooks: no key, no
paid call. `hybrid_openai` adds OpenAI embeddings and is opt-in. The public site
makes neither call.

## Bring your own key

Off unless `NEXT_PUBLIC_ARGUS_BYOK_ENABLED=true`. In the debugger a visitor can
judge open claims with their own OpenAI key:

- the request goes from their browser to `api.openai.com`; Argus never receives it
- the key is held in component state only, never in storage, a URL, a log or an export
- models are limited to the two above, at most 20 claims, `store: false`
- they confirm before anything is sent and are told their account is charged
- there is no fallback to an owner key

A keyless preflight shows OpenAI accepts the cross-origin request. **A real call
from the browser with a key has not been tested.**
