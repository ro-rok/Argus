"""M8.4 contamination-boundary tests, mirroring test_chaos_isolation.py and
test_observability_provider_isolation.py's AST-based approach exactly.

The chaos controller must never be able to invoke the production ARGUS
agent (no `/alerts/ingest`, no ARQ worker, no LangGraph investigation run)
and must never construct an evidence ID itself -- that machinery is owned
exclusively by app.agent.investigation.evidence_identity, called only from
app.agent.investigation.nodes.gather_evidence_node.
"""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTROLLER_DIR = REPO_ROOT / "backend" / "chaos" / "controller"
CLI_PATH = REPO_ROOT / "backend" / "chaos" / "cli.py"

FORBIDDEN_MODULES = (
    "app.agent",
    "app.api",
    "app.worker",
    "app.services.investigation",
    "app.agent.investigation.evidence_identity",
    "app.agent.investigation.causal_grounding",
    "app.agent.investigation.causal_schemas",
)


def _controller_and_cli_files() -> list[Path]:
    return [*CONTROLLER_DIR.rglob("*.py"), CLI_PATH]


def test_chaos_controller_never_imports_the_production_agent_or_api():
    offenders = []
    for path in _controller_and_cli_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(alias.name == mod or alias.name.startswith(mod + ".") for mod in FORBIDDEN_MODULES):
                        offenders.append((str(path.relative_to(REPO_ROOT)), alias.name))
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(module == mod or module.startswith(mod + ".") for mod in FORBIDDEN_MODULES):
                    offenders.append((str(path.relative_to(REPO_ROOT)), module))
    assert offenders == [], f"chaos controller must never import the production agent/API: {offenders}"


def test_chaos_controller_never_references_alerts_ingest_or_arq():
    needles = ["/alerts/ingest", "enqueue_investigation", "run_investigation", "ARQ_", "arq.create_pool"]
    offenders = []
    for path in _controller_and_cli_files():
        text = path.read_text(encoding="utf-8")
        hits = [needle for needle in needles if needle in text]
        if hits:
            offenders.append((str(path.relative_to(REPO_ROOT)), hits))
    assert offenders == [], f"chaos controller must never reference ARGUS ingest/worker execution: {offenders}"


def test_chaos_controller_never_constructs_evidence_id_strings():
    needles = ['f"incident:', "f'incident:'", ".format(incident_id"]
    offenders = []
    for path in _controller_and_cli_files():
        text = path.read_text(encoding="utf-8")
        hits = [needle for needle in needles if needle in text]
        if hits:
            offenders.append((str(path.relative_to(REPO_ROOT)), hits))
    assert offenders == [], f"chaos controller must never construct evidence-ID strings itself: {offenders}"


def test_no_docker_wide_destructive_command_string_appears_anywhere_in_the_controller():
    """Belt-and-suspenders textual check on top of the docker_client.py
    runtime guard tests (test_chaos_controller_docker_client.py) -- proves
    the dangerous shapes don't even appear as source text anywhere in this
    package, not just that the guard would refuse them at runtime."""
    needles = ["system prune", "docker rm", "docker volume rm", "docker network rm", "compose down", "rm -rf /"]
    offenders = []
    for path in _controller_and_cli_files():
        text = path.read_text(encoding="utf-8").lower()
        hits = [needle for needle in needles if needle in text]
        if hits:
            offenders.append((str(path.relative_to(REPO_ROOT)), hits))
    assert offenders == [], f"forbidden destructive-command text found: {offenders}"


def test_controller_directory_exists_and_is_nonempty():
    files = list(CONTROLLER_DIR.rglob("*.py"))
    assert len(files) >= 6
