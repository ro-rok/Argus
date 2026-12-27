"""Log search that keeps the newest matches and says what it left out.

`structured.py` (kept unchanged) returns the *oldest* matches up to the limit,
so a long healthy period can push every failure line out of the result. This
provider keeps the newest ones, reports the total, and on a miss describes what
the window does contain so the next query can use real vocabulary.

`select_log_entries` is shared with the replay provider, so a stored experiment
answers a query exactly as the live testbed would.
"""

from __future__ import annotations

import json
from datetime import datetime

from app.providers.observability.logs.base import DEFAULT_LOG_RESULT_LIMIT, LogEntry, LogQueryResult
from app.providers.observability.logs.structured import StructuredLogProvider

HINT_FIELDS = ("level", "message", "status_code", "dependency", "path", "event")
MAX_HINT_VALUES = 12


def field_hints(records: list[dict]) -> dict:
    """Distinct values per searchable field, most frequent first."""
    values = {}
    for name in HINT_FIELDS:
        counts: dict[str, int] = {}
        for record in records:
            if record.get(name) is not None:
                key = str(record[name])
                counts[key] = counts.get(key, 0) + 1
        if counts:
            values[name] = [value for value, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:MAX_HINT_VALUES]]
    return values


def select_log_entries(
    records: list[dict],
    *,
    service: str,
    query: str,
    start_time: datetime,
    end_time: datetime,
    request_id: str | None = None,
    limit: int = DEFAULT_LOG_RESULT_LIMIT,
) -> tuple[tuple[LogEntry, ...], int, dict]:
    """Returns `(newest matches in time order, total matches, hints)`."""
    query_l = query.lower().strip()
    in_window: list[dict] = []
    matches: list[LogEntry] = []
    for record in records:
        entry_time = StructuredLogProvider._parse_timestamp(record.get("timestamp"))
        if entry_time is None or not (start_time <= entry_time <= end_time):
            continue
        if request_id is not None and record.get("request_id") != request_id:
            continue
        in_window.append(record)
        message = StructuredLogProvider._render_message(record)
        if query_l and query_l not in message.lower() and query_l not in json.dumps(record, sort_keys=True).lower():
            continue
        matches.append(
            LogEntry(
                timestamp=record.get("timestamp", ""),
                service=record.get("service", service),
                message=message,
                request_id=record.get("request_id"),
                level=record.get("level"),
            )
        )
    matches.sort(key=lambda entry: entry.timestamp)
    newest = tuple(matches[-limit:]) if limit > 0 else ()
    return newest, len(matches), ({} if matches else field_hints(in_window))


class RecentStructuredLogProvider(StructuredLogProvider):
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
        records = [record for record in map(self._parse_line, raw_lines) if record is not None]
        entries, total, hints = select_log_entries(
            records, service=service, query=query, start_time=start_time, end_time=end_time,
            request_id=request_id, limit=limit,
        )
        return LogQueryResult(
            service=service,
            query=query,
            window_minutes=max(1, round((end_time - start_time).total_seconds() / 60)),
            entries=entries,
            provider_source="structured",
            query_provenance={"log_source": self._log_source, "container": service, "raw_line_count": len(raw_lines)},
            total_match_count=total,
            hints=hints,
        )
