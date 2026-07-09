"""M9.3 pre-live gate step: freezes the 8 MODEL_VALIDATION_INPUT_V1 records
(REAL-INC-001/002/003 + 5 golden incidents) to disk BEFORE any live model
call is made. This is what gate items 8/9 (PRE-LIVE MODEL VALIDATION GATE)
require: frozen, hash-bound inputs that every compared model will receive
byte-identically.

Run with:
    python backend/scripts/freeze_model_validation_inputs.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.model_validation.build_inputs import build_all_frozen_inputs  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = REPO_ROOT / "backend" / "evaluations" / "model_validation" / "inputs" / "model_validation_inputs_v1.json"


def main() -> None:
    inputs = build_all_frozen_inputs()
    payload = {
        "contract_version": "MODEL_VALIDATION_INPUT_V1",
        "case_count": len(inputs),
        "cases": [item.model_dump(mode="json") for item in inputs],
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)} ({len(inputs)} frozen cases).")
    for item in inputs:
        print(f"  {item.case_id}: input_sha256={item.input_sha256[:16]}...")


if __name__ == "__main__":
    main()
