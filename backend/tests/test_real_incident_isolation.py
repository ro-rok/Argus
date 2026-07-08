"""M8.5 contamination/architecture-boundary tests, mirroring
test_chaos_controller_isolation.py's AST-based approach.

The M8.5 runner and its reusable `chaos.real_incident` package must never
call the production LangGraph investigation in-process (no import of
`app.agent.investigation.graph`/`nodes`, `app.services.investigation`, or
`app.worker`) -- the M8.5 spec requires the ARGUS API and ARQ worker to run
as genuinely separate OS processes, driven only over the real HTTP API. An
in-process graph import would make that boundary unenforceable, since
nothing would then stop a future edit from invoking the graph directly and
silently reintroducing the M8.5-forbidden in-process shortcut.

This is also the concrete, testable proxy for "no ARGUS production graph/
prompt/confidence/retrieval/grounding/evidence-ID behavior is changed by the
runner": the runner cannot change what it never imports, and the reusable
`chaos.real_incident` package only ever reads already-produced incident
state (evidence_identity.validate_evidence_id, causal_grounding.
GROUNDING_CONTRACT_VERSION) -- it never imports anything that could mutate
graph topology, prompts, confidence weights, or retrieval ranking.
"""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_INCIDENT_DIR = REPO_ROOT / "backend" / "chaos" / "real_incident"
RUNNER_SCRIPT = REPO_ROOT / "backend" / "scripts" / "m8_5_real_incident_smoke.py"
# M8.9: the standalone REAL-INC-002 sibling runner, same isolation guarantee.
RUNNER_SCRIPT_M8_9 = REPO_ROOT / "backend" / "scripts" / "m8_9_real_incident_002_smoke.py"
# M8.10: the standalone REAL-INC-003 sibling runner, same isolation guarantee.
RUNNER_SCRIPT_M8_10 = REPO_ROOT / "backend" / "scripts" / "m8_10_real_incident_003_smoke.py"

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

# The only production imports chaos.real_incident/the M8.5 runner may ever
# make: read-only chaos ground truth/contract vocabulary, and the two
# already-frozen, deterministic, evidence-only production modules this
# package is explicitly documented to read one-directionally (see
# backend/chaos/real_incident/__init__.py).
ALLOWED_APP_IMPORTS = (
    "app.agent.investigation.evidence_identity",
    "app.agent.investigation.causal_grounding",
    "app.core.config",
)


def _files() -> list[Path]:
    return [*REAL_INCIDENT_DIR.rglob("*.py"), RUNNER_SCRIPT, RUNNER_SCRIPT_M8_9, RUNNER_SCRIPT_M8_10]


def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    return modules


def test_real_incident_package_and_runner_never_import_the_production_graph_or_process_entrypoints():
    offenders = []
    for path in _files():
        for module in _imported_modules(path):
            if any(module == forbidden or module.startswith(forbidden + ".") for forbidden in FORBIDDEN_MODULES):
                offenders.append((str(path.relative_to(REPO_ROOT)), module))
    assert offenders == [], (
        f"chaos.real_incident / the M8.5 runner must never import the production graph, node functions, "
        f"or process entrypoints directly (must go over the real HTTP API instead): {offenders}"
    )


def test_real_incident_package_only_imports_the_documented_narrow_app_surface():
    offenders = []
    for path in REAL_INCIDENT_DIR.rglob("*.py"):
        for module in _imported_modules(path):
            if module == "app" or module.startswith("app."):
                if not any(module == allowed or module.startswith(allowed + ".") for allowed in ALLOWED_APP_IMPORTS):
                    offenders.append((str(path.relative_to(REPO_ROOT)), module))
    assert offenders == [], f"chaos.real_incident imported an app.* module outside its documented narrow surface: {offenders}"


def test_real_incident_files_are_not_empty_the_check_itself_is_meaningful():
    assert list(REAL_INCIDENT_DIR.rglob("*.py")), "no chaos/real_incident files found -- isolation check would be vacuous"
    assert RUNNER_SCRIPT.exists(), "M8.5 runner script not found -- isolation check would be vacuous"
    assert RUNNER_SCRIPT_M8_9.exists(), "M8.9 runner script not found -- isolation check would be vacuous"
    assert RUNNER_SCRIPT_M8_10.exists(), "M8.10 runner script not found -- isolation check would be vacuous"
