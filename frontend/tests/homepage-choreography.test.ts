import { describe, expect, it } from "vitest";
import {
  AUTHORITY,
  CHAPTER,
  CHAPTER_STATEMENT_MAX_STAGGER_MS,
  HERO,
  HERO_FIELD,
  HERO_READABLE_BEATS,
  HERO_READABLE_BY_MS,
  HERO_SETTLED_BY_MS,
  MOBILE_SCALE,
  RECOVERY,
  RECOVERY_SEPARATION_MS,
  TABLET_SCALE,
  beatStyle,
  fieldHandoffProgress,
  type Beat,
} from "@/lib/motion/homepage-choreography";

const end = (beat: Beat) => beat.delay + beat.duration;

/** What `calc(var(--argus-delay) * var(--argus-scale) * 1ms)` in globals.css
 * resolves to for a given viewport scale. */
const scaled = (beat: Beat, scale: number): Beat => ({
  delay: beat.delay * scale,
  duration: beat.duration * scale,
});

/**
 * Phase 8. The homepage's entrance is a timeline, and a timeline can be
 * wrong in ways a screenshot cannot show: a heading that arrives after the
 * button beneath it, a reveal that keeps the product's own thesis off screen
 * for two seconds, a "recovery is separate from action" chapter whose two
 * halves quietly end up arriving together.
 *
 * These assertions are about the ARGUMENT the motion makes, not about taste.
 * Nothing here forbids retuning a duration; all of it forbids retuning one
 * into saying something the accepted corpus does not.
 */
