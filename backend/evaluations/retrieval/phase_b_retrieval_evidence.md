# Phase B Retrieval Evidence Report

Not a new benchmark -- an exploratory evidence report showing how the existing, unmodified M6 hybrid retrieval path (RRF fusion of Atlas-style vector + lexical ranks) surfaces the Phase B showcase corpus.

Corpus: 36 total candidate documents (10 Phase B retrieval-eligible).

## Query: `checkout payment dependency failure`

_Broad symptom+dependency phrase; expect checkout/payment runbooks and the dependency map to surface._

**Assessment:** Expected/useful. phase-b-checkout-service-runbook ranks #0, phase-b-payment-service-runbook #2, phase-b-dependency-map #4 -- three of five top-k hits are Phase B, interleaved with the pre-existing M6 chunks covering the same topic.

| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |
|---|---|---|---|---|---|---|---|---|
| 0 | phase-b-chunk-0036045d0ee2ef5e | checkout-service: phase-b-checkout-service-runbook | checkout-service | 0.985 | 1 | 0 | runbook | True |
| 1 | chunk-59e63d5d57a5b5ee | checkout-service: Payment Dependency Timeout Handling | checkout-service | 0.970 | 0 | 2 | runbook | False |
| 2 | phase-b-chunk-53e08a5c35be633a | payment-service: phase-b-payment-service-runbook | payment-service | 0.939 | 3 | 1 | runbook | True |
| 3 | chunk-c60609a3d4c519cd | shared: Services: cart-service, checkout-service, payment-service, product-catalog-service, shipping-service, support-assistant-service. | shared | 0.864 | 6 | 3 | architecture | False |
| 4 | phase-b-chunk-2af67815104d3438 | shared: phase-b-dependency-map | shared | 0.864 | 5 | 4 | architecture | True |

## Query: `payment-service unavailable`

_Expect the payment-service runbook and observability guide (connection_error semantics)._

**Assessment:** Partially expected. phase-b-payment-service-runbook surfaces at #2 and phase-b-checkout-service-runbook at #4, but phase-b-observability-guide (which actually defines the connection_error/timeout vocabulary) does not appear in the top 5 -- M6's pre-existing 'Upstream Gateway Degradation' and 'Outbound Connection Pool Exhaustion' chunks outrank it. Failure case: a query phrased at the symptom level ('unavailable') does not reliably surface the doc that defines the underlying literal log vocabulary.

| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |
|---|---|---|---|---|---|---|---|---|
| 0 | chunk-59e63d5d57a5b5ee | checkout-service: Payment Dependency Timeout Handling | checkout-service | 0.939 | 1 | 3 | runbook | False |
| 1 | chunk-fb55a1eb1616088f | payment-service: Upstream Gateway Degradation | payment-service | 0.939 | 0 | 4 | runbook | False |
| 2 | phase-b-chunk-53e08a5c35be633a | payment-service: phase-b-payment-service-runbook | payment-service | 0.909 | 4 | 2 | runbook | True |
| 3 | chunk-88c874b990178847 | payment-service: Outbound Connection Pool Exhaustion | payment-service | 0.894 | 2 | 5 | runbook | False |
| 4 | phase-b-chunk-0036045d0ee2ef5e | checkout-service: phase-b-checkout-service-runbook | checkout-service | 0.879 | 7 | 1 | runbook | True |

## Query: `checkout 5xx spike`

_Alert-shaped phrasing; expect checkout-service runbook and incident-response playbook._

**Assessment:** Partially expected. phase-b-dependency-map ranks #0 (reasonable -- it directly discusses cross-service error propagation), but neither phase-b-checkout-service-runbook nor phase-b-incident-response-playbook appears in the top 5; the checkout-service runbook does not use the literal phrase '5xx' or 'spike'. Failure case: alert-shaped short queries favor whichever doc's vocabulary happens to overlap lexically, not necessarily the most operationally relevant one.

| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |
|---|---|---|---|---|---|---|---|---|
| 0 | phase-b-chunk-2af67815104d3438 | shared: phase-b-dependency-map | shared | 0.926 | 5 | 0 | architecture | True |
| 1 | chunk-59e63d5d57a5b5ee | checkout-service: Payment Dependency Timeout Handling | checkout-service | 0.912 | 3 | 3 | runbook | False |
| 2 | chunk-88c874b990178847 | payment-service: Outbound Connection Pool Exhaustion | payment-service | 0.897 | 1 | 6 | runbook | False |
| 3 | chunk-f9a6308bcaa26810 | checkout-service: DB Connection Pool Exhaustion | checkout-service | 0.882 | 4 | 4 | runbook | False |
| 4 | chunk-2bb2b3931bc0c78d | cart-service: Bot Traffic / Thread Pool Exhaustion | cart-service | 0.882 | 0 | 8 | runbook | False |

## Query: `connection_error from checkout to payment`

_Exact log-field vocabulary; expect the observability guide to rank highly (it is the only doc using this literal token)._

**Assessment:** Not as expected -- this is the report's clearest failure case. phase-b-observability-guide (the only Phase B document containing the literal token 'connection_error') does not appear in the top 5 despite the query using that exact token; phase-b-payment-service-runbook (#1) and phase-b-checkout-service-runbook (#3) surface instead, alongside pre-existing M6 chunks. This mirrors the real lexical-vocabulary-gap limitation documented from REAL-INC-003 (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md): embedding-based similarity does not guarantee an exact literal token match ranks the document that defines it.

| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |
|---|---|---|---|---|---|---|---|---|
| 0 | chunk-59e63d5d57a5b5ee | checkout-service: Payment Dependency Timeout Handling | checkout-service | 0.957 | 0 | 3 | runbook | False |
| 1 | phase-b-chunk-53e08a5c35be633a | payment-service: phase-b-payment-service-runbook | payment-service | 0.942 | 4 | 0 | runbook | True |
| 2 | chunk-c60609a3d4c519cd | shared: Services: cart-service, checkout-service, payment-service, product-catalog-service, shipping-service, support-assistant-service. | shared | 0.884 | 7 | 1 | architecture | False |
| 3 | phase-b-chunk-0036045d0ee2ef5e | checkout-service: phase-b-checkout-service-runbook | checkout-service | 0.884 | 1 | 7 | runbook | True |
| 4 | chunk-88c874b990178847 | payment-service: Outbound Connection Pool Exhaustion | payment-service | 0.870 | 5 | 4 | runbook | False |

## Query: `circuit breaker behavior`

_Expect the dependency map (only Phase B doc discussing circuit-breaker policy)._

**Assessment:** Partially expected. phase-b-dependency-map appears at #2, behind two pre-existing M6 chunks ('Payment Dependency Timeout Handling', the shared service-map chunk) that also discuss circuit-breaker behavior in comparable depth -- the M6 corpus already covers this topic, so Phase B is additive rather than uniquely responsible for the hit here.

| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |
|---|---|---|---|---|---|---|---|---|
| 0 | chunk-59e63d5d57a5b5ee | checkout-service: Payment Dependency Timeout Handling | checkout-service | 0.985 | 0 | 1 | runbook | False |
| 1 | chunk-c60609a3d4c519cd | shared: Services: cart-service, checkout-service, payment-service, product-catalog-service, shipping-service, support-assistant-service. | shared | 0.955 | 1 | 2 | architecture | False |
| 2 | phase-b-chunk-2af67815104d3438 | shared: phase-b-dependency-map | shared | 0.955 | 3 | 0 | architecture | True |
| 3 | chunk-c6050a9ce51a21fb | checkout-service: A/B Test Config Issues | checkout-service | 0.864 | 4 | 5 | runbook | False |
| 4 | chunk-ff0f91c2f132f913 | checkout-service: Deploy Rollback | checkout-service | 0.758 | 13 | 3 | runbook | False |

## Query: `recovery verification after payment dependency outage`

