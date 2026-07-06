"""Frozen prediction-normalization contracts for the M7 benchmark.

Corrected in the M7.1 correction pass (Fix 1): exact root-cause normalization and
category normalization are separate contracts with separate rule files and
different matching strictness. Mixing category-broad words (deploy, outage,
connection pool, config, hallucination) into exact root-cause matching would let a
merely-plausible-sounding guess pass primary scoring, which is exactly the defect
this correction fixes.

Maps a predicted hypothesis (free-text `root_cause`, per
`app.agent.investigation.schemas.HypothesisResult` -- there is no structured cause
identifier on that schema today) onto one of the manifest's canonical labels, or
`unresolved`. See ARGUS_E2E_EVALUATION_V1.md for the frozen precedence rules and the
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

_EVAL_DIR = Path(__file__).resolve().parent
DEFAULT_CATEGORY_RULES_PATH = _EVAL_DIR / "category_normalization_rules_v1.json"
DEFAULT_ROOT_CAUSE_RULES_PATH = _EVAL_DIR / "root_cause_normalization_rules_v1.json"


@dataclass
class NormalizationResult:
    predicted_label: str
    provenance: str
    candidate_labels: list[str] = field(default_factory=list)


def load_category_rules(path: Path = DEFAULT_CATEGORY_RULES_PATH) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_root_cause_rules(path: Path = DEFAULT_ROOT_CAUSE_RULES_PATH) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _contains_any(haystack: str, needles: list[str]) -> bool:
    return any(needle.lower() in haystack for needle in needles)


def _contains_all(haystack: str, needles: list[str]) -> bool:
    return all(needle.lower() in haystack for needle in needles)


def normalize_root_cause_prediction(
    hypothesis_text: str,
    *,
    structured_cause_id: str | None = None,
    rules: dict | None = None,
) -> NormalizationResult:
    """Resolve a free-text hypothesis to a single PRIMARY exact root-cause label.

    Precedence (frozen, see spec Fix 1):
      1. structured_cause_id, if the caller has one (not available today -- see
         normalize_category_prediction's docstring, same reasoning applies).
      2. deterministic_alias: a label matches only if one of its curated,
         incident-specific alias phrases is present verbatim.
      3. deterministic_keyword: a label matches only if EVERY token in its
         `all_of` set is present simultaneously (AND, not OR) -- deliberately
         stricter than category matching, so a single broad/generic word can
         never by itself resolve an exact label.
      4. unresolved.

    Multiple labels matching at any tier fails closed to unresolved. A generic,
    category-flavored guess that does not name the specific mechanism is expected
    to resolve to `unresolved`, not to the wrong (or the right, for the wrong
    reason) exact label.
    """
    if structured_cause_id:
        return NormalizationResult(structured_cause_id, STRUCTURED, [structured_cause_id])

    rules = rules if rules is not None else load_root_cause_rules()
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
        if rule.get("all_of") and _contains_all(text, rule["all_of"])
    )
    if len(keyword_matches) == 1:
        return NormalizationResult(keyword_matches[0], DETERMINISTIC_KEYWORD, keyword_matches)
    return NormalizationResult(UNRESOLVED, UNRESOLVED, keyword_matches)


def normalize_category_prediction(
    hypothesis_text: str,
    *,
    structured_cause_id: str | None = None,
    rules: dict | None = None,
) -> NormalizationResult:
    """Resolve a free-text hypothesis to a single SECONDARY category label.

    Precedence (frozen):
      1. structured_cause_id, if the caller has one (no production schema exposes
         this today -- kept as a live code path for a future evaluator version).
      2. deterministic_alias: any curated alias phrase present.
      3. deterministic_keyword: at least one `service_tokens` entry AND at least
         one `category_keywords` entry present (OR within each set, AND across
         the two sets) -- deliberately coarser than root-cause matching, since
         this is a secondary, category-level signal only.
      4. unresolved.

    Do NOT use this function's result for primary root-cause correctness scoring.
    """
    if structured_cause_id:
        return NormalizationResult(structured_cause_id, STRUCTURED, [structured_cause_id])

    rules = rules if rules is not None else load_category_rules()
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
