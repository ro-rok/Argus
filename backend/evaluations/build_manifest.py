"""Deterministic generator for the frozen M7 benchmark manifest.

Ground-truth classification (corrected in the M7.1 correction pass -- see
ARGUS_E2E_EVALUATION_V1.md Fix 1): the benchmark ground truth is now split into two
independent labels per incident:

* `expected_root_cause_label` (PRIMARY metric) -- State C. Exact, incident-specific
  root cause. Requires human interpretation of `ground_truth_root_cause` prose, so
  it is NOT computed here algorithmically -- it is loaded verbatim from the
  separately reviewed `root_cause_label_map_v1.json` and merely validated for
  completeness/uniqueness/format against the golden dataset.
* `expected_category_label` (SECONDARY metric) -- State B. `f"{service_slug}_
  {root_cause_category}"`, a pure, reviewable function of two pre-existing
  structured fields (`service`, `root_cause_category`). This was the ONLY label in
  the original M7.1 pass; it is preserved here, renamed, and demoted to secondary
  because it does not reliably distinguish the exact defect (e.g. two different
  checkout deploy regressions would collide on this label alone).

This script never imports anything from `app.*`. Re-running it against an
unchanged `incidents.json` and an unchanged `root_cause_label_map_v1.json` MUST
reproduce the committed manifest byte-for-byte
(`backend/tests/test_evaluation_contract.py` enforces this as a drift guard).

Run with:
    .venv\\Scripts\\python.exe backend/evaluations/build_manifest.py
"""

import hashlib
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
INCIDENTS_PATH = REPO_ROOT / "data" / "synthetic" / "incidents.json"
ROOT_CAUSE_MAP_PATH = Path(__file__).resolve().parent / "root_cause_label_map_v1.json"
MANIFEST_PATH = Path(__file__).resolve().parent / "manifests" / "argus_e2e_manifest_v1.json"

MANIFEST_VERSION = "v1"
CATEGORY_POLICY_ID = "service_slug_plus_root_cause_category_v1"
ROOT_CAUSE_POLICY_ID = "reviewed_manual_map_v1"

LABEL_PATTERN = re.compile(r"[a-z0-9_]+")

# Deterministic, reviewable slug for each service literal in the golden dataset.
# Not derived from free text -- a fixed lookup table over the six known services.
SERVICE_SLUGS = {
    "checkout-service": "checkout",
    "payment-service": "payment",
    "cart-service": "cart",
    "shipping-service": "shipping",
    "product-catalog-service": "catalog",
    "support-assistant-service": "support_assistant",
}


def derive_category_label(service: str, category: str) -> str:
    slug = SERVICE_SLUGS.get(service)
    if slug is None:
        raise ValueError(f"No registered slug for service {service!r}; extend SERVICE_SLUGS deliberately, do not guess.")
    if not LABEL_PATTERN.fullmatch(category):
        raise ValueError(f"root_cause_category {category!r} is not already machine-safe snake_case.")
    return f"{slug}_{category}"


