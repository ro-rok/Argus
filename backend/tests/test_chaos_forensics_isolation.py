"""M8.7 contamination/architecture-boundary tests, mirroring
test_chaos_evaluator_isolation.py's AST-based approach, scoped to the new
`evaluations.chaos.forensics` submodule.

The forensics package only ever analyzes already-persisted incident state
(dicts) -- it must never import the production graph/nodes/worker/API/
services, and (like the rest of `evaluations.chaos`) needs nothing from
`backend/app/` at all.
"""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = REPO_ROOT / "backend" / "app"
FORENSICS_DIR = REPO_ROOT / "backend" / "evaluations" / "chaos" / "forensics"


def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    return modules


def test_forensics_never_imports_app_at_all():
    offenders = []
    for path in FORENSICS_DIR.rglob("*.py"):
        for module in _imported_modules(path):
            if module == "app" or module.startswith("app."):
                offenders.append((str(path.relative_to(REPO_ROOT)), module))
    assert offenders == [], f"evaluations.chaos.forensics must not import backend/app/ at all: {offenders}"


def test_production_app_package_never_imports_evaluations_chaos_forensics():
    offenders = []
    for path in APP_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name == "evaluations" or alias.name.startswith("evaluations.") for alias in node.names):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
            elif isinstance(node, ast.ImportFrom):
                if node.module and (node.module == "evaluations" or node.module.startswith("evaluations.")):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], f"production code must never import evaluations (including evaluations.chaos.forensics): {offenders}"


def test_forensics_files_are_not_empty_the_check_itself_is_meaningful():
    assert list(FORENSICS_DIR.glob("*.py")), "no evaluations/chaos/forensics files found -- isolation check would be vacuous"
