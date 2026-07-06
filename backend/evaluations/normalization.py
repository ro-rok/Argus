"""Frozen prediction-normalization contract for the M7 benchmark.

Maps a predicted hypothesis (free-text `root_cause`, per
`app.agent.investigation.schemas.HypothesisResult` -- there is no structured cause
identifier on that schema today) onto one of the manifest's canonical labels, or
`unresolved`. See ARGUS_E2E_EVALUATION_V1.md for the frozen precedence rule and the
warning against editing this after live predictions have been inspected.

This module has no dependency on `app.*`.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

STRUCTURED = "structured"
DETERMINISTIC_ALIAS = "deterministic_alias"
DETERMINISTIC_KEYWORD = "deterministic_keyword"
UNRESOLVED = "unresolved"

VALID_PROVENANCE = {STRUCTURED, DETERMINISTIC_ALIAS, DETERMINISTIC_KEYWORD, UNRESOLVED}

DEFAULT_RULES_PATH = Path(__file__).resolve().parent / "normalization_rules_v1.json"


@dataclass
class NormalizationResult:
    predicted_label: str
    provenance: str
    candidate_labels: list[str] = field(default_factory=list)


def load_rules(path: Path = DEFAULT_RULES_PATH) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _contains_any(haystack: str, needles: list[str]) -> bool:
    return any(needle.lower() in haystack for needle in needles)


def normalize_prediction(
    hypothesis_text: str,
    *,
    structured_cause_id: str | None = None,
    rules: dict | None = None,
) -> NormalizationResult:
    """Resolve a free-text hypothesis to a single canonical label.

    Precedence (frozen, see spec Phase 4):
      1. structured_cause_id, if the caller has one (no production schema exposes
         this today -- kept as a live code path for a future evaluator version).
      2. deterministic alias matching against every label's alias phrases.
      3. deterministic keyword matching (service token AND category keyword).
      4. unresolved.

    Multiple labels matching at any tier fails closed to unresolved -- ambiguous
    wording never receives the benefit of the doubt.
    """
    if structured_cause_id:
        return NormalizationResult(structured_cause_id, STRUCTURED, [structured_cause_id])

    rules = rules if rules is not None else load_rules()
    text = (hypothesis_text or "").lower()

    alias_matches = sorted(
        label
        for label, rule in rules["labels"].items()
        if _contains_any(text, rule.get("aliases", []))
    )
    if len(alias_matches) == 1:
        return NormalizationResult(alias_matches[0], DETERMINISTIC_ALIAS, alias_matches)
    if len(alias_matches) > 1:
        return NormalizationResult(UNRESOLVED, UNRESOLVED, alias_matches)

    keyword_matches = sorted(
        label
        for label, rule in rules["labels"].items()
        if _contains_any(text, rule.get("service_tokens", [])) and _contains_any(text, rule.get("category_keywords", []))
    )
    if len(keyword_matches) == 1:
        return NormalizationResult(keyword_matches[0], DETERMINISTIC_KEYWORD, keyword_matches)
    return NormalizationResult(UNRESOLVED, UNRESOLVED, keyword_matches)
