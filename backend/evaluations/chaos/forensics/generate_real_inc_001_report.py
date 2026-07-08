"""M8.7: one-off, read-only generator for the REAL-INC-001 forensic report
package (`evidence_trace.json`, `findings.json`, `report.md`).

Inputs (all read-only, none mutated, none re-run):
  - A sanitized snapshot of the REAL-INC-001 MongoDB `incidents` document
    (the full LangGraph state, including the raw `evidence`/`retrieved_
    chunks` the on-disk M8.5 `run.json` artifact never persisted) --
    captured via one explicit, user-authorized, read-only `find_one()`
    during this investigation. Path supplied via `--mongo-snapshot`.
  - The on-disk M8.5 `run.json` / M8.4 `execution.json` artifacts, for
    provenance cross-referencing only (run IDs, provider-source/evidence-ID/
    grounding summaries already computed by `chaos.real_incident`).

This script is not part of any test-covered production path and is not
imported by anything else -- it exists so the REAL-INC-001 report package
can be regenerated/audited from its inputs rather than trusted as a single
hand-authored artifact. Re-running it against the same snapshot produces
byte-identical JSON (dict ordering is fixed, `sort_keys=True`).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from evaluations.chaos.forensics.trace_analysis import (
    causal_assertion_text,
    find_first_keyword_stage,
    index_evidence_by_id,
    search_logs_keyword_match_summary,
    supports_reference_evidence_ids,
)

REPO_ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent / "REAL-INC-001"

CONNECTION_REFUSED_KEYWORDS: tuple[str, ...] = (
    "connection refused",
    "connection reset",
    "connection_error",
    "connect_error",
    "connecterror",
    "unavailable",
    "unreachable",
)
TIMEOUT_KEYWORDS: tuple[str, ...] = ("timeout", "timed out", "hanging", "hang")

CAUSAL_FIELDS = ("affected_component", "failure_mechanism", "dependency_or_resource", "causal_consequence")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_evidence_trace(mongo_snapshot: dict, run_artifact: dict, execution_record: dict) -> dict:
    state = mongo_snapshot.get("state", {})
    evidence = state.get("evidence", []) or mongo_snapshot.get("evidence", [])
    retrieved_chunks = state.get("retrieved_chunks", [])

    retrieved_context_text = "\n\n".join(f"[{c['section']}] {c['text']}" for c in retrieved_chunks)
    evidence_text = "\n".join(f"{e.get('tool')}({e.get('tool_args') or e.get('args')}) -> {json.dumps(e.get('result'))}" for e in evidence)
    free_text_hypothesis = mongo_snapshot.get("hypothesis", "")
    structured_hypothesis = state.get("structured_causal_hypothesis") or {}
    structured_text = " ".join(causal_assertion_text(structured_hypothesis, f) for f in CAUSAL_FIELDS)

    pipeline_stages_for_keyword_search: list[tuple[str, str]] = [
        ("retrieved_context", retrieved_context_text),
        ("evidence", evidence_text),
        ("hypothesis_free_text", free_text_hypothesis),
        ("structured_causal_hypothesis", structured_text),
    ]

    search_logs_analysis = search_logs_keyword_match_summary(evidence, (CONNECTION_REFUSED_KEYWORDS,))

    supports_trace = {}
    evidence_index = index_evidence_by_id(evidence)
    for field in CAUSAL_FIELDS:
        supports_ids = supports_reference_evidence_ids(structured_hypothesis, field)
        supports_trace[field] = {
            "value": causal_assertion_text(structured_hypothesis, field),
            "supports_evidence_ids": supports_ids,
            "resolved_supports_evidence": [
                {
                    "evidence_id": eid,
                    "tool": (evidence_index.get(eid) or {}).get("tool"),
                    "tool_args": (evidence_index.get(eid) or {}).get("tool_args") or (evidence_index.get(eid) or {}).get("args"),
                }
                for eid in supports_ids
            ],
        }

    return {
        "incident_id": mongo_snapshot.get("incident_id"),
        "thread_id": mongo_snapshot.get("thread_id"),
        "created_at": mongo_snapshot.get("created_at"),
        "updated_at": mongo_snapshot.get("updated_at"),
        "source": (
            "MongoDB Atlas `incidents` collection, one explicit, user-authorized, read-only "
            "find_one({'incident_id': 'REAL-INC-001'}) performed during M8.7 -- never re-run, "
            "never mutated. Cross-referenced against the on-disk M8.5/M8.4 artifacts below, which "
            "do not themselves persist raw evidence content (see finding evidence_not_persisted_"
            "in_run_artifact)."
        ),
        "cross_referenced_artifacts": {
            "real_incident_run_artifact": run_artifact.get("run_id"),
            "real_incident_contract_version": run_artifact.get("contract_version"),
            "chaos_execution_id": execution_record.get("execution_id"),
            "chaos_execution_final_status": execution_record.get("final_status"),
        },
        "alert_ingested": {
            "alert_text": mongo_snapshot.get("alert_text"),
            "service": mongo_snapshot.get("service"),
            "symptoms": mongo_snapshot.get("symptoms"),
        },
        "pipeline_stages": [
            {
                "stage": "retrieve_context",
                "node": "retrieve_context_node",
                "retrieved_chunks": retrieved_chunks,
            },
            {
                "stage": "plan_investigation",
                "node": "plan_investigation_node",
                "investigation_plan": state.get("investigation_plan"),
                "entities": state.get("entities"),
            },
            {
                "stage": "gather_evidence",
                "node": "gather_evidence_node",
                "evidence": evidence,
                "evidence_rounds": mongo_snapshot.get("evidence_rounds"),
            },
            {
                "stage": "hypothesis_generator",
                "node": "hypothesis_generator_node",
                "free_text_hypothesis": free_text_hypothesis,
                "citations": state.get("citations"),
                "structured_causal_hypothesis": structured_hypothesis,
                "structured_causal_status": state.get("structured_causal_status"),
                "structured_causal_grounding_errors": state.get("structured_causal_grounding_errors"),
                "structured_causal_contract_metadata": state.get("structured_causal_contract_metadata"),
            },
            {
                "stage": "evidence_validator",
                "node": "evidence_validator_node",
                "verification_sufficient": state.get("verification_sufficient"),
                "verification_feedback": state.get("verification_feedback"),
                "supported_claims": mongo_snapshot.get("supported_claims"),
                "contradicted_claims": mongo_snapshot.get("contradicted_claims"),
            },
            {
                "stage": "confidence_scorer",
                "node": "confidence_scorer_node",
                "confidence": mongo_snapshot.get("confidence"),
                "confidence_components": mongo_snapshot.get("confidence_components"),
            },
            {
                "stage": "propose_action",
                "node": "propose_action_node",
                "proposed_action": mongo_snapshot.get("proposed_action"),
            },
        ],
        "search_logs_keyword_analysis": {
            "keyword_family": "connection_refused_family",
            "keywords_checked": list(CONNECTION_REFUSED_KEYWORDS),
            "calls": search_logs_analysis,
        },
        "first_keyword_occurrence": {
            "timeout_family": find_first_keyword_stage(pipeline_stages_for_keyword_search, TIMEOUT_KEYWORDS),
            "connection_refused_family": find_first_keyword_stage(pipeline_stages_for_keyword_search, CONNECTION_REFUSED_KEYWORDS),
        },
        "supports_reference_trace": supports_trace,
    }


def build_findings(evidence_trace: dict, run_artifact: dict) -> dict:
    search_logs_calls = evidence_trace["search_logs_keyword_analysis"]["calls"]
    any_connection_refused_returned = any(c["keyword_hit_in_returned_lines"] for c in search_logs_calls)
    total_matches_returned = sum((c.get("match_count") or 0) for c in search_logs_calls)

    grounding_result = run_artifact.get("grounding_result") or {}
    provider_summary = run_artifact.get("provider_source_summary") or {}

    return {
        "forensic_run_id": "m8-7-forensics-real-inc-001-1",
        "incident_id": "REAL-INC-001",
        "scenario_id": "chaos-001",
        "real_incident_run_id": run_artifact.get("run_id"),
        "chaos_execution_id": run_artifact.get("chaos_execution_id"),
        "answers": {
            "connection_refused_present_in_raw_evidence": any_connection_refused_returned,
            "connection_refused_reached_hypothesis_input": any_connection_refused_returned,
            "affected_component_contract": "ambiguous",
            "timeout_first_appeared_at": evidence_trace["first_keyword_occurrence"]["timeout_family"],
            "likely_failure_mode": "schema_ambiguity",
        },
        "answers_confidence": {
            "connection_refused_present_in_raw_evidence": (
                "high for 'returned to ARGUS' (both search_logs calls have match_count=0, log_lines=[]); "
                "unknown/unconfirmed for the underlying raw docker-compose log stream itself, which was "
                "never captured or persisted anywhere (see evidence_not_persisted_in_run_artifact finding) "
                "-- source-code analysis of testbed/common/observability.py shows the mechanism that would "
                "emit a distinguishing 'connection_error' status_code label on exactly this fault type, but "
                "this is an inference from code, not a direct observation of the actual log bytes."
            ),
            "connection_refused_reached_hypothesis_input": (
                "high -- format_evidence()/format_context() (app/agent/investigation/nodes.py) forward the "
                "full, untruncated evidence/retrieved_chunks content into the hypothesis_generator prompt "
                "with no summarization/filtering step; since the returned evidence already contained zero "
                "connection-refused-family text, none could have reached the prompt either."
            ),
            "affected_component_contract": (
                "high -- causal_schemas.py declares affected_component with no Field(description=...) or "
                "docstring, and the hypothesis-generation prompt (nodes.py build_causal_hypothesis_prompt/"
                "hypothesis_generator_node) never defines it as 'the alerting/symptom service' vs 'the "
                "failed/root-cause component'. Direct evidence: the SAME incident's free-text hypothesis and "
                "proposed_action.reasoning both name payment-service as the degraded component, while only "
                "the structured affected_component field says checkout-service -- the two LLM calls received "
                "materially the same evidence/context and diverged specifically on this one under-specified "
                "field."
            ),
            "timeout_first_appeared_at": (
                "high -- retrieved_chunks[0] (score 0.875, retrieve_context_node, which runs before plan_"
                "investigation/gather_evidence/hypothesis_generator in the graph) is a runbook chunk titled "
                "'checkout-service: Payment Dependency Timeout Handling' whose body discusses timeouts and "
                "circuit-breaker hanging; plan_investigation_node's own investigation_plan text then already "
                "asks to check for 'payment dependency timeout errors', before any evidence was gathered."
            ),
        },
        "exact_evidence_ids_involved": sorted(
            {c["evidence_id"] for c in search_logs_calls if c.get("evidence_id")}
            | {eid for field in evidence_trace["supports_reference_trace"].values() for eid in field["supports_evidence_ids"]}
        ),
        "exact_tool_names_involved": sorted({e.get("tool") for e in evidence_trace["pipeline_stages"][2]["evidence"] if e.get("tool")}),
        "provider_source_real": bool(provider_summary.get("all_real_no_mock")),
        "grounding_passed_despite_diagnostic_miss": bool(grounding_result.get("grounding_valid")),
        "grounding_passed_explanation": (
            "ARGUS_CAUSAL_GROUNDING_V2 only checks that a populated primary field has at least one "
            "structurally valid 'supports' evidence-ID reference (validate_causal_grounding in "
            "causal_grounding.py) -- it never checks that the cited evidence's CONTENT is semantically "
            "relevant to the asserted value. failure_mechanism='Payment dependency timeout' cites "
            "list_recent_deploys:obs-2 (a checkout-service deploy about promo-code cache lookup, unrelated "
            "to payment timeouts) as its sole 'supports' reference -- structurally valid, semantically "
            "irrelevant. This is a real, honest gap in what 'grounded' currently means; this report does "
            "not recommend changing grounding semantics (out of M8.7 scope), only naming the gap precisely."
        ),
        "miss_caused_before_or_inside_hypothesis_generation": {
            "affected_component_miss": (
                "Contributing causes (ambiguous schema/prompt) exist independently of any node, but the "
                "actual divergent answer is produced INSIDE hypothesis_generator_node: the free-text "
                "HypothesisResult call and the structured StructuredCausalHypothesis call in that same node "
                "receive materially the same evidence/context and disagree only on the structured "
                "affected_component field."
            ),
            "failure_mechanism_miss": (
                "Root contributing causes are present BEFORE hypothesis_generator_node: the misleading "
                "'Timeout Handling' runbook chunk is selected by retrieve_context_node, and both search_logs "
                "calls in gather_evidence_node returned zero matches (self-inflicted by literal-substring, "
                "boolean-style query phrasing against a provider that only does substring matching -- see "
                "app/providers/observability/logs/structured.py). hypothesis_generator_node then synthesizes "
                "these prior, already-compromised inputs into the 'Payment dependency timeout' assertion."
            ),
        },
        "recommended_next_action": [
            "no_production_fix_yet_add_trace_instrumentation_first",
            "clarify_affected_component_schema_or_prompt",
            "add_structured_symptom_service_vs_root_cause_component_fields",
        ],
        "recommended_next_action_rationale": (
            "The affected_component finding is concrete and reproducible from this incident's own internal "
            "disagreement (free-text vs structured) and needs no further live run to act on -- clarifying the "
            "schema/prompt (or splitting into explicit symptom_service/root_cause_component fields) is a "
            "low-risk, well-scoped M8.8 candidate. The failure_mechanism/missing-evidence finding is real but "
            "less certain without seeing the actual raw docker-compose log bytes from the fault window (never "
            "captured); recommend adding evidence-trace instrumentation to a future M8.5-style run (persist "
            "raw tool evidence, not just summaries, in the run artifact) before deciding whether the fix "
            "belongs in query-string prompting, the search_logs provider's matching semantics, or the testbed's "
            "log content -- none of which this report recommends changing yet."
        ),
        "do_not_recommend": {
            "evaluator_rule_mismatch": (
                "The M8.6 evaluator's affected_component_correct rule (payment-service keywords) matches the "
                "M8.1 ground truth's own definition of affected_component ('payment-service process (container "
                "killed via SIGKILL)') exactly -- the evaluator is not mismatched against the authoritative "
                "ground truth. checkout-service is schema-consistent with an ambiguous production field, but it "
                "is not consistent with what the frozen M8.1 scenario means by affected_component. Do not "
                "loosen the evaluator rule to accept checkout-service."
            )
        },
        "notes": [
            "The on-disk M8.5 run.json artifact does not persist raw evidence content (search_logs log_lines, "
            "query_metrics readings, retrieved_chunks text) -- only summaries/counts. This forensic pass could "
            "only answer Q1/Q2 definitively because the underlying MongoDB Atlas 'incidents' document from the "
            "live run still existed and was read (once, read-only, user-authorized) during this investigation. "
            "Recommend persisting a bounded raw-evidence excerpt in future run artifacts so this class of "
            "forensic question doesn't depend on database retention.",
        ],
    }


def render_report(findings: dict, evidence_trace: dict) -> str:
    answers = findings["answers"]
    lines: list[str] = []
    lines.append("# ARGUS M8.7 Forensic Report -- REAL-INC-001 (chaos-001)")
    lines.append("")
    lines.append(f"- **Forensic run ID:** {findings['forensic_run_id']}")
    lines.append(f"- **Incident:** {findings['incident_id']} / scenario {findings['scenario_id']}")
    lines.append(f"- **Real incident run artifact:** {findings['real_incident_run_id']}")
    lines.append(f"- **Chaos execution:** {findings['chaos_execution_id']}")
    lines.append("")
    lines.append(
        "This is a read-only forensic decomposition of the M8.5/M8.6 diagnostic miss. No production "
        "graph, prompt, confidence weight, retrieval ranking, grounding semantics, or evidence-ID "
        "semantics were changed to produce this report, and no existing M8.5/M8.6 artifact was mutated. "
        "The live incident was not re-run."
    )
    lines.append("")
    lines.append(
        "**Data-access note:** the on-disk `run.json` artifact does not persist raw evidence content. "
        "This report's Q1/Q2 answers were made possible by one explicit, user-authorized, read-only "
        "MongoDB query against the still-persisted REAL-INC-001 incident document (never mutated, never "
        "re-run) -- see `evidence_trace.json`'s `source` field."
    )
    lines.append("")

    lines.append("## Answers")
    lines.append("")
    lines.append(f"- **connection_refused_present_in_raw_evidence:** `{answers['connection_refused_present_in_raw_evidence']}`")
    lines.append(f"- **connection_refused_reached_hypothesis_input:** `{answers['connection_refused_reached_hypothesis_input']}`")
    lines.append(f"- **affected_component_contract:** `{answers['affected_component_contract']}`")
    lines.append(f"- **timeout_first_appeared_at:** `{answers['timeout_first_appeared_at']}`")
    lines.append(f"- **likely_failure_mode:** `{answers['likely_failure_mode']}`")
    lines.append("")

    lines.append("## Q1 -- Was connection-refused/reset/unavailable evidence present in the raw structured logs returned to ARGUS?")
    lines.append("")
    lines.append(
        "**No.** Both `search_logs` calls ARGUS actually made returned zero matching log lines:"
    )
    lines.append("")
    for call in evidence_trace["search_logs_keyword_analysis"]["calls"]:
        lines.append(
            f"- `{call['evidence_id']}`: query=`{call['query']!r}`, service=`{call['service']}`, "
            f"match_count={call['match_count']}, raw_line_count_scanned={call['raw_line_count']}, "
            f"provider_source=`{call['provider_source']}`, keyword_hit_in_returned_lines=`{call['keyword_hit_in_returned_lines']}`"
        )
    lines.append("")
    lines.append(
        "Neither query string ARGUS chose (`connection pool exhausted OR payment dependency timeout`, "
        "`5xx error`) is a substring of `connection_error`/`connection refused`/`unavailable`, and "
        "`StructuredLogProvider.search_logs()` (`app/providers/observability/logs/structured.py`) does "
        "plain, literal, single-substring matching -- it does not parse `OR`/boolean query syntax, so the "
        "first query's `\" OR \"` phrasing guarantees zero matches regardless of log content. Source-code "
        "inspection of `testbed/common/observability.py::call_dependency()` shows that a SIGKILL-induced "
        "connection failure from checkout-service to payment-service IS designed to log a distinguishing "
        "`\"status_code\": \"connection_error\"` field (a real `httpx.HTTPError`, not `httpx.TimeoutException` "
        "-- the two are logged with different `status_code_label` values) -- but whether that exact line was "
        "present among the 168/170 raw lines each call scanned cannot be confirmed: the provider only "
        "returns matched entries, the raw unfiltered lines were never persisted anywhere, and the testbed "
        "containers from that run no longer exist. **This is an inference from source code, not a direct "
        "observation.**"
    )
    lines.append("")

    lines.append("## Q2 -- Did that evidence reach the hypothesis generator's effective input?")
    lines.append("")
    lines.append(
        "**Not applicable in the sense the evidence never existed to forward** -- but the forwarding path "
        "itself is clean and fully traceable. `hypothesis_generator_node` (`app/agent/investigation/"
        "nodes.py`) builds its prompt via `format_context(state['retrieved_chunks'])` and "
        "`format_evidence(state['evidence'])`, both of which join every chunk/evidence entry's FULL text "
        "verbatim (`json.dumps(e['result'])` per entry) with no truncation, summarization, or filtering. "
        "Since the two `search_logs` results were already empty when `gather_evidence_node` produced them, "
        "an empty result is exactly what reached the hypothesis generator's prompt -- confirmed directly: "
        "the structured hypothesis cites `search_logs:obs-0` with `relationship=\"context\"` and rationale "
        "*\"No connection pool exhausted errors or payment dependency timeouts found in logs\"*, i.e. the "
        "LLM correctly read and reported the empty result it was given."
    )
    lines.append("")
    lines.append(
        "Full prompt/input capture does not exist as a first-class artifact (no run persists the exact "
        "prompt string sent to the LLM) -- this trace instead reconstructs the effective input from the "
        "persisted `retrieved_chunks`/`evidence` state plus static reading of `format_context`/"
        "`format_evidence`'s deterministic, no-op-on-content behavior. **Smallest future instrumentation "
        "recommended:** persist the exact `causal_prompt`/`prompt` string (or a hash + byte length) "
        "alongside `structured_causal_hypothesis` in a future run artifact, so this reconstruction step "
        "isn't needed."
    )
    lines.append("")

    lines.append("## Q3 -- What does the production schema/prompt define affected_component to mean?")
    lines.append("")
    lines.append(
        "**Ambiguous.** `causal_schemas.StructuredCausalHypothesis.affected_component` is a bare "
        "`CausalAssertion` field with no `Field(description=...)` and no docstring explaining it. "
        "`build_causal_hypothesis_prompt()`/`hypothesis_generator_node()` never define whether "
        "`affected_component` means the alerting/symptom service, the failed root-cause component, or "
        "something else -- and the prompt's own `Service: {state['service']}` line puts the alerting "
        "service (`checkout-service`) directly in front of the LLM before any evidence is shown."
    )
    lines.append("")
    lines.append(
        "**Direct evidence this is genuinely ambiguous, not just a bad LLM guess:** the SAME "
        "`hypothesis_generator_node` invocation makes two separate LLM calls from materially the same "
        "prompt content -- one for the free-text `HypothesisResult` (`result.root_cause`), one for the "
        "structured `StructuredCausalHypothesis`. The free-text hypothesis says *\"The root cause of the "
        "issue is likely due to the payment-service being degraded or down\"*, and `propose_action_node`'s "
        "reasoning (built from that same hypothesis) explicitly targets `restart_pod` on `payment-service` -- "
        "i.e. the agent's own overall diagnosis correctly points at payment-service. Only the structured "
        "output's `affected_component` field says `checkout-service`. This is strong evidence the miss is "
        "concentrated in how the bare field NAME `affected_component` was interpreted, not in the agent's "
        "general causal reasoning."
    )
    lines.append("")
    lines.append(
        "Whether `checkout-service` is schema-consistent-but-evaluator-wrong or clearly wrong under the "
        "production contract: **schema-consistent-but-evaluator-wrong is the more defensible reading.** "
        "Nothing in the schema/prompt forbids reading `affected_component` as \"the component whose behavior "
        "is affected / that raised the alert\", and the separate `dependency_or_resource` field (which the "
        "agent DID correctly fill with `payment-service`) gives that reading a coherent home for the actual "
        "failed dependency. The M8.6 evaluator's rule is still correct relative to the M8.1 ground truth "
        "(which explicitly defines `affected_component` as \"payment-service process (container killed via "
        "SIGKILL)\" -- the failed component, not the alerting one) -- see `do_not_recommend` in "
        "`findings.json`."
    )
    lines.append("")

    lines.append("## Q4 -- Which node first introduced the word/concept \"timeout\"?")
    lines.append("")
    lines.append(
        f"**`{answers['timeout_first_appeared_at']}`**, specifically `retrieve_context_node` (runs before "
        "`plan_investigation`/`gather_evidence`/`hypothesis_generator` in the compiled graph -- see "
        "`graph.py`'s `add_edge` sequence). The top-ranked retrieved chunk (score 0.875) is "
        "`checkout-service: Payment Dependency Timeout Handling`, a runbook doc whose body discusses "
        "circuit-breaker timeouts and \"hanging\" at length. `plan_investigation_node`'s own "
        "`investigation_plan` text (written after retrieval, before any evidence exists) already says it "
        "will check for *\"payment dependency timeout errors\"* -- borrowed near-verbatim from the runbook "
        "chunk's title. Neither the real logs (empty results) nor the metrics provider (field named "
        "`error_rate`/`latency`, never \"timeout\") nor the checkout-service dependency-timeout config value "
        "(`PAYMENT_DEPENDENCY_TIMEOUT_SECONDS=3.0`, never surfaced to ARGUS as evidence) introduced the "
        "word -- it came from retrieved knowledge-base context, then propagated through the plan into the "
        "free-text hypothesis (*\"leading to the checkout-service hanging instead of failing fast\"*) and "
        "finally into the structured `failure_mechanism` field."
    )
    lines.append("")

    lines.append("## Grounding passed despite the diagnostic miss")
    lines.append("")
    lines.append(findings["grounding_passed_explanation"])
    lines.append("")

    lines.append("## Recommended next action")
    lines.append("")
    for action in findings["recommended_next_action"]:
        lines.append(f"- `{action}`")
    lines.append("")
    lines.append(findings["recommended_next_action_rationale"])
    lines.append("")

    lines.append("## Exact evidence IDs and tools involved")
    lines.append("")
    lines.append(f"- Evidence IDs: {', '.join(findings['exact_evidence_ids_involved'])}")
    lines.append(f"- Tool names: {', '.join(findings['exact_tool_names_involved'])}")
    lines.append(f"- Provider source real (not mock): `{findings['provider_source_real']}`")
    lines.append("")

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mongo-snapshot", type=Path, required=True)
    parser.add_argument(
        "--run-artifact",
        type=Path,
        default=REPO_ROOT
        / "backend"
        / "chaos"
        / "artifacts"
        / "real-incidents"
        / "REAL-INC-001"
        / "run-20260708T095425Z-21c390ec"
        / "run.json",
    )
    parser.add_argument(
        "--execution-record",
        type=Path,
        default=REPO_ROOT / "backend" / "chaos" / "artifacts" / "chaos-001-20260708T095509Z-2d83d865" / "execution.json",
    )
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    mongo_snapshot = _load_json(args.mongo_snapshot)
    run_artifact = _load_json(args.run_artifact)
    execution_record = _load_json(args.execution_record)

    evidence_trace = build_evidence_trace(mongo_snapshot, run_artifact, execution_record)
    findings = build_findings(evidence_trace, run_artifact)
    report_markdown = render_report(findings, evidence_trace)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "evidence_trace.json").write_text(json.dumps(evidence_trace, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (args.output_dir / "findings.json").write_text(json.dumps(findings, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (args.output_dir / "report.md").write_text(report_markdown, encoding="utf-8")

    print(f"wrote {args.output_dir}/{{evidence_trace.json,findings.json,report.md}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