describe("Homepage choreography", () => {
  describe("readability budget", () => {
    it("every hero element carrying words has fully arrived within the readable budget", () => {
      for (const key of HERO_READABLE_BEATS) {
        const beat = HERO[key];
        expect(beat, `HERO.${key} must exist`).toBeDefined();
        expect(end(beat), `HERO.${key} finishes at ${end(beat)}ms`).toBeLessThanOrEqual(HERO_READABLE_BY_MS);
      }
    });

    it("the whole opening, field included, has settled inside the settle budget", () => {
      const lastField = Math.max(
        ...Object.values(HERO_FIELD).map((beat) => HERO.fieldOrigin.delay + end(beat)),
      );
      const lastHero = Math.max(...Object.values(HERO).map(end));
      expect(Math.max(lastField, lastHero)).toBeLessThanOrEqual(HERO_SETTLED_BY_MS);
    });

    it("nothing in the hero waits on a preloader: the first element moves immediately", () => {
      expect(Math.min(...Object.values(HERO).map((beat) => beat.delay))).toBe(0);
    });
  });

  describe("hierarchy is the order", () => {
    it("the hero's content track arrives in reading order", () => {
      const order = [
        HERO.eyebrow,
        HERO.headline1,
        HERO.headline2,
        HERO.headline3,
        HERO.headline4,
        HERO.thesisRule,
        HERO.thesis,
        HERO.ctaPrimary,
        HERO.ctaSecondary,
      ];
      for (let index = 1; index < order.length; index += 1) {
        expect(order[index].delay, `beat ${index} starts after beat ${index - 1}`).toBeGreaterThanOrEqual(
          order[index - 1].delay,
        );
      }
    });

    it("puts the whole structure track in place before the content track finishes", () => {
      // The accepted replay resolves asynchronously, so its records can and
      // do arrive part way through the opening. The frame that holds them
      // therefore has to be early enough that data can never overtake it,
      // which is why the strip's rule and label sit on the structure track
      // rather than at the end of the content track.
      expect(HERO.frameRule.delay).toBeLessThan(HERO.stripRule.delay);
      expect(HERO.stripRule.delay).toBeLessThan(HERO.stripLabel.delay);
      expect(HERO.stripLabel.delay).toBeLessThan(HERO.ctaPrimary.delay);
      expect(HERO.stripRule.delay).toBeLessThan(HERO.thesis.delay);
    });

    it("keeps the strip's own records off the presentation timeline entirely", () => {
      // Their arrival is gated by the accepted artifact resolving, never by
      // a clock. A finding may never be withheld to suit a sequence.
      expect(HERO.stripStages).toBeUndefined();
      expect(HERO.stripInspector).toBeUndefined();
      expect(HERO_READABLE_BEATS).not.toContain("stripStages");
    });

    it("a rule always draws before the content it frames arrives", () => {
      expect(HERO.thesisRule.delay).toBeLessThan(HERO.thesis.delay);
      expect(HERO.stripRule.delay).toBeLessThan(HERO.stripLabel.delay);
      expect(CHAPTER.rule.delay).toBeLessThanOrEqual(CHAPTER.number.delay);
      expect(RECOVERY.verificationRule.delay).toBeLessThan(RECOVERY.verification.delay);
    });

    it("the field is measured before anything is put into it", () => {
      expect(HERO_FIELD.corners.delay).toBeLessThan(HERO_FIELD.disturbance.delay);
      expect(HERO_FIELD.columns.delay).toBeLessThan(HERO_FIELD.disturbance.delay);
      expect(HERO_FIELD.depths.delay).toBeLessThan(HERO_FIELD.disturbance.delay);
      // Phase 8.1: the frame's own calibration -- graduation ticks, the
      // neutral authority ghost, the empty claim slot -- is structure too,
      // and has to be in place before the disturbance registers into it.
      expect(HERO_FIELD.calibration.delay).toBeLessThan(HERO_FIELD.disturbance.delay);
    });

    it("draws the single consequence ring after the disturbance has landed, never before", () => {
      // Phase 8.1's signature gesture: the core registers, THEN its one
      // bounded ring is measured outward from it. A ring that started before
      // the point it belongs to would read as decoration, not a finding.
      expect(HERO_FIELD.rings.delay).toBeGreaterThanOrEqual(HERO_FIELD.disturbance.delay);
    });

    it("a chapter reads header, then statement, then lead, then body, then provenance", () => {
      const order = [CHAPTER.rule, CHAPTER.question, CHAPTER.statement, CHAPTER.lead, CHAPTER.body, CHAPTER.source];
      for (let index = 1; index < order.length; index += 1) {
        expect(order[index].delay).toBeGreaterThan(order[index - 1].delay);
      }
    });

    it("a chapter is materially faster than the hero: only the hero is cinematic", () => {
      // Measured against the hero's WHOLE opening, field included, because
      // that is what a reader actually experiences as the hero's length.
      const chapterSpan = Math.max(...Object.values(CHAPTER).map(end));
      const heroSpan = Math.max(
        ...Object.values(HERO).map(end),
        ...Object.values(HERO_FIELD).map((beat) => HERO.fieldOrigin.delay + end(beat)),
      );
      expect(chapterSpan).toBeLessThan(heroSpan * 0.7);
    });
  });

  describe("semantic honesty", () => {
    it("chapter 07 keeps a real, substantial gap between an action decision and its verification", () => {
      // Chapter 07's entire claim is that these are two records, written by
      // different actors, several events apart. If a later tidy up collapses
      // the gap, the page starts implying action produced recovery.
      expect(RECOVERY_SEPARATION_MS).toBeGreaterThanOrEqual(250);
      expect(RECOVERY.verification.delay).toBeGreaterThan(end(RECOVERY.action) - RECOVERY.action.duration / 2);
    });

    it("chapter 07's distance annotation lands after the verification it describes", () => {
      expect(RECOVERY.distance.delay).toBeGreaterThan(RECOVERY.verification.delay);
    });

    it("chapter 06 draws the authority boundary before any outcome exists beyond it", () => {
      expect(end(AUTHORITY.boundary)).toBeGreaterThan(AUTHORITY.boundary.delay);
      expect(AUTHORITY.outcome.delay).toBeGreaterThanOrEqual(AUTHORITY.boundary.delay);
      expect(AUTHORITY.outcome.delay).toBeGreaterThan(AUTHORITY.boundaryLabel.delay);
    });

    it("approval and escalation share one beat exactly: neither outcome is celebrated over the other", () => {
      // There is deliberately a single `outcome` beat rather than a pair.
      // Approval and escalation are both correct results of a human
      // deciding, and a difference in timing would editorialise that.
      const outcomeKeys = Object.keys(AUTHORITY).filter((key) => key.startsWith("outcome"));
      expect(outcomeKeys).toEqual(["outcome"]);
    });
  });

  describe("the hero to chapter field handoff", () => {
    const viewport = 900;

    it("hands over completely: the two copies of the field always sum to exactly one", () => {
      // The hero draws its copy at 1 minus this, the stage draws its copy at
      // this. If the sum ever left 1 the reader would see either two fields
      // at once or a gap with none, which is precisely the hard scene reset
      // the persistent field exists to avoid.
      for (let scroll = 0; scroll <= viewport * 1.5; scroll += 25) {
        const progress = fieldHandoffProgress(scroll, viewport);
        expect(progress + (1 - progress)).toBe(1);
        expect(progress).toBeGreaterThanOrEqual(0);
        expect(progress).toBeLessThanOrEqual(1);
      }
    });

    it("is monotonic, so scrolling back up reverses it exactly", () => {
      let previous = -1;
      for (let scroll = 0; scroll <= viewport * 1.5; scroll += 25) {
        const progress = fieldHandoffProgress(scroll, viewport);
        expect(progress).toBeGreaterThanOrEqual(previous);
        previous = progress;
      }
    });

    it("starts and finishes inside the first viewport, and holds after it", () => {
      expect(fieldHandoffProgress(0, viewport)).toBe(0);
      expect(fieldHandoffProgress(viewport * 0.42, viewport)).toBe(0);
      expect(fieldHandoffProgress(viewport * 0.82, viewport)).toBe(1);
      expect(fieldHandoffProgress(viewport * 8, viewport)).toBe(1);
    });

    it("degrades safely before the viewport has been measured", () => {
      expect(fieldHandoffProgress(500, 0)).toBe(0);
    });
  });

  describe("emitted custom properties", () => {
    it("beats are emitted unitless so one media query can scale the whole sequence", () => {
      expect(beatStyle({ delay: 190, duration: 620 })).toEqual({
        "--argus-delay": "190",
        "--argus-dur": "620",
      });
    });

    it("an explicit easing is passed through, and omitted when not given", () => {
      expect(beatStyle({ delay: 0, duration: 100 }, "linear")["--argus-ease"]).toBe("linear");
      expect(beatStyle({ delay: 0, duration: 100 })["--argus-ease"]).toBeUndefined();
    });
  });

  describe("narrow viewports", () => {
    it("compress rather than replay the desktop sequence", () => {
      expect(MOBILE_SCALE).toBeLessThan(TABLET_SCALE);
      expect(TABLET_SCALE).toBeLessThan(1);
      expect(MOBILE_SCALE).toBeGreaterThan(0.4);
    });

    it("keep the same order after scaling, so the hierarchy survives compression", () => {
      const order = [HERO.eyebrow, HERO.headline1, HERO.thesis, HERO.ctaPrimary].map((beat) =>
        scaled(beat, MOBILE_SCALE),
      );
      for (let index = 1; index < order.length; index += 1) {
        expect(order[index].delay).toBeGreaterThanOrEqual(order[index - 1].delay);
      }
    });

    it("bring the mobile readable budget comfortably inside the desktop one", () => {
      const worst = Math.max(...HERO_READABLE_BEATS.map((key) => end(scaled(HERO[key], MOBILE_SCALE))));
      expect(worst).toBeLessThan(HERO_READABLE_BY_MS * MOBILE_SCALE + 1);
    });
  });

  describe("statement stagger", () => {
    it("caps total accumulated stagger so a long heading is not slower to read than a short one", () => {
      const longest = "Recovery is verified, not declared.".split(" ").length;
      const perWord = Math.min(
        CHAPTER.statementStagger.delay,
        CHAPTER_STATEMENT_MAX_STAGGER_MS / (longest - 1),
      );
      expect(perWord * (longest - 1)).toBeLessThanOrEqual(CHAPTER_STATEMENT_MAX_STAGGER_MS);
    });
  });
});
