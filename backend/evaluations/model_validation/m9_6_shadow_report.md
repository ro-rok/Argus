# ARGUS M9.6 Model Shadow Comparison Report -- REAL-INC-004/005

**Model validation shadow result -- not a new M7 baseline.**

Same-evidence comparison over the 2 new M9.6 real incidents (chaos-002 latency/timeout degradation, chaos-003 resource-pressure/saturation), comparing production Llama (groq/llama-3.3-70b-versatile) against gpt-oss-120b (groq) and GPT-5.5 (openai) on byte-identical evidence per case. Additive to, never a replacement for, M9.3's 8-case model_validation_results.json.

## Model rows

| Role | Provider | Model ID | Family | Available | Skipped | Error | Mean latency (ms) | Evidence-ref valid rate | All-dims-correct rate |
|---|---|---|---|---|---|---|---|---|---|
| production | groq | llama-3.3-70b-versatile | llama | 2/2 | 0 | 0 | 1072 | 1.00 | 0.00 |
| gpt_oss | groq | openai/gpt-oss-120b | gpt-oss | 2/2 | 0 | 0 | 3530 | 0.50 | 0.50 |
| frontier | openai | gpt-5.5 | frontier | 2/2 | 0 | 0 | 21561 | 1.00 | 1.00 |
| llama_secondary | groq | llama-3.3-70b-versatile | llama | 0/2 | 2 | 0 | n/a | n/a | n/a |

## Skipped / errored rows (with reasons)

- `case-real-inc-004` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model
- `case-real-inc-005` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model

No leaderboard winner is claimed from two incidents. Evidence-ID validation is NOT loosened for any model -- a shortened/truncated evidence ID (e.g. gpt-oss-120b's observed obs-N truncation pattern in M9.3) is still recorded as invalid, never auto-normalized.

