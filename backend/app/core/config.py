import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "Argus"
    data_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[3] / "data" / "synthetic")
    mongodb_uri: str = field(default_factory=lambda: os.getenv("MONGODB_URI", ""))
    mongodb_database: str = field(default_factory=lambda: os.getenv("MONGODB_DATABASE", "argus"))
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", ""))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    embedding_model: str = field(default_factory=lambda: os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"))
    # Reported by the evaluation scripts. Routing itself is app/providers/llm/routing.py.
    groq_primary_model: str = field(default_factory=lambda: os.getenv("ARGUS_MODEL_DIAGNOSIS", "openai/gpt-oss-120b"))
    groq_fallback_model: str = field(default_factory=lambda: os.getenv("ARGUS_MODEL_DIAGNOSIS_FALLBACK", "qwen/qwen3.8-27b"))
    # M8.3: observability provider selection. Default is always "mock" so
    # the offline test suite and every frozen benchmark make zero external
    # calls unless an operator explicitly opts into the real M8.2 testbed
    # backends. See app/providers/observability/.
    metrics_provider: str = field(default_factory=lambda: os.getenv("METRICS_PROVIDER", "mock"))
    log_provider: str = field(default_factory=lambda: os.getenv("LOG_PROVIDER", "mock"))
    prometheus_url: str = field(default_factory=lambda: os.getenv("PROMETHEUS_URL", "http://localhost:9090"))
    testbed_log_source: str = field(default_factory=lambda: os.getenv("TESTBED_LOG_SOURCE", "testbed"))
    # M9.7: ARGUS_CAUSAL_GROUNDING_V3 (semantic claim-evidence grounding).
    # Default OFF -- byte-identical production behavior for every existing
    # caller/test unless an operator explicitly opts in. See
    # app/agent/investigation/semantic_grounding.py and nodes.hypothesis_
    # generator_node's gated call site.
    semantic_grounding_v3_enabled: bool = field(default_factory=lambda: os.getenv("SEMANTIC_GROUNDING_V3_ENABLED", "false").lower() in ("1", "true", "yes"))
    # "gated" compares dependencies against baselines and may abstain (see
    # app/agent/investigation/gated.py); "baseline" is the earlier behaviour.
    investigation_mode: str = field(
        default_factory=lambda: "baseline" if os.getenv("ARGUS_INVESTIGATION_MODE", "").strip().lower() == "baseline" else "gated"
    )
    # M10.10: deployment environment name, read once here so any safety gate
    # that must never fire in production has one, explicit, already-tested
    # source of truth instead of re-deriving it ad hoc. Defaults to
    # "development" (the safe, permissive default for local/test runs); a
    # real deployment must set ARGUS_ENV=production explicitly.
    environment: str = field(default_factory=lambda: os.getenv("ARGUS_ENV", "development"))
    # M10.10 correction pass: `environment` alone cannot distinguish "ARGUS_ENV
    # was never set, so this fell back to the development default" from "an
    # operator explicitly configured ARGUS_ENV=development". A safety gate
    # that only checks `environment == "development"` would treat both the
    # same, which is exactly the fail-open gap this field closes: it is
    # `True` only when the raw ARGUS_ENV variable is actually present (and
    # non-empty) in the process environment, independent of what value it
    # holds.
    environment_explicitly_configured: bool = field(default_factory=lambda: bool(os.getenv("ARGUS_ENV")))
    # M10.10 LIVE-E2E-002: a dedicated, test-only, off-by-default failure
    # injection switch for release-candidate validation against real
    # infrastructure (see InvestigationService.run_investigation()). Requires
    # ALL of: this explicit opt-in; `environment_explicitly_configured`
    # being `True` (ARGUS_ENV was actually set, not merely defaulted);
    # `environment` being explicitly one of InvestigationService.
    # E2E_FAILURE_INJECTION_ALLOWED_ENVIRONMENTS (an allowlist, not a "not
    # production" denylist, so an unset, empty, mistyped, or unrecognized
    # environment value fails closed); and a fixed, obscure sentinel string
    # inside the submitted alert_text: never reachable by an ordinary alert,
    # and structurally refused outright in production, an unrecognized
    # environment, or a missing ARGUS_ENV, regardless of this flag's value.
    e2e_failure_injection_enabled: bool = field(
        default_factory=lambda: os.getenv("ARGUS_E2E_FAILURE_INJECTION_ENABLED", "false").lower() in ("1", "true", "yes")
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
