# Comparison integrity addendum — `argus-e2e-causal-comparison-v1-live-run-1`

**This addendum binds already-frozen artifacts by hash. It does not modify, regenerate, rewrite, reorder, normalize, or replace `records.json`, `v1_summary.json`, `structured_summary.json`, `paired_analysis.json`, or `comparison_report.md` under `backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/`. No incident was rerun; no Groq/OpenAI/MongoDB Atlas/Redis/ARQ call was made anywhere in producing this addendum.**

## Frozen artifact hashes

- `records.json`: `7cd39906960b809c5cd94f066c84ed92cbb987e5e1c63d16bbff0169322a8ab0` (143910 bytes)
- `v1_summary.json`: `4e148679d7d89766a86c485c738bed141c1a6dec4359220c5fa35fd4eeb7f738` (25934 bytes)
- `structured_summary.json`: `9bd4408644afba750e292881160fabbea4a87bf952a52f0f461c3290a043d74e` (2126 bytes)
- `paired_analysis.json`: `2ceb991d25a6cfa2bb37cc7976b8928fb59c8dcf6cd50b2e2148997723b1c560` (8235 bytes)
- `comparison_report.md`: `c2408e03e3dc6a7b021d0fd4eb08148cd22851de4f36316439d3a75bbaa75e15` (3785 bytes)

## Strict grounding contract (Item 1 — future runs only)

- **Grounding contract version:** ARGUS_CAUSAL_GROUNDING_V2
- **Historical grounding contract:** ARGUS_CAUSAL_GROUNDING_V1 (weak, superseded): a populated causal assertion was considered grounded by any single non-contradicting evidence reference -- a 'context'-only reference was sufficient on its own to mark the assertion (and, if every populated field passed, the whole structured hypothesis) grounding-valid. This comparison run's persisted grounding_valid values were computed under this contract. The current production contract (ARGUS_CAUSAL_GROUNDING_V2) requires an explicit 'supports' reference for each populated primary assertion and applies to future runs only -- it is never applied retroactively to these frozen records.
- The strict contract applies to future runs only. It was not, and cannot be, applied retroactively to this comparison run's already-persisted `grounding_valid` values.

## Corrected structured metric semantics (Item 2)

- **Semantic Structured Hit@1:** 9 / 24 = 37.50%
- **Grounded Structured Hit@1:** 8 / 24 = 33.33%
- **Grounding-invalid records:** 1
- **Grounding-invalid incident(s):** INC-020
- **Generation-failed count:** 0 []
- **Generation-degraded count:** 0 (no status distinct from generation_failed exists in this evaluator version's vocabulary)
- **Semantic unresolved count:** 12
- **Semantic ambiguous count:** 1 ['INC-013']

**INC-020**: `semantically_correct=true`, `grounding_valid=false`, `grounded_correct=false`. INC-020 is not moved into a semantically-wrong category by this addendum -- its structured prediction (`catalog_smart_search_inprocess_fuzzy_match_cpu_exhaustion`) exactly matches its expected root-cause label; only its evidence-link contract is invalid (an alternative-hypothesis assertion and its `triggering_change_or_condition` field relied on non-`supports` references).

The frozen `structured_summary.json`'s `invalid_or_degraded_count=0` is not incorrect under its own definition (it counts only records with no usable structured hypothesis at all), but reading it in isolation could suggest zero invalid records of any kind exist -- one grounding-invalid record (INC-020) is tracked separately via `structured_summary.json`'s own `grounding_valid_rate` field (23/24 = 95.83%). This addendum reports the two concepts under separate, unambiguous names.

## Evidence-ID identity (Item 3 — future runs only)

- **Historical (V1) tool evidence-ID scope:** incident-local by membership -- `tool:<tool_name>:obs-<n>`, correctness depended on validation against the current incident's own evidence inventory, not global uniqueness.
- **New (V2) tool evidence-ID format:** `incident:<incident_id>:tool:<tool_name>:obs-<n>` (`app.agent.investigation.evidence_identity`), explicitly namespaced and independently verifiable.
- **Retrieval evidence-ID format:** unchanged (`retrieval:<doc_id>`).
- This comparison run's own evidence IDs remain in the historical V1 format (produced before this closure pass); they are read here, not rewritten.

## Latency disclosure

### Historical V1 baseline

- P50 ≈ 31,698.6 ms
- P95 ≈ 62,878.9 ms

### Structured comparison

- P50 ≈ 99,728.7 ms
- P95 ≈ 189,594.7 ms

### Ratios (calculated directly from the two frozen record sets above)

- P50 ratio ≈ 3.15×
- P95 ratio ≈ 3.02×

**The structured comparison exhibited an approximately threefold end-to-end latency increase relative to the historical V1 baseline.**

**This comparison does not establish that structured causal generation alone caused the increase. Average evidence rounds also increased materially, from approximately 1.12 in the historical baseline to approximately 2.08 in the structured comparison. Provider latency, retry behavior, evidence-loop depth, and the additional structured-generation call must be decomposed separately.**

Observed end-to-end performance regression requiring decomposition in M8 or a later dedicated performance milestone. The structured schema alone is not claimed to have caused the regression; the extra LLM call is not claimed to account for the entire regression; this comparison does not prove production latency will always triple.

## Retrospective proof limits

### What can be proven now

- The five comparison artifact bytes above match their recorded hashes.
- The currently preserved source-manifest bytes match their recorded hash.
- The currently preserved canonical/final corpus snapshots match their recorded hashes and agree with each other (`pre_post_equal=True`).
- The currently preserved boundary-audit files match their recorded per-file hashes and the recorded aggregate digest.
- The recorded adapter-rules hash matches the currently computed `adapter_rules_sha256()`.
- The five comparison artifacts were not modified during this closure pass (hashed before and after all other work in this pass).

### What cannot automatically be proven retrospectively

> This addendum binds the currently preserved progress evidence to the immutable comparison artifacts. Where a progress file did not already have a contemporaneous immutable hash at execution time, this pass can prove its current content and internal consistency, but cannot independently prove that the file was never altered between execution and this addendum.

The progress/resume directory (`backend/evaluations/runs/.argus-e2e-causal-comparison-v1-live-run-1.progress/`) was not sealed with a contemporaneous hash at execution time -- only this addendum's hashes, computed after the fact, exist. No chain of custody stronger than "currently self-consistent" is claimed for it.

## Provenance

- Recorded Git SHA (from the run's own source manifest): `7ce15fd5531a9df252faf16a01d83eeaa4fa475a`
- Current Git SHA (at addendum time): `695676049a8a7c9dcf8c7acae30660f449d3d870`
- Working tree clean at addendum time: False
- Runtime: Python 3.13.3 (tags/v3.13.3:6280bb5, Apr  8 2025, 14:47:33) [MSC v.1943 64 bit (AMD64)], Windows-11-10.0.26200-SP0
- Dependency-lock hash: 045e16fb0f6beb87f6a5cf56b88e374733b542fe2ac1457b73253d0fa1c3ca38

## Status

- No live rerun of any incident occurred to produce this addendum.
- No frozen comparison artifact was changed.
- The historical baseline (`argus-e2e-baseline-v1-live-run-1`) remains untouched and unreferenced by any write in this pass.

