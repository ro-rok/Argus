"use client";

import Link from "next/link";
import { Fragment, useMemo, useState } from "react";
import { useQueries } from "@tanstack/react-query";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ArrowLeftRight, ArrowUpRight } from "lucide-react";
import { UnavailableState } from "@/components/status/unavailable-state";
import { Button } from "@/components/ui/button";
import { getShowcaseSummary } from "@/lib/api/showcase";
import { useIncidentCorpus } from "@/lib/hooks/use-incident-corpus";
import { useMultiScenarioComparison } from "@/lib/hooks/use-showcase-comparisons";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import type { IncidentCorpusEntry } from "@/lib/incidents/corpus";
import { buildCompareRows, type CompareRow, type CompareSide } from "@/lib/workspace/workspace-views";
import { cn } from "@/lib/utils";
import { InvestigationResultsSkeleton } from "./investigation-results";
import { ProvenanceLabel } from "./workspace-ui";

const GROUP_NOTES: Record<CompareRow["group"], string | null> = {
  Overview: null,
  "ARGUS claims": "What ARGUS asserted. Correctness is under Evaluation.",
  Evaluation: "Scored after the run against the scenario's known fault.",
  Grounding: "Structural validity of citations (V2) and, where assessed, semantic support for the mechanism claim (V3).",
  Evidence: "Counts from the accepted multi-scenario comparison artifact.",
};

/**
 * Side-by-side comparison of two accepted investigations. Limited to the
 * accepted replay corpus on purpose: only those carry evaluated causal
 * dimensions and grounding verdicts, so a live run would be a column of
 * "unavailable" rows rather than a comparison.
 */
