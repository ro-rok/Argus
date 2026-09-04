"use client";

import { useState } from "react";
import Link from "next/link";
import { motion } from "motion/react";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useRealInc005Falsification } from "@/lib/hooks/use-showcase-comparisons";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { buildGroundingCaseStudy } from "@/lib/homepage/grounding-case-study";
import { STRUCTURAL_GROUNDING_STATUS_LABELS } from "@/lib/investigation/structural-grounding";
import { MOTION_CATEGORY } from "@/lib/motion/tokens";
import { StatusBadge } from "@/components/status/status-badge";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { ResolveStatusBadge } from "@/components/motion/primitives";
import { GroundingVerdictRing } from "@/components/homepage/grounding-verdict-ring";
import { cn } from "@/lib/utils";

const INCIDENT_ID = "REAL-INC-005";

type Step = "claim" | "citation" | "structural" | "semantic";
const STEP_ORDER: Step[] = ["claim", "citation", "structural", "semantic"];
const STEP_ACTION_LABEL: Record<Exclude<Step, "semantic">, string> = {
  claim: "Show cited evidence",
  citation: "Run structural check (V2)",
  structural: "Run semantic check (V3)",
};

/**
 * Chapter 05 -- the homepage's signature moment, and the Phase 3 lesson
 * stated at homepage scale: a valid citation is not proof.
 *
 * Composed as a four-row ledger the reader advances themselves. Each click
 * is an explicit, user-paced state change, never a forced or looping
 * animation, and every value comes from `buildGroundingCaseStudy`, which
 * only reads the accepted REAL-INC-005 artifacts.
 *
 * The two verdicts are deliberately stacked and adjacent: the structural
 * pass sits directly above the semantic verdict that contradicts the
 * comfortable reading of it. V2 and V3 answer different questions, and the
 * layout is what makes that legible before the labels do.
 *
 * Phase 8 gave the sequence the motion that argument deserves, without
 * adding a single new assertion to it:
 *
 *  - A TRACE runs down the ledger's gutter. Each step the reader takes
 *    extends it to the next row, so advancing reads as following one chain
 *    rather than as four independent panels switching on.
 *  - The trace into the SEMANTIC row is severed. It draws part way, stops,
 *    and leaves a measured gap before the row's own mark. Nothing about the
 *    citation stopped being real; what stopped is the chain of support.
 *  - The two checks are drawn as rings. The structural ring closes. The
 *    semantic ring is drawn identically and does not, because the answer
 *    recorded in the accepted artifacts is that the cited search does not
 *    support the claim.
 *
 * Every one of those marks restates something the row's own words already
 * say, so all of them are `aria-hidden` and reduced motion loses nothing.
 */
