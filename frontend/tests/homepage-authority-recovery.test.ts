import { describe, expect, it } from "vitest";
import type { ReplayTranscript } from "@/lib/investigation/replay-types";
import {
  authorityStatusLabel,
  buildAuthorityAndRecovery,
} from "@/lib/homepage/authority-and-recovery";
import { buildCausalClaim, CAUSAL_FIELD_ORDER } from "@/lib/homepage/causal-claim";
import { fixtures } from "./homepage-fixtures";

/**
 * Phase 4: the two builders behind the Authority and Recovery chapters, and
 * the structured-claim builder behind the Hypothesis chapter. Every
 * assertion runs against the real bundled artifacts, never a synthetic
 * stand-in, so a drift in the accepted corpus fails here rather than turning
 * into a quietly wrong homepage claim.
 */

const inc001 = fixtures.realInc001Replay as unknown as ReplayTranscript;
const inc003 = fixtures.realInc003Replay as unknown as ReplayTranscript;

describe("buildAuthorityAndRecovery", () => {
  it("reads both real terminal states of the approval boundary from the accepted corpus", () => {
    const result = buildAuthorityAndRecovery([inc001, inc003]);
    expect(result.available).toBe(true);
    if (!result.available) return;

    const statuses = result.value.outcomes.map((outcome) => outcome.status);
    expect(statuses).toContain("approved");
    expect(statuses).toContain("escalated");
  });

  it("keeps recovery as a separate later record, not folded into the decision", () => {
    const result = buildAuthorityAndRecovery([inc001, inc003]);
    expect(result.available).toBe(true);
    if (!result.available) return;

    for (const recovery of result.value.recoveries) {
      expect(recovery.eventsAfterBoundary, recovery.incidentId).not.toBeNull();
      expect(recovery.eventsAfterBoundary!, recovery.incidentId).toBeGreaterThan(0);
      expect(recovery.status).toBe("recovered");
    }
  });

  it("shows recovery is recorded by an actor other than the investigating agent", () => {
    const result = buildAuthorityAndRecovery([inc001, inc003]);
    expect(result.available).toBe(true);
    if (!result.available) return;

    expect(result.value.recoveryActors.length).toBeGreaterThan(0);
    expect(result.value.recoveryActors).not.toContain("argus_agent");
  });

  it("fails closed when a transcript has no approval boundary", () => {
    const stripped: ReplayTranscript = {
      ...inc003,
      timeline_events: inc003.timeline_events.filter((event) => event.phase !== "approval_or_escalation"),
    };
    const result = buildAuthorityAndRecovery([stripped]);
    expect(result.available).toBe(false);
    if (result.available) return;
    expect(result.reason).toMatch(/approval_or_escalation/);
  });

  it("fails closed when a transcript has no recovery record, rather than implying recovery", () => {
    const stripped: ReplayTranscript = {
      ...inc003,
      timeline_events: inc003.timeline_events.filter((event) => event.phase !== "recovery"),
    };
    const result = buildAuthorityAndRecovery([stripped]);
    expect(result.available).toBe(false);
    if (result.available) return;
    expect(result.reason).toMatch(/recovery/);
  });

  it("fails closed on an empty corpus rather than rendering an empty boundary", () => {
    const result = buildAuthorityAndRecovery([]);
    expect(result.available).toBe(false);
  });

  it("falls back to the artifact's own wording for a status it has no label for", () => {
    expect(authorityStatusLabel("approved")).toBe("Approved by a human");
    expect(authorityStatusLabel("escalated")).toBe("Escalated to a human");
    expect(authorityStatusLabel("some_future_status")).toBe("some_future_status");
  });
});

describe("buildCausalClaim", () => {
  it("reads all five real V3 causal dimensions in narrative order, each citing evidence", () => {
    const result = buildCausalClaim(inc003);
    expect(result.available).toBe(true);
    if (!result.available) return;

    expect(result.value.fields.map((field) => field.name)).toEqual([...CAUSAL_FIELD_ORDER]);
    for (const field of result.value.fields) {
      expect(field.value.length, field.name).toBeGreaterThan(0);
      expect(field.evidenceIds.length, field.name).toBeGreaterThan(0);
      for (const evidenceId of field.evidenceIds) {
        expect(evidenceId).toMatch(/^incident:REAL-INC-003:/);
      }
    }
  });

  it("carries the verbatim structural grounding status without reinterpreting it", () => {
    const result = buildCausalClaim(inc003);
    expect(result.available).toBe(true);
    if (!result.available) return;
    expect(result.value.groundingStatusRaw).toMatch(/^valid \(/);
  });

  it("fails closed when the hypothesis event carries no causal fields", () => {
    const stripped: ReplayTranscript = {
      ...inc003,
      timeline_events: inc003.timeline_events.map((event) =>
        event.event_id === "evt-23" ? { ...event, causal_fields: null } : event,
      ),
    };
    const result = buildCausalClaim(stripped);
    expect(result.available).toBe(false);
  });

  it("fails closed on a partial hypothesis rather than presenting it as complete", () => {
    const partial: ReplayTranscript = {
      ...inc003,
      timeline_events: inc003.timeline_events.map((event) => {
        if (event.event_id !== "evt-23" || !event.causal_fields) return event;
        const fields = { ...event.causal_fields };
        delete fields.failure_mechanism;
        return { ...event, causal_fields: fields };
      }),
    };
    const result = buildCausalClaim(partial);
    expect(result.available).toBe(false);
    if (result.available) return;
    expect(result.reason).toMatch(/failure_mechanism/);
  });
});
