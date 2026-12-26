"""Runs one configuration and model over held-out cases, and scores stored runs.

    python -m evaluations.heldout.run run --config B --model gpt-6-luna [--repeat 1] [case ...]
    python -m evaluations.heldout.run report

`run` calls a paid model and needs ARGUS_SPEND_LEDGER. A run that already exists
is skipped; one that fails is recorded in `failures.jsonl`, not retried.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.agent.investigation.gated import GATED_PROMPT_VERSION
from app.providers.llm import routing
from argus_lab.score import score_run, summarize

HERE = Path(__file__).resolve().parent
#: C and D are the gated investigation before and after the second reliability pass.
CONFIGS = {"A": "baseline", "B": "gated", "C": "gated", "D": "gated"}


def case_set() -> tuple[Path, Path]:
    """`ARGUS_HELDOUT_SET=V2` selects the second set; its results are kept apart."""
    version = os.getenv("ARGUS_HELDOUT_SET", "V1")
    return HERE / f"ARGUS_HELDOUT_{version}", HERE / ("results" if version == "V1" else f"results_{version.lower()}")


def redact(message: str) -> str:
    """Provider errors name the account; the record is published, so it does not."""
    return re.sub(r"\borg_[A-Za-z0-9]+", "org_[redacted]", message)


def diagnosis_id(config: str, model: str, repeat: int) -> str:
    return f"{config.lower()}-{model.split('/')[-1]}-{repeat}"


def run(config: str, model: str, repeat: int, cases: list[str]) -> None:
    CASES, RESULTS = case_set()
    from argus_lab.diagnose import diagnose

    if not os.getenv("ARGUS_SPEND_LEDGER"):
        raise SystemExit("Set ARGUS_SPEND_LEDGER so paid calls are counted against the budget.")
    for case in cases:
        bundle = CASES / case
        name = diagnosis_id(config, model, repeat)
        if (bundle / "diagnoses" / name).exists():
            print(f"{case} {name}: already recorded")
            continue
        try:
            with routing.pin_model(model):
                diagnose(bundle, name, model_info={"provider": routing.model_spec(model).provider, "pinned": model},
                         mode=CONFIGS[config])
        except Exception as error:  # noqa: BLE001 - the failure is the result
            cause = error.__cause__ or error
            entry = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "case": case, "diagnosis_id": name,
                     "error": type(cause).__name__, "detail": redact(str(cause))[:200]}
            RESULTS.mkdir(exist_ok=True)
            with open(RESULTS / "failures.jsonl", "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry) + "\n")
            shutil.rmtree(bundle / "diagnoses" / name, ignore_errors=True)
            print(f"{case} {name}: FAILED {entry['error']}: {entry['detail']}")
            continue
        row = score_run(bundle, name)
        print(f"{case} {name}: {row['status']} asserted={row['asserted_component']} expected={row['expected_component']} "
              f"calls={row['model_calls']} cost={row['estimated_cost_usd']} spent={routing.SpendLedger().total():.4f}")


def provenance(folder: Path) -> dict:
    """What produced a run, read from its own trace."""
    trace = json.loads((folder / "trace.json").read_text(encoding="utf-8"))
    gated = trace.get("investigation_mode") == "gated"
    return {
        "mode": "gated" if gated else "baseline",
        "prompt_version": GATED_PROMPT_VERSION if gated else trace.get("investigation_guidance_version"),
        "started_at": trace.get("started_at"),
    }


CAUSAL_FIELDS = ("failure_mechanism", "causal_consequence", "dependency_or_resource")


def judged(folder: Path) -> dict:
    """The semantic judge's verdicts on the causal claims, where it was run. Kept
    apart from the frozen scorer, which does not use them."""
    path = folder / "semantic.json"
    if not path.exists():
        return {"causal_claims_judged": None, "causal_claims_accepted": None, "judge_models": []}
    claims = [c for c in json.loads(path.read_text(encoding="utf-8"))["claims"] if c["field"] in CAUSAL_FIELDS]
    return {
        "causal_claims_judged": len(claims),
        "causal_claims_accepted": sum(1 for c in claims if c["status"] == "supported"),
        "judge_models": sorted({a["model"] for c in claims for a in c["answers"]}),
    }


def case_info(bundle: Path) -> dict:
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    truth = json.loads((bundle / "ground_truth.json").read_text(encoding="utf-8"))
    return {
        "case": bundle.name,
        "origin": manifest["origin"],
        "category": truth.get("category"),
        "config": manifest["reproducibility"].get("config"),
        "manifest_sha256": hashlib.sha256((bundle / "manifest.json").read_bytes()).hexdigest(),
    }


def report() -> None:
    CASES, RESULTS = case_set()
    rows = []
    for bundle in sorted(CASES.iterdir()):
        for folder in sorted((bundle / "diagnoses").glob("*")):
            rows.append(score_run(bundle, folder.name) | provenance(folder) | judged(folder))
    failures_path = RESULTS / "failures.jsonl"
    failures = [json.loads(line) for line in failures_path.read_text(encoding="utf-8").splitlines()] if failures_path.exists() else []
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row["diagnosis_id"], []).append(row)
    RESULTS.mkdir(exist_ok=True)
    document = {
        "protocol": CASES.name,
        "cases": [case_info(bundle) for bundle in sorted(CASES.iterdir())],
        "failures": failures,
        "summaries": {name: summarize(group) for name, group in sorted(groups.items())},
        "runs": rows,
    }
    (RESULTS / "scores.json").write_text(json.dumps(document, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(document["summaries"], indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(prog="evaluations.heldout.run")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("run")
    one.add_argument("--config", choices=sorted(CONFIGS), required=True)
    one.add_argument("--model", required=True)
    one.add_argument("--repeat", type=int, default=1)
    one.add_argument("cases", nargs="*")
    commands.add_parser("report")
    args = parser.parse_args()
    if args.command == "report":
        report()
    else:
        run(args.config, args.model, args.repeat, args.cases or sorted(p.name for p in case_set()[0].iterdir()))


if __name__ == "__main__":
    main()
