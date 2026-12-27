import Link from "next/link";
import { Glyph, PairFigure, StatusMark } from "@/components/home/marks";
import { runHref } from "@/components/home/run-parts";
import type { RecordedHome } from "@/lib/recorded/load-recorded";
import { CHAPTERS, type PairKind, type RecordedRun } from "@/lib/recorded/recorded-run";

/** What the gap between an answer and its record means, one recorded example
 * for each case. */
export function CitationKey({ runs, heldValue }: Pick<RecordedHome, "runs" | "heldValue">) {
  const find = (id: string, field: string) => runs.find((run) => run.id === id)?.claims.find((claim) => claim.field === field);
  const mechanism = find("REAL-INC-005", "failure_mechanism");
  const unchecked = runs.find((run) => run.id === "REAL-INC-002")?.claims[0];
  const empty = find("REAL-INC-005", "dependency_or_resource");

  const rows: { kind: PairKind; term: string; meaning: string; example: string | null; href: string }[] = [
    {
      kind: "held",
      term: "Joined",
      meaning: "The record supports the answer.",
      example: heldValue
        ? `“${heldValue}” as the place it hurt, in REAL-INC-001. It was checked again after the run, and is the only citation in that check that held.`
        : null,
      href: "/lab?tab=grounding",
    },
    {
      kind: "apart",
      term: "Set apart",
      meaning: "The record does not support it, or the cited query failed.",
      example: mechanism ? `“${mechanism.value}” cites a search that found nothing.` : null,
      href: runHref("REAL-INC-005", undefined, "failure_mechanism"),
    },
    {
      kind: "open",
      term: "Broken line",
      meaning: "Nobody checked this citation.",
      example: unchecked ? `“${unchecked.value}” as the ${unchecked.name.toLowerCase()} in REAL-INC-002.` : null,
      href: runHref("REAL-INC-002", undefined, unchecked?.field ?? "root_cause_component"),
    },
    {
      kind: "void",
      term: "Empty place",
      meaning: "The answer cites nothing, or the record is missing.",
      example: empty ? `ARGUS left “${empty.name}” empty in REAL-INC-005.` : null,
      href: runHref("REAL-INC-005", undefined, "dependency_or_resource"),
    },
  ];

  return (
    <section className="band" aria-labelledby="gap-h">
      <div className="band-h">
        <h2 id="gap-h">A gap means the evidence does not fit</h2>
        <p>Each answer stands in front of the record it cites. If they sit apart, the citation did not hold.</p>
      </div>
      <ol className="gap-list">
        {rows.map((row) => (
          <li key={row.kind}>
            <PairFigure kind={row.kind} />
            <div>
              <h3>{row.term}</h3>
              <p>{row.meaning}</p>
            </div>
            <p className="gap-ex">
              {row.example ?? "No recorded example."}{" "}
              <Link href={row.href} prefetch={false}>
                See it<span className="sr-only">: {row.term}</span>
              </Link>
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}

/** Every incident as one line of steps, in chapter columns of equal scale,
 * so their lengths compare. */
export function RecordedLines({ runs }: { runs: RecordedRun[] }) {
  const stepsIn = (run: RecordedRun, key: string) => run.chapters.find((chapter) => chapter.key === key)?.steps ?? [];
  const columns = CHAPTERS.map((chapter) => `minmax(0, ${Math.max(2.6, ...runs.map((run) => stepsIn(run, chapter.key).length))}fr)`).join(" ");
  return (
    <section className="band" aria-labelledby="five-h">
      <div className="band-h">
        <h2 id="five-h">Five recorded incidents, step by step</h2>
        <p>Each fault was injected into a test system on purpose, so the answers could be scored.</p>
      </div>
      <div className="lines5" data-motion-group="">
        <div className="l5-h" aria-hidden="true" style={{ gridTemplateColumns: columns }}>
          {CHAPTERS.map((chapter) => (
            <span key={chapter.key}>{chapter.label}</span>
          ))}
        </div>
        <ol>
          {runs.map((run) => (
            <li key={run.id}>
              <Link href={runHref(run.id)} prefetch={false}>
                <span className="l5-t">
                  <strong>{run.headline.join(" ")}</strong>
                  <span className="note">
                    <span className="mono">{run.id}</span>, {run.steps.length} steps, {run.score.correct} of {run.score.total} correct
                  </span>
                  <StatusMark mark={run.decision} />
                </span>
                <span className="l5-c" aria-hidden="true" style={{ gridTemplateColumns: columns }}>
                  {CHAPTERS.map((chapter) => (
                    <span key={chapter.key}>
                      {stepsIn(run, chapter.key).map((index) => (
                        <i key={index} className={`k-${run.steps[index].mark.kind}`} style={{ "--s": index } as React.CSSProperties}>
                          <Glyph kind={run.steps[index].mark.kind} />
                        </i>
                      ))}
                    </span>
                  ))}
                </span>
              </Link>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

export function PersonDecides({ runs }: Pick<RecordedHome, "runs">) {
  const approved = runs.filter((run) => run.decision.key === "approved").length;
  const escalated = runs.filter((run) => run.decision.key === "escalated").length;
  return (
    <section className="band limits" aria-labelledby="lim-h">
      <h2 id="lim-h">A person decides</h2>
      <div>
        <p className="big">
          ARGUS can propose a restart or a rollback. Someone has to approve it, and even then only simulated state
          changes.
        </p>
        <ul>
          <li>
            <Link href="/incidents">
              {approved} simulated approvals and {escalated} escalations
            </Link>
          </li>
          <li>
            <Link href="/lab?tab=failure-analysis">Where the answers fell short</Link>
          </li>
          <li>
            <Link href="/walkthrough">Follow one incident from alert to record</Link>
          </li>
          <li>
            <Link href="/architecture">How a run works</Link>
          </li>
        </ul>
      </div>
    </section>
  );
}
