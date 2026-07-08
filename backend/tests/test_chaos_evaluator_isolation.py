"""M8.6 contamination/architecture-boundary tests, mirroring
test_real_incident_isolation.py's AST-based approach.

`backend/evaluations/chaos/` must never import the production LangGraph
investigation, worker, API routes, or services -- it only ever reads
already-computed, already-persisted M8.1/M8.4/M8.5 artifacts. And
`backend/app/` must never import `evaluations` (any submodule, including
this new one) or `chaos` (any submodule) -- already covered by
`test_evaluation_contract.py`/`test_chaos_isolation.py`, re-asserted here
scoped specifically to this package so the M8.6 test suite is self-contained.
"""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = REPO_ROOT / "backend" / "app"
CHAOS_EVAL_DIR = REPO_ROOT / "backend" / "evaluations" / "chaos"

FORBIDDEN_MODULES = (
    "app.agent.investigation.graph",
    "app.agent.investigation.nodes",
    "app.agent.investigation.routing",
    "app.agent.investigation.tools",
    "app.domain.confidence",
    "app.domain.recovery",
    "app.services.investigation",
    "app.worker",
    "app.api",
)


def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    return modules


def test_chaos_evaluator_never_imports_production_graph_nodes_worker_api_or_services():
    offenders = []
    for path in CHAOS_EVAL_DIR.rglob("*.py"):
        for module in _imported_modules(path):
            if any(module == forbidden or module.startswith(forbidden + ".") for forbidden in FORBIDDEN_MODULES):
                offenders.append((str(path.relative_to(REPO_ROOT)), module))
    assert offenders == [], f"evaluations.chaos must never import the production graph/nodes/worker/API/services: {offenders}"


def test_chaos_evaluator_never_imports_app_at_all():
    """Stronger than the forbidden-list check above: this evaluator needs
    nothing from backend/app/ at all -- every field it scores is already
    computed and persisted on the M8.5 RealIncidentRunArtifact."""
    offenders = []
    for path in CHAOS_EVAL_DIR.rglob("*.py"):
        for module in _imported_modules(path):
            if module == "app" or module.startswith("app."):
                offenders.append((str(path.relative_to(REPO_ROOT)), module))
    assert offenders == [], f"evaluations.chaos must not import backend/app/ at all: {offenders}"


def test_production_app_package_never_imports_evaluations_chaos_package():
    offenders = []
    for path in APP_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(
                    alias.name == "evaluations" or alias.name.startswith("evaluations.") or alias.name == "chaos" or alias.name.startswith("chaos.")
                    for alias in node.names
                ):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
            elif isinstance(node, ast.ImportFrom):
                if node.module and (
                    node.module == "evaluations" or node.module.startswith("evaluations.") or node.module == "chaos" or node.module.startswith("chaos.")
                ):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], f"production code must never import evaluations/chaos (including evaluations.chaos): {offenders}"


def test_chaos_evaluator_files_are_not_empty_the_check_itself_is_meaningful():
    assert list(CHAOS_EVAL_DIR.glob("*.py")), "no evaluations/chaos files found -- isolation check would be vacuous"
