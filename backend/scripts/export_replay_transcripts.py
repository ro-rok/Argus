"""M9.2: exports ARGUS_INVESTIGATION_REPLAY_V1 replay transcripts for
REAL-INC-001, REAL-INC-002, and REAL-INC-003 to the showcase package source
area (`showcase/incidents/<incident_id>/replay.json`).

These are derived, immutable outputs: rebuilding from identical source
artifacts and an unchanged generator produces byte-identical JSON (no
wall-clock timestamps are embedded in the content). They are replaced only
by re-running this script after a source artifact or generator-version
change, never hand-edited.

Run with:
    python backend/scripts/export_replay_transcripts.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.replay.build_replay import (  # noqa: E402
    build_real_inc_001_transcript,
    build_real_inc_002_transcript,
    build_real_inc_003_transcript,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SHOWCASE_INCIDENTS_DIR = REPO_ROOT / "showcase" / "incidents"

BUILDERS = {
    "REAL-INC-001": build_real_inc_001_transcript,
    "REAL-INC-002": build_real_inc_002_transcript,
    "REAL-INC-003": build_real_inc_003_transcript,
}


def canonical_json(transcript) -> str:
    return json.dumps(transcript.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def main() -> None:
    for incident_id, builder in BUILDERS.items():
        transcript = builder()
        output_dir = SHOWCASE_INCIDENTS_DIR / incident_id
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "replay.json"
        output_path.write_text(canonical_json(transcript), encoding="utf-8")
        print(f"Wrote {output_path.relative_to(REPO_ROOT)} ({len(transcript.timeline_events)} events).")


if __name__ == "__main__":
    main()
