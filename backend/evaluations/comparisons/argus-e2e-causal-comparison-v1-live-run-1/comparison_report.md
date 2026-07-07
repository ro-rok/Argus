# Argus Structured Causal Comparison — `argus-e2e-causal-comparison-v1-live-run-1`

**This is a paired structured-output comparison against the historical V1 baseline incidents (`argus-e2e-baseline-v1-live-run-1`). It is NOT a replacement baseline, NOT a corrected V1 baseline, NOT the new official baseline, and NOT an unbiased holdout evaluation.**

## Identity

- **Comparison run ID:** argus-e2e-causal-comparison-v1-live-run-1
- **Evaluator version:** ARGUS_E2E_CAUSAL_COMPARISON_V1
- **Compared against (historical baseline):** argus-e2e-baseline-v1-live-run-1
- **Adapter rules version:** ARGUS_CAUSAL_ADAPTER_V1
- **Adapter rules hash:** 3abdc3076ba9aa7315822b2e89d18f6b892dbac5c0f161bd83bb466002ace155
- **Is baseline:** False
- **Baseline locked:** False
- **Incident count:** 25
- **V1 scored incident count:** 24
- **V1 evaluation error count:** 1

## Historical V1-compatible metrics (unchanged V1 scorer/normalizer)

- **V1 free-text Root-cause Hit@1:** 37.50%
- **V1 Category Hit@1:** 54.17%
- **Retrieval Hit@2:** 91.67%
- **V1 unresolved free-text predictions:** 14

## Structured causal adapter metrics (new, evaluation-only)

- **Structured causal Root-cause Hit@1:** 37.50% (scored_incident_count=24)
- **Structured unresolved count:** 12
- **Ambiguous count:** 1
- **Invalid/degraded count:** 0
- **Field-completeness rate:** 91.67%
- **Evidence-reference structural validity (grounded rate):** 95.83%
- **Per-field availability:**
  - component: 100.00%
  - mechanism: 100.00%
  - trigger: 91.67%
  - dependency: 66.67%
  - consequence: 100.00%

## Paired analysis

| Category | Count |
|---|---|
| both_correct | 4 |
| both_wrong | 2 |
| evaluation_error_excluded | 1 |
| structured_invalid_or_degraded | 0 |
| structured_unresolved | 8 |
| v1_correct_structured_wrong | 5 |
| v1_unresolved_structured_resolved | 5 |
| v1_wrong_structured_correct | 0 |

Structured predictions are never silently substituted for V1 predictions -- both are
reported, incident by incident, in `paired_analysis.json`.

## Confidence

- **Historical modal confidence (context):** 0.55 on 23/24 scored incidents (`argus-e2e-baseline-v1-live-run-1`)
- **Unique confidence values in this comparison run:** 20
- **Modal confidence value / percentage:** 0.707 / 12.50%
- **Confidence variance:** 0.0134
- **Per-component variance:**
  - ambiguity_penalty: 0.0191
  - citation_coverage: 0.0496
  - evidence_agreement: 0.0011
  - final_confidence: 0.0134
  - grounding_penalty: 0.0100
  - missing_evidence_penalty: 0.2483
  - missing_fields_penalty: 0.0000
  - retrieval_support: 0.0801
  - tool_success_rate: 0.0000
- **Per-component missing rate:**
  - ambiguity_penalty: 4.00%
  - citation_coverage: 4.00%
  - evidence_agreement: 4.00%
  - final_confidence: 4.00%
  - grounding_penalty: 4.00%
  - missing_evidence_penalty: 4.00%
  - missing_fields_penalty: 4.00%
  - retrieval_support: 4.00%
  - tool_success_rate: 4.00%
- **Confidence separation (V1-correct vs V1-incorrect):** true_mean=0.6034 false_mean=0.6128 gap=-0.0093
- **Confidence separation (grounded vs ungrounded structured output):** true_mean=0.6180 false_mean=0.4083 gap=0.2097

## Same-25 limitation

**These are the same 25 incidents already inspected during development of the V1 contract
and this structured-causal pass. This run is valid for paired engineering comparison only.
It is NOT an unbiased estimate of generalization. Adapter rules were frozen and hashed
before this run executed and must not be tuned after inspecting these results under this
same evaluator version -- any rule change requires a new evaluator version and a fresh run.
Future external claims about structured-causal accuracy require an untouched holdout
dataset or newly-generated chaos incidents, neither of which this run provides.**

