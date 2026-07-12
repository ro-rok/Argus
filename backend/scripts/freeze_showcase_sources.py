"""M9 Phase 1: freeze the exact identity (SHA-256) of every accepted source
artifact and protected contract module that M9's generated showcase evidence
(Phase B corpus manifest, replay transcripts, showcase package) is derived
from or bound by.

This script does not modify any source. It reads each accepted M7/M8
artifact and protected contract/provider module, hashes its raw bytes, and
writes a single frozen manifest to
`backend/evaluations/manifests/showcase_source_freeze_v1.json`.

Two things depend on this manifest:
  1. Every M9-generated artifact (Phase B corpus manifest, replay
     transcripts, showcase package files) records `source_hashes` copied
     from here, so a reader can verify what exact bytes a derived artifact
     came from without trusting prose claims.
  2. `backend/scripts/audit_forbidden_file_changes.py` re-hashes the same
     paths and diffs against this frozen manifest to prove M9 never mutated
     a real-incident artifact, a frozen M7 baseline artifact, an M8 forensic
     report, or a production contract/provider module.

Re-running this script recomputes hashes from whatever is currently on
disk -- it does not itself enforce immutability, it only records identity.
Run `audit_forbidden_file_changes.py` (which compares against a
git-committed copy of this manifest) to detect drift.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"

FREEZE_CONTRACT_VERSION = "ARGUS_SHOWCASE_SOURCE_FREEZE_V1"
OUTPUT_PATH = BACKEND_ROOT / "evaluations" / "manifests" / "showcase_source_freeze_v1.json"

# (key, path relative to repo root). Every path here is treated as an
# immutable, accepted M7/M8 artifact or a protected production module for
# the duration of M9 -- see ROADMAP.md / docs/progress-notes.md for
# acceptance history. M9 must never write to any of these paths.
SOURCE_PATHS: dict[str, str] = {
    # REAL-INC-001 (M8.5/M8.7) -- canonical run is the completed one, not the
    # earlier failed-preflight attempt (run-20260708T095138Z-9ef12b8f), which
    # is itself left untouched on disk but is not a diagnostic source.
    "REAL-INC-001.run": "backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json",
    "REAL-INC-001.discarded_preflight_run": "backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095138Z-9ef12b8f/run.json",
    "REAL-INC-001.forensic_report": "backend/evaluations/chaos/forensics/REAL-INC-001/report.md",
    "REAL-INC-001.forensic_findings": "backend/evaluations/chaos/forensics/REAL-INC-001/findings.json",
    "REAL-INC-001.forensic_evidence_trace": "backend/evaluations/chaos/forensics/REAL-INC-001/evidence_trace.json",
    # REAL-INC-002 (M8.8/M8.9)
    "REAL-INC-002.run": "backend/chaos/artifacts/real-incidents/REAL-INC-002/run-20260708T170507Z-4826ef46/run.json",
    "REAL-INC-002.forensic_report": "backend/evaluations/chaos/forensics/REAL-INC-002/report.md",
    "REAL-INC-002.forensic_findings": "backend/evaluations/chaos/forensics/REAL-INC-002/findings.json",
    "REAL-INC-002.forensic_evidence_trace": "backend/evaluations/chaos/forensics/REAL-INC-002/evidence_trace.json",
    "REAL-INC-002.causal_contract_comparison": "backend/evaluations/chaos/causal_contract_comparisons/m8-9-real-inc-002-comparison-1/comparison.json",
    "REAL-INC-002.causal_contract_comparison_report": "backend/evaluations/chaos/causal_contract_comparisons/m8-9-real-inc-002-comparison-1/report.md",
    # REAL-INC-003 (M8.10)
    "REAL-INC-003.run": "backend/chaos/artifacts/real-incidents/REAL-INC-003/run-20260708T180708Z-0e354a2e/run.json",
    "REAL-INC-003.forensic_report": "backend/evaluations/chaos/forensics/REAL-INC-003/report.md",
    "REAL-INC-003.forensic_findings": "backend/evaluations/chaos/forensics/REAL-INC-003/findings.json",
    "REAL-INC-003.forensic_evidence_trace": "backend/evaluations/chaos/forensics/REAL-INC-003/evidence_trace.json",
    # Frozen M7 golden dataset / baseline / comparison (ARGUS_E2E_BASELINE_V1)
    "M7.manifest": "backend/evaluations/manifests/argus_e2e_manifest_v1.json",
    "M7.baseline_records": "backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/records.json",
    "M7.baseline_summary": "backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/summary.json",
    "M7.baseline_report": "backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/report.md",
    "M7.comparison_records": "backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/records.json",
    "M7.comparison_paired_analysis": "backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/paired_analysis.json",
    "M7.comparison_structured_summary": "backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/structured_summary.json",
    "M7.comparison_v1_summary": "backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/v1_summary.json",
    "M7.comparison_report": "backend/evaluations/comparisons/argus-e2e-causal-comparison-v1-live-run-1/comparison_report.md",
    "data.synthetic_incidents": "data/synthetic/incidents.json",
    "data.synthetic_runbooks": "data/synthetic/runbooks.json",
    # Protected production contracts/providers M9 must not modify.
    "contract.causal_schemas": "backend/app/agent/investigation/causal_schemas.py",
    "contract.tool_query_contract": "backend/app/agent/investigation/tool_query_contract.py",
    "contract.structured_log_provider": "backend/app/providers/observability/logs/structured.py",
    "contract.scorer_v3": "backend/evaluations/chaos/scorer_v3.py",
    "contract.scorer_v2": "backend/evaluations/chaos/scorer.py",
    "contract.chaos_match": "backend/chaos/real_incident/chaos_match.py",
    "contract.knowledge_repository": "backend/app/repositories/knowledge.py",
    "contract.retrieval": "backend/app/agent/investigation/retrieval.py",
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def sha256_of_normalized(path: Path) -> str:
    """Line-ending-normalized content hash (CRLF/CR collapsed to LF).

    Git stores blobs LF-normalized internally; a checkout with
    `core.autocrlf=true` (the common Windows default) rewrites tracked text
    files to CRLF on disk. Hashing raw filesystem bytes then makes identical,
    unmodified content hash differently purely depending on which OS/git
    config checked it out, which is a false positive for any freeze/audit
    that compares a hash recorded on one checkout against another. Used only
    by the M9.6/M9.7 pre-change freeze and audit pair, which have no other
    consumer relying on their exact hash values, unlike `sha256_of` above
    (relied on by `showcase_source_freeze_v1.json` and the replay transcripts'
    embedded `source_hashes`, left untouched here to avoid an unrelated
    ripple).
    """
    digest = hashlib.sha256()
    digest.update(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
    return digest.hexdigest()


def build_freeze() -> dict:
    sources: dict[str, dict] = {}
    missing: list[str] = []
    for key, rel_path in sorted(SOURCE_PATHS.items()):
        abs_path = REPO_ROOT / rel_path
        if not abs_path.is_file():
            missing.append(rel_path)
            continue
        sources[key] = {
            "path": rel_path,
            "sha256": sha256_of(abs_path),
            "size_bytes": abs_path.stat().st_size,
        }

    if missing:
        raise FileNotFoundError(
            "M9 source freeze cannot proceed; missing required source artifact(s): "
            + ", ".join(missing)
        )

    return {
        "contract_version": FREEZE_CONTRACT_VERSION,
        "source_count": len(sources),
        "sources": sources,
    }


def main() -> None:
    freeze = build_freeze()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(freeze, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)} ({freeze['source_count']} sources).")


if __name__ == "__main__":
    sys.exit(main())
