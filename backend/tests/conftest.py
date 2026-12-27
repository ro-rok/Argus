import re
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["MONGODB_URI"] = ""
os.environ["REDIS_URL"] = ""
# M8.3: force the default (offline, zero-external-call) observability
# providers regardless of whatever an operator's shell/`.env` happens to
# have set for live M8.2 testbed work.
os.environ["METRICS_PROVIDER"] = "mock"
os.environ["LOG_PROVIDER"] = "mock"
os.environ["ARGUS_RETRIEVAL_MODE"] = "lexical"
# The fixtures below script the earlier investigation's model calls. The gated
# investigation, the service default, has its own tests with its own stand-in.
os.environ["ARGUS_INVESTIGATION_MODE"] = "baseline"
# The offline suite must never reach a paid API, even when the shell or `.env`
# holds real keys. Set (not popped) so `load_dotenv()` cannot fill them in.
for _key in ("OPENAI_API_KEY", "GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3"):
    os.environ[_key] = ""

import pytest
from fastapi.testclient import TestClient

from app.api.access import reset_submission_limit
from langchain_core.messages import AIMessage

from app.agent.investigation import nodes
from app.agent.investigation.causal_schemas import (
    CausalAssertion,
    EvidenceReference,
    StructuredCausalHypothesis,
    StructuredCausalHypothesisV3,
)
from app.agent.investigation.schemas import ActionDecision, EvidenceValidationResult, HypothesisResult, RecoveryCriteria, TriageResult
from app.agent.investigation.tools import reset_simulated_infra_state
from app.api.dependencies import get_investigation_queue
from app.main import app
from app.repositories.incidents import InMemoryIncidentRepository
from app.repositories.knowledge import knowledge_repository
from app.services.jobs import NoopInvestigationQueue


class FakeInvestigationQueue(NoopInvestigationQueue):
    def __init__(self):
        self.enqueued: list[str] = []

    async def enqueue_investigation(self, incident_id: str) -> str:
        self.enqueued.append(incident_id)
        return f"investigation:{incident_id}"


@pytest.fixture(autouse=True)
def isolate_chaos_artifacts(monkeypatch, tmp_path):
    """Controller runs in tests must not write "execution records" into the
    repository, where they are indistinguishable from real experiment history."""
    from chaos.controller import execution_record

    monkeypatch.setattr(execution_record, "ARTIFACTS_DIR", tmp_path / "chaos-artifacts")


