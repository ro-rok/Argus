"use client";

/** E: one recorded incident in six short chapters, on the real components. */
import { useEffect, useState } from "react";
import Link from "next/link";
import { ServiceMap } from "@/components/experiments/service-map";
import { Button } from "@/components/ui/button";
import { VerdictMark, fieldLabel } from "@/components/experiments/verdict";
import { findingOf } from "@/lib/design-preview/outcome";
import { SHOWCASE } from "@/lib/showcase";
import { cn } from "@/lib/utils";
import { EvidenceInspector, FindingPanel, Heading, MetricLanes, RunState, Transport, mapMarks, short, useExperimentPlayback } from "./parts";
import { PreviewShell, type Selection } from "./shell";

const CHAPTERS = ["The alert", "Watch it fail", "The AI's answer", "Check the evidence", "What really happened", "When ARGUS says no"] as const;

/** Claims appear one at a time, each with the verdict its citations earned. */
function Gate({ selection }: { selection: Selection }) {
  const [shown, setShown] = useState(1);
  const [evidenceId, setEvidenceId] = useState<string | null>(null);
  return (
    <RunState selection={selection}>
      {(diagnosis) => (
        <div className="grid min-w-0 gap-4 lg:grid-cols-2">
          <div className="flex min-w-0 flex-col gap-2">
            <ul className="border-t border-rule-standard">
              {diagnosis.audit.claims.slice(0, shown).map((claim) => (
                <li key={claim.field} className="border-b border-rule-standard py-2">
                  <span className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs text-text-muted">{fieldLabel(claim.field)}</span>
                    <VerdictMark verdict={claim.verdict} />
                  </span>
                  <p className="text-sm break-words text-text-primary">{claim.value ?? "Not stated"}</p>
                  <p className="text-xs text-text-secondary">{claim.reason}</p>
                  <span className="mt-1 flex flex-wrap gap-1">
                    {claim.evidence.length === 0 ? <span className="text-xs text-semantic-insufficient">No evidence cited</span> : null}
                    {claim.evidence.map((e) => (
                      <button key={`${e.evidence_id}-${e.relationship}`} type="button" aria-pressed={evidenceId === e.evidence_id} onClick={() => setEvidenceId(e.evidence_id)} className="rounded-sm border border-rule-standard px-1.5 font-mono text-xs text-text-secondary aria-pressed:bg-surface-selected focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
                        {short(e.evidence_id)}
                      </button>
                    ))}
                  </span>
                </li>
              ))}
            </ul>
            {shown < diagnosis.audit.claims.length ? (
              <Button variant="outline" size="sm" className="self-start" onClick={() => setShown(shown + 1)}>
                Check the next claim ({shown} of {diagnosis.audit.claims.length} checked)
              </Button>
            ) : (
              <p className="text-xs text-text-muted">All {diagnosis.audit.claims.length} claims checked.</p>
            )}
          </div>
          <div className="min-w-0 rounded-lg border border-rule-standard bg-surface-inspector p-3">
            <EvidenceInspector diagnosis={diagnosis} evidenceId={evidenceId} />
          </div>
        </div>
      )}
    </RunState>
  );
}

function Refusals({ selection }: { selection: Selection }) {
  const { diagnosis, run } = selection;
  const rejected = diagnosis?.audit.claims.filter((c) => !["supported", "needs_semantic_judgment"].includes(c.verdict)) ?? [];
  const open = run?.outcome?.links.filter((l) => !l.established) ?? [];
  return (
    <div className="flex max-w-[75ch] flex-col gap-3 text-sm text-text-secondary">
      <p>
        A model can sound certain about anything. ARGUS accepts a claim only as far as the calls it cites support it: a runbook
        is not an incident, an empty search proves nothing, one reading is not a degradation, and no action is proposed on an
        unconfirmed cause.
      </p>
      {rejected.length ? (
        <div>
          <Heading>Rejected in this run</Heading>
          <ul className="mt-1 list-disc pl-4 text-xs">
            {rejected.map((c) => <li key={c.field}>{fieldLabel(c.field)}: {c.reason}</li>)}
          </ul>
        </div>
      ) : null}
      {open.length ? (
        <div>
          <Heading>Causal links it could not establish</Heading>
          <ul className="mt-1 list-disc pl-4 text-xs">{open.map((l) => <li key={l.link}>{fieldLabel(l.link)}: {l.detail}</li>)}</ul>
        </div>
      ) : null}
      {diagnosis && !rejected.length && !open.length ? (
        <p>Nothing in this run was rejected.{SHOWCASE ? "" : " The workbench shows the cases where the answer was withheld."}</p>
      ) : null}
      <p className="flex flex-wrap gap-4">
        {/* Showcase mode redirects the previews, so it does not offer them. */}
        {SHOWCASE ? null : (
          <>
            <Link href="/design-preview/workbench" className="text-text-primary underline underline-offset-2">Held-out results</Link>
            <Link href="/design-preview/failures" className="text-text-primary underline underline-offset-2">Investigations that failed</Link>
          </>
        )}
        <Link href={`/experiments/${selection.entry.id}`} className="text-text-primary underline underline-offset-2">Open the full debugger</Link>
      </p>
    </div>
  );
}