export function CompareView() {
  const hasMounted = useHasMounted();
  const corpus = useIncidentCorpus();
  const scenarios = useMultiScenarioComparison();
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();

  const entries = useMemo(() => corpus.results.flatMap((result) => (result.status === "available" ? [result.entry] : [])), [corpus.results]);
  const ids = entries.map((entry) => entry.incidentId);
  const fallbackA = ids[ids.length - 2] ?? ids[0] ?? null;
  const fallbackB = ids[ids.length - 1] ?? null;
  const aId = ids.includes(searchParams.get("a") ?? "") ? searchParams.get("a")! : fallbackA;
  const bId = ids.includes(searchParams.get("b") ?? "") ? searchParams.get("b")! : fallbackB;

  const summaries = useQueries({
    queries: [aId, bId].map((id) => ({
      queryKey: ["showcase", "summary", id],
      queryFn: () => getShowcaseSummary(id!),
      enabled: Boolean(id),
      staleTime: Infinity,
    })),
  });

  const setPair = (a: string | null, b: string | null) => {
    const params = new URLSearchParams();
    if (a) params.set("a", a);
    if (b) params.set("b", b);
    if (showDifferencesOnly) params.set("diff", "1");
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
  };

  // Local state so the control responds immediately; the URL mirrors it.
  const [showDifferencesOnly, setShowDifferencesOnly] = useState(() => searchParams.get("diff") === "1");

  if (!hasMounted || corpus.isLoading) return <InvestigationResultsSkeleton rows={6} />;
  if (corpus.isError || entries.length < 2) {
    return <UnavailableState reason="At least two accepted replays are needed to compare, and the accepted corpus could not be loaded." />;
  }

  const entryA = entries.find((entry) => entry.incidentId === aId)!;
  const entryB = entries.find((entry) => entry.incidentId === bId)!;
  const sideA: CompareSide = { entry: entryA, summary: summaries[0]?.data, scenario: scenarios.data?.entries.find((entry) => entry.incident_id === aId) };
  const sideB: CompareSide = { entry: entryB, summary: summaries[1]?.data, scenario: scenarios.data?.entries.find((entry) => entry.incident_id === bId) };
  const rows = buildCompareRows(sideA, sideB);
  const differing = rows.filter((row) => row.differs).length;
  const visibleRows = showDifferencesOnly ? rows.filter((row) => row.differs) : rows;
  const groups = Array.from(new Set(visibleRows.map((row) => row.group)));

  const toggleDiff = () => {
    const next = !showDifferencesOnly;
    setShowDifferencesOnly(next);
    const params = new URLSearchParams(window.location.search);
    if (next) params.set("diff", "1");
    else params.delete("diff");
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
  };

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-3 rounded-lg border border-rule-standard bg-surface-field p-4 md:flex-row md:items-end">
        <PickSide label="Investigation A" value={aId} entries={entries} disabledId={bId} onChange={(value) => setPair(value, bId)} />
        <Button variant="outline" size="icon" aria-label="Swap A and B" className="self-start md:self-end" onClick={() => setPair(bId, aId)}>
          <ArrowLeftRight aria-hidden />
        </Button>
        <PickSide label="Investigation B" value={bId} entries={entries} disabledId={aId} onChange={(value) => setPair(aId, value)} />
        <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-text-secondary md:ml-auto md:pb-2">
          <input type="checkbox" checked={showDifferencesOnly} onChange={toggleDiff} className="size-3.5 accent-[var(--text-primary)]" />
          Differences only <span className="font-mono text-text-muted">({differing})</span>
        </label>
      </div>

      <div className="overflow-x-auto rounded-lg border border-rule-standard bg-surface-field">
        <table className="w-full min-w-[38rem] border-collapse text-left text-sm">
          <caption className="sr-only">
            Comparison of {aId} and {bId}
          </caption>
          <thead>
            <tr className="border-b border-rule-standard">
              <th scope="col" className="w-[26%] px-4 py-3 align-bottom font-mono text-[0.625rem] font-medium uppercase tracking-[0.12em] text-text-muted">
                Field
              </th>
              <SideHeader entry={entryA} letter="A" />
              <SideHeader entry={entryB} letter="B" />
            </tr>
          </thead>
          <tbody>
            {groups.map((group) => (
              <Fragment key={group}>
                <tr className="border-b border-rule-quiet bg-surface-annotation">
                  <th scope="rowgroup" colSpan={3} className="px-4 py-2 text-left">
                    <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <span className="font-mono text-[0.6875rem] font-medium uppercase tracking-[0.12em] text-text-secondary">{group}</span>
                      {group === "ARGUS claims" ? <ProvenanceLabel kind="model" /> : group === "Evaluation" ? <ProvenanceLabel kind="evaluator" /> : null}
                      {GROUP_NOTES[group] ? <span className="text-[0.6875rem] font-normal text-text-muted">{GROUP_NOTES[group]}</span> : null}
                    </span>
                  </th>
                </tr>
                {visibleRows
                  .filter((row) => row.group === group)
                  .map((row) => (
                    <tr key={`${group}-${row.label}`} className="border-b border-rule-quiet align-top last:border-b-0">
                      <th scope="row" className={cn("px-4 py-2.5 text-xs font-normal text-text-secondary", row.differs && "shadow-[inset_2px_0_0_var(--rule-emphasized)]")}>
                        <span className="flex items-center gap-2">
                          {row.label}
                          {row.differs ? (
                            <span className="font-mono text-[0.625rem] text-text-muted" title="Values differ">
                              ≠
                            </span>
                          ) : null}
                        </span>
                      </th>
                      <Cell value={row.a} tone={row.tone?.a ?? null} />
                      <Cell value={row.b} tone={row.tone?.b ?? null} />
                    </tr>
                  ))}
              </Fragment>
            ))}
            {visibleRows.length === 0 ? (
              <tr>
                <td colSpan={3} className="px-4 py-8 text-center text-sm text-text-muted">
                  These two investigations do not differ on any compared field.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PickSide({
  label,
  value,
  entries,
  disabledId,
  onChange,
}: {
  label: string;
  value: string | null;
  entries: IncidentCorpusEntry[];
  disabledId: string | null;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex min-w-0 flex-1 flex-col gap-1.5">
      <span className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted">{label}</span>
      <select
        value={value ?? ""}
        onChange={(event) => onChange(event.target.value)}
        className="h-9 w-full min-w-0 rounded-md border border-rule-standard bg-surface-annotation px-2.5 text-sm text-text-primary transition-colors hover:border-rule-emphasized focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
      >
        {entries.map((entry) => (
          <option key={entry.incidentId} value={entry.incidentId} disabled={entry.incidentId === disabledId}>
            {entry.title}
          </option>
        ))}
      </select>
    </label>
  );
}

function SideHeader({ entry, letter }: { entry: IncidentCorpusEntry; letter: "A" | "B" }) {
  return (
    <th scope="col" className="w-[37%] px-4 py-3 align-top font-normal">
      <span className="flex flex-col gap-1">
        <span className="flex items-center gap-2">
          <span className="inline-flex size-5 items-center justify-center rounded-sm border border-rule-emphasized font-mono text-[0.625rem] text-text-secondary">{letter}</span>
          <span className="font-mono text-xs text-text-muted">{entry.incidentId}</span>
        </span>
        <span className="text-sm font-medium leading-snug text-text-primary">{entry.title.replace(/^REAL-INC-\d+:\s*/, "")}</span>
        <Link
          href={`${entry.theaterHref}?view=report`}
          className="inline-flex w-fit items-center gap-1 text-xs text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
        >
          Open report <ArrowUpRight aria-hidden className="size-3" />
        </Link>
      </span>
    </th>
  );
}

function Cell({ value, tone }: { value: string | null; tone: "good" | "bad" | null }) {
  return (
    <td className="px-4 py-2.5 align-top">
      {value === null ? (
        <span className="text-xs text-text-muted">Not recorded</span>
      ) : (
        <span
          className={cn(
            "break-words text-sm",
            tone === "good" ? "text-semantic-supported" : tone === "bad" ? "text-semantic-failed" : "text-text-primary",
          )}
        >
          {value}
        </span>
      )}
    </td>
  );
}
