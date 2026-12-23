import Link from "next/link";
import { PairFigure, StatusMark } from "@/components/home/marks";
import type { RecordedRun, RunClaim, RunRecord, RunStep } from "@/lib/recorded/recorded-run";
import { cn } from "@/lib/utils";

/** Every link into the investigation uses the Theater's own deep links. */
export function runHref(id: string, view?: "timeline" | "evidence" | "report", claim?: string): string {
  if (claim) return `/incidents/${id}?view=evidence-graph&claim=${claim}`;
  return view ? `/incidents/${id}?view=${view}` : `/incidents/${id}`;
}

export const recordFor = (run: RecordedRun, id: string): RunRecord | undefined => run.records.find((record) => record.id === id);

/** The answer: what was concluded, what does not hold, what was decided. */
export function AnswerSheet({ run }: { run: RecordedRun }) {
  return (
    <article className="sheet on-sheet" aria-label={`${run.id}, the answer`}>
      <p className="sh-id mono">{run.id}</p>
      <h2 className="sh-h">
        {run.headline[0]}
        <br />
        {run.headline[1]}
      </h2>
      <p className="sh-line">{run.line}</p>
      <ul className="sh-why">
        {run.weak.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <div className="sh-dec">
        <h3>Decision</h3>
        <StatusMark mark={run.decision} />
        <p>{run.decision.text}</p>
      </div>
      <p className="sh-score">
        The evaluator scored {run.score.correct} of {run.score.total} answers correct.
      </p>
    </article>
  );
}

export function ClaimCard({ run, claim }: { run: RecordedRun; claim: RunClaim }) {
  const body = (
    <>
      <span className="cl-n">{claim.name}</span>
      <span className="cl-v">{claim.value ?? "Left empty"}</span>
      <span className="cl-s">
        <StatusMark mark={claim.evaluator} />
        <StatusMark mark={claim.support} />
      </span>
    </>
  );
  const className = cn("slab claim", `p-${claim.pair}`);
  if (claim.recordIds.length === 0) return <div className={className}>{body}</div>;
  return (
    <Link className={className} href={runHref(run.id, undefined, claim.field)} prefetch={false}>
      {body}
    </Link>
  );
}

export function RecordCard({ run, record, claim }: { run: RecordedRun; record: RunRecord; claim: RunClaim }) {
  return (
    <Link className={cn("slab rec", `s-${record.shape}`)} href={runHref(run.id, undefined, claim.field)} prefetch={false}>
      <span className="rc-k">
        {record.source}
        <span className="mono">{record.short}</span>
      </span>
      <span className="rc-t">{record.title}</span>
      <StatusMark mark={record.mark} />
    </Link>
  );
}

/** What ARGUS read and never cited. */
export function UncitedRecords({ run, max = 5 }: { run: RecordedRun; max?: number }) {
  const context = run.records.filter((record) => record.isContext && record.citedBy.length === 0);
  const results = run.records.filter((record) => !record.isContext && record.shape !== "missing" && record.citedBy.length === 0);
  const room = Math.max(1, max - context.length);
  const row = (record: RunRecord) => (
    <li key={record.id}>
      <Link className="ctx" href={runHref(run.id, "evidence")} prefetch={false}>
        <span className="ctx-t">{record.title}</span>
        <StatusMark mark={record.mark} />
      </Link>
    </li>
  );
  return (
    <div className="rest">
      <h3>Runbooks not cited</h3>
      {context.length > 0 ? <ul>{context.map(row)}</ul> : <p className="note">None recorded.</p>}
      <h3>Results not cited</h3>
      {results.length > 0 ? <ul>{results.slice(0, room).map(row)}</ul> : <p className="note">None.</p>}
      {results.length > room ? <p className="note">and {results.length - room} more in the investigation</p> : null}
    </div>
  );
}

/** One step in full: what came back, which answers cite it, and when. */
export function StepDetail({ run, step, inline = false }: { run: RecordedRun; step: RunStep; inline?: boolean }) {
  const records = step.recordIds.map((id) => recordFor(run, id)).filter((record) => record !== undefined);
  const citing = run.claims.filter((claim) => claim.recordIds.some((id) => step.recordIds.includes(id)));
  return (
    <article className="now" aria-live={inline ? undefined : "polite"}>
      <div className="now-f">
        {inline ? null : (
          <>
            <p className="mono">Step {step.index + 1}</p>
            <h3>{step.title}</h3>
            <StatusMark mark={step.mark} />
          </>
        )}
        <p>{step.body}</p>
      </div>
      <div>
        <h4>What came back</h4>
        {records.length > 0 ? (
          records.map((record) => <p key={record.id}>{record.reading === step.body ? record.title : record.reading}</p>)
        ) : (
          <p>This step produced no record.</p>
        )}
      </div>
      <div>
        <h4>Cited by</h4>
        {citing.length > 0 ? (
          <ul>
            {citing.map((claim) => (
              <li key={claim.field}>
                <Link href={runHref(run.id, undefined, claim.field)} prefetch={false}>
                  {claim.name}
                </Link>
                <StatusMark mark={claim.support} />
              </li>
            ))}
          </ul>
        ) : (
          <p>{records.length > 0 ? "No answer cites it." : "Nothing to cite."}</p>
        )}
      </div>
      <div>
        <h4>Recorded time</h4>
        <p>
          {step.time ? <span className="mono">{step.time}</span> : "Time not recorded"}
          {step.tied ? ", shared with another step" : ""}
        </p>
      </div>
    </article>
  );
}

/** The same run as plain lists, by choice or where depth does not fit. */
export function RunList({
  run,
  view,
  at,
  onStep,
}: {
  run: RecordedRun;
  view: "answer" | "evidence" | "timeline";
  at: number;
  onStep: (index: number) => void;
}) {
  if (view === "answer") return <div className="flat fl-answer"><AnswerSheet run={run} /></div>;
  if (view === "evidence") {
    return (
      <div className="flat">
        <h2 className="fl-h">Evidence cited by each answer</h2>
        <ol className="fl-pairs">
          {run.claims.map((claim) => {
            const records = claim.recordIds.map((id) => recordFor(run, id)).filter((record) => record !== undefined);
            return (
              <li key={claim.field}>
                <ClaimCard run={run} claim={claim} />
                <PairFigure kind={claim.pair} />
                <div className="fl-recs">
                  {records.length > 0
                    ? records.map((record) => <RecordCard key={record.id} run={run} record={record} claim={claim} />)
                    : <p className="empty-place">Nothing cited</p>}
                </div>
              </li>
            );
          })}
        </ol>
      </div>
    );
  }
  return (
    <div className="flat fl-line">
      <h2 className="fl-h">Steps in recorded order</h2>
      {run.chapters.map((chapter) => (
        <section key={chapter.key} aria-label={chapter.label}>
          <h3 className="fl-ch">
            {chapter.label} <span>{chapter.steps.length}</span>
          </h3>
          <ol className="fl-steps">
            {chapter.steps.map((index) => {
              const step = run.steps[index];
              return (
                <li key={index}>
                  <button type="button" aria-expanded={index === at} onClick={() => onStep(index)}>
                    <span className="mono">{index + 1}</span>
                    <span>{step.title}</span>
                    <StatusMark mark={step.mark} />
                  </button>
                  {index === at ? <StepDetail run={run} step={step} inline /> : null}
                </li>
              );
            })}
          </ol>
        </section>
      ))}
    </div>
  );
}
