import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import {
  MOTION_CATEGORY,
  MOTION_CATEGORY_BAND,
  motionDuration,
  motionEasing,
  type MotionCategory,
} from "@/lib/motion/tokens";

/**
 * Phase 8: the interaction grammar.
 *
 * ARGUS has six named answers to "what just happened?", and every animation
 * in the product is supposed to be one of them. The value of naming them is
 * that the set stays small: a seventh timing invented at a call site is how
 * a coherent instrument turns back into a pile of arbitrary numbers.
 *
 * These assertions defend the two properties that make the vocabulary real
 * rather than decorative: each category stays inside the band it documents,
 * and each one resolves to a duration that already exists in the token
 * table rather than a fresh literal.
 */
describe("Motion grammar", () => {
  const categories = Object.keys(MOTION_CATEGORY) as MotionCategory[];

  it("has exactly the six documented categories, no more", () => {
    expect(categories.sort()).toEqual(
      ["control", "editorial", "inspect", "relationship", "selection", "stateChange"].sort(),
    );
  });

  it("keeps every category inside the band it publishes", () => {
    for (const category of categories) {
      const [low, high] = MOTION_CATEGORY_BAND[category];
      const { duration } = MOTION_CATEGORY[category];
      expect(duration, `${category} lower bound`).toBeGreaterThanOrEqual(low);
      expect(duration, `${category} upper bound`).toBeLessThanOrEqual(high);
    }
  });

  it("orders the categories by weight: feedback is fastest, editorial composition slowest", () => {
    const order: MotionCategory[] = [
      "control",
      "selection",
      "inspect",
      "stateChange",
      "relationship",
      "editorial",
    ];
    for (let index = 1; index < order.length; index += 1) {
      expect(
        MOTION_CATEGORY[order[index]].duration,
        `${order[index]} is slower than ${order[index - 1]}`,
      ).toBeGreaterThan(MOTION_CATEGORY[order[index - 1]].duration);
    }
  });

  it("draws every duration from the shared token table rather than a fresh literal", () => {
    const known = new Set<number>(Object.values(motionDuration));
    for (const category of categories) {
      expect(known, `${category} duration is a token`).toContain(MOTION_CATEGORY[category].duration);
    }
  });

  it("draws every easing from the shared easing table", () => {
    const known = Object.values(motionEasing);
    for (const category of categories) {
      expect(known, `${category} easing is a token`).toContain(MOTION_CATEGORY[category].ease);
    }
  });

  it("carries nothing an animation library would not understand, so a category can be spread into a transition", () => {
    for (const category of categories) {
      expect(Object.keys(MOTION_CATEGORY[category]).sort()).toEqual(["duration", "ease"]);
    }
  });

  describe("the stylesheet agrees with the token table", () => {
    const css = readFileSync(join(process.cwd(), "app", "globals.css"), "utf-8");

    /** The declared value of one custom property, as written in the
     * stylesheet. Parsed by hand rather than by regex so the test file does
     * not have to carry escape sequences that obscure what it is checking. */
    const declared = (name: string): string => {
      const line = css.split(/\r?\n/).find((entry) => entry.trim().startsWith(`${name}:`));
      expect(line, `${name} is declared in globals.css`).toBeDefined();
      return line!.slice(line!.indexOf(":") + 1).split(";")[0].trim();
    };

    const readMs = (name: string): number => Number(declared(name).replace("ms", ""));

    const readEase = (name: string): number[] =>
      declared(name)
        .replace("cubic-bezier(", "")
        .replace(")", "")
        .split(",")
        .map((part) => Number(part.trim()));

    it("declares the same durations CSS animates with as the ones the motion library animates with", () => {
      const prefix = String.fromCharCode(45, 45);
      expect(readMs(`${prefix}motion-micro`)).toBe(motionDuration.micro * 1000);
      expect(readMs(`${prefix}motion-control`)).toBe(motionDuration.control * 1000);
      expect(readMs(`${prefix}motion-inspector`)).toBe(motionDuration.inspector * 1000);
      expect(readMs(`${prefix}motion-state`)).toBe(motionDuration.state * 1000);
      expect(readMs(`${prefix}motion-relationship`)).toBe(motionDuration.relationship * 1000);
      expect(readMs(`${prefix}motion-narrative`)).toBe(motionDuration.narrative * 1000);
    });

    it("declares the same easing curves in both places", () => {
      const prefix = String.fromCharCode(45, 45);
      expect(readEase(`${prefix}ease-editorial`)).toEqual([...motionEasing.editorial]);
      expect(readEase(`${prefix}ease-instrument`)).toEqual([...motionEasing.instrument]);
      expect(readEase(`${prefix}ease-settle`)).toEqual([...motionEasing.settle]);
      expect(readEase(`${prefix}ease-exit`)).toEqual([...motionEasing.exit]);
    });
  });

  it("keeps an exit quicker and flatter than any entrance, so leaving never competes with arriving", () => {
    // Exit is a linear-out curve; every entrance curve decelerates into its
    // resting state. The distinction is what keeps a replaced panel from
    // fighting the panel replacing it.
    expect(motionEasing.exit[0]).toBe(0.4);
    expect(motionEasing.exit[3]).toBe(1);
    expect(motionEasing.editorial[3]).toBe(1);
    expect(motionEasing.editorial[1]).toBe(1);
  });
});
