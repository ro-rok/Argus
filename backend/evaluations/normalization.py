"""Frozen prediction-normalization contracts for the M7 benchmark.

Corrected in the M7.1 correction pass (Fix 1): exact root-cause normalization and
category normalization are separate contracts with separate rule files and
different matching strictness. Mixing category-broad words (deploy, outage,
connection pool, config, hallucination) into exact root-cause matching would let a
merely-plausible-sounding guess pass primary scoring, which is exactly the defect
this correction fixes.

Corrected further in the M7.1 final mandatory concept-group correction pass:
`normalize_root_cause_prediction()` no longer has an alias-first short-circuit.
An earlier ruleset let any single curated alias resolve an exact label
immediately, even when that alias expressed only one of several concepts
required to distinguish the incident's specific cause (e.g. one half of a
compound cause, a bare feature name, or an upstream condition shared with other
incidents). Exact labels now resolve exclusively through `required_groups`:
mandatory concept groups combined with AND, each satisfied by any one of its
OR'd phrases. Aliases remain in `root_cause_normalization_rules_v1.json` as
human-review documentation only -- they have no effect on matching.
`normalize_category_prediction()` is unchanged and keeps its broader,
alias-first behavior, since category correctness is a secondary metric.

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


def _matches_required_groups(haystack: str, required_groups: list[list[str]]) -> bool:
    """AND across groups, OR within a group. See validate_root_cause_rules for the
    structural invariants every `required_groups` entry must satisfy."""
    return all(_contains_any(haystack, group) for group in required_groups)


def validate_root_cause_rules(rules: dict, *, manifest_labels: set[str] | None = None) -> list[str]:
    """Deterministic, structural validation of the mandatory concept-group ruleset.

    Returns a list of human-readable defect descriptions; an empty list means the
    ruleset is structurally valid. No NLP/semantic judgment is performed -- every
    check below is a shape/duplication check on the rules data itself.
    """
    errors: list[str] = []
    labels = rules.get("labels", {})

    if manifest_labels is not None and set(labels.keys()) != manifest_labels:
        missing = manifest_labels - set(labels.keys())
        extra = set(labels.keys()) - manifest_labels
        if missing:
            errors.append(f"rules missing manifest labels: {sorted(missing)}")
        if extra:
            errors.append(f"rules contain labels absent from the manifest: {sorted(extra)}")

    for label, rule in labels.items():
        required_groups = rule.get("required_groups")
        if not required_groups:
            errors.append(f"{label}: has no required_groups")
            continue

        seen_phrases: dict[str, int] = {}
        seen_group_signatures: set[tuple[str, ...]] = set()
        for group in required_groups:
            if not group:
                errors.append(f"{label}: contains an empty required group")
                continue
            for phrase in group:
                if not phrase or not phrase.strip():
                    errors.append(f"{label}: contains an empty phrase")
                    continue
                seen_phrases[phrase.lower()] = seen_phrases.get(phrase.lower(), 0) + 1
            signature = tuple(sorted(p.lower() for p in group))
            if signature in seen_group_signatures:
                errors.append(f"{label}: duplicate required group {list(group)!r}")
            seen_group_signatures.add(signature)

        duplicate_phrases = [phrase for phrase, count in seen_phrases.items() if count > 1]
        if duplicate_phrases:
            errors.append(f"{label}: duplicate phrase(s) across groups create accidental ambiguity: {duplicate_phrases}")

        if len(required_groups) == 1 and all(
            phrase and " " not in phrase.strip() for phrase in required_groups[0]
        ):
            errors.append(f"{label}: has only one overly broad one-word required group {required_groups[0]!r}")

    return errors


def normalize_root_cause_prediction(
    hypothesis_text: str,
    *,
    structured_cause_id: str | None = None,
    rules: dict | None = None,
) -> NormalizationResult:
    """Resolve a free-text hypothesis to a single PRIMARY exact root-cause label.

    Precedence (frozen, M7.1 final mandatory concept-group correction pass):
      1. structured_cause_id, if the caller has one (not available today -- see
         normalize_category_prediction's docstring, same reasoning applies).
      2. deterministic_keyword: a label matches only if EVERY one of its
         `required_groups` is satisfied -- a group is satisfied when ANY one of
         its phrases is present (OR within a group), and ALL groups must be
         satisfied simultaneously (AND across groups). There is no alias-first
         short-circuit: a curated alias phrase is just one OR-option inside
         whichever group it was folded into, and can never by itself bypass the
         other mandatory groups. `aliases` on each label is documentation/review
         metadata only and plays no role in matching.
      3. unresolved.

    Multiple labels matching fails closed to unresolved, as does zero labels
    matching. A prediction that names only one half of a compound cause, a bare
    feature/flag name, a symptom, or an upstream/dependency condition -- but not
    every required concept group -- is expected to resolve to `unresolved`, not
    to the wrong (or the right, for the wrong reason) exact label.
    """
    if structured_cause_id:
        return NormalizationResult(structured_cause_id, STRUCTURED, [structured_cause_id])

    rules = rules if rules is not None else load_root_cause_rules()
    text = (hypothesis_text or "").lower()

    matches = sorted(
        label
        for label, rule in rules["labels"].items()
        if _matches_required_groups(text, rule.get("required_groups", []))
    )
    if len(matches) == 1:
        return NormalizationResult(matches[0], DETERMINISTIC_KEYWORD, matches)
    return NormalizationResult(UNRESOLVED, UNRESOLVED, matches)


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