@pytest.fixture(autouse=True)
def reset_state(monkeypatch):
    repository = InMemoryIncidentRepository()
    queue = FakeInvestigationQueue()
    app.state.incident_repository = repository
    app.state.investigation_queue = queue
    nodes.INCIDENT_HISTORY.clear()
    knowledge_repository.clear_trusted()
    reset_simulated_infra_state()

    def fake_invoke(messages):
        return AIMessage(content="Fake plan/postmortem.")

    def fake_invoke_with_tools(messages, tools):
        return AIMessage(
            content="",
            tool_calls=[
                {"name": "list_recent_deploys", "args": {"service": "checkout-service", "hours_back": 6}, "id": "call_deploys"},
                {"name": "search_logs", "args": {"service": "checkout-service", "query": "promo_code null cache", "minutes_back": 30}, "id": "call_logs"},
                {"name": "query_metrics", "args": {"service": "checkout-service", "metric": "5xx_error_rate", "minutes_back": 15}, "id": "call_metrics"},
            ],
        )

    def fake_invoke_structured(schema, messages):
        if schema is TriageResult:
            return TriageResult(severity="P2", alert_type="5xx_spike", key_entities=["checkout-service"])
        if schema is HypothesisResult:
            return HypothesisResult(
                root_cause="checkout-service v2.14.0 introduced a promo-code null pointer regression.",
                supporting_evidence=["checkout-service: Deploy Rollback", "search_logs", "list_recent_deploys"],
            )
        if schema is EvidenceValidationResult:
            return EvidenceValidationResult(
                grounded=True,
                sufficient=True,
                supported_claims=["deploy and log evidence support the regression hypothesis"],
                contradicted_claims=[],
                missing_evidence=[],
                feedback="Sufficient evidence to act.",
            )
        if schema is ActionDecision:
            return ActionDecision(
                action_required=True,
                action_type="rollback_deploy",
                action_target="checkout-service v2.14.0",
                reasoning="The implicated deploy matches the onset and log pattern.",
            )
        if schema is RecoveryCriteria:
            return RecoveryCriteria(
                tool_name="query_metrics",
                tool_args={"service": "checkout-service", "metric": "5xx_error_rate", "minutes_back": 15},
                comparison="lte",
                rationale="5xx error rate should return to a healthy level.",
            )
        if schema is StructuredCausalHypothesis:
            # Parse whichever stable evidence IDs the node actually offered
            # in the prompt (real retrieval/tool-call output, not mocked) so
            # the fake's citations are always genuinely grounded -- this
            # exercises the real M7.4B grounding-validation path end-to-end,
            # not just in the dedicated unit tests.
            evidence_ids = re.findall(r"(?:retrieval:|incident:[^:\s'\"]+:tool:)[^\s'\"\],]+", messages)
            primary = evidence_ids[0] if evidence_ids else "retrieval:none"
            secondary = evidence_ids[1] if len(evidence_ids) > 1 else primary
            return StructuredCausalHypothesis(
                affected_component=CausalAssertion(
                    value="checkout-service",
                    evidence_references=[EvidenceReference(evidence_id=primary, relationship="supports", rationale="fake test evidence")],
                ),
                failure_mechanism=CausalAssertion(
                    value="promo-code null pointer regression introduced by the v2.14.0 deploy",
                    evidence_references=[EvidenceReference(evidence_id=secondary, relationship="supports", rationale="fake test evidence")],
                ),
                causal_consequence=CausalAssertion(
                    value="elevated checkout 5xx error rate",
                    evidence_references=[EvidenceReference(evidence_id=primary, relationship="supports", rationale="fake test evidence")],
                ),
            )
        if issubclass(schema, StructuredCausalHypothesisV3):
            # M8.8: this fixture's canned incident (checkout-service's own
            # v2.14.0 deploy regressed) is a self-contained failure, not a
            # dependency failure -- symptom_component and root_cause_component
            # are genuinely the same service here, exercising that branch of
            # the V3 contract end-to-end (see the dependency-failure case
            # covered by test_causal_hypothesis_prompt_v3.py/test_causal_
            # schemas_v3.py instead).
            evidence_ids = re.findall(r"(?:retrieval:|incident:[^:\s'\"]+:tool:)[^\s'\"\],]+", messages)
            primary = evidence_ids[0] if evidence_ids else "retrieval:none"
            secondary = evidence_ids[1] if len(evidence_ids) > 1 else primary
            return StructuredCausalHypothesisV3(
                symptom_component=CausalAssertion(
                    value="checkout-service",
                    evidence_references=[EvidenceReference(evidence_id=primary, relationship="supports", rationale="fake test evidence")],
                ),
                root_cause_component=CausalAssertion(
                    value="checkout-service",
                    evidence_references=[EvidenceReference(evidence_id=primary, relationship="supports", rationale="fake test evidence")],
                ),
                failure_mechanism=CausalAssertion(
                    value="promo-code null pointer regression introduced by the v2.14.0 deploy",
                    evidence_references=[EvidenceReference(evidence_id=secondary, relationship="supports", rationale="fake test evidence")],
                ),
                causal_consequence=CausalAssertion(
                    value="elevated checkout 5xx error rate",
                    evidence_references=[EvidenceReference(evidence_id=primary, relationship="supports", rationale="fake test evidence")],
                ),
            )
        raise AssertionError(f"Unexpected schema: {schema}")

    monkeypatch.setattr(nodes.llm_client, "invoke", fake_invoke)
    monkeypatch.setattr(nodes.llm_client, "invoke_with_tools", fake_invoke_with_tools)
    monkeypatch.setattr(nodes.llm_client, "invoke_structured", fake_invoke_structured)


@pytest.fixture
def investigation_queue():
    return FakeInvestigationQueue()


OPERATOR_TOKEN = "test-operator-token"


@pytest.fixture(autouse=True)
def _live_api_for_tests(monkeypatch):
    """The API is closed by default; tests open it with a token of their own."""
    monkeypatch.setenv("ARGUS_LIVE_API_ENABLED", "true")
    monkeypatch.setenv("ARGUS_OPERATOR_TOKEN", OPERATOR_TOKEN)
    monkeypatch.setenv("ARGUS_MAX_ACTIVE_INVESTIGATIONS", "100")
    monkeypatch.setenv("ARGUS_INGEST_PER_HOUR", "1000")


@pytest.fixture
def client(investigation_queue):
    app.dependency_overrides[get_investigation_queue] = lambda: investigation_queue
    reset_submission_limit()
    try:
        with TestClient(app, headers={"Authorization": f"Bearer {OPERATOR_TOKEN}"}) as test_client:
            test_client.app.state.incident_repository = InMemoryIncidentRepository()
            yield test_client
    finally:
        app.dependency_overrides.pop(get_investigation_queue, None)


@pytest.fixture
def incident_repository():
    return app.state.incident_repository
