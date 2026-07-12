"""M10.10 LIVE-E2E-002: the test-only, off-by-default failure injection
`InvestigationService._should_inject_e2e_failure()` uses to prove the real
`investigation.failed` path against real infrastructure. Every test here
proves the safety gate, not the LLM investigation itself (that is the live
E2E script's job): the injection must fire only when ALL four hold: the
explicit opt-in flag, ARGUS_ENV having been explicitly configured (not
merely defaulted), the resulting environment being explicitly allowlisted,
and the fixed sentinel string being present. The environment check is an
allowlist (`E2E_FAILURE_INJECTION_ALLOWED_ENVIRONMENTS`), not a "not
production" denylist: an unknown, missing, empty, malformed, or
production-like value must fail closed rather than pass by default. A
missing or empty ARGUS_ENV must fail closed even though `Settings.
environment` itself defaults to `"development"` (an allowlisted value) in
that case: `environment_explicitly_configured` is the signal that
distinguishes a real explicit value from that default.
"""

import asyncio
from dataclasses import replace

import pytest

from app.core.config import Settings
from app.repositories.incidents import InMemoryIncidentRepository
from app.repositories.investigation_events import InMemoryInvestigationEventRepository
from app.services.investigation import (
    E2E_FAILURE_INJECTION_ALLOWED_ENVIRONMENTS,
    E2E_FORCED_FAILURE_SENTINEL,
    InvestigationService,
)


def _settings(**overrides) -> Settings:
    base = Settings(
        mongodb_uri="",
        redis_url="",
        openai_api_key="",
        e2e_failure_injection_enabled=False,
        environment="development",
        environment_explicitly_configured=True,
    )
    return replace(base, **overrides)


def test_injection_fires_when_flag_environment_and_sentinel_all_align(monkeypatch):
    settings = _settings(e2e_failure_injection_enabled=True, environment="development")
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    def graph_should_not_run(*args, **kwargs):
        raise AssertionError("graph must not run when the e2e failure injection fires")

    monkeypatch.setattr("app.services.investigation.graph.invoke", graph_should_not_run)

    async def run():
        repository = InMemoryIncidentRepository()
        event_repository = InMemoryInvestigationEventRepository()
        service = InvestigationService(repository, event_repository)
        record = await repository.create(
            alert_text=f"PagerDuty P1: checkout-service failing. {E2E_FORCED_FAILURE_SENTINEL}",
            service="checkout-service",
            symptoms=[],
            incident_id="INC-E2E-INJECT-1",
        )
        result = await service.run_investigation(record.incident_id)
        events = await event_repository.list_events(record.incident_id)
        return result, events

    result, events = asyncio.run(run())

    assert result is not None
    assert result.status == "failed"
    assert result.execution_result["reason"] == "e2e_forced_failure"
    failed_events = [event for event in events if event.event_type == "investigation.failed"]
    assert len(failed_events) == 1
    assert failed_events[0].payload["safe_failure_reason"] == "e2e_forced_failure"


def test_injection_never_fires_without_the_explicit_flag(monkeypatch):
    settings = _settings(e2e_failure_injection_enabled=False, environment="development")
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    async def run():
        repository = InMemoryIncidentRepository()
        service = InvestigationService(repository)
        record = await repository.create(
            alert_text=f"PagerDuty P1: checkout-service failing. {E2E_FORCED_FAILURE_SENTINEL}",
            service="checkout-service",
            symptoms=[],
            incident_id="INC-E2E-INJECT-2",
        )
        return service._should_inject_e2e_failure(record)

    assert asyncio.run(run()) is False


def test_injection_never_fires_in_production_even_with_flag_and_sentinel(monkeypatch):
    settings = _settings(e2e_failure_injection_enabled=True, environment="production")
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    async def run():
        repository = InMemoryIncidentRepository()
        service = InvestigationService(repository)
        record = await repository.create(
            alert_text=f"PagerDuty P1: checkout-service failing. {E2E_FORCED_FAILURE_SENTINEL}",
            service="checkout-service",
            symptoms=[],
            incident_id="INC-E2E-INJECT-3",
        )
        return service._should_inject_e2e_failure(record)

    assert asyncio.run(run()) is False


@pytest.mark.parametrize(
    "environment",
    ["prod", "Production", "PRODUCTION", "unknown", "", "producti0n", "developmentt", "STAGING"],
)
def test_injection_never_fires_for_an_unrecognized_or_production_like_environment(monkeypatch, environment):
    settings = _settings(e2e_failure_injection_enabled=True, environment=environment)
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    async def run():
        repository = InMemoryIncidentRepository()
        service = InvestigationService(repository)
        record = await repository.create(
            alert_text=f"PagerDuty P1: checkout-service failing. {E2E_FORCED_FAILURE_SENTINEL}",
            service="checkout-service",
            symptoms=[],
            incident_id=f"INC-E2E-INJECT-ENV-{environment or 'empty'}",
        )
        return service._should_inject_e2e_failure(record)

    assert asyncio.run(run()) is False


