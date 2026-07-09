"""M9.3 offline tests: provider-row structure and (critically) a regression
test locking in the fix for a real incident during M9 development, where
`backend/scripts/run_embedding_validation.py` set MONGODB_URI="" *inside* a
function, too late to prevent `app.core.config.get_settings()` (lru_cache'd)
from having already cached a real MONGODB_URI from an earlier call in the
same process -- causing an unintended live write to the configured Atlas
cluster. The fix moves the env override to true module-import time and adds
a hard runtime assertion; both are verified structurally here so this class
of bug cannot silently regress.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EMBEDDING_SCRIPT_PATH = REPO_ROOT / "backend" / "scripts" / "run_embedding_validation.py"


def test_embedding_script_sets_env_override_before_any_other_import():
    """The MONGODB_URI/REDIS_URL override must appear before the first
    non-stdlib import in the file -- verified by checking it precedes the
    `evaluations.model_validation.embedding_validation` import line."""
    lines = EMBEDDING_SCRIPT_PATH.read_text(encoding="utf-8").splitlines()
    env_override_line = next(i for i, line in enumerate(lines) if 'os.environ["MONGODB_URI"] = ""' in line)
    first_project_import_line = next(
        i for i, line in enumerate(lines) if line.strip().startswith("from evaluations.")
    )
    assert env_override_line < first_project_import_line, (
        "MONGODB_URI override must be set before importing evaluations.model_validation.embedding_validation "
        "(which may transitively cause app.core.config.get_settings() to be called and cached with a real URI)"
    )


def test_embedding_script_has_no_env_override_inside_a_function():
    """The previous (buggy) version set the override inside
    run_hybrid_reference_point() itself, after other calls in the same
    process had already cached get_settings(). It must only appear at
    module level now."""
    source = EMBEDDING_SCRIPT_PATH.read_text(encoding="utf-8")
    lines = source.splitlines()
    for i, line in enumerate(lines):
        if 'os.environ["MONGODB_URI"] = ""' in line:
            # Walk backwards: the nearest non-blank preceding line at a
            # shallower or equal indent should not be inside a `def`.
            indent = len(line) - len(line.lstrip())
            assert indent == 0, f"MONGODB_URI override at line {i + 1} is indented (inside a function/block), expected module-level (indent 0)"


def test_run_hybrid_reference_point_has_safety_assertion():
    source = EMBEDDING_SCRIPT_PATH.read_text(encoding="utf-8")
    assert "InMemoryKnowledgeRepository" in source
    assert "raise RuntimeError" in source
    func_start = source.index("def run_hybrid_reference_point")
    func_body = source[func_start : func_start + 2000]
    assert "isinstance(knowledge_repository, InMemoryKnowledgeRepository)" in func_body


def test_build_phase_b_retrieval_evidence_script_also_sets_override_early():
    """Sibling script using the same pattern -- confirm it isn't affected
    by the same class of bug."""
    path = REPO_ROOT / "backend" / "scripts" / "build_phase_b_retrieval_evidence.py"
    lines = path.read_text(encoding="utf-8").splitlines()
    env_override_line = next(i for i, line in enumerate(lines) if 'os.environ["MONGODB_URI"] = ""' in line)
    first_sys_path_line = next(i for i, line in enumerate(lines) if "sys.path.insert" in line)
    assert env_override_line < first_sys_path_line


def test_model_validation_scripts_never_touch_knowledge_repository():
    """run_model_validation.py (Suite A/B model comparison) must never
    import app.repositories.knowledge / app.agent.investigation.retrieval --
    it has no legitimate reason to touch the knowledge repository at all."""
    path = REPO_ROOT / "backend" / "scripts" / "run_model_validation.py"
    source = path.read_text(encoding="utf-8")
    assert "app.repositories.knowledge" not in source
    assert "app.agent.investigation.retrieval" not in source