def load_root_cause_map() -> dict:
    with ROOT_CAUSE_MAP_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def build_manifest() -> dict:
    raw = INCIDENTS_PATH.read_bytes()
    incidents = json.loads(raw)
    dataset_sha256 = hashlib.sha256(raw).hexdigest()

    root_cause_map_raw = ROOT_CAUSE_MAP_PATH.read_bytes()
    root_cause_map_sha256 = hashlib.sha256(root_cause_map_raw).hexdigest()
    root_cause_map = load_root_cause_map()["entries"]

    dataset_ids = {incident["incident_id"] for incident in incidents}
    map_ids = set(root_cause_map.keys())
    if dataset_ids != map_ids:
        raise ValueError(
            "root_cause_label_map_v1.json must contain exactly one entry per golden "
            f"incident_id. Missing from map: {sorted(dataset_ids - map_ids)}; "
            f"extra in map: {sorted(map_ids - dataset_ids)}."
        )

    entries = []
    seen_root_cause_labels: dict[str, str] = {}
    seen_category_labels: dict[str, str] = {}
    for incident in incidents:
        incident_id = incident["incident_id"]

        category_label = derive_category_label(incident["service"], incident["root_cause_category"])
        if category_label in seen_category_labels:
            raise ValueError(
                f"Category label collision: {incident_id!r} and "
                f"{seen_category_labels[category_label]!r} both derive to {category_label!r}."
            )
        seen_category_labels[category_label] = incident_id

        root_cause_entry = root_cause_map[incident_id]
        root_cause_label = root_cause_entry["exact_root_cause_label"]
        if not LABEL_PATTERN.fullmatch(root_cause_label):
            raise ValueError(f"{incident_id}: exact_root_cause_label {root_cause_label!r} is not machine-safe snake_case.")
        if root_cause_label in seen_root_cause_labels:
            raise ValueError(
                f"Exact root-cause label collision: {incident_id!r} and "
                f"{seen_root_cause_labels[root_cause_label]!r} both use {root_cause_label!r}. "
                "Exact labels must be reviewed for uniqueness in root_cause_label_map_v1.json."
            )
        seen_root_cause_labels[root_cause_label] = incident_id

        entries.append({
            "incident_id": incident_id,
            "service": incident["service"],
            "category": incident["root_cause_category"],
            "expected_root_cause_label": root_cause_label,
            "root_cause_source_field": root_cause_entry["source_field"],
            "root_cause_source_text": root_cause_entry["source_text"],
            "root_cause_derivation_note": root_cause_entry["derivation_note"],
            "expected_category_label": category_label,
            "relevant_runbook_section": incident["relevant_runbook_section"],
            "category_label_source_fields": ["service", "root_cause_category"],
        })

    entries.sort(key=lambda e: e["incident_id"])

    return {
        "manifest_version": MANIFEST_VERSION,
        "dataset_version": f"argus_golden_incidents_v1-{dataset_sha256[:16]}",
        "source_dataset": "data/synthetic/incidents.json",
        "source_dataset_sha256": dataset_sha256,
        "root_cause_label_map_source": "backend/evaluations/root_cause_label_map_v1.json",
        "root_cause_label_map_sha256": root_cause_map_sha256,
        "ground_truth_state": {
            "root_cause": "C",
            "category": "B",
        },
        "category_derivation_policy": {
            "policy_id": CATEGORY_POLICY_ID,
            "description": (
                "expected_category_label = f'{SERVICE_SLUGS[service]}_{root_cause_category}'. "
                "Both source fields are pre-existing structured fields on each golden incident "
                "record. Verified unique across all 25 incidents as a (service, "
                "root_cause_category) pair at generation time; this script raises instead of "
                "silently overwriting if that ever stops holding for a future incident. This is "
                "a SECONDARY metric only -- it does not reliably distinguish the exact defect."
            ),
            "source_fields": ["service", "root_cause_category"],
            "service_slug_table": SERVICE_SLUGS,
        },
        "root_cause_derivation_policy": {
            "policy_id": ROOT_CAUSE_POLICY_ID,
            "description": (
                "expected_root_cause_label is loaded verbatim from the separately reviewed "
                "root_cause_label_map_v1.json, which a human authored by reading each "
                "incident's ground_truth_root_cause text. This script does not derive exact "
                "labels from free text algorithmically -- it only validates that the map has "
                "exactly one entry per golden incident_id, that every label is machine-safe "
                "snake_case, and that all 25 labels are unique. This is the PRIMARY metric."
            ),
            "source_fields": ["ground_truth_root_cause"],
            "reviewed_by": "human (see root_cause_label_map_v1.json derivation_note per entry)",
        },
        "incident_count": len(entries),
        "incidents": entries,
    }


def main() -> None:
    manifest = build_manifest()
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(f"Wrote {MANIFEST_PATH} ({manifest['incident_count']} incidents, dataset_version={manifest['dataset_version']})")


if __name__ == "__main__":
    main()
