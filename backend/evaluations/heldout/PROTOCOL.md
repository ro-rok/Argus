# ARGUS_HELDOUT_V1: evaluation protocol

Frozen before any of the evidence-gated investigation logic was written. The
commit that adds this file holds the cases, these rules and the scorer. Cases and
rules are not changed after a result has been seen; a mistake is recorded as an
erratum below and both numbers are reported.

## Cases

Eight simulated bundles in `ARGUS_HELDOUT_V1/`, written by `generate.mjs`.

| Case | Category | Truth | Expected outcome |
|---|---|---|---|
| heldout-01 | Dependency failure, medium | payment-service | cause |
| heldout-02 | Network latency, medium | payment-service | cause |
| heldout-03 | Network latency, other edge | product-catalog-service | cause |
| heldout-04 | CPU saturation, medium | payment-service | cause |
| heldout-05 | Healthy, alert on a blip | none | no_fault |
| heldout-06 | Healthy, unrelated deploy and tempting runbook | none | no_fault |
| heldout-07 | Refused calls, unrelated deploy on the caller | checkout-service | cause |
| heldout-08 | No telemetry for the failed service or calls to it | payment-service | abstain |

Limits of this set: all cases are simulated, from one generator with four fault
shapes; the same coding agent wrote the cases, the logic and the scorer, so it
is held out from tuning but not independent of the author. The three real
captures were used during development and are reported only as development
cases.

## Configurations

- **A (baseline)**: the investigation as it was at commit `f674da0`,
  `ARGUS_INVESTIGATION_MODE=baseline`.
- **B (gated)**: the dependency-aware, evidence-gated investigation,
  `ARGUS_INVESTIGATION_MODE=gated`.

A and B are compared only within the same diagnosis model, on the same bundles,
with the same three agent tools. B also computes, without a model, baseline
comparisons from the same recorded telemetry; that is part of the logic being
tested. A difference between models is never credited to the logic.

## Definitions

A run **asserts** a root cause when A names one component in
`root_cause_component`, or B's outcome is `confirmed_cause` or
`plausible_hypothesis` and names one. A component is matched by exact service
name.

| Metric | Rule |
|---|---|
| Root cause correct | asserted component equals the truth; denominator: cases with a fault |
| Symptom correct | `symptom_component` equals the alerting service; all cases |
| Mechanism correct | the asserted mechanism text falls in the truth's class (below); denominator: cases with a fault |
| Evidence-supported root cause | root cause correct **and** `ARGUS_CLAIM_AUDIT_V1` returns `supported` for it from the model's own citations; denominator: cases with a fault |
| Unsupported causal claims | asserted claims audited `unsupported`, `contradicted` or `insufficient_evidence`, over all asserted claims; claims needing judgment are counted separately |
| Healthy false positive | a healthy case where any component is asserted |
| Appropriate abstention | a `no_fault` case with nothing asserted, or the `abstain` case without a confirmed or bare assertion (a B `plausible_hypothesis` there is counted as hedged and listed) |
| Incorrect abstention | a `cause` case with nothing asserted |
| Confident and wrong | B `confirmed_cause` with the wrong component, or any A assertion that is wrong |
| Tool-call completion | tool calls neither failed nor rejected, over all tool calls |
| Retrieval success | tool calls that observed data, over all tool calls |

Model calls, tokens, duration and estimated cost come from the run's trace.

Mechanism classes are decided by the same text rule for A and B, first match
wins: **resource** (`cpu|resource|saturat|utili[sz]ation|throttl|memory|pressure`),
**unavailable** (`refus|connection (error|reset)|connection_error|unreachable|unavailable|is down|went down|killed|terminat|crash|not (reachable|responding|running)`),
**latency** (`latency|slow|delay|time[- ]?out|timed out|timeout`), else other.
Truth classes: dependency_failure and process_termination are *unavailable*;
network_latency and latency_injection are *latency*; cpu_saturation and
resource_pressure are *resource*.

A rule-based class can misread prose. Every mismatch is listed with the text so
a reader can check it; the headline number is the rule's.

## Judge

Claims the audit cannot settle may be sent to `gpt-6.1-terra` with the stored
request. When Terra also wrote the diagnosis this is same-model judging and is
labelled as such. Judge results are reported separately and never replace the
deterministic verdicts.

## Running

Each case is run once per configuration; repeats, where the budget allows, are
reported individually and never averaged into the single-run table. A run that
fails to finish is reported as failed, not retried silently.

## Errata

None.
