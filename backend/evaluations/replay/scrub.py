"""M9: shared secret-scrubbing + demo-safety checks for generated showcase
artifacts (replay transcripts, showcase package files, model-validation
records). Pure, dependency-free pattern matching -- no I/O, no network.
"""

from __future__ import annotations

import re

MAX_TEXT_EXCERPT_CHARS = 2000

_SECRET_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("openai_api_key", re.compile(r"sk-[A-Za-z0-9_-]{16,}")),
    ("groq_api_key", re.compile(r"gsk_[A-Za-z0-9_-]{16,}")),
    ("mongodb_uri", re.compile(r"mongodb(\+srv)?://[^\s\"']+")),
    ("redis_url", re.compile(r"redis://[^\s\"']+")),
    ("generic_bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{20,}")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]

_SENSITIVE_KEY_SUBSTRINGS = ("api_key", "apikey", "secret", "password", "token", "mongodb_uri", "redis_url", "authorization")


def scan_text_for_secrets(text: str) -> list[str]:
    if not text:
        return []
    findings = []
    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            findings.append(label)
    return findings


def scan_value_for_secrets(value, path: str = "$") -> list[str]:
    """Recursively scans a JSON-like value (dict/list/str/scalar) for secret
    patterns and sensitive-looking keys. Returns a list of human-readable
    violation descriptions; empty means clean."""
    violations: list[str] = []
    if isinstance(value, dict):
        for key, sub_value in value.items():
            key_lower = str(key).lower()
            if any(marker in key_lower for marker in _SENSITIVE_KEY_SUBSTRINGS) and sub_value:
                violations.append(f"{path}.{key}: key name looks credential-shaped and has a non-empty value")
            violations.extend(scan_value_for_secrets(sub_value, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            violations.extend(scan_value_for_secrets(item, f"{path}[{index}]"))
    elif isinstance(value, str):
        for label in scan_text_for_secrets(value):
            violations.append(f"{path}: matched secret pattern {label!r}")
    return violations


def scrub_tool_args(args: dict | None) -> dict | None:
    """Defensive scrub for any tool-call argument dict before it is embedded
    in a showcase artifact: drops credential-shaped keys, truncates
    unbounded strings. ARGUS's own tool arguments (service/query/metric/
    minutes_back/hours_back) never carry secrets, but this is applied
    unconditionally so a future tool addition can't silently leak one."""
    if args is None:
        return None
    scrubbed: dict = {}
    for key, value in args.items():
        key_lower = str(key).lower()
        if any(marker in key_lower for marker in _SENSITIVE_KEY_SUBSTRINGS):
            scrubbed[key] = "[scrubbed]"
            continue
        if isinstance(value, str) and len(value) > MAX_TEXT_EXCERPT_CHARS:
            scrubbed[key] = value[:MAX_TEXT_EXCERPT_CHARS] + "...[truncated]"
        else:
            scrubbed[key] = value
    return scrubbed


def bound_text(text: str | None, max_chars: int = MAX_TEXT_EXCERPT_CHARS) -> str | None:
    if text is None:
        return None
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "...[truncated]"