function View({ selection }: { selection: Selection }) {
  const { experiment, diagnosis, run, truth } = selection;
  const [chapter, setChapter] = useState(0);
  const [service, setService] = useState("");
  const playback = useExperimentPlayback(experiment);
  const seek = playback.seek;

  // "Watch it fail" starts a little before the alert, so the change is visible.
  useEffect(() => {
    if (chapter === 1) seek(8);
  }, [chapter, seek]);

  const named = diagnosis && run ? findingOf(run, diagnosis).component : null;
  return (
    <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[13rem_minmax(0,1fr)]">
      <nav aria-label="Chapters" className="min-w-0 self-start lg:sticky lg:top-20">
        <ol className="flex gap-1 overflow-x-auto lg:flex-col">
          {CHAPTERS.map((title, i) => (
            <li key={title} className="shrink-0">
              <button
                type="button"
                aria-current={chapter === i ? "step" : undefined}
                onClick={() => setChapter(i)}
                className={cn("w-full border-l-2 px-3 py-1.5 text-left text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring", chapter === i ? "border-text-primary bg-surface-selected text-text-primary" : "border-rule-standard text-text-muted hover:bg-surface-hover")}
              >
                {i + 1}. {title}
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <section aria-label={CHAPTERS[chapter]} className="flex min-w-0 flex-col gap-4">
        <h1 className="text-2xl font-semibold text-balance text-text-primary">
          {chapter === 0 ? `${experiment.alert.service} is failing. Which service caused it?` : CHAPTERS[chapter]}
        </h1>
        {chapter === 0 ? (
          <div className="flex max-w-[75ch] flex-col gap-3 text-sm text-text-secondary">
            <p>
              {experiment.manifest.origin === "simulated"
                ? "This incident is simulated telemetry, generated by a seeded simulator."
                : "Four small services ran on a test bench, one was deliberately broken, and everything below was recorded from it."}
            </p>
            <p className="border-l-2 border-semantic-insufficient pl-3 text-text-primary">{experiment.alert.alert_text}</p>
            <p>An AI agent investigated with read-only tools. ARGUS then checks whether what it claims is backed by what it saw.</p>
          </div>
        ) : null}
        {chapter === 1 && experiment.metrics ? (
          <>
            <p className="text-sm text-text-secondary">Press play. The service that raises the alert is not necessarily the one that broke.</p>
            <ServiceMap metrics={experiment.metrics} playhead={playback.playhead} selected={service} onSelect={setService} marks={truth ? mapMarks(selection) : {}} />
            <Transport experiment={experiment} playback={playback} />
            <MetricLanes experiment={experiment} measure="error_rate" playhead={playback.playhead} onSeek={playback.seek} />
          </>
        ) : null}
        {chapter === 1 && !experiment.metrics ? <p className="text-sm text-text-muted">No time series was recorded for this run.</p> : null}
        {chapter === 2 ? (
          <>
            {named ? <p className="text-sm text-text-secondary">The agent&apos;s answer, before anything is checked against the truth.</p> : null}
            <FindingPanel selection={selection} truth={truth} />
          </>
        ) : null}
        {chapter === 3 ? <Gate selection={selection} /> : null}
        {chapter === 4 ? (
          truth ? (
            <>
              <p className="max-w-[75ch] border-l-2 border-semantic-human pl-3 text-sm text-text-primary">{truth.mechanism_summary}</p>
              <FindingPanel selection={selection} truth={truth} />
              {experiment.metrics ? (
                <ServiceMap metrics={experiment.metrics} playhead={playback.playhead} selected={service} onSelect={setService} marks={mapMarks(selection)} />
              ) : null}
            </>
          ) : (
            <p className="text-sm text-text-secondary">
              The injected cause is still hidden. Use &ldquo;Reveal ground truth&rdquo; above when you have made up your own mind.
            </p>
          )
        ) : null}
        {chapter === 5 ? <Refusals selection={selection} /> : null}
        <div className="flex gap-2 border-t border-rule-standard pt-3">
          <Button variant="outline" size="sm" disabled={chapter === 0} onClick={() => setChapter(chapter - 1)}>Back</Button>
          <Button size="sm" disabled={chapter === CHAPTERS.length - 1} onClick={() => setChapter(chapter + 1)}>
            {chapter === CHAPTERS.length - 1 ? "Done" : `Next: ${CHAPTERS[chapter + 1]}`}
          </Button>
        </div>
      </section>
    </div>
  );
}

export function Showcase({ home = false }: { home?: boolean }) {
  return <PreviewShell design="showcase" home={home}>{(selection) => <View selection={selection} />}</PreviewShell>;
}
