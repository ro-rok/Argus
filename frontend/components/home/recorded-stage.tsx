"use client";

import { useCallback, useEffect, useRef, useState, type CSSProperties, type KeyboardEvent as ReactKeyboardEvent } from "react";
import Link from "next/link";
import { Glyph, PairFigure, StatusMark } from "@/components/home/marks";
import { AnswerSheet, ClaimCard, RecordCard, RunList, StepDetail, UncitedRecords, recordFor, runHref } from "@/components/home/run-parts";
import {
  STAGE_VIEWS,
  createStageMotion,
  scrollToStage,
  stageViewAt,
  type StageMotion,
  type StageView,
} from "@/components/home/scene-motion";
import type { RecordedRun } from "@/lib/recorded/recorded-run";
import { cn } from "@/lib/utils";

const VIEW_COPY: Record<StageView, { label: string; hint: string }> = {
  answer: { label: "Answer", hint: "What ARGUS concluded" },
  evidence: { label: "Evidence", hint: "What it cites" },
  timeline: { label: "Timeline", hint: "Every step, in order" },
};

const WIDE = "(min-width: 1024px) and (min-height: 620px)";
const isWide = () => window.matchMedia(WIDE).matches;
const isStill = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * The homepage opening: one recorded run in three views.
 *
 * Wide windows get the scene, where scrolling moves from the answer, to the
 * records it cites, to every step in order. Narrow ones get three cards the
 * browser scrolls natively. CSS picks between them, so the server's HTML is
 * already right for either. Tabs, arrow keys, a list view and a skip link
 * reach the same content without scrolling, and with reduced motion each view
 * simply appears.
 */
