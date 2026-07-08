"""M8.7: forensic decomposition of real chaos-incident diagnostic misses.

Read-only, analysis-only. Nothing here changes production behavior --
these helpers only ever read an already-persisted incident state/evidence
trace (a plain dict shaped like `IncidentState`/the M8.5 Mongo `incidents`
document) and answer deterministic, mechanical questions about it: which
pipeline stage a keyword first appears in, whether a `search_logs` result
actually matched anything, which evidence IDs a causal assertion's
"supports" references point at. No LLM judge, no production graph/prompt/
confidence/retrieval/grounding/evidence-ID change, and (like the rest of
`evaluations.chaos`) zero imports from `backend/app/`.

See `REAL-INC-001/` for the first forensic report package this module
produced (`report.md`, `findings.json`, `evidence_trace.json`).
"""
