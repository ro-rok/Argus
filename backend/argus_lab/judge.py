"""Optional semantic judgment of the claims deterministic rules cannot settle.

The request for each claim is built here, once, and stored next to the
diagnosis as `judge_request.json`. The local runner below and the browser's
bring-your-own-key path both send that stored request unchanged, so there is one
prompt and one schema. Results are kept apart from the deterministic audit.

The models are OpenAI's hosted ones: "local" means this client runs on the
developer's machine, not the model.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from app.agent.investigation.semantic_judge import SemanticJudgeOutput, _build_judge_prompt
from app.providers.llm.routing import SpendLedger

REQUEST_CONTRACT = "ARGUS_JUDGE_REQUEST_V1"
DEFAULT_JUDGE_MODEL = "gpt-6.1-terra"
ESCALATION_MODEL = "gpt-6.2-sol"
#: USD per million (input, output) tokens, checked 2026-12-24.
PRICES = {"gpt-6.1-terra": (1.00, 5.00), "gpt-6.2-sol": (2.00, 10.00)}
MAX_OUTPUT_TOKENS = 2_000
MAX_EVIDENCE_CHARS = 1_800
STATUSES = ("supported", "unsupported", "contradicted", "insufficient_evidence")


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _strict_schema() -> dict:
    """OpenAI strict mode wants every property required and no defaults."""
    schema = SemanticJudgeOutput.model_json_schema()
    for prop in schema["properties"].values():
        prop.pop("default", None)
    schema["required"] = list(schema["properties"])
    schema["additionalProperties"] = False
    return schema


def _evidence_payload(cited: list[str], evidence: dict) -> list[dict]:
    tools = {item.get("evidence_id"): item for item in evidence.get("tool_evidence", [])}
    chunks = {f"retrieval:{c.get('chunk_id')}": c for c in evidence.get("retrieved", [])}
    payload = []
    for evidence_id in cited:
        if evidence_id in tools:
            item = tools[evidence_id]
            payload.append({
                "evidence_id": evidence_id, "source": "tool_result", "tool": item.get("tool"),
                "args": item.get("args"), "content": json.dumps(item.get("result"), sort_keys=True)[:MAX_EVIDENCE_CHARS],
            })
        elif evidence_id in chunks:
            chunk = chunks[evidence_id]
            payload.append({
                "evidence_id": evidence_id, "source": "retrieved_context",
                "content": str(chunk.get("text") or chunk.get("content") or "")[:MAX_EVIDENCE_CHARS],
            })
    return payload


def build_requests(diagnosis_dir: Path) -> dict | None:
    """Writes `judge_request.json`. Returns `None` when nothing needs judgment."""
    audit = _read(diagnosis_dir / "audit.json")
    evidence = _read(diagnosis_dir / "evidence.json")
    requests = []
    for claim in audit["claims"]:
        if claim["verdict"] != "needs_semantic_judgment" or not claim.get("value"):
            continue
        cited = [e["evidence_id"] for e in claim.get("evidence", []) if e.get("relationship") == "supports"]
        payload = _evidence_payload(cited, evidence)
        if payload:
            requests.append({"field": claim["field"], "value": claim["value"],
                             "prompt": _build_judge_prompt(claim["field"], claim["value"], payload)})
    if not requests:
        return None
    document = {
        "contract_version": REQUEST_CONTRACT,
        "default_model": DEFAULT_JUDGE_MODEL,
        "allowed_models": sorted(PRICES),
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "response_schema": _strict_schema(),
        "requests": requests,
    }
    _write(diagnosis_dir / "judge_request.json", document)
    return document


def _call_openai(model: str, prompt: str, schema: dict) -> tuple[dict, int, int]:
    from openai import OpenAI

    response = OpenAI(api_key=os.environ["OPENAI_API_KEY"], max_retries=1, timeout=90).chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_completion_tokens=MAX_OUTPUT_TOKENS,
        response_format={"type": "json_schema", "json_schema": {"name": "judgment", "strict": True, "schema": schema}},
    )
    return (json.loads(response.choices[0].message.content),
            response.usage.prompt_tokens, response.usage.completion_tokens)


def run_judge(
    diagnosis_dir: Path, *, model: str = DEFAULT_JUDGE_MODEL, escalation: str | None = ESCALATION_MODEL, call=_call_openai,
) -> dict:
    """Judges each stored request. A claim the first model calls
    `insufficient_evidence` is ambiguous, and is asked again of `escalation`;
    both answers are recorded."""
    out_path = diagnosis_dir / "semantic.json"
    if out_path.exists():
        raise FileExistsError(f"{out_path} exists; a recorded judgment is not overwritten")
    document = _read(diagnosis_dir / "judge_request.json")
    for name in filter(None, (model, escalation)):
        if name not in PRICES:
            raise ValueError(f"{name!r} is not an approved judge model: {sorted(PRICES)}")
    ledger = SpendLedger()

    def ask(name: str, prompt: str) -> dict:
        in_price, out_price = PRICES[name]
        ledger.check((len(prompt) / 4 * in_price + MAX_OUTPUT_TOKENS * out_price) / 1_000_000)
        answer, input_tokens, output_tokens = call(name, prompt, document["response_schema"])
        cost = (input_tokens * in_price + output_tokens * out_price) / 1_000_000
        ledger.add(name, input_tokens, output_tokens, cost)
        status = answer.get("support_status")
        return {
            "model": name, "status": status if status in STATUSES else "insufficient_evidence",
            "reason": str(answer.get("reason", ""))[:400], "input_tokens": input_tokens,
            "output_tokens": output_tokens, "estimated_cost_usd": round(cost, 6),
        }

    claims = []
    for request in document["requests"]:
        answers = [ask(model, request["prompt"])]
        if escalation and answers[0]["status"] == "insufficient_evidence":
            answers.append(ask(escalation, request["prompt"]))
        claims.append({"field": request["field"], "value": request["value"], "status": answers[-1]["status"],
                       "reason": answers[-1]["reason"], "answers": answers})
    result = {
        "contract_version": "ARGUS_SEMANTIC_JUDGMENT_V1",
        "judged_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "claims": claims,
        "estimated_cost_usd": round(sum(a["estimated_cost_usd"] for c in claims for a in c["answers"]), 6),
    }
    _write(out_path, result)
    return result