export function RecordedStage({ run }: { run: RecordedRun }) {
  const [view, setView] = useState<StageView>("answer");
  const [at, setAt] = useState(run.decision.stepIndex);
  const [flat, setFlat] = useState(false);
  const wrapRef = useRef<HTMLElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<HTMLDivElement>(null);
  const cardsRef = useRef<HTMLDivElement>(null);
  const motionRef = useRef<StageMotion | null>(null);
  const viewRef = useRef<StageView>("answer");
  /** While a button press moves the camera, scroll events are its echo. */
  const holdUntil = useRef(0);

  const show = useCallback((next: StageView) => {
    if (viewRef.current === next) return;
    viewRef.current = next;
    setView(next);
  }, []);

  const range = useCallback(() => {
    const wrap = wrapRef.current;
    const stage = stageRef.current;
    if (!wrap || !stage) return { top: 0, length: 0 };
    const offset = parseFloat(getComputedStyle(stage).top) || 0;
    return {
      top: wrap.getBoundingClientRect().top + window.scrollY - offset,
      length: wrap.offsetHeight - stage.offsetHeight,
    };
  }, []);

  const select = useCallback(
    (next: StageView) => {
      show(next);
      const index = STAGE_VIEWS.indexOf(next);
      if (!isWide()) {
        const track = cardsRef.current;
        const card = track?.children[index] as HTMLElement | undefined;
        if (track && card) {
          holdUntil.current = performance.now() + 700;
          track.scrollTo({ left: card.offsetLeft - parseFloat(getComputedStyle(track).paddingLeft), behavior: isStill() ? "instant" : "smooth" });
        }
        return;
      }
      const { top, length } = range();
      if (length > 1) {
        holdUntil.current = performance.now() + 950;
        window.scrollTo({ top: top + (length * index) / 2, behavior: "instant" });
      }
      motionRef.current?.go(next);
    },
    [range, show],
  );

  // The scene and its scroll link. One write per frame, no React render
  // except when the reader crosses into another view.
  useEffect(() => {
    const scene = sceneRef.current;
    if (flat || !scene) return;
    const motion = createStageMotion(scene, run.chapters, run.claims.length, isStill);
    motionRef.current = motion;
    motion.go(viewRef.current, true);

    let queued = false;
    const follow = () => {
      queued = false;
      if (performance.now() < holdUntil.current || !isWide() || isStill()) return;
      const { top, length } = range();
      if (length <= 1) return;
      const position = scrollToStage((window.scrollY - top) / length);
      show(stageViewAt(position));
      motion.track(position);
    };
    const onScroll = () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(follow);
    };
    if (window.scrollY > 0) onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      motion.destroy();
      motionRef.current = null;
    };
  }, [flat, range, run, show]);

  // The cards scroll natively; this only keeps the tabs in step with them.
  useEffect(() => {
    const track = cardsRef.current;
    if (!track) return;
    const cards = Array.from(track.children);
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries.find((candidate) => candidate.intersectionRatio > 0.6);
        if (entry && !isWide() && performance.now() > holdUntil.current) show(STAGE_VIEWS[cards.indexOf(entry.target)]);
      },
      { root: track, threshold: [0.61] },
    );
    cards.forEach((card) => observer.observe(card));
    return () => observer.disconnect();
  }, [show]);

  function onTabKey(event: ReactKeyboardEvent<HTMLButtonElement>) {
    const index = STAGE_VIEWS.indexOf(view);
    const target = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: STAGE_VIEWS.length - 1 }[event.key];
    if (target === undefined) return;
    event.preventDefault();
    const next = STAGE_VIEWS[(target + STAGE_VIEWS.length) % STAGE_VIEWS.length];
    select(next);
    document.getElementById(`stage-tab-${next}`)?.focus({ preventScroll: true });
  }

  function onPlateKey(event: ReactKeyboardEvent<HTMLDivElement>) {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    const next = step ? at + step : event.key === "Home" ? 0 : event.key === "End" ? run.steps.length - 1 : null;
    if (next === null) return;
    event.preventDefault();
    if (next < 0 || next >= run.steps.length) return;
    setAt(next);
    event.currentTarget.querySelectorAll<HTMLElement>(".plate")[next]?.focus({ preventScroll: true });
  }

  function openTimeline(index?: number) {
    if (index !== undefined) setAt(index);
    select("timeline");
    document.getElementById("stage-tab-timeline")?.focus({ preventScroll: true });
  }

  const step = run.steps[at];

  return (
    <section ref={wrapRef} className={cn("stage-wrap", flat && "is-flat")} aria-labelledby="hero-heading">
      <div ref={stageRef} className="stage">
        <header className="hero-h">
          <h1 id="hero-heading">
            <span>Check the cause </span>
            <span>before you act on it.</span>
          </h1>
          <p>
            ARGUS investigates an alert, names a cause and shows the records behind it. Here is one recorded run,
            including what it got wrong.
          </p>
          <Link className="btn hero-cta" href={runHref(run.id)}>
            Open the investigation
          </Link>
        </header>

        <div className="stage-bar">
          <div className="vp-tabs" role="tablist" aria-label="View of the recorded run">
            {STAGE_VIEWS.map((candidate) => (
              <button
                key={candidate}
                type="button"
                role="tab"
                id={`stage-tab-${candidate}`}
                aria-controls="stage-panel"
                aria-selected={candidate === view}
                tabIndex={candidate === view ? 0 : -1}
                onClick={() => select(candidate)}
                onKeyDown={onTabKey}
              >
                <span>{VIEW_COPY[candidate].label}</span>
                <small>{VIEW_COPY[candidate].hint}</small>
              </button>
            ))}
          </div>
          <div className="stage-act">
            <Link className="btn" href={runHref(run.id)}>
              Open the investigation
            </Link>
            <button type="button" className="btn line" aria-pressed={flat} onClick={() => setFlat((value) => !value)}>
              Show as a list
            </button>
            {flat ? null : (
              <a className="skip" href="#below-hero">
                Skip ahead
              </a>
            )}
          </div>
        </div>

        <div className="model" id="stage-panel" role="tabpanel" aria-labelledby={`stage-tab-${view}`}>
          {flat ? (
            <div className="model-wide">
              <RunList run={run} view={view} at={at} onStep={setAt} />
            </div>
          ) : (
            <div className="scene model-wide" ref={sceneRef}>
              {/* The steps in depth are a pointer shortcut. The same steps are
                  real buttons in the timeline, so this copy stays hidden from
                  assistive technology. */}
              <div className="deck" aria-hidden="true">
                {run.steps.map((entry, index) => (
                  <div
                    key={entry.index}
                    className={`k-${entry.mark.kind}`}
                    style={{ "--f": ((run.steps.length - 1 - index) / run.steps.length).toFixed(2), "--i": index } as CSSProperties}
                    onClick={() => openTimeline(index)}
                  >
                    <span>
                      <b>{index + 1}</b>
                      <Glyph kind={entry.mark.kind} />
                      <u>{entry.title}</u>
                      <s>{entry.mark.label}</s>
                    </span>
                  </div>
                ))}
              </div>
              <button type="button" className="cover" onClick={() => openTimeline()}>
                <span className="cv-h">{run.steps.length} steps, in order</span>
                {run.chapters.map((chapter) => (
                  <span key={chapter.key} className="cv-r">
                    <span>{chapter.label}</span>
                    <StepGlyphs run={run} steps={chapter.steps} className="cv-m" />
                    <b>{chapter.steps.length}</b>
                  </span>
                ))}
              </button>
              <div className="pl pl-history" data-layer="history">
                <div className="cells" role="group" aria-label="Steps in recorded order" onKeyDown={onPlateKey}>
                  {run.chapters.map((chapter) => (
                    <h3 key={chapter.key} className="cell-h">
                      {chapter.label} <span>{chapter.steps.length}</span>
                    </h3>
                  ))}
                  {run.steps.map((entry) => {
                    const selected = entry.index === at;
                    return (
                      <button
                        key={entry.index}
                        type="button"
                        className={cn("plate", `k-${entry.mark.kind}`, selected && "on")}
                        tabIndex={selected ? 0 : -1}
                        aria-current={selected ? "step" : undefined}
                        onClick={() => setAt(entry.index)}
                      >
                        <span className="sr-only">Step </span>
                        <span className="pl-num mono">{entry.index + 1}</span>
                        <Glyph kind={entry.mark.kind} />
                        <span className="pl-t">{entry.title}</span>
                        <span className="sr-only">{`, ${entry.mark.label}${entry.cited ? ", cited" : ""}`}</span>
                        {entry.cited ? <span className="pl-c" title="An answer cites this record" /> : null}
                      </button>
                    );
                  })}
                </div>
              </div>
              <div className="pl pl-rest" data-layer="rest" data-label="Context">
                <UncitedRecords run={run} />
              </div>
              <ol className="pl pl-records" data-layer="records" data-label="Evidence" aria-label="Cited records">
                {run.claims.map((claim) => {
                  const record = recordFor(run, claim.recordIds[0]);
                  return (
                    <li key={claim.field} className={`p-${claim.pair}`}>
                      {record ? <RecordCard run={run} record={record} claim={claim} /> : <span className="empty-place">Nothing cited</span>}
                      {claim.recordIds.length > 1 ? <span className="more">and {claim.recordIds.length - 1} more</span> : null}
                    </li>
                  );
                })}
              </ol>
              <ol className="pl pl-claims" data-layer="claims" data-label="Explanation" aria-label="What ARGUS answered">
                {run.claims.map((claim) => (
                  <li key={claim.field}>
                    <ClaimCard run={run} claim={claim} />
                  </li>
                ))}
              </ol>
              <div className="pl pl-sheet" data-layer="sheet">
                <AnswerSheet run={run} />
              </div>
              <div className="pl pl-now on-sheet" data-layer="now">
                <StepDetail run={run} step={step} />
              </div>
            </div>
          )}

          <div className="cards" ref={cardsRef} tabIndex={0} role="group" aria-label="Answer, evidence and timeline. Swipe, or use the tabs above.">
            <section className="card c-answer" aria-label="Answer">
              <AnswerSheet run={run} />
            </section>
            <section className="card" aria-label="Evidence">
              <h2>Do the citations hold?</h2>
              <ol className="c-ev">
                {run.claims.map((claim) => (
                  <li key={claim.field}>
                    <Link href={runHref(run.id, undefined, claim.field)} prefetch={false}>
                      <span className="cl-n">{claim.name}</span>
                      <span className="cl-v">{claim.value ?? "Left empty"}</span>
                      <PairFigure kind={claim.pair} />
                      <StatusMark mark={claim.support} />
                    </Link>
                  </li>
                ))}
              </ol>
            </section>
            <section className="card" aria-label="Timeline">
              <h2>{run.steps.length} steps, in order</h2>
              <ol className="c-tl">
                {run.chapters.map((chapter) => (
                  <li key={chapter.key}>
                    <Link href={runHref(run.id, "timeline")} prefetch={false}>
                      <span>{chapter.label}</span>
                      <b>{chapter.steps.length}</b>
                      <StepGlyphs run={run} steps={chapter.steps} className="glyphs" />
                    </Link>
                  </li>
                ))}
              </ol>
              <p className="note">Spacing shows order, not time.</p>
            </section>
          </div>
        </div>
      </div>
    </section>
  );
}

function StepGlyphs({ run, steps, className }: { run: RecordedRun; steps: number[]; className: string }) {
  return (
    <span className={className} aria-hidden="true">
      {steps.map((index) => (
        <i key={index} className={`k-${run.steps[index].mark.kind}`}>
          <Glyph kind={run.steps[index].mark.kind} />
        </i>
      ))}
    </span>
  );
}
