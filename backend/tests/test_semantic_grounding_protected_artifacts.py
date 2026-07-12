"""M9.7 required tests #19/#20: V2 historical behavior remains reproducible
in comparison mode, and the protected-artifact hash audit passes.

M10.10 HARDEN-001 note: the hash audit compares against a manifest generated
by re-hashing files on disk. Historically it hashed raw filesystem bytes,
which differ from the git-stored content whenever the checkout's line-ending
config (e.g. Windows `core.autocrlf=true`) rewrites tracked text to CRLF:
a false positive unrelated to real content drift. `freeze_m9_7_sources.py`/
`audit_m9_7_immutable_paths.py` now hash line-ending-normalized content
instead (`sha256_of_normalized`), and the derived `showcase/**` package was
retired from this historical-source manifest (it is separately, correctly
protected by `build_showcase_package.py` + `validate_showcase_package.py` /
`showcase/manifest.json`, which regenerate deterministically and are not
tied to a one-time pre-M9.7 snapshot)."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend" / "scripts"))


def test_m9_7_protected_artifact_hash_audit_passes():
    import audit_m9_7_immutable_paths

    assert audit_m9_7_immutable_paths.main() == 0


def test_m9_7_freeze_manifest_covers_real_inc_004_and_005():
    freeze_path = REPO_ROOT / "backend" / "evaluations" / "manifests" / "m9_7_pre_change_freeze_v1.json"
    frozen = json.loads(freeze_path.read_text(encoding="utf-8"))
    sources = frozen["immutable_sources"]
    assert "REAL-INC-004.run" in sources
    assert "REAL-INC-005.run" in sources
    assert "contract.causal_grounding" in sources
    assert "contract.evidence_identity" in sources


def test_m9_7_freeze_manifest_no_longer_protects_derived_showcase_files():
    """Regression guard for HARDEN-001 Strategy C: the derived showcase
    package must not reappear in this historical-source manifest, since it is
    already correctly, separately protected by the reproducible showcase
    builder plus `showcase/manifest.json`. Re-adding it here would silently
    reintroduce the same permanent false-positive drift this milestone fixed."""
    freeze_path = REPO_ROOT / "backend" / "evaluations" / "manifests" / "m9_7_pre_change_freeze_v1.json"
    frozen = json.loads(freeze_path.read_text(encoding="utf-8"))
    sources = frozen["immutable_sources"]
    assert not any(key.startswith("showcase.") for key in sources), (
        "derived showcase.* entries must not be protected by the M9.7 pre-change freeze"
    )


def test_v2_grounding_behavior_is_reproduced_unchanged_via_the_same_causal_grounding_module():
    """The evaluation runner computes v2_result by calling causal_grounding.
    validate_causal_grounding_v3() directly -- the exact same, completely
    unmodified V2 structural validator production uses -- never a
    reimplementation. This proves the comparison's 'v2_result' column is
    genuinely historical V2 behavior, not a V3-flavored approximation."""
    from app.agent.investigation import causal_grounding
    from evaluations.semantic_grounding import runner

    assert runner.validate_causal_grounding_v3 is causal_grounding.validate_causal_grounding_v3


def test_v2_result_for_a_known_structurally_grounded_case_is_grounded():
    from evaluations.semantic_grounding.cases import FROZEN_CASES
    from evaluations.semantic_grounding.runner import run_case

    case = next(c for c in FROZEN_CASES if c.case_id == "SG-001")
    result = run_case(case, judge_enabled=False)
    # SG-001's citation is structurally valid (a real, known evidence_id with
    # relationship=supports) -- V2 must say "grounded" regardless of V3's
    # semantic verdict, exactly reproducing REAL-INC-001's own persisted
    # grounding_result.grounding_valid=true.
    assert result.v2_result == "grounded"
