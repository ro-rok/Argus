"""M8.3 contamination-boundary tests, mirroring
test_chaos_isolation.py::test_production_app_package_never_imports_the_chaos_package
exactly: an AST-based import check (not a substring grep) proving the
observability-provider package never imports the evidence-ID/causal-
grounding machinery or the chaos package, plus a substring guard proving it
never constructs an evidence ID itself.

Providers must return plain MetricQueryResult/LogQueryResult data and
nothing else -- evidence IDs (`incident:<incident_id>:tool:<tool_name>:
obs-<n>`) are assigned exclusively by
app.agent.investigation.evidence_identity.build_tool_evidence_id(), called
only from app.agent.investigation.nodes.gather_evidence_node.
"""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROVIDERS_DIR = REPO_ROOT / "backend" / "app" / "providers" / "observability"

FORBIDDEN_MODULES = (
    "app.agent.investigation.evidence_identity",
    "app.agent.investigation.causal_grounding",
    "app.agent.investigation.causal_schemas",
    "chaos",
)


def test_observability_providers_never_import_evidence_identity_grounding_or_chaos():
    offenders = []
    for path in PROVIDERS_DIR.rglob("*.py"):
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
    assert offenders == [], f"observability providers must never import evidence-ID/grounding/chaos machinery: {offenders}"


def test_observability_providers_never_construct_evidence_id_strings():
    """Narrow substring guard, deliberately scoped to actual f-string/format
    construction syntax (never plain prose) so it doesn't fire on this
    package's own docstrings explaining the evidence-ID contract by name --
    mirrors test_chaos_isolation.py's principle that a comment merely
    mentioning a concept is not a violation, but code that would actually
    build one is. The AST import check above is the primary guarantee;
    this catches a hand-rolled string built without ever importing
    evidence_identity at all."""
    needles = ['f"incident:', "f'incident:'", ".format(incident_id"]
    offenders = []
    for path in PROVIDERS_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        hits = [needle for needle in needles if needle in text]
        if hits:
            offenders.append((str(path.relative_to(REPO_ROOT)), hits))
    assert offenders == [], f"observability providers must never construct evidence-ID strings themselves: {offenders}"


def test_observability_providers_directory_exists_and_is_nonempty():
    # Guards against the two checks above silently passing over an empty/
    # missing directory (e.g. a typo'd path) and reporting false confidence.
    provider_files = list(PROVIDERS_DIR.rglob("*.py"))
    assert len(provider_files) >= 6
