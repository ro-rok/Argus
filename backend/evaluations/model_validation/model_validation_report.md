# ARGUS M9.3 Model Validation Report

**Model validation shadow result -- not a new M7 baseline.**

Bounded showcase study over 8 frozen cases (REAL-INC-001/002/003 + 5 representative M7 golden incidents), comparing the production model path against an OpenAI frontier model and gpt-oss-120b (via the already-configured Groq provider path). Every model received byte-identical evidence for a given case (see MODEL_VALIDATION_INPUT_V1 input_sha256 binding).

## Model rows

| Role | Provider | Model ID | Family | Available | Skipped | Error | Mean latency (ms) | Mean field completeness | Evidence-ref valid rate | Suite A all-dims-correct rate |
|---|---|---|---|---|---|---|---|---|---|---|
| production | groq | llama-3.3-70b-versatile | llama | 8/8 | 0 | 0 | 1068 | 1.00 | 1.00 | 0.00 |
| gpt_oss | groq | openai/gpt-oss-120b | gpt-oss | 8/8 | 0 | 0 | 2619 | 1.00 | 0.50 | 0.33 |
| frontier | openai | gpt-5.5 | frontier | 8/8 | 0 | 0 | 15942 | 1.00 | 1.00 | 0.00 |
| llama_secondary | groq | llama-3.3-70b-versatile | llama | 0/8 | 8 | 0 | n/a | n/a | n/a | n/a |

## Skipped / errored rows (with reasons)

- `case-real-inc-001` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model
- `case-real-inc-002` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model
- `case-real-inc-003` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model
- `case-golden-inc-001` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model
- `case-golden-inc-002` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model
- `case-golden-inc-003` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model
- `case-golden-inc-012` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model
- `case-golden-inc-021` / `llama_secondary`: status=skipped, reason=not_distinct_from_production_path: the configured production model IS this Llama model

