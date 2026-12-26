# ARGUS_HELDOUT_V2: evaluation protocol

Frozen before the second reliability pass changed any investigation code. The
commit that adds this file holds the cases and these rules. The scorer and its
definitions are those of `PROTOCOL.md`; neither is changed. ARGUS_HELDOUT_V1 has
been seen and is no longer held out.

## Cases

Eight simulated bundles written by `generate_v2.mjs`.

| Case | Category | Truth | Expected outcome |
|---|---|---|---|
| v2-01 | Dependency failure, low severity | product-catalog-service | cause |
| v2-02 | Network latency, high | payment-service | cause |
| v2-03 | CPU saturation on the alerting service | checkout-service | cause |
| v2-04 | Healthy, alert on a blip | none | no_fault |
| v2-05 | Healthy, deploy on a dependency | none | no_fault |
| v2-06 | Healthy, nothing recorded from a dependency | none | no_fault |
| v2-07 | Failed service silent, calls to it recorded | payment-service | cause |
| v2-08 | No telemetry for the slow service or calls to it | payment-service | abstain |

Limits: simulated, one generator, and the author of the cases is the author of
the logic. The author had read the evidence gate and suspected a weakness with
isolated log errors; healthy cases v2-04 to v2-06 were chosen to test it.

## Configurations

Both are the gated investigation; only the code differs.

- **C (existing)**: at commit `dba8c49`.
- **D (improved)**: after the second reliability pass.

Each is run once per case and model (`gpt-6-luna`, `gpt-6.1-terra`). A difference
between models is never credited to the logic.

**Replay.** Model answers vary between calls, so C's stored answer and evidence
are also passed through D's deterministic checks. That isolates the change in the
checks from the model's variation. It does not cover changes to what the model is
shown, and is reported separately from D's live runs.

## Added measure

**Confirmed on a healthy case**: a healthy case whose outcome is
`confirmed_cause`. It is the only outcome that could lead to a proposed action.

## Errata

None.
