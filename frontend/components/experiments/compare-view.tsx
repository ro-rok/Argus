"use client";

import { useQueries } from "@tanstack/react-query";
import { DataTable, Th } from "@/components/primitives/data-table";
import { LoadingState } from "@/components/primitives/states";
import { loadDiagnosis } from "@/lib/experiments/load";
import type { DiagnosisSummary } from "@/lib/experiments/types";
import { VerdictMark, fieldLabel } from "./verdict";

/** Runs side by side on the same evidence. */
export function CompareView({
  experimentId,
  summaries,
  revealed,
}: {
  experimentId: string;
  summaries: DiagnosisSummary[];
  revealed: boolean;
}) {
  const results = useQueries({
    queries: summaries.map((s) => ({
      queryKey: ["experiment-diagnosis", experimentId, s.id],
      queryFn: () => loadDiagnosis(experimentId, s.id, { semantic: s.hasSemantic, judgeRequest: s.hasJudgeRequest }),
      staleTime: Infinity,
    })),
  });
  if (results.some((r) => r.isPending)) return <LoadingState label="Loading runs" />;
  const fields = [...new Set(results.flatMap((r) => r.data?.audit.claims.map((c) => c.field) ?? []))];
  const rows: [string, (s: DiagnosisSummary) => string][] = [
    ["Model", (s) => s.models],
    ["Prompt", (s) => s.promptVersion],
    ["Root cause named", (s) => (revealed ? s.rootCauseOutcome.replace(/_/g, " ") : "reveal ground truth to see")],
    ["Tool calls", (s) => String(s.toolCalls)],
    ["Estimated cost", (s) => (s.costUsd === null ? "not captured" : `$${s.costUsd.toFixed(4)}`)],
    ["Duration", (s) => (s.durationSeconds === null ? "not captured" : `${s.durationSeconds.toFixed(0)} s`)],
  ];

  return (
    <DataTable
      caption="Comparison of investigation runs"
      minWidth={200 + summaries.length * 240}
      head={[<Th key="">Measure</Th>, ...summaries.map((s) => <Th key={s.id} className="font-mono">{s.id}</Th>)]}
    >
      {rows.map(([label, value]) => (
        <tr key={label} className="border-b border-rule-quiet align-top">
          <th scope="row" className="py-1.5 pr-3 text-left text-xs font-normal text-text-muted">{label}</th>
          {summaries.map((s) => (
            <td key={s.id} className="py-1.5 pr-3 font-mono text-xs break-words text-text-primary">{value(s)}</td>
          ))}
        </tr>
      ))}
      {fields.map((field) => (
        <tr key={field} className="border-b border-rule-quiet align-top">
          <th scope="row" className="py-2 pr-3 text-left text-xs font-normal text-text-muted">{fieldLabel(field)}</th>
          {results.map((result, i) => {
            const claim = result.data?.audit.claims.find((c) => c.field === field);
            return (
              <td key={summaries[i].id} className="py-2 pr-3 text-xs text-text-secondary">
                {claim ? (
                  <div className="flex flex-col items-start gap-1">
                    <VerdictMark verdict={claim.verdict} />
                    <span className="break-words">{claim.value}</span>
                  </div>
                ) : (
                  "not claimed"
                )}
              </td>
            );
          })}
        </tr>
      ))}
    </DataTable>
  );
}
