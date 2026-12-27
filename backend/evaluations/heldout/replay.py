"""Puts stored model answers through the current deterministic checks.

    python -m evaluations.heldout.replay V1:b V2:c

No model is called. Each run's answer and evidence are exactly as recorded, so a
changed outcome is the doing of the checks. Changes to what a model is shown, or
to which observations it asks for, are not covered.
"""

from __future__ import annotations

import json
import sys

from app.agent.investigation import gated
from app.agent.investigation.causal_chain import ASSERTING, CONFIRMED, named_service
from evaluations.heldout.run import HERE


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def replay(case, folder) -> dict:
    summary, truth = read(folder / "hypothesis.json"), read(case / "ground_truth.json")
    evidence = read(folder / "evidence.json")["tool_evidence"]
    state = {"evidence": evidence, "service": read(case / "alert.json")["service"]}
    now = gated.conclude(state, summary.get("hypothesis") or None, [], "ok")["outcome"]
    before = summary["outcome"]
    expected = truth.get("expected_root_cause_component")
    wanted = truth.get("expected_outcome") or ("cause" if expected else "no_fault")

    def side(outcome):
        root = named_service(outcome.get("root_cause_component")) if outcome["status"] in ASSERTING else None
        return {"status": outcome["status"], "component": root}

    return {"case": case.name, "diagnosis_id": folder.name, "expected_outcome": wanted, "expected_component": expected,
            "recorded": side(before), "replayed": side(now)}


def tally(rows, side) -> dict:
    faults = [r for r in rows if r["expected_component"] and r["expected_outcome"] == "cause"]
    healthy = [r for r in rows if r["expected_outcome"] == "no_fault"]

    def count(group, test):
        return f"{sum(1 for r in group if test(r))}/{len(group)}"

    return {
        "right_service_on_answerable_faults": count(faults, lambda r: r[side]["component"] == r["expected_component"]),
        "confirmed_right": count(faults, lambda r: r[side]["status"] == CONFIRMED and r[side]["component"] == r["expected_component"]),
        "confirmed_wrong": count(rows, lambda r: r[side]["status"] == CONFIRMED and r[side]["component"] != r["expected_component"]),
        "healthy_blamed": count(healthy, lambda r: r[side]["component"] is not None),
        "healthy_confirmed": count(healthy, lambda r: r[side]["status"] == CONFIRMED),
    }


def main() -> None:
    document = {}
    for wanted in sys.argv[1:]:
        version, _, prefix = wanted.partition(":")
        rows = [
            replay(case, folder)
            for case in sorted((HERE / f"ARGUS_HELDOUT_{version}").iterdir())
            for folder in sorted((case / "diagnoses").glob(f"{prefix}-*"))
        ]
        document[wanted] = {
            "runs": len(rows),
            "recorded": tally(rows, "recorded"),
            "replayed": tally(rows, "replayed"),
            "changed": [r for r in rows if r["recorded"] != r["replayed"]],
        }
    print(json.dumps(document, indent=1))


if __name__ == "__main__":
    main()
