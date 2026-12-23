"use client";

import { useMemo } from "react";
import { LoadingState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { Button } from "@/components/ui/button";
import { KeyValueList, NumberedHeading, ProvenanceLabel } from "@/components/workspace/workspace-ui";
import { useShowcaseForensic } from "@/lib/hooks/use-showcase-incident";
import type { IncidentPresentationProjection } from "@/lib/investigation/projection-types";
import { ShowcaseAssetError } from "@/lib/api/showcase";
import { buildForensicView } from "@/lib/workspace/workspace-views";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";

/**
 * The accepted post-run forensic package for a replay: the questions asked
 * of the run's artifacts afterwards, their recorded answers, and the
 * analyst notes. Answers are shown verbatim as Yes/No in a neutral colour,
 * because many questions are phrased so that "Yes" is the bad outcome
 * (e.g. "RAG primed incorrect mechanism").
 */
export function ForensicReviewView({ projection, isHistorical }: { projection: IncidentPresentationProjection; isHistorical: boolean }) {
  const isReplay = projection.source === "showcase_replay";
  const query = useShowcaseForensic(isReplay && !isHistorical ? projection.incidentId : undefined);
  const jumpToLive = useInvestigationTheaterStore((state) => state.jumpToLive);
  const view = useMemo(() => (query.data ? buildForensicView(query.data) : null), [query.data]);

  if (!isReplay) {
    return (
      <UnavailableState reason="No forensic package exists for live investigations. Forensic packages are post-run analyses bundled with accepted replays." />
    );
  }
  if (isHistorical) {
    return (
      <div className="flex flex-col items-start gap-3">
        <UnavailableState reason="Forensic conclusions describe the complete run, so they are only shown at the latest point in the timeline, never alongside an earlier state." className="w-full" />
        <Button variant="outline" size="sm" onClick={jumpToLive}>
          Show latest
        </Button>
      </div>
    );
  }
  if (query.isLoading) return <LoadingState label="Loading forensic package…" />;
  if (query.isError || !view) {
    return (
      <UnavailableState
        reason={query.error instanceof ShowcaseAssetError ? `The forensic package could not be loaded: ${query.error.message}` : "No forensic package is bundled for this replay."}
      />
    );
  }

  const yes = view.answers.filter((answer) => answer.answer === true).length;
  const no = view.answers.filter((answer) => answer.answer === false).length;

  return (
    <div className="grid min-w-0 grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
      <div className="flex min-w-0 flex-col gap-10">
        <section aria-labelledby="forensic-questions" className="flex flex-col gap-4">
          <NumberedHeading index={1} title="Forensic questions" id="forensic-questions">
            <ProvenanceLabel kind="evaluator" />
          </NumberedHeading>
          <p className="text-sm leading-relaxed text-text-secondary">
            Questions answered after the run by inspecting its recorded artifacts. Read each answer against its question: a &ldquo;Yes&rdquo; is not
            necessarily a good outcome.
          </p>
          {view.answers.length === 0 ? (
            <UnavailableState reason="This forensic package records no question-and-answer findings." />
          ) : (
            <div className="overflow-hidden rounded-md border border-rule-quiet">
              <table className="w-full border-collapse text-left text-sm">
                <caption className="sr-only">
                  Forensic questions and recorded answers ({yes} yes, {no} no)
                </caption>
                <thead>
                  <tr className="border-b border-rule-quiet bg-surface-annotation font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">
                    <th scope="col" className="px-3 py-2 font-medium">Question</th>
                    <th scope="col" className="w-20 px-3 py-2 font-medium">Answer</th>
                    {view.answers.some((answer) => answer.confidence) ? (
                      <th scope="col" className="w-28 px-3 py-2 font-medium">Confidence</th>
                    ) : null}
                  </tr>
                </thead>
                <tbody className="divide-y divide-rule-quiet">
                  {view.answers.map((answer) => (
                    <tr key={answer.key} className="align-top">
                      <th scope="row" className="px-3 py-2.5 font-normal">
                        <span className="flex flex-col gap-0.5">
                          <span className="text-sm text-text-primary">{answer.question}</span>
                          <span className="break-all font-mono text-[0.625rem] text-text-muted">{answer.key}</span>
                        </span>
                      </th>
                      <td className="px-3 py-2.5">
                        <span className="inline-flex rounded-sm border border-rule-standard px-1.5 py-px font-mono text-xs text-text-primary">
                          {answer.answer === true ? "Yes" : answer.answer === false ? "No" : answer.answer}
                        </span>
                      </td>
                      {view.answers.some((candidate) => candidate.confidence) ? (
                        <td className="px-3 py-2.5 font-mono text-xs text-text-secondary">{answer.confidence ?? "—"}</td>
                      ) : null}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section aria-labelledby="forensic-notes" className="flex flex-col gap-4">
          <NumberedHeading index={2} title="Analyst notes" id="forensic-notes" />
          {view.notes.length === 0 ? (
            <p className="text-sm text-text-muted">No notes recorded.</p>
          ) : (
            <ol className="flex flex-col gap-3">
              {view.notes.map((note, index) => (
                <li key={index} className="grid grid-cols-[1.75rem_minmax(0,1fr)] gap-2 text-sm leading-relaxed text-text-secondary">
                  <span className="font-mono text-xs tabular-nums text-text-muted">{String(index + 1).padStart(2, "0")}</span>
                  <span className="break-words">{note}</span>
                </li>
              ))}
            </ol>
          )}
        </section>

        {view.additional.length > 0 ? (
          <section aria-labelledby="forensic-additional" className="flex flex-col gap-4">
            <NumberedHeading index={3} title="Additional findings" id="forensic-additional" />
            <p className="text-xs text-text-muted">Every other field in the package, verbatim. Expand one to inspect it.</p>
            <div className="flex flex-col divide-y divide-rule-quiet rounded-md border border-rule-quiet">
              {view.additional.map((item) => (
                <details key={item.key} className="group px-3 py-2.5">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-3 rounded-sm text-sm text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring [&::-webkit-details-marker]:hidden">
                    <span className="flex min-w-0 flex-col">
                      <span>{item.label}</span>
                      <span className="break-all font-mono text-[0.625rem] text-text-muted">{item.key}</span>
                    </span>
                    <span aria-hidden className="font-mono text-text-muted transition-transform duration-200 group-open:rotate-45">+</span>
                  </summary>
                  <div className="mt-2">
                    {typeof item.value === "string" ? (
                      <p className="break-words text-sm leading-relaxed text-text-secondary">{item.value}</p>
                    ) : (
                      <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-md bg-surface-annotation p-3 font-mono text-xs text-text-secondary">
                        {JSON.stringify(item.value, null, 2)}
                      </pre>
                    )}
                  </div>
                </details>
              ))}
            </div>
          </section>
        ) : null}
      </div>

      <aside aria-label="Forensic package provenance" className="flex min-w-0 flex-col gap-4 rounded-lg border border-rule-standard bg-surface-inspector p-4 lg:sticky lg:top-32">
        <div className="flex flex-col gap-1">
          <span className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted">Recorded answers</span>
          <span className="font-mono text-sm text-text-primary">
            {yes} yes · {no} no
          </span>
        </div>
        <KeyValueList rows={view.provenance.map((row) => ({ label: row.label, value: row.value, mono: true }))} />
        <p className="text-xs leading-relaxed text-text-muted">Artifact from the accepted showcase package. The SHA-256 identifies the exact source this analysis read.</p>
      </aside>
    </div>
  );
}
