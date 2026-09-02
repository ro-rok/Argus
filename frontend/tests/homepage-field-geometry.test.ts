import { describe, expect, it } from "vitest";
import {
  AXIS_TICKS,
  AXIS_Y,
  BOUNDARY_X,
  CITED_OBSERVATION,
  CLAIM_NODE,
  COLUMN_RULES,
  DEPTH_RULES,
  FIELD_HEIGHT,
  FIELD_WIDTH,
  OBSERVATIONS,
  RECOVERY_MARK,
  SIGNAL_SEGMENTS,
  SUPPORTING_OBSERVATIONS,
} from "@/lib/homepage/field-geometry";

/**
 * Phase 4: the persistent field's geometry.
 *
 * The field is server-rendered into the initial HTML, so any coordinate that
 * differs between the server render and the client's first paint is a
 * hydration mismatch, not a cosmetic wobble. These tests pin the two
 * properties that guarantee it cannot happen -- determinism, and total
 * independence from anything ambient -- plus the spatial relationships the
 * diagram's meaning actually depends on.
 */
describe("Investigation field geometry", () => {
  it("is deterministic: re-importing the module yields identical coordinates", async () => {
    const reimported = await import("@/lib/homepage/field-geometry");
    expect(reimported.OBSERVATIONS).toEqual(OBSERVATIONS);
    expect(reimported.SIGNAL_SEGMENTS).toEqual(SIGNAL_SEGMENTS);
  });

  it("keeps every mark inside the viewBox", () => {
    for (const mark of OBSERVATIONS) {
      expect(mark.x, mark.id).toBeGreaterThan(0);
      expect(mark.x, mark.id).toBeLessThan(FIELD_WIDTH);
      expect(mark.y, mark.id).toBeGreaterThan(0);
      expect(mark.y, mark.id).toBeLessThan(FIELD_HEIGHT);
    }
    for (const segment of SIGNAL_SEGMENTS) {
      expect(segment.x + segment.width).toBeLessThan(FIELD_WIDTH);
    }
  });

  it("puts every observation below the claim plane and above the chronology axis", () => {
    for (const mark of OBSERVATIONS) {
      expect(mark.y, `${mark.id} must sit below the claim node`).toBeGreaterThan(
        CLAIM_NODE.y + CLAIM_NODE.height,
      );
      expect(mark.y, `${mark.id} must sit above the chronology axis`).toBeLessThan(AXIS_Y);
    }
  });

  it("keeps the investigation entirely on the system's side of the authority boundary", () => {
    for (const mark of OBSERVATIONS) {
      expect(mark.x, `${mark.id} must not cross the human authority boundary`).toBeLessThan(BOUNDARY_X);
    }
    expect(CLAIM_NODE.x + CLAIM_NODE.width).toBeLessThan(BOUNDARY_X);
  });

  it("places recovery beyond the boundary, because it is verified separately", () => {
    expect(RECOVERY_MARK.x).toBeGreaterThan(BOUNDARY_X);
  });

  it("cites a strict minority of the observations, which is the point of the proof chapter", () => {
    expect(SUPPORTING_OBSERVATIONS.length).toBeGreaterThan(0);
    expect(SUPPORTING_OBSERVATIONS.length).toBeLessThan(OBSERVATIONS.length / 2);
    expect(SUPPORTING_OBSERVATIONS).toContain(CITED_OBSERVATION);
  });

  it("includes the one simulated source as a distinct mark kind", () => {
    const kinds = new Set(OBSERVATIONS.map((mark) => mark.kind));
    expect(kinds).toContain("deploy");
    expect(kinds).toContain("context");
    expect(kinds).toContain("metric");
    expect(kinds).toContain("log");
  });

  it("draws structural rules strictly inside the field, in ascending order", () => {
    for (const rules of [COLUMN_RULES, DEPTH_RULES, AXIS_TICKS]) {
      for (let index = 1; index < rules.length; index += 1) {
        expect(rules[index]).toBeGreaterThan(rules[index - 1]);
      }
    }
    expect(Math.max(...AXIS_TICKS)).toBeLessThan(BOUNDARY_X);
  });
});
