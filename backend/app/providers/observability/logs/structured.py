"""M8.3: StructuredLogProvider -- reads the M8.2 testbed's own real
structured JSON logs (testbed/common/observability.py's `_JsonFormatter`)
via `docker compose logs`. Deliberately lightweight: no Loki, no
Elasticsearch, no log-shipping agent -- matching M8.2's explicit non-goals.
`TESTBED_LOG_SOURCE` is the working directory `docker compose` is invoked
from (the testbed's compose-project directory, e.g. `testbed/`), not a
container name or URL.

This provider never constructs an evidence ID and never imports anything
from app.agent.investigation.{evidence_identity, causal_grounding,
causal_schemas} or the chaos package -- see
backend/tests/test_observability_provider_isolation.py.
"""

import json
import subprocess
from datetime import datetime

from app.providers.observability.logs.base import (
    DEFAULT_LOG_RESULT_LIMIT,
    LogEntry,
    LogProviderCommandError,
    LogProviderMalformedResponseError,
    LogProviderTimeoutError,
    LogQueryResult,
)

DEFAULT_COMMAND_TIMEOUT_SECONDS = 10.0

# Matches testbed/common/observability.py's _JsonFormatter.formatTime() call
# (`self.formatTime(record, "%Y-%m-%dT%H:%M:%S")`).
_LOG_TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S"


class StructuredLogProvider:
    def __init__(self, *, log_source: str, command_timeout_seconds: float = DEFAULT_COMMAND_TIMEOUT_SECONDS):
        self._log_source = log_source
        self._command_timeout_seconds = command_timeout_seconds

    def search_logs(
        self,
        *,
        service: str,
        query: str,
        start_time: datetime,
        end_time: datetime,
        request_id: str | None = None,
        limit: int = DEFAULT_LOG_RESULT_LIMIT,
    ) -> LogQueryResult:
        raw_lines = self._fetch_raw_lines(service)
        query_l = query.lower().strip()

        entries: list[LogEntry] = []
        for raw_line in raw_lines:
            parsed = self._parse_line(raw_line)
            if parsed is None:
                continue  # skip non-JSON noise (e.g. uvicorn's own access-log lines)

            entry_time = self._parse_timestamp(parsed.get("timestamp"))
            if entry_time is None or not (start_time <= entry_time <= end_time):
                continue

            if request_id is not None and parsed.get("request_id") != request_id:
                continue

            message = self._render_message(parsed)
            if query_l and query_l not in message.lower() and query_l not in json.dumps(parsed, sort_keys=True).lower():
                continue

            entries.append(
                LogEntry(
                    timestamp=parsed.get("timestamp", ""),
                    service=parsed.get("service", service),
                    message=message,
                    request_id=parsed.get("request_id"),
                    level=parsed.get("level"),
                )
            )

        # Deterministic ordering: chronological, ties broken by original
        # (already docker-compose-chronological) relative order -- Python's
        # sort is stable, so a plain timestamp-ascending sort suffices.
        entries.sort(key=lambda entry: entry.timestamp)
        bounded = tuple(entries[:limit])

        window_minutes = max(1, round((end_time - start_time).total_seconds() / 60))
        return LogQueryResult(
            service=service,
            query=query,
            window_minutes=window_minutes,
            entries=bounded,
            provider_source="structured",
            query_provenance={
                "log_source": self._log_source,
                "container": service,
                "raw_line_count": len(raw_lines),
            },
        )

    def _fetch_raw_lines(self, service: str) -> list[str]:
        """The one seam tests mock -- returns raw stdout lines from
        `docker compose logs` for a single service, already free of the
        `<service> | ` prefix (--no-log-prefix)."""
        try:
            result = subprocess.run(
                ["docker", "compose", "logs", "--no-color", "--no-log-prefix", service],
                cwd=self._log_source,
                capture_output=True,
                text=True,
                timeout=self._command_timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise LogProviderTimeoutError(
                f"docker compose logs timed out after {self._command_timeout_seconds}s"
            ) from exc
        except OSError as exc:
            raise LogProviderCommandError(f"could not invoke docker compose logs: {type(exc).__name__}") from exc

        if result.returncode != 0:
            raise LogProviderCommandError(f"docker compose logs exited {result.returncode} for service={service!r}")
        return result.stdout.splitlines()

    @staticmethod
    def _parse_line(raw_line: str) -> dict | None:
        stripped = raw_line.strip()
        if not stripped or not stripped.startswith("{"):
            return None
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            return None
        return parsed if isinstance(parsed, dict) else None

    @staticmethod
    def _parse_timestamp(value) -> datetime | None:
        if not isinstance(value, str):
            return None
        try:
            return datetime.strptime(value, _LOG_TIMESTAMP_FORMAT)
        except ValueError:
            return None

    @staticmethod
    def _render_message(parsed: dict) -> str:
        core = f"{parsed.get('level', 'INFO')} {parsed.get('service', '')}: {parsed.get('message', '')}"
        extra = {
            key: value
            for key, value in parsed.items()
            if key not in ("timestamp", "level", "service", "request_id", "message")
        }
        if extra:
            core += f" {json.dumps(extra, sort_keys=True)}"
        return core.strip()
