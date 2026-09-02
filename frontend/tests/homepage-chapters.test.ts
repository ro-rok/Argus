import { describe, expect, it } from "vitest";
import { HOMEPAGE_CHAPTERS, CHAPTER_COUNT, FIELD_STATES, chapterIndexById } from "@/lib/homepage/chapters";
import { fractionalChapter } from "@/components/homepage/narrative-stage";
import { layerWindow } from "@/components/homepage/investigation-field";

/**
 * Phase 4: the chapter model and the scroll mapping that reads it. These are
 * the two pieces the rail, the anchors and the persistent field all depend
 * on agreeing about, so they are tested directly rather than only through
 * the rendered page.
 */
describe("Homepage chapter model", () => {
  it("declares eight chapters with unique ids and unique field states", () => {
    expect(HOMEPAGE_CHAPTERS).toHaveLength(CHAPTER_COUNT);
    expect(CHAPTER_COUNT).toBe(8);

    const ids = HOMEPAGE_CHAPTERS.map((chapter) => chapter.id);
    expect(new Set(ids).size).toBe(ids.length);

    const states = HOMEPAGE_CHAPTERS.map((chapter) => chapter.fieldState);
    expect(new Set(states).size).toBe(states.length);
    expect(states).toEqual([...FIELD_STATES]);
  });

  it("numbers chapters 01..08 in document order", () => {
    expect(HOMEPAGE_CHAPTERS.map((chapter) => chapter.number)).toEqual([
      "01",
      "02",
      "03",
      "04",
      "05",
      "06",
      "07",
      "08",
    ]);
  });

  it("gives every chapter a statement, a question, a purpose and a named artifact source", () => {
    for (const chapter of HOMEPAGE_CHAPTERS) {
      expect(chapter.statement.length, `${chapter.id} statement`).toBeGreaterThan(0);
      expect(chapter.question.length, `${chapter.id} question`).toBeGreaterThan(0);
      expect(chapter.purpose.length, `${chapter.id} purpose`).toBeGreaterThan(0);
      // Provenance must point at something nameable, never a vague claim.
      expect(chapter.source, `${chapter.id} source`).toMatch(/REAL-INC-\d{3}|showcase\//);
    }
  });

  it("keeps the Phase 3 lesson as the proof chapter's verbatim heading", () => {
    const proof = HOMEPAGE_CHAPTERS[chapterIndexById("proof")];
    expect(proof.statement).toBe("A valid citation is not proof");
  });

  it("resolves unknown chapter ids to -1 rather than silently returning the first chapter", () => {
    expect(chapterIndexById("disturbance")).toBe(0);
    expect(chapterIndexById("record")).toBe(7);
    expect(chapterIndexById("not-a-chapter")).toBe(-1);
  });
});

describe("fractionalChapter", () => {
  const anchors = [0, 1000, 2000, 3000, 4000, 5000, 6000, 7000];

  it("clamps below the first anchor and at the last, never returning an out-of-range index", () => {
    expect(fractionalChapter(-500, anchors)).toBe(0);
    expect(fractionalChapter(0, anchors)).toBe(0);
    expect(fractionalChapter(99_999, anchors)).toBe(anchors.length - 1);
  });

  it("interpolates continuously between anchors", () => {
    expect(fractionalChapter(500, anchors)).toBeCloseTo(0.5);
    expect(fractionalChapter(2000, anchors)).toBe(2);
    expect(fractionalChapter(2250, anchors)).toBeCloseTo(2.25);
  });

  it("is monotonically non-decreasing across the whole scroll range", () => {
    let previous = -1;
    for (let scroll = -200; scroll <= 7600; scroll += 137) {
      const value = fractionalChapter(scroll, anchors);
      expect(value, `scroll=${scroll}`).toBeGreaterThanOrEqual(previous);
      previous = value;
    }
  });

  it("never divides by a zero span when two chapters measure identically", () => {
    const degenerate = [0, 1000, 1000, 2000];
    expect(Number.isFinite(fractionalChapter(1000, degenerate))).toBe(true);
    expect(Number.isFinite(fractionalChapter(1500, degenerate))).toBe(true);
  });

  it("returns 0 for an unmeasured page rather than throwing", () => {
    expect(fractionalChapter(1234, [])).toBe(0);
  });
});

describe("Investigation field layer windows", () => {
  it("gives every chapter exactly one layer, in ascending order, with overlapping handoffs", () => {
    for (let layer = 1; layer <= CHAPTER_COUNT; layer += 1) {
      const [start, end] = layerWindow(layer);
      expect(end, `layer ${layer}`).toBeGreaterThan(start);
      // Complete before the chapter's own centre, so the layer is fully
      // present while its chapter is being read.
      expect(end).toBeLessThan(layer - 0.5);
      if (layer > 1) {
        const [previousStart] = layerWindow(layer - 1);
        expect(start).toBeGreaterThan(previousStart);
      }
    }
  });
});