export function GroundingCaseStudySection() {
  const { replayQuery, evidenceQuery } = useShowcaseIncident(INCIDENT_ID);
  const falsificationQuery = useRealInc005Falsification();
  const [stepIndex, setStepIndex] = useState(0);

  if (replayQuery.isLoading || evidenceQuery.isLoading || falsificationQuery.isLoading) {
    return <LoadingState label="Loading grounding case study" />;
  }
  if (!replayQuery.data || !evidenceQuery.data || !falsificationQuery.data) {
    return <ErrorState description={`${INCIDENT_ID}'s grounding artifacts could not be loaded right now.`} />;
  }

  const caseStudyResult = buildGroundingCaseStudy(replayQuery.data, evidenceQuery.data, falsificationQuery.data);
  if (!caseStudyResult.available) {
    return <ErrorState description={caseStudyResult.reason} />;
  }
  const study = caseStudyResult.value;
  const step = STEP_ORDER[stepIndex];
  const reached = (target: Step) => STEP_ORDER.indexOf(target) <= stepIndex;

  return (
    <div className="flex flex-col gap-8">
      <ol className="border-t border-rule-emphasized">
        <LedgerRow index="01" label="Claim" state="reached" trace="start">
          <p className="text-base leading-relaxed text-text-primary">{study.claimValue}</p>
          <Caption className="mt-2">{INCIDENT_ID} &middot; causal hypothesis (failure_mechanism)</Caption>
        </LedgerRow>

        <LedgerRow
          index="02"
          label="Cited evidence"
          state={reached("citation") ? "reached" : "pending"}
          trace={reached("citation") ? "continues" : "waiting"}
        >
          {reached("citation") ? (
            <StepReveal>
              <IdentifierLabel className="block break-all text-text-secondary">
                {study.citationToolName}({JSON.stringify(study.citationArgs)})
              </IdentifierLabel>
              <p className="mt-2 font-mono text-sm text-semantic-observation">
                {study.citationMatchCount === 0
                  ? "0 matches"
                  : `${study.citationMatchCount ?? "unknown"} matches`}
              </p>
              <Caption className="mt-2">
                A real tool call, really recorded, really cited by the claim above.
              </Caption>
            </StepReveal>
          ) : (
            <PendingLine />
          )}
        </LedgerRow>

        <LedgerRow
          index="03"
          label="Structural grounding (V2)"
          state={reached("structural") ? "reached" : "pending"}
          trace={reached("structural") ? "continues" : "waiting"}
        >
          {reached("structural") ? (
            <StepReveal>
              <div className="flex items-center gap-3">
                <GroundingVerdictRing kind="closes" />
                <ResolveStatusBadge motionKey="v2">
                  <StatusBadge
                    status={study.structuralGroundingStatusValue}
                    label={STRUCTURAL_GROUNDING_STATUS_LABELS[study.structuralGroundingStatusValue]}
                  />
                </ResolveStatusBadge>
              </div>
              <IdentifierLabel className="mt-3 block break-words">{study.structuralGroundingStatusRaw}</IdentifierLabel>
              <Caption className="mt-2">
                V2 asks whether the claim cites a structurally valid evidence ID. It does. That is the whole
                question V2 asks.
              </Caption>
            </StepReveal>
          ) : (
            <PendingLine />
          )}
        </LedgerRow>

        <LedgerRow
          index="04"
          label="Semantic grounding (V3)"
          state={reached("semantic") ? "verdict" : "pending"}
          trace={reached("semantic") ? "severed" : "waiting"}
        >
          {reached("semantic") ? (
            <StepReveal>
              <div className="flex items-center gap-3">
                <GroundingVerdictRing kind="stops" />
                <ResolveStatusBadge motionKey="v3">
                  <StatusBadge status={study.semanticSupportStatus} />
                </ResolveStatusBadge>
              </div>
              {study.semanticJudgeReason ? (
                <p className="mt-3 max-w-[62ch] text-sm leading-relaxed text-text-secondary">
                  {study.semanticJudgeReason}
                </p>
              ) : null}
              <IdentifierLabel className="mt-2 block break-words">{study.validatorProvenance}</IdentifierLabel>
              <Caption className="mt-3">
                V3 asks a different question: does the cited evidence actually support what the claim says?
                Here it does not. The citation was never the proof.
              </Caption>
            </StepReveal>
          ) : (
            <PendingLine />
          )}
        </LedgerRow>
      </ol>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        {step !== "semantic" ? (
          <Button size="sm" onClick={() => setStepIndex((current) => Math.min(current + 1, STEP_ORDER.length - 1))}>
            {STEP_ACTION_LABEL[step]}
          </Button>
        ) : (
          <Button size="sm" variant="outline" onClick={() => setStepIndex(0)}>
            Reset
          </Button>
        )}
        <Button
          size="sm"
          variant="ghost"
          nativeButton={false}
          render={<Link href={`/incidents/${INCIDENT_ID}?view=evidence-graph&claim=failure_mechanism`} />}
        >
          Open this claim in the Evidence Graph
        </Button>
        <Button size="sm" variant="ghost" nativeButton={false} render={<Link href="/lab?tab=grounding" />}>
          Explore Semantic Grounding
        </Button>
      </div>
    </div>
  );
}

/** How the ledger's trace behaves at one row.
 *
 *   start      the chain begins here, and the segment below the mark is
 *              already drawn: the claim exists before anything is asked of it
 *   waiting    the reader has not asked this question yet
 *   continues  the chain reached this row intact
 *   severed    the chain reached this row and stopped short of it
 */
type TraceState = "start" | "waiting" | "continues" | "severed";

/** One ledger row. `pending` rows keep their label and their place in the
 * sequence, so the reader always sees how many steps remain rather than
 * having content appear out of nowhere. */
function LedgerRow({
  index,
  label,
  state,
  trace,
  children,
}: {
  index: string;
  label: string;
  state: "reached" | "pending" | "verdict";
  trace: TraceState;
  children: React.ReactNode;
}) {
  return (
    <li
      className={cn(
        "relative grid gap-3 border-b py-6 pl-7 sm:grid-cols-[minmax(0,11rem)_minmax(0,1fr)] sm:gap-6",
        state === "verdict" ? "border-semantic-failed/40" : "border-rule-quiet",
      )}
    >
      <LedgerTrace trace={trace} />
      <div className="flex items-baseline gap-3">
        <span className="font-mono text-annotation tabular-nums text-text-muted">{index}</span>
        <MetaLabel
          as="span"
          className={cn(state === "pending" ? "text-text-muted" : "text-text-secondary")}
        >
          {label}
        </MetaLabel>
      </div>
      <div className="min-w-0">{children}</div>
    </li>
  );
}

