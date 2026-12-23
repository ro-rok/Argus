import Link from "next/link";
import { MetaLabel, Body, Caption } from "@/components/primitives/typography";
import { StructuralRule } from "@/components/primitives/surfaces";

/**
 * Phase 5: the standing context that sits above the `/investigate` form so
 * the page answers "what does starting require, and what happens next"
 * before a single field is filled. Static, source-safe copy: the lifecycle
 * steps are the real fixed 14-node graph's user-visible phases, and the only
 * claim about backend readiness is made by the form's own health probe
 * below, never here.
 */

export const LIFECYCLE = [
  "Handed to a separate worker process, off the request path",
  "Evidence gathered from real metrics and logs, up to three rounds",
  "A structured causal hypothesis, every field citing evidence",
  "Structural grounding checked; semantic grounding if enabled",
  "A human approval gate, only if the proposed action changes real state",
  "Recovery verified against a metric-safe threshold, then a postmortem",
] as const;

export function PreInvestigationContext() {
  return (
    <section aria-label="Before you start" className="flex flex-col gap-6">
      <div className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
        <div className="flex flex-col gap-2">
          <MetaLabel className="text-[0.65rem] text-text-muted">What starting requires</MetaLabel>
          <Body className="text-sm">
            A service name and the alert text are required. Any extra observed detail is optional, one line per item.
            Nothing else the original design doc mentioned (auth, a chat endpoint) exists; this form submits only the fields
            the real backend request schema accepts.
          </Body>
        </div>
        <div className="flex flex-col gap-2">
          <MetaLabel className="text-[0.65rem] text-text-muted">What happens next</MetaLabel>
          <ol className="flex flex-col gap-1">
            {LIFECYCLE.map((step, index) => (
              <li key={index} className="flex gap-2 text-sm text-text-secondary">
                <span className="font-mono text-xs tabular-nums text-text-muted">{String(index + 1).padStart(2, "0")}</span>
                <span>{step}</span>
              </li>
            ))}
          </ol>
        </div>
      </div>

      <StructuralRule />

      <Caption className="text-xs">
        Prefer to inspect a finished run first?{" "}
        <Link href="/incidents" className="text-text-primary underline underline-offset-4 hover:text-text-secondary">
          Browse the accepted investigation corpus
        </Link>{" "}
        &mdash; five real incidents, each replayable in the same Investigation Theater a live run uses.
      </Caption>
    </section>
  );
}