_Expect the recovery-verification guide._

**Assessment:** Expected/useful. phase-b-recovery-verification-guide ranks #0 with the maximum fused score (1.000), and phase-b-payment-service-runbook also appears at #2.

| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |
|---|---|---|---|---|---|---|---|---|
| 0 | phase-b-chunk-db6f136140023764 | shared: phase-b-recovery-verification-guide | shared | 1.000 | 0 | 0 | runbook | True |
| 1 | chunk-59e63d5d57a5b5ee | checkout-service: Payment Dependency Timeout Handling | checkout-service | 0.955 | 1 | 2 | runbook | False |
| 2 | phase-b-chunk-53e08a5c35be633a | payment-service: phase-b-payment-service-runbook | payment-service | 0.909 | 2 | 4 | runbook | True |
| 3 | chunk-88c874b990178847 | payment-service: Outbound Connection Pool Exhaustion | payment-service | 0.848 | 5 | 5 | runbook | False |
| 4 | chunk-c60609a3d4c519cd | shared: Services: cart-service, checkout-service, payment-service, product-catalog-service, shipping-service, support-assistant-service. | shared | 0.833 | 4 | 7 | architecture | False |

## Query: `tool query contract literal substring search`

_Expect the incident-response playbook's search_logs contract section._

**Assessment:** Partially expected -- a second clear failure case. phase-b-incident-response-playbook (#2) and phase-b-observability-guide (#3) both surface, but two semantically unrelated M6 chunks ('Database Query Performance', 'Search Feature CPU Exhaustion') outrank them at #0/#1, apparently because 'query'/'search' overlap lexically with database/search-feature content despite unrelated meaning. Failure case: short technical-jargon queries can be pulled toward lexically-similar but semantically-unrelated chunks.

| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |
|---|---|---|---|---|---|---|---|---|
| 0 | chunk-9c622de6120a7545 | payment-service: Database Query Performance | payment-service | 0.925 | 1 | 4 | runbook | False |
| 1 | chunk-d402cc6bd3a9db5e | product-catalog-service: Search Feature CPU Exhaustion | product-catalog-service | 0.925 | 0 | 5 | runbook | False |
| 2 | phase-b-chunk-10cdae7b2e4e3db6 | shared: phase-b-incident-response-playbook | shared | 0.925 | 5 | 0 | runbook | True |
| 3 | phase-b-chunk-c40c8cd0632896f2 | shared: phase-b-observability-guide | shared | 0.896 | 6 | 1 | runbook | True |
| 4 | chunk-30451faf0e338235 | support-assistant-service: Prompt Injection & Unauthorized Tool Actions | support-assistant-service | 0.881 | 2 | 6 | runbook | False |

## Query: `checkout payment failure investigation context`

_Broad investigation-context phrase spanning architecture/dependency-map/playbook._

**Assessment:** Expected/useful. phase-b-checkout-service-runbook (#2) and phase-b-dependency-map (#4) both surface in the top 5 alongside the pre-existing M6 chunks covering the same dependency relationship.

| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |
|---|---|---|---|---|---|---|---|---|
| 0 | chunk-59e63d5d57a5b5ee | checkout-service: Payment Dependency Timeout Handling | checkout-service | 0.910 | 0 | 6 | runbook | False |
| 1 | chunk-c60609a3d4c519cd | shared: Services: cart-service, checkout-service, payment-service, product-catalog-service, shipping-service, support-assistant-service. | shared | 0.910 | 6 | 0 | architecture | False |
| 2 | phase-b-chunk-0036045d0ee2ef5e | checkout-service: phase-b-checkout-service-runbook | checkout-service | 0.896 | 4 | 3 | runbook | True |
| 3 | chunk-9c622de6120a7545 | payment-service: Database Query Performance | payment-service | 0.881 | 1 | 7 | runbook | False |
| 4 | phase-b-chunk-2af67815104d3438 | shared: phase-b-dependency-map | shared | 0.881 | 7 | 1 | architecture | True |

