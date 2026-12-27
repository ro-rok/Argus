"""Which links of a causal explanation the observations establish, and how far
the diagnosis may therefore go (`ARGUS_CAUSAL_CHAIN_V1`,
`ARGUS_DIAGNOSIS_OUTCOME_V1`).

Five links are checked separately: the symptom, the affected component, the
failure mechanism, the dependency or resource involved, and the consequence.
Only observations count: a runbook, an empty or failed call, or a single metric
reading with no baseline establishes nothing. Log lines follow the same rule:
where the same service or call was compared with its baseline and its error rate
was normal, stray errors are not a failure, and where nothing was compared, only
repeated ones are. The check never names a component
of its own; it can only refuse to confirm the one the model named.

It does not prove causation. A confirmed cause means the observations show the
whole chain in the right order with nothing pointing past it.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from app.domain.observation import OBSERVED, classify_tool_evidence
from app.domain.topology import TESTBED_EDGES, call_path, dependencies_of, merge_edges

CHAIN_VERSION = "ARGUS_CAUSAL_CHAIN_V1"
OUTCOME_VERSION = "ARGUS_DIAGNOSIS_OUTCOME_V1"

CONFIRMED = "confirmed_cause"
PLAUSIBLE = "plausible_hypothesis"
INSUFFICIENT = "insufficient_evidence"
CONTRADICTORY = "contradictory_evidence"
NO_FAULT = "no_fault_established"
ASSERTING = (CONFIRMED, PLAUSIBLE)

STATUS_LABELS = {
    CONFIRMED: "Confirmed cause",
    PLAUSIBLE: "Plausible hypothesis",
    INSUFFICIENT: "Insufficient evidence",
    CONTRADICTORY: "Contradictory evidence",
    NO_FAULT: "No fault established",
}

LINKS = ("observed_symptom", "affected_component", "failure_mechanism", "dependency_or_resource", "causal_consequence")

#: A cause may be seen this much later than its effect and still precede it,
#: because readings are taken in 5-second buckets.
ORDER_TOLERANCE = timedelta(seconds=10)
#: With nothing to compare against, how many different failing lines show a failure.
MIN_FAILING_LINES = 3

_SERVICE = re.compile(r"\b(?:[a-z]+-)+service\b|\bgateway\b")
_LINE = re.compile(r"^(?P<level>\S+) (?P<service>\S+): (?P<message>\S+) (?P<extra>\{.*\})$")
_TEXT_CLASSES = (
    ("resource_saturation", r"cpu|resource|saturat|utili[sz]ation|throttl|memory|pressure"),
    ("unavailable", r"refus|connection|unreachable|unavailable|down|killed|terminat|crash|not (reachable|responding|running)"),
    ("latency", r"latency|slow|delay|time[- ]?out|timed out|timeout"),
)


def named_service(value: str | None) -> str | None:
    """The one service a claim names, or `None` when it names none or several."""
    found = sorted(set(_SERVICE.findall((value or "").lower())))
    return found[0] if len(found) == 1 else None


def _time(value) -> datetime | None:
    try:
        return datetime.strptime(str(value)[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None


def _status_kind(status) -> str | None:
    text = str(status)
    if text in ("connection_error", "timeout"):
        return text
    return "error_response" if len(text) == 3 and text.startswith("5") else None


class Observations:
    """What the tool evidence shows, independent of any hypothesis."""

    def __init__(self, evidence: list[dict]):
        self.own: dict[str, dict[str, dict]] = {}  # service -> signal -> fact
        self.edges: dict[tuple[str, str], dict] = {}  # failing edge -> fact
        self.seen_services: set[str] = set()
        self.seen_edges: set[tuple[str, str]] = set()
        #: Services whose metrics were set against their own earlier values.
        self.compared: set[str] = set()
        self.deploys: dict[str, str] = {}
        #: Services and calls whose error rate was measured and found normal.
        self.quiet: set = set()
        #: Failing log lines, held until every comparison has been read.
        self.lines: dict = {}
        for entry in evidence or []:
            evidence_id = entry.get("evidence_id")
            result = entry.get("result")
            if not evidence_id or not isinstance(result, dict) or classify_tool_evidence(entry) != OBSERVED:
                continue
            reader = getattr(self, f"_read_{entry.get('tool')}", None)
            if reader:
                reader(result, evidence_id)
        self._weigh_log_lines()

    def _weigh_log_lines(self):
        """Log lines add detail to a measured failure. Against a normal
        measurement they are noise, and with no measurement only repetition counts."""
        for key, lines in self.lines.items():
            edge = isinstance(key, tuple)
            measured = key in self.edges if edge else "error_rate" in self.own.get(key, {})
            if key in self.quiet or (not measured and len(lines) < MIN_FAILING_LINES):
                continue
            for line, (status, at, evidence_id) in lines.items():
                if edge:
                    self._edge(*key, {_status_kind(status)}, f"calls from {key[0]} to {key[1]} returned {status}", evidence_id, at)
                else:
                    self._own(key, "error_rate", f"{key} responded {status}", evidence_id, at)

    def _own(self, service, signal, detail, evidence_id, onset=None):
        fact = self.own.setdefault(service, {}).setdefault(signal, {"detail": detail, "ids": [], "onset": None})
        fact["ids"].append(evidence_id)
        if onset and (fact["onset"] is None or onset < fact["onset"]):
            fact["onset"] = onset

    def _edge(self, caller, callee, kinds, detail, evidence_id, onset=None):
        fact = self.edges.setdefault((caller, callee), {"kinds": set(), "detail": detail, "ids": [], "onset": None})
        fact["kinds"].update(kinds)
        fact["ids"].append(evidence_id)
        if onset and (fact["onset"] is None or onset < fact["onset"]):
            fact["onset"] = onset

    def _read_compare_service(self, result, evidence_id):
        service = result.get("service")
        if result.get("status") == "unavailable":
            return
        self.seen_services.add(service)
        self.compared.add(service)
        if ((result.get("signals") or {}).get("error_rate") or {}).get("status") == "normal":
            self.quiet.add(service)
        for signal, info in (result.get("signals") or {}).items():
            if info.get("status") == "degraded":
                detail = f"{service} {signal.replace('_', ' ')} {info['observed']:g} against a baseline of {info['baseline']:g}"
                self._own(service, signal, detail, evidence_id, _time(info.get("onset")))

    def _read_compare_dependency(self, result, evidence_id):
        edge = (result.get("service"), result.get("dependency"))
        self.seen_edges.add(edge)
        signals = result.get("signals") or {}
        if (signals.get("error_rate") or {}).get("status") == "normal":
            self.quiet.add(edge)
        if result.get("status") != "degraded":
            return
        kinds = {_status_kind(status) for status in result.get("failure_kinds") or {}} - {None}
        onsets = [_time(info.get("onset")) for info in signals.values() if info.get("status") == "degraded"]
        if signals.get("latency_ms", {}).get("status") == "degraded":
            kinds.add("slow")
        if signals.get("error_rate", {}).get("status") == "degraded" and not kinds:
            kinds.add("error_response")
        shown = ", ".join(sorted(kinds)).replace("_", " ")
        self._edge(*edge, kinds, f"calls from {edge[0]} to {edge[1]} degraded ({shown})", evidence_id,
                   min((o for o in onsets if o), default=None))

    def _read_query_metrics(self, result, evidence_id):
        service, semantic = result.get("service"), result.get("metric_semantic")
        current, base = result.get("current"), result.get("baseline")
        if not isinstance(current, (int, float)):
            return
        self.seen_services.add(service)
        # A reading with nothing to compare it with does not show degradation.
        if not isinstance(base, (int, float)):
            return
        self.compared.add(service)
        signal = {"error_rate": "error_rate", "latency": "latency_ms", "utilization": "utilization_percent"}.get(semantic)
        abnormal = {
            "error_rate": current >= max(5, 3 * base),
            "latency_ms": current >= max(2 * base, base + 50),
            "utilization_percent": current >= 80 and current >= base + 30,
        }
        if signal == "error_rate" and not abnormal[signal]:
            self.quiet.add(service)
        if signal and abnormal[signal]:
            self._own(service, signal, f"{service} {semantic} {current:g} against a baseline of {base:g}", evidence_id)

    def _read_search_logs(self, result, evidence_id):
        searched = result.get("service")
        if searched:
            self.seen_services.add(searched)
        for line in result.get("log_lines") or []:
            if not isinstance(line, str):
                continue
            stamp, _, rest = line.partition(" ")
            at = _time(stamp)
            match = _LINE.match(rest if at else line)
            if not match:
                continue
            try:
                extra = json.loads(match["extra"])
            except json.JSONDecodeError:
                continue
            kind = _status_kind(extra.get("status_code"))
            if match["message"] == "dependency_call" and extra.get("dependency"):
                edge = (match["service"], extra["dependency"])
                self.seen_edges.add(edge)
                if kind:
                    # Keyed by the line, so a repeated search counts it once.
                    self.lines.setdefault(edge, {}).setdefault(line, (extra["status_code"], at, evidence_id))
            elif match["message"] == "http_request" and kind:
                self.lines.setdefault(match["service"], {}).setdefault(line, (extra["status_code"], at, evidence_id))

    def _read_list_recent_deploys(self, result, evidence_id):
        if result.get("deploys"):
            self.deploys[result.get("service")] = evidence_id

    # ---- questions -----------------------------------------------------

    def anything_wrong(self) -> bool:
        return bool(self.own or self.edges)

    def calls_into(self, service):
        return {edge: fact for edge, fact in self.edges.items() if edge[1] == service}

    def calls_from(self, service):
        return {edge: fact for edge, fact in self.edges.items() if edge[0] == service}

    def degraded(self, service) -> bool:
        return service in self.own or bool(self.calls_into(service))


def _ids(facts) -> list[str]:
    return list(dict.fromkeys(i for fact in facts for i in fact["ids"]))


def _link(name: str, facts: list[dict], established: str, missing: str) -> dict:
    ok = bool(facts)
    return {
        "link": name,
        "established": ok,
        "detail": established if ok else missing,
        "evidence_ids": _ids(facts)[:6],
    }


def mechanism_class_of(hypothesis: dict) -> str:
    stated = hypothesis.get("mechanism_class")
    if stated and stated != "unknown":
        return stated
    text = ((hypothesis.get("failure_mechanism") or {}).get("value") or "").lower()
    return next((name for name, pattern in _TEXT_CLASSES if re.search(pattern, text)), "unknown")


def verify_chain(hypothesis: dict | None, evidence: list[dict], alert_service: str) -> dict:
    """The chain and the status the observations alone allow."""
    hypothesis = hypothesis or {}
    seen = Observations(evidence)
    edges = merge_edges(TESTBED_EDGES, [*seen.seen_edges, *seen.edges])
    symptom = named_service((hypothesis.get("symptom_component") or {}).get("value")) or alert_service
    root = named_service((hypothesis.get("root_cause_component") or {}).get("value"))
    mechanism = mechanism_class_of(hypothesis)

    symptom_facts = [*seen.own.get(symptom, {}).values(), *seen.calls_from(symptom).values()]
    links = [_link("observed_symptom", symptom_facts, symptom_facts[0]["detail"] if symptom_facts else "",
                   f"No observation shows {symptom} departing from its baseline.")]

    own = seen.own.get(root, {}) if root else {}
    into = seen.calls_into(root) if root else {}
    component_facts = [*own.values(), *into.values()]
    links.append(_link("affected_component", component_facts, component_facts[0]["detail"] if component_facts else "",
                       f"No observation shows {root or 'a named component'} failing."))

    saturated = "utilization_percent" in own
    mechanism_facts: list[dict] = []
    if mechanism == "unavailable":
        mechanism_facts = [f for f in into.values() if "connection_error" in f["kinds"]]
    elif mechanism == "latency" and not saturated:
        mechanism_facts = [f for f in into.values() if f["kinds"] & {"slow", "timeout"}]
        mechanism_facts += [own["latency_ms"]] if "latency_ms" in own else []
    elif mechanism == "resource_saturation" and saturated:
        mechanism_facts = [own["utilization_percent"]]
    elif mechanism == "application_error" and root and "error_rate" in own and not seen.calls_from(root):
        mechanism_facts = [own["error_rate"]]
    links.append(_link("failure_mechanism", mechanism_facts,
                       f"The observations are of the kind a {mechanism.replace('_', ' ')} failure produces.",
                       "A deploy near the incident is a correlation, not a mechanism." if mechanism == "change_related"
                       else f"No observation is specific to the stated mechanism ({mechanism.replace('_', ' ')})."))

    path = call_path(symptom, root, edges) if root else None
    deeper = sorted({callee for _, callee in seen.calls_from(root)}) if root else []
    unobserved = []
    if root:
        # A stray line from a dependency is not an observation of its health.
        unobserved = [d for d in dependencies_of(root, edges) if (root, d) not in seen.seen_edges and d not in seen.compared]

    path_facts: list[dict] = []
    if root == symptom:
        if saturated:
            path_facts = [own["utilization_percent"]]
        elif own and not deeper and not unobserved:
            path_facts = list(own.values())
        path_detail = f"The fault is within {root}: its own resource or behaviour, with no failing dependency."
        path_missing = f"A dependency of {root} is unobserved or failing, so the fault cannot be placed inside it."
    else:
        if path and all(edge in seen.edges for edge in path):
            path_facts = [seen.edges[edge] for edge in path]
        path_detail = f"Every call from {symptom} down to {root} is failing or slow."
        path_missing = f"The calls from {symptom} down to {root} are not all observed to be failing or slow."
    links.append(_link("dependency_or_resource", path_facts, path_detail, path_missing))

    consequence_facts: list[dict] = []
    order_missing = "The observations do not show the cause reaching the symptom."
    if path_facts and component_facts and symptom_facts:
        cause_times = [f["onset"] for f in (mechanism_facts or component_facts) if f["onset"]]
        effect_times = [f["onset"] for f in symptom_facts if f["onset"]]
        if not cause_times or not effect_times:
            order_missing = "No timestamps place the cause before the symptom."
        elif min(cause_times) <= min(effect_times) + ORDER_TOLERANCE:
            consequence_facts = [*path_facts, *symptom_facts]
        else:
            order_missing = "The symptom started before the named cause."
    links.append(_link("causal_consequence", consequence_facts,
                       "The cause was observed no later than the symptom it explains.", order_missing))

    elsewhere = sorted(
        {s for s in seen.own if s != root} | {callee for _, callee in seen.edges if callee != root}
    )
    if not seen.anything_wrong():
        status = NO_FAULT if symptom in seen.compared else INSUFFICIENT
    elif root is None:
        status = INSUFFICIENT
    elif deeper:
        status = CONTRADICTORY
    elif not component_facts:
        status = CONTRADICTORY if elsewhere else INSUFFICIENT
    elif all(link["established"] for link in links) and not unobserved:
        status = CONFIRMED
    elif links[0]["established"] or links[1]["established"]:
        status = PLAUSIBLE
    else:
        status = INSUFFICIENT

    gaps, observations = [], []
    for link in links:
        if not link["established"] and status != NO_FAULT:
            gaps.append(link["detail"])
    if status == NO_FAULT:
        # Still say what was never looked at.
        gaps += [f"No metrics were compared for {s}." for s in dependencies_of(symptom, edges) if s not in seen.compared]
    for service in deeper:
        gaps.append(f"{root} is itself failing to call {service}, so the cause may lie further down.")
        observations.append(f"Inspect {service}: its metrics against baseline and its logs for the same period.")
    for service in unobserved:
        gaps.append(f"Nothing was recorded about {service}, which {root} depends on.")
        observations.append(f"Record request metrics and logs for {service} and for calls to it.")
    if status in (PLAUSIBLE, INSUFFICIENT, CONTRADICTORY):
        for service in [symptom, *dependencies_of(symptom, edges)]:
            if service not in seen.seen_services:
                gaps.append(f"No metrics were observed for {service}.")
                observations.append(f"Record request and CPU metrics for {service}.")
        if root and not links[2]["established"]:
            observations.append(f"Capture the error returned by failing calls to {root}, and {root}'s CPU and latency, with a baseline.")

    return {
        "contract_version": CHAIN_VERSION,
        "status": status,
        "symptom_component": symptom,
        "root_cause_component": root,
        "mechanism_class": mechanism,
        "links": links,
        "points_further_to": deeper,
        "unobserved_dependencies": unobserved,
        "missing_evidence": list(dict.fromkeys(gaps)),
        "recommended_observations": list(dict.fromkeys(observations)),
    }


_ASSESSMENT_CEILING = {"cannot_determine": INSUFFICIENT, "conflicting_evidence": CONTRADICTORY}


def decide_outcome(hypothesis: dict | None, chain: dict, root_is_cited: bool, mechanism_is_cited: bool = True) -> dict:
    """The more conservative of what the model said and what the chain allows.
    `root_is_cited` and `mechanism_is_cited` are whether the model's own
    references for those claims include an observation of the failure."""
    hypothesis = hypothesis or {}
    assessment = hypothesis.get("assessment")
    status = chain["status"]
    if status != NO_FAULT:
        if assessment in _ASSESSMENT_CEILING:
            status = _ASSESSMENT_CEILING[assessment]
        elif assessment == "no_fault_visible":
            status = CONTRADICTORY
        elif status == CONFIRMED and (assessment != "cause_identified" or not (root_is_cited and mechanism_is_cited)):
            status = PLAUSIBLE
    missing = list(chain["missing_evidence"])
    if chain["status"] == CONFIRMED and status == PLAUSIBLE and not root_is_cited:
        missing.append("The diagnosis did not cite an observation for its root cause.")
    if chain["status"] == CONFIRMED and status == PLAUSIBLE and not mechanism_is_cited:
        missing.append("The diagnosis did not cite an observation for how it says the service failed.")
    asserting = status in ASSERTING
    mechanism = (hypothesis.get("failure_mechanism") or {}).get("value")
    return {
        "contract_version": OUTCOME_VERSION,
        "status": status,
        "label": STATUS_LABELS[status],
        "model_assessment": assessment,
        "root_cause_component": chain["root_cause_component"] if asserting else None,
        "failure_mechanism": mechanism if asserting else None,
        "unconfirmed_hypothesis": None if status == CONFIRMED else {
            "root_cause_component": (hypothesis.get("root_cause_component") or {}).get("value"),
            "failure_mechanism": mechanism,
        },
        "links": chain["links"],
        "missing_evidence": missing,
        "recommended_observations": list(dict.fromkeys(
            [*chain["recommended_observations"], *(hypothesis.get("recommended_observations") or [])[:3]]
        )) if status not in (CONFIRMED, NO_FAULT) else [],
        "remediation_allowed": status == CONFIRMED,
    }


def narrative(outcome: dict) -> str:
    status, root = outcome["status"], outcome["root_cause_component"]
    if status == CONFIRMED:
        return f"Confirmed cause: {root}. {outcome['failure_mechanism'] or ''}".strip()
    if status == PLAUSIBLE:
        return f"Plausible hypothesis, not confirmed: {root}. {outcome['failure_mechanism'] or ''}".strip()
    if status == NO_FAULT:
        return "No fault established: nothing observed departed from its baseline for long enough to count."
    held = (outcome.get("unconfirmed_hypothesis") or {}).get("root_cause_component")
    tail = f" Unconfirmed idea: {held}." if held else ""
    return f"{STATUS_LABELS[status]}: a root cause cannot be confirmed.{tail}"
