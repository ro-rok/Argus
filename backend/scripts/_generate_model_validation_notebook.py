"""One-off generator for notebooks/02_model_and_embedding_validation.ipynb.
Not part of the M9 runtime pipeline -- run manually only if the notebook
needs to be regenerated from scratch after a structural change. Ordinary
edits should be made to the notebook file directly.
"""

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
NOTEBOOK_PATH = REPO_ROOT / "notebooks" / "02_model_and_embedding_validation.ipynb"


def md(*lines: str) -> dict:
    source = "\n".join(lines)
    return {"cell_type": "markdown", "metadata": {}, "source": source.splitlines(keepends=True)}


def code(*lines: str) -> dict:
    source = "\n".join(lines)
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": source.splitlines(keepends=True)}


CELLS = [
    md(
        "# ARGUS M9.3 — Model and Embedding Validation",
        "",
        "**This notebook is a showcase validation study, not a new correctness milestone.** Every result below is "
        "labeled *\"Model validation shadow result — not a new M7 baseline\"* / *\"Embedding validation showcase "
        "study — not a replacement for the accepted M6/M7 retrieval benchmark.\"* It does not fine-tune models, "
        "change `ARGUS_E2E_BASELINE_V1`, tune scorers/evaluators, change retrieval ranking, or hard-code any "
        "provider substitution.",
        "",
        "## Methodology",
        "",
        "1. **Suite A (real-incident diagnostic comparison).** REAL-INC-001/002/003. For each incident, a "
        "`MODEL_VALIDATION_INPUT_V1` record was built *before any live model call* from the same bounded evidence "
        "ARGUS itself had (its own tool-call evidence trace and retrieved knowledge-base context, read directly "
        "from the immutable run artifact) — never the original run's own hypothesis/diagnosis, and never chaos-"
        "injection internals (e.g. SIGKILL). Every compared model receives byte-identical rendered evidence for a "
        "given case (`input_sha256`-bound).",
        "2. **Suite B (golden shadow validation).** 5 representative frozen M7 golden incidents "
        "(INC-001/002/003/012/021). The frozen `ARGUS_E2E_BASELINE_V1` run only persists aggregate telemetry for "
        "these, not raw tool evidence — Suite B therefore reports **structural output compliance**, not "
        "evidence-grounded diagnosis parity with Suite A. This is a deliberate, honestly-labeled scope limit, not an "
        "oversight.",
        "3. **Model rows**: `production` (the actual configured Groq client, `app.providers.llm.groq.llm_client`), "
        "`gpt_oss` (gpt-oss-120b via the already-configured Groq provider path — no new hosted provider was added), "
        "`frontier` (OpenAI, `OPENAI_FRONTIER_MODEL` env override or a `gpt-5.5` → `gpt-5` cascade), and "
        "`llama_secondary` (always cleanly skipped — not distinct from `production`).",
        "4. **Scoring**: Suite A reuses the existing, unmodified `evaluations.chaos.scorer_v3."
        "score_causal_dimensions_v3` — no LLM judge, no new/loosened rules.",
        "5. **Embedding validation**: a frozen set of 10 queries with expected document IDs (declared *before* any "
        "embedding comparison ran) compares `text-embedding-3-small` (current production, shown twice — once "
        "labeled \"current\", once explicitly named), `text-embedding-3-large`, a pure-lexical reference, and the "
        "real, unmodified production hybrid RRF path.",
        "",
        "**This notebook does not make new live provider calls.** It reads the already-persisted result artifacts "
        "under `backend/evaluations/model_validation/` (produced by `backend/scripts/run_model_validation.py` and "
        "`backend/scripts/run_embedding_validation.py`), so re-running this notebook top-to-bottom is free, safe, "
        "and deterministic. Regenerating the underlying live-call artifacts is a separate, explicit step (run those "
        "two scripts directly) — this keeps the notebook itself reproducible without incurring new API cost every "
        "time it is opened.",
    ),
    md("## 0. Setup"),
    code(
        "import json",
        "import sys",
        "from pathlib import Path",
        "",
        "REPO_ROOT = Path.cwd().parent if (Path.cwd() / 'notebooks').exists() is False else Path.cwd()",
        "if not (REPO_ROOT / 'backend').exists():",
        "    REPO_ROOT = Path.cwd().parent",
        "sys.path.insert(0, str(REPO_ROOT / 'backend'))",
        "",
        "MODEL_VALIDATION_DIR = REPO_ROOT / 'backend' / 'evaluations' / 'model_validation'",
        "",
        "def load(name):",
        "    path = MODEL_VALIDATION_DIR / name",
        "    if not path.is_file():",
        "        return None",
        "    return json.loads(path.read_text(encoding='utf-8'))",
        "",
        "def print_table(rows, columns):",
        "    widths = [max(len(str(r.get(c, ''))) for r in ([dict(zip(columns, columns))] + rows)) for c in columns]",
        "    def fmt_row(values):",
        "        return ' | '.join(str(v).ljust(w) for v, w in zip(values, widths))",
        "    print(fmt_row(columns))",
        "    print('-+-'.join('-' * w for w in widths))",
        "    for r in rows:",
        "        print(fmt_row([r.get(c, '') for c in columns]))",
        "",
        "print('Repo root:', REPO_ROOT)",
    ),
    md(
        "## 1. Frozen model-validation inputs (`MODEL_VALIDATION_INPUT_V1`)",
        "",
        "Built and hash-bound *before* any live model call. All 8 cases below are proven (by "
        "`backend/tests/test_model_validation_inputs.py`) to be deterministic, ground-truth-free, and free of any "
        "new retrieval/log-search/metric/Mongo call.",
    ),
    code(
        "inputs_payload = load('inputs/model_validation_inputs_v1.json')",
        "rows = [",
        "    {",
        "        'case_id': c['case_id'],",
        "        'suite': c['suite'],",
        "        'source_incident_id': c['source_incident_id'],",
        "        'evidence_items': len(c['evidence_items']),",
        "        'context_items': len(c['retrieved_context_items']),",
        "        'input_sha256': c['input_sha256'][:16] + '...',",
        "    }",
        "    for c in inputs_payload['cases']",
        "]",
        "print_table(rows, ['case_id', 'suite', 'source_incident_id', 'evidence_items', 'context_items', 'input_sha256'])",
    ),
    md(
        "## 2. Model comparison — role summary",
        "",
        "`availability_status`/`skip_reason` are recorded per the exact provider response, never inferred. "
        "`llama_secondary` is always cleanly skipped (not distinct from `production`) rather than duplicating that "
        "row under a different label.",
    ),
    code(
        "summary = load('model_validation_summary.json')",
        "print(summary['shadow_label'])",
        "print()",
        "rows = summary['role_summaries']",
        "print_table(",
        "    rows,",
        "    ['requested_role', 'provider', 'model_id', 'cases_available', 'cases_skipped', 'cases_error',",
        "     'mean_latency_ms', 'mean_field_completeness', 'evidence_reference_valid_rate', 'suite_a_all_dimensions_correct_rate'],",
        ")",
    ),
    md(
        "## 3. Suite A — per-incident diagnostic comparison",
        "",
        "For each real incident, what each model concluded from the *same* bounded evidence.",
    ),
    code(
        "comparison = load('model_comparison_by_incident.json')",
        "print(comparison['shadow_label'])",
        "for incident_id, incident_rows in comparison['comparisons'].items():",
        "    print(f'\\n--- {incident_id} ---')",
        "    print_table(",
        "        incident_rows,",
        "        ['requested_role', 'model_id', 'status', 'root_cause_component', 'failure_mechanism', 'all_dimensions_correct'],",
        "    )",
    ),
    md(
        "## 4. Notable findings",
        "",
        "**Finding 1 — the `failure_mechanism` miss is an evidence limitation, not a model-capability gap.** "
        "Across REAL-INC-001/002, *every* compared model (llama-3.3-70b, gpt-oss-120b, GPT-5.5) independently "
        "converged on a plausible-sounding mechanism (SDK incompatibility / timeout / latency) that does not match "
        "the scenario's keyword rule for the actual mechanism (an immediate connection failure) — despite GPT-5.5 "
        "being a materially more capable frontier model. This is strong independent evidence for known limitation #1 "
        "(lexical query-vocabulary gap): the bounded evidence available to *any* model here never included direct "
        "connection-failure log content, so no model — regardless of capability — could have cited it.",
        "",
        "**Finding 2 — gpt-oss-120b's evidence citations were truncated, not fabricated.** Where gpt-oss-120b's "
        "`evidence_ids_used` failed the strict evidence-reference validator, inspection showed it had dropped the "
        "long structured prefix (e.g. citing `obs-4` instead of `incident:REAL-INC-003:tool:search_logs:obs-4`, or "
        "`fb55a1eb1616088f` instead of `chunk-fb55a1eb1616088f`) rather than inventing a nonexistent ID. This is a "
        "citation-*format* quirk distinct from true hallucination, and is still correctly flagged invalid under the "
        "strict (unmodified) validator — the distinction is reported here for transparency, not used to relax "
        "scoring.",
        "",
        "**Finding 3 — gpt-oss-120b requires Groq's `json_schema` structured-output method, not the default "
        "`function_calling` method** (the latter returned a 400 error: *\"Tool choice is required, but model did not "
        "call a tool\"* — Groq's own documented dedicated Structured Output API resolved it cleanly). This is a "
        "genuine provider/model-boundary finding, not a workaround that changes scoring.",
    ),
    code(
        "results = load('model_validation_results.json')",
        "skipped_or_error = [r for r in results['records'] if r['status'] != 'ok']",
        "print(f\"{len(skipped_or_error)} skipped/errored rows out of {len(results['records'])} total:\")",
        "for r in skipped_or_error:",
        "    print(f\" - {r['case_id']} / {r['requested_role']}: status={r['status']}, reason={r['skip_reason']}\")",
    ),
    md(
        "## 5. Embedding validation — frozen query set",
        "",
        "10 queries with expected relevant document IDs, declared *before* any embedding comparison ran (see "
        "`evaluations/model_validation/embedding_validation.py::_build_frozen_queries`) — expected IDs are computed "
        "from each document's own known identity, never hand-typed hashes, and never adjusted after inspecting a "
        "result.",
    ),
    code(
        "embedding_summary = load('embedding_validation_summary.json')",
        "print(embedding_summary['showcase_label'])",
        "print()",
        "print_table(",
        "    embedding_summary['model_summaries'],",
        "    ['requested_role', 'model_id', 'availability_status', 'latency_ms', 'estimated_cost_usd', 'mean_hit_at_3', 'mean_recall_at_3', 'mrr'],",
        ")",
    ),
    md(
        "## 6. Why hybrid retrieval is retained",
        "",
        "Pure-semantic, pure-lexical, and the real production hybrid (RRF) path, all measured against the same "
        "frozen query set.",
    ),
    code(
        "lex = embedding_summary['lexical_only_reference']",
        "hyb = embedding_summary['hybrid_rrf_reference']",
        "print_table(",
        "    [",
        "        {'method': 'lexical_only', 'mean_hit_at_3': lex['mean_hit_at_3'], 'mean_recall_at_3': lex['mean_recall_at_3']},",
        "        {'method': 'hybrid_rrf (production, current embedding model)', 'mean_hit_at_3': hyb['mean_hit_at_3'], 'mean_recall_at_3': hyb['mean_recall_at_3']},",
        "    ],",
        "    ['method', 'mean_hit_at_3', 'mean_recall_at_3'],",
        ")",
        "print()",
        "print(embedding_summary['why_hybrid_retention_recommended'])",
        "print()",
        "print('Example semantic-ranking failure case (see backend/evaluations/retrieval/phase_b_retrieval_evidence.md):', embedding_summary['example_semantic_failure_case_query'])",
    ),
    md(
        "## 7. Where these artifacts live",
        "",
        "- `backend/evaluations/model_validation/model_validation_results.json` — full per-case, per-model records.",
        "- `backend/evaluations/model_validation/model_validation_summary.json` — role-level aggregates.",
        "- `backend/evaluations/model_validation/model_comparison_by_incident.json` — per-incident comparison "
        "(also folded into each `showcase/incidents/<id>/replay.json`'s `model_comparison_summary` field for M10).",
        "- `backend/evaluations/model_validation/model_validation_report.md` — the same data as a static report.",
        "- `backend/evaluations/model_validation/embedding_validation_results.json` / `embedding_validation_summary.json`.",
        "- `docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md` — the accepted, evidence-backed limitations this "
        "study informs (items 1, 11, 12 in particular).",
        "",
        "**Reminder:** nothing in this notebook is a new M7 baseline, a scorer change, a retrieval-ranking change, "
        "or a production embedding-default change.",
    ),
]


def main() -> None:
    notebook = {
        "cells": CELLS,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "pygments_lexer": "ipython3"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    NOTEBOOK_PATH.write_text(json.dumps(notebook, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {NOTEBOOK_PATH}")


if __name__ == "__main__":
    main()
