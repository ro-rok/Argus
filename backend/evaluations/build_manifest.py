"""Deterministic generator for the frozen M7 benchmark manifest.

Ground-truth classification: STATE B (see ARGUS_E2E_EVALUATION_V1.md). The golden
dataset (`data/synthetic/incidents.json`) already carries two structured fields per
incident -- `service` and `root_cause_category` -- that are independently real
(not invented for this pass) and, verified across the full 25-incident set, unique
as a (service, root_cause_category) pair. Canonical labels are therefore a pure,
reviewable function of those two existing fields: no free-text parsing of
`ground_truth_root_cause`, no per-incident human authorship of a label.

This script is itself the documented derivation policy, not just a one-off
generator: re-running it against an unchanged `incidents.json` MUST reproduce the
committed manifest byte-for-byte. `backend/tests/test_evaluation_contract.py`
enforces this as a drift guard. It never imports anything from `app.*` -- the
manifest must stay reachable independently of the production graph/retrieval code.

Run with:
    .venv\\Scripts\\python.exe backend/evaluations/build_manifest.py
"""

import hashlib
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
INCIDENTS_PATH = REPO_ROOT / "data" / "synthetic" / "incidents.json"
MANIFEST_PATH = Path(__file__).resolve().parent / "manifests" / "argus_e2e_manifest_v1.json"

MANIFEST_VERSION = "v1"
POLICY_ID = "service_slug_plus_root_cause_category_v1"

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


def derive_label(service: str, category: str) -> str:
    slug = SERVICE_SLUGS.get(service)
    if slug is None:
        raise ValueError(f"No registered slug for service {service!r}; extend SERVICE_SLUGS deliberately, do not guess.")
    if not re.fullmatch(r"[a-z0-9_]+", category):
        raise ValueError(f"root_cause_category {category!r} is not already machine-safe snake_case.")
    return f"{slug}_{category}"


def build_manifest() -> dict:
    raw = INCIDENTS_PATH.read_bytes()
    incidents = json.loads(raw)
    dataset_sha256 = hashlib.sha256(raw).hexdigest()

    entries = []
    seen_labels: dict[str, str] = {}
    for incident in incidents:
        label = derive_label(incident["service"], incident["root_cause_category"])
        if label in seen_labels:
            raise ValueError(
                f"Canonical label collision: {incident['incident_id']!r} and "
                f"{seen_labels[label]!r} both derive to {label!r}. The State-B "
                "uniqueness assumption this manifest depends on no longer holds."
            )
        seen_labels[label] = incident["incident_id"]
        entries.append({
            "incident_id": incident["incident_id"],
            "service": incident["service"],
            "category": incident["root_cause_category"],
            "expected_root_cause_label": label,
            "relevant_runbook_section": incident["relevant_runbook_section"],
            "label_source_fields": ["service", "root_cause_category"],
        })

    entries.sort(key=lambda e: e["incident_id"])

    return {
        "manifest_version": MANIFEST_VERSION,
        "dataset_version": f"argus_golden_incidents_v1-{dataset_sha256[:16]}",
        "source_dataset": "data/synthetic/incidents.json",
        "source_dataset_sha256": dataset_sha256,
        "ground_truth_state": "B",
        "derivation_policy": {
            "policy_id": POLICY_ID,
            "description": (
                "expected_root_cause_label = f'{SERVICE_SLUGS[service]}_{root_cause_category}'. "
                "Both source fields are pre-existing structured fields on each golden incident "
                "record, not derived from ground_truth_root_cause prose. Verified unique across "
                "all 25 incidents as a (service, root_cause_category) pair at generation time; "
                "build_manifest.py raises instead of silently overwriting if that ever stops "
                "holding for a future incident."
            ),
            "source_fields": ["service", "root_cause_category"],
            "service_slug_table": SERVICE_SLUGS,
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