/**
 * The chain running down the ledger's left gutter.
 *
 * One element per row, drawn from the top down when the reader reaches that
 * row, so four separate clicks compose into a single continuous trace rather
 * than four unrelated reveals.
 *
 * The severed variant is the chapter's whole point rendered as geometry. The
 * trace runs into the semantic row and then STOPS, at a measured terminator
 * rather than by fading out, and the rest of that row's gutter stays empty.
 * A line that merely faded would read as an incomplete drawing; a line that
 * ends against a cut mark reads as a chain of support that ran out, which is
 * exactly what the accepted REAL INC 005 artifacts record.
 *
 * Nothing here is an error treatment. There is no shake and no flash: in
 * ARGUS an unsupported verdict is a correct, calm result of asking the right
 * question, and the composition says so by staying still.
 */
function LedgerTrace({ trace }: { trace: TraceState }) {
  const shouldReduceMotion = useReducedMotionSafe();
  const drawn = trace !== "waiting";
  const severed = trace === "severed";
  const height = severed ? "38%" : "100%";
  const transition = shouldReduceMotion ? { duration: 0 } : MOTION_CATEGORY.relationship;

  return (
    <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 left-0 w-3">
      <span className="absolute left-[3px] top-0 h-full w-px bg-rule-quiet" />
      {drawn ? (
        <motion.span
          className={cn(
            "absolute left-[3px] top-0 w-px origin-top",
            severed ? "bg-semantic-failed/70" : "bg-text-secondary/60",
          )}
          style={{ height }}
          initial={shouldReduceMotion ? { scaleY: 1 } : { scaleY: 0 }}
          animate={{ scaleY: 1 }}
          transition={transition}
        />
      ) : null}
      {severed ? (
        // The terminator. It arrives after the trace has finished drawing,
        // so the reader sees the chain stop rather than finding it already
        // stopped.
        <motion.span
          className="absolute left-0 h-px w-[9px] bg-semantic-failed"
          style={{ top: "38%" }}
          initial={shouldReduceMotion ? { opacity: 1, scaleX: 1 } : { opacity: 0, scaleX: 0.2 }}
          animate={{ opacity: 1, scaleX: 1 }}
          transition={
            shouldReduceMotion
              ? { duration: 0 }
              : { ...MOTION_CATEGORY.control, delay: MOTION_CATEGORY.relationship.duration }
          }
        />
      ) : null}
      <span
        className={cn(
          "absolute left-0 top-6 size-[7px] rounded-full border transition-colors duration-[var(--motion-state)]",
          trace === "waiting"
            ? "border-rule-emphasized bg-bg-base"
            : severed
              ? "border-semantic-failed bg-bg-base"
              : "border-text-secondary bg-text-secondary",
        )}
      />
    </span>
  );
}

/**
 * A row's content arriving after the reader asked for it. Inspector timed,
 * because that is exactly what this is: a panel replaced in response to a
 * known selection, not an editorial flourish.
 *
 * There is deliberately NO delay parameter. The pause that separates the
 * structural check from the semantic one lives in the ring, which is an
 * illustration, and never in the verdict itself. An earlier revision held
 * the semantic row's words back by 160ms to match the ring; on the recorded
 * frames that produced a visibly empty row at 315ms, which reads for a
 * moment as though the check had returned nothing. Motion may pace an
 * illustration. It may never pace a finding.
 */
function StepReveal({ children }: { children: React.ReactNode }) {
  const shouldReduceMotion = useReducedMotionSafe();
  if (shouldReduceMotion) return <div>{children}</div>;
  return (
    <motion.div
      initial={{ opacity: 0, y: 5 }}
      animate={{ opacity: 1, y: 0 }}
      transition={MOTION_CATEGORY.inspect}
    >
      {children}
    </motion.div>
  );
}

function PendingLine() {
  return (
    <p className="font-mono text-annotation text-text-muted">
      <span aria-hidden="true" className="mr-2 inline-block h-px w-6 translate-y-[-3px] bg-rule-emphasized" />
      not run yet
    </p>
  );
}
