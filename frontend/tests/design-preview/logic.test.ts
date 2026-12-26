import { describe, expect, it } from "vitest";
import { configFromParams } from "@/components/design-preview/sandbox";
import { defaultRun } from "@/components/design-preview/shell";
import { aggregate, cellKind, columns, parseRunId, rowsOf, type ScoreRow, type Scores } from "@/lib/design-preview/evaluation";
import { serviceHealth } from "@/lib/design-preview/health";
import { findingOf, type DiagnosisOutcome } from "@/lib/design-preview/outcome";
import { retrospective } from "@/lib/experiments/retrospective";
import type { Diagnosis, DiagnosisSummary, Metrics, Series } from "@/lib/experiments/types";

const outcome = (patch: Partial<DiagnosisOutcome>): DiagnosisOutcome => ({
  status: "confirmed_cause", label: "Confirmed cause", model_assessment: "cause_identified",
  root_cause_component: "payment-service", failure_mechanism: "unreachable", unconfirmed_hypothesis: null,
  links: [], missing_evidence: [], recommended_observations: [], remediation_allowed: true, ...patch,
});
const diagnosis = (verdict: string, value: string | null) =>
  ({ audit: { claims: value === null ? [] : [{ field: "root_cause_component", value, verdict }] } }) as unknown as Diagnosis;

describe("findingOf", () => {
  it("reports an abstention without a component, keeping the idea apart", () => {
    const finding = findingOf(
      { mode: "gated", outcome: outcome({ status: "insufficient_evidence", label: "Insufficient evidence", root_cause_component: null, unconfirmed_hypothesis: { root_cause_component: "payment-service", failure_mechanism: null } }) },
      diagnosis("supported", "payment-service"),
    );
    expect(finding.component).toBeNull();
    expect(finding.tone).toBe("insufficient");
    expect(finding.note).toContain("Unconfirmed idea: payment-service");
  });

  it("does not call an earlier run's unsupported claim supported", () => {
    const finding = findingOf({ mode: "baseline", outcome: null }, diagnosis("unsupported", "payment-service"));
    expect(finding.tone).toBe("insufficient");
    expect(finding.label).toContain("does not settle");
  });
});

const http = (service: string, errors: number[], duration = 10): Series => ({
  service, kind: "http", requests: errors.map(() => 10), errors, duration_ms: errors.map(() => duration * 10),
}) as unknown as Series;
const times = (count: number) => Array.from({ length: count }, (_, i) => `2026-01-01T12:00:${String(i).padStart(2, "0")}`);

describe("serviceHealth", () => {
  it("separates failing, normal and unrecorded services", () => {
    const metrics = {
      step_seconds: 5, timestamps: times(20),
      series: [
        http("checkout-service", [...Array(15).fill(0), ...Array(5).fill(10)]),
        http("gateway", Array(20).fill(0)),
        { service: "payment-service", kind: "utilization", value: Array(20).fill(null) },
      ],
    } as unknown as Metrics;
    const states = Object.fromEntries(serviceHealth(metrics, 19).map((h) => [h.service, h.state]));
    expect(states).toEqual({ "checkout-service": "failing", gateway: "ok", "payment-service": "no_data" });
  });
});

describe("retrospective", () => {
  const metrics = {
    step_seconds: 5, timestamps: times(12),
    series: [http("checkout-service", [0, 0, 0, 0, 10, 10, 10, 10, 0, 0, 0, 0])],
  } as unknown as Metrics;
  const events = (at: string[]) => [
    { type: "fault_injected", at: times(12)[4] },
    ...at.map((time) => ({ type: "fault_removed", at: time })),
  ];

  it("splits the record at the fault times and measures recovery", () => {
    const result = retrospective(metrics, events([times(12)[8]]))!;
    const errors = result.rows.find((r) => r.measure === "error_rate")!;
    expect(errors.values).toEqual({ baseline: 0, fault: 100, recovery: 0 });
    expect(result.recoverySeconds).toBe(0);
  });

  it("says recovery is unavailable when the record ends first", () => {
    const result = retrospective(metrics, events([]))!;
    expect(result.recoverySeconds).toBeNull();
    expect(result.rows[0].values.recovery).toBeNull();
    expect(retrospective(metrics, [])).toBeNull();
  });
});

const row = (id: string, name: string, patch: Partial<ScoreRow> = {}) =>
  ({
    case: name, diagnosis_id: id, expected_outcome: "cause", expected_component: "payment-service",
    asserted_component: "payment-service", status: "confirmed_cause", root_cause_correct: true,
    healthy_false_positive: null, claims_asserted: 4, claims_unsupported: 1, input_tokens: 100, output_tokens: 20,
    ...patch,
  }) as ScoreRow;

describe("evaluation", () => {
  it("reads configuration, model and repeat from a run id", () => {
    expect(parseRunId("b-gpt-6.1-terra-2")).toEqual({ config: "B", model: "gpt-6.1-terra", repeat: 2 });
    expect(parseRunId("eval-4")).toBeNull();
  });

  it("judges each cell by what the case calls for", () => {
    expect(cellKind(row("b-m-1", "c"), false)).toBe("right");
    expect(cellKind(row("b-m-1", "c", { asserted_component: null }), false)).toBe("abstained");
    expect(cellKind(row("b-m-1", "c", { expected_outcome: "no_fault" }), false)).toBe("wrong");
    expect(cellKind(row("b-m-1", "c", { expected_outcome: "no_fault", asserted_component: null }), false)).toBe("right");
    // Confirming a cause that the evidence cannot confirm is wrong even when the service is right.
    expect(cellKind(row("b-m-1", "c", { expected_outcome: "abstain" }), false)).toBe("wrong");
    expect(cellKind(row("b-m-1", "c", { expected_outcome: "abstain", status: "plausible_hypothesis" }), false)).toBe("right");
    expect(cellKind(undefined, true)).toBe("failed");
    expect(cellKind(undefined, false)).toBe("not_run");
  });

  it("counts with denominators and keeps repeats out of the columns", () => {
    const scores = {
      protocol: "x", cases: [], failures: [],
      runs: [row("a-m-1", "c1", { root_cause_correct: false }), row("b-m-1", "c1"), row("b-m-1", "c2", { root_cause_correct: null }), row("b-m-2", "c1")],
    } as Scores;
    const [a, b] = columns(scores);
    expect([a.config, b.config]).toEqual(["A", "B"]);
    const totals = aggregate(rowsOf(scores, b));
    expect(totals.runs).toBe(2);
    expect(totals.rootCause).toEqual({ count: 1, of: 1 });
    expect(totals.unsupportedClaims).toEqual({ count: 2, of: 8 });
  });
});

describe("preview selection", () => {
  it("honours only values the simulator supports", () => {
    const config = configFromParams(new URLSearchParams("scenario=healthy&service=payment-service&severity=extreme&duration=7&seed=-3"));
    expect(config).toEqual({ scenario: "healthy", service: "checkout-service", severity: "high", durationSeconds: 120, seed: 11 });
  });

  it("opens the newest run that could abstain", () => {
    const summaries = (...ids: string[]) => ids.map((id) => ({ id })) as DiagnosisSummary[];
    expect(defaultRun(summaries("b-gpt-6-luna-1", "eval-4"))).toBe("b-gpt-6-luna-1");
    expect(defaultRun(summaries("eval-4"))).toBe("eval-4");
    expect(defaultRun([])).toBe("");
  });
});