def test_injection_never_fires_when_argus_env_is_missing_from_the_real_process_environment(monkeypatch):
    # Real end-to-end check through the actual Settings() default_factory
    # chain (os.getenv), not a manually constructed Settings object: proves
    # the real defaulting behavior, not just the gate's own logic. A
    # missing ARGUS_ENV resolves `environment` to the allowlisted
    # "development" default, so without `environment_explicitly_configured`
    # this would fail open; it must not.
    monkeypatch.delenv("ARGUS_ENV", raising=False)
    settings = Settings(mongodb_uri="", redis_url="", openai_api_key="", e2e_failure_injection_enabled=True)
    assert settings.environment == "development"
    assert settings.environment_explicitly_configured is False
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    async def run():
        repository = InMemoryIncidentRepository()
        service = InvestigationService(repository)
        record = await repository.create(
            alert_text=f"PagerDuty P1: checkout-service failing. {E2E_FORCED_FAILURE_SENTINEL}",
            service="checkout-service",
            symptoms=[],
            incident_id="INC-E2E-INJECT-ENV-MISSING",
        )
        return service._should_inject_e2e_failure(record)

    assert asyncio.run(run()) is False


def test_injection_never_fires_when_argus_env_is_set_to_an_empty_string(monkeypatch):
    # Real end-to-end check: ARGUS_ENV present but empty must behave the
    # same as missing, not as an explicit configuration.
    monkeypatch.setenv("ARGUS_ENV", "")
    settings = Settings(mongodb_uri="", redis_url="", openai_api_key="", e2e_failure_injection_enabled=True)
    assert settings.environment_explicitly_configured is False
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    async def run():
        repository = InMemoryIncidentRepository()
        service = InvestigationService(repository)
        record = await repository.create(
            alert_text=f"PagerDuty P1: checkout-service failing. {E2E_FORCED_FAILURE_SENTINEL}",
            service="checkout-service",
            symptoms=[],
            incident_id="INC-E2E-INJECT-ENV-EMPTY",
        )
        return service._should_inject_e2e_failure(record)

    assert asyncio.run(run()) is False


def test_injection_never_fires_when_flag_and_allowlisted_environment_align_but_not_explicitly_configured(monkeypatch):
    # The gate must not fire on `environment` value alone, even when that
    # value is allowlisted, unless environment_explicitly_configured is
    # also True. Directly proves the fix: checking only
    # `settings.environment == "development"` could never distinguish this
    # case from a real explicit configuration.
    settings = _settings(e2e_failure_injection_enabled=True, environment="development", environment_explicitly_configured=False)
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    async def run():
        repository = InMemoryIncidentRepository()
        service = InvestigationService(repository)
        record = await repository.create(
            alert_text=f"PagerDuty P1: checkout-service failing. {E2E_FORCED_FAILURE_SENTINEL}",
            service="checkout-service",
            symptoms=[],
            incident_id="INC-E2E-INJECT-NOT-EXPLICIT",
        )
        return service._should_inject_e2e_failure(record)

    assert asyncio.run(run()) is False


@pytest.mark.parametrize("environment", sorted(E2E_FAILURE_INJECTION_ALLOWED_ENVIRONMENTS))
def test_injection_fires_for_every_explicitly_allowed_environment(monkeypatch, environment):
    settings = _settings(e2e_failure_injection_enabled=True, environment=environment)
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    async def run():
        repository = InMemoryIncidentRepository()
        service = InvestigationService(repository)
        record = await repository.create(
            alert_text=f"PagerDuty P1: checkout-service failing. {E2E_FORCED_FAILURE_SENTINEL}",
            service="checkout-service",
            symptoms=[],
            incident_id=f"INC-E2E-INJECT-ALLOWED-{environment}",
        )
        return service._should_inject_e2e_failure(record)

    assert asyncio.run(run()) is True


def test_injection_never_fires_without_the_sentinel_text(monkeypatch):
    settings = _settings(e2e_failure_injection_enabled=True, environment="development")
    monkeypatch.setattr("app.services.investigation.get_settings", lambda: settings)

    async def run():
        repository = InMemoryIncidentRepository()
        service = InvestigationService(repository)
        record = await repository.create(
            alert_text="PagerDuty P1: checkout-service failing, no sentinel present here",
            service="checkout-service",
            symptoms=[],
            incident_id="INC-E2E-INJECT-4",
        )
        return service._should_inject_e2e_failure(record)

    assert asyncio.run(run()) is False


def test_injection_is_off_by_default_settings(monkeypatch):
    monkeypatch.delenv("ARGUS_E2E_FAILURE_INJECTION_ENABLED", raising=False)
    monkeypatch.delenv("ARGUS_ENV", raising=False)
    default_settings = Settings(mongodb_uri="", redis_url="", openai_api_key="")

    assert default_settings.e2e_failure_injection_enabled is False
    assert default_settings.environment == "development"
    assert default_settings.environment_explicitly_configured is False
