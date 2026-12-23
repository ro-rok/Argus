/**
 * Plain-language headlines for the five recorded incidents, written from each
 * replay's own narrative summary, events and evidence. `uncertain` lines name
 * the event, claim or evidence record they rest on, and
 * `tests/recorded-run.test.ts` fails if one of those stops resolving.
 */

export type AccountRef = { event: number } | { claim: string } | { evidence: string };

export interface IncidentAccount {
  headline: [string, string];
  line: string;
  uncertain: { text: string; ref: AccountRef }[];
  decision: string;
}

export const RECORDED_INCIDENT_IDS = [
  "REAL-INC-001",
  "REAL-INC-002",
  "REAL-INC-003",
  "REAL-INC-004",
  "REAL-INC-005",
] as const;

export type RecordedIncidentId = (typeof RECORDED_INCIDENT_IDS)[number];

export const ACCOUNTS: Record<RecordedIncidentId, IncidentAccount> = {
  "REAL-INC-001": {
    headline: ["The right repair.", "The wrong service on the form."],
    line: "The structured answer blamed checkout-service. The proposed repair went to payment-service, where the fault was.",
    uncertain: [
      { text: "ARGUS named checkout-service as the affected component. The evaluator scored that incorrect.", ref: { claim: "affected_component" } },
      { text: "The word “timeout” came from a runbook. The evaluator scored the mechanism incorrect.", ref: { claim: "failure_mechanism" } },
    ],
    decision: "An operator approved a simulated restart of payment-service. Nothing real was restarted.",
  },
  "REAL-INC-002": {
    headline: ["It found the service.", "It missed the failure."],
    line: "Splitting symptom from root cause fixed the naming. One badly formed log search still hid how the service failed.",
    uncertain: [
      { text: "The mechanism, “unreachable or erroring”, was scored incorrect.", ref: { claim: "failure_mechanism" } },
      { text: "The only log search joined three ideas with OR. The provider matches literal text, so it could not match.", ref: { evidence: "search_logs:obs-0" } },
    ],
    decision: "An operator approved a simulated action. The action itself was not recorded.",
  },
  "REAL-INC-003": {
    headline: ["Every answer correct.", "No action taken."],
    line: "All five fields were scored correct, the only full pass in the set. ARGUS still escalated and asked for no approval.",
    uncertain: [
      { text: "All nine log searches returned nothing. The words tried did not match the words in the logs.", ref: { event: 21 } },
      { text: "The mechanism cites one of those empty searches.", ref: { claim: "failure_mechanism" } },
    ],
    decision: "ARGUS escalated. It asked for no approval and took no action. The run does not record why.",
  },
  "REAL-INC-004": {
    headline: ["The right cause.", "Described too loosely."],
    line: "Four of five fields were correct. “Degradation” was vaguer than the latency evidence ARGUS already held.",
    uncertain: [
      { text: "The mechanism, “payment-service degradation”, was scored incorrect for being imprecise.", ref: { claim: "failure_mechanism" } },
      { text: "Both log searches returned nothing.", ref: { event: 12 } },
    ],
    decision: "An operator approved a simulated restart of payment-service. Nothing real was restarted.",
  },
  "REAL-INC-005": {
    headline: ["The right service.", "The wrong reason."],
    line: "ARGUS found the failing service, then explained the failure with a phrase from an unrelated runbook.",
    uncertain: [
      { text: "The mechanism, “Cache Layer Failure / Thundering Herd”, was scored incorrect. It is the title of a retrieved runbook.", ref: { claim: "failure_mechanism" } },
      { text: "The root cause cites a metric query that failed, so the citation proves nothing.", ref: { evidence: "query_metrics:obs-2" } },
    ],
    decision: "ARGUS escalated. It asked for no approval and took no action. The run does not record why.",
  },
};
