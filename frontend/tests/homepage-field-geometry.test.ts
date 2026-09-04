import { describe, expect, it } from "vitest";
import {
  AXIS_TICKS,
  AXIS_Y,
  BOUNDARY_X,
  CITED_OBSERVATION,
  CLAIM_NODE,
  CLAIM_SLOT,
  COLUMN_RULES,
  DEPTH_GRADUATIONS,
  DEPTH_RULES,
  FIELD_HEIGHT,
  FIELD_WIDTH,
  FRAME,
  FRAME_CORNERS,
  OBSERVATIONS,
  RECOVERY_MARK,
  SIGNAL_SEGMENTS,
  SUPPORTING_OBSERVATIONS,
  TIME_GRADUATIONS,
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

  /**
   * Phase 8.1: the instrument frame.
   *
   * The frame is the field's single biggest compositional change, so its
   * geometry gets the same determinism and containment guarantees as the
   * marks it now bounds -- and everything that already lived in the field
   * has to still fit inside it.
   */
  describe("the instrument frame", () => {
    it("sits strictly inside the viewBox, with room for a stroke on every edge", () => {
      expect(FRAME.x).toBeGreaterThan(0);
      expect(FRAME.y).toBeGreaterThan(0);
      expect(FRAME.x + FRAME.width).toBeLessThan(FIELD_WIDTH);
      expect(FRAME.y + FRAME.height).toBeLessThan(FIELD_HEIGHT);
    });

    it("has exactly four corners, one per quadrant, each pointing inward", () => {
      expect(FRAME_CORNERS).toHaveLength(4);
      for (const [cx, cy, sx, sy] of FRAME_CORNERS) {
        expect([FRAME.x, FRAME.x + FRAME.width]).toContain(cx);
        expect([FRAME.y, FRAME.y + FRAME.height]).toContain(cy);
        expect(Math.abs(sx)).toBe(1);
        expect(Math.abs(sy)).toBe(1);
      }
    });

    it("keeps every existing mark, rule and boundary inside the new frame", () => {
      for (const mark of OBSERVATIONS) {
        expect(mark.x).toBeGreaterThan(FRAME.x);
        expect(mark.x).toBeLessThan(FRAME.x + FRAME.width);
      }
      for (const rules of [COLUMN_RULES, DEPTH_RULES]) {
        expect(Math.min(...rules)).toBeGreaterThan(FRAME.x);
        expect(Math.max(...rules)).toBeLessThan(FRAME.x + FRAME.width);
      }
      expect(BOUNDARY_X).toBeGreaterThan(FRAME.x);
      expect(BOUNDARY_X).toBeLessThan(FRAME.x + FRAME.width);
      expect(RECOVERY_MARK.x).toBeLessThan(FRAME.x + FRAME.width);
    });

    it("graduates the two meaningful edges in ascending, contained order", () => {
      for (const graduations of [TIME_GRADUATIONS, DEPTH_GRADUATIONS]) {
        for (let index = 1; index < graduations.length; index += 1) {
          expect(graduations[index]).toBeGreaterThan(graduations[index - 1]);
        }
      }
      expect(Math.min(...TIME_GRADUATIONS)).toBeGreaterThan(FRAME.x);
      expect(Math.max(...TIME_GRADUATIONS)).toBeLessThan(FRAME.x + FRAME.width);
      expect(Math.min(...DEPTH_GRADUATIONS)).toBeGreaterThan(FRAME.y);
      expect(Math.max(...DEPTH_GRADUATIONS)).toBeLessThan(FRAME.y + FRAME.height);
    });
  });

  /**
   * The empty claim slot exists so the real claim can dissolve into exactly
   * where it promised to be. If the two footprints ever drifted apart, the
   * hero stage would show a claim shaped hole that chapter 04's real claim
   * then resolves somewhere else -- a second box, not a kept promise.
   */
  it("holds the claim slot at exactly the real claim node's footprint", () => {
    expect(CLAIM_SLOT.x).toBe(CLAIM_NODE.x);
    expect(CLAIM_SLOT.y).toBe(CLAIM_NODE.y);
    expect(CLAIM_SLOT.width).toBe(CLAIM_NODE.width);
    expect(CLAIM_SLOT.height).toBe(CLAIM_NODE.height);
  });
});
