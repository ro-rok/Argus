"use client";

/** D: configurations and models side by side on the frozen held-out cases. */
import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { EmptyState, ErrorState, LoadingState } from "@/components/primitives/states";
import {
  CELL_LABELS, CONFIG_LABELS, aggregate, cellKind, columns, loadScores, parseRunId, rowsOf,
  type CellKind, type Column, type Rate, type ScoreRow, type Scores,
} from "@/lib/design-preview/evaluation";
import { cn } from "@/lib/utils";
import { Heading } from "./parts";
import { PreviewShell } from "./shell";

const CELL_RULE: Record<CellKind, string> = {
  right: "border-semantic-supported",
  wrong: "border-semantic-failed",
  abstained: "border-semantic-insufficient",
  failed: "border-semantic-failed",
  not_run: "border-semantic-unavailable",
};
const categoryLabel = (category: string | null) =>
  category ? category.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()) : "Uncategorised";

const fraction = ({ count, of }: Rate) => (of ? `${count} of ${of}` : "none apply");
const METRICS: { label: string; better: "higher" | "lower" | null; value: (a: ReturnType<typeof aggregate>) => string }[] = [
  { label: "Right root service", better: "higher", value: (a) => fraction(a.rootCause) },
  { label: "Right mechanism", better: "higher", value: (a) => fraction(a.mechanism) },
  { label: "Right, with supporting evidence", better: "higher", value: (a) => fraction(a.supported) },
  { label: "Unsupported claims", better: "lower", value: (a) => fraction(a.unsupportedClaims) },
  { label: "Claims the rules leave to judgment", better: null, value: (a) => String(a.needsJudgment) },
  { label: "Causal claims the judge accepted", better: "higher", value: (a) => (a.judged.of ? fraction(a.judged) : "not judged") },
  { label: "Healthy cases blamed", better: "lower", value: (a) => fraction(a.falsePositives) },
  { label: "Abstained when it should", better: "higher", value: (a) => fraction(a.abstainedRightly) },
  { label: "Abstained when it should not", better: "lower", value: (a) => fraction(a.abstainedWrongly) },
  { label: "Confident and wrong", better: "lower", value: (a) => fraction(a.confidentAndWrong) },
  { label: "Tool calls that completed", better: "higher", value: (a) => fraction(a.completedCalls) },
  { label: "Model calls", better: "lower", value: (a) => String(a.modelCalls) },
  { label: "Tokens", better: "lower", value: (a) => a.tokens.toLocaleString("en-US") },
  { label: "Estimated cost", better: "lower", value: (a) => `$${a.costUsd.toFixed(4)}` },
  { label: "Mean seconds per case", better: "lower", value: (a) => (a.meanSeconds === null ? "none" : a.meanSeconds.toFixed(1)) },
];

function Detail({ row, caseName, column, scores }: { row: ScoreRow | undefined; caseName: string; column: Column; scores: Scores }) {
  const info = scores.cases.find((c) => c.case === caseName);
  const failure = scores.failures.find((f) => f.case === caseName && f.diagnosis_id.startsWith(`${column.config.toLowerCase()}-${column.model}-`));
  const rows: [string, string][] = row
    ? [
        ["Expected", row.expected_outcome === "no_fault" ? "no fault" : `${row.expected_component}${row.expected_outcome === "abstain" ? ", with too little evidence to confirm it" : ""}`],
        ["Asserted", row.asserted_component ?? "no cause"],
        ["Mechanism", row.asserted_mechanism ?? "not stated"],
        ["Outcome", row.status?.replace(/_/g, " ") ?? "the earlier investigation reports none"],
        ["Claims unsupported", `${row.claims_unsupported} of ${row.claims_asserted}`],
        ["Calls", `${row.model_calls} model, ${row.tool_calls} tool`],
        ["Tokens", `${row.input_tokens.toLocaleString("en-US")} in, ${row.output_tokens.toLocaleString("en-US")} out`],
        ["Cost and time", `$${row.estimated_cost_usd.toFixed(5)}, ${row.duration_seconds?.toFixed(1) ?? "?"} s`],
        ["Run", `${row.diagnosis_id}, ${row.started_at?.slice(0, 19) ?? "time not recorded"}`],
        ["Prompt", row.prompt_version ?? "not recorded"],
        ["Models", row.models.join(", ")],
      ]
    : [["Result", failure ? `${failure.error}: ${failure.detail}` : "This combination was not run."]];
  return (
    <section aria-label="Selected result" aria-live="polite" className="min-w-0 rounded-lg border border-rule-standard bg-surface-inspector p-3">
      <Heading>{caseName} · {CONFIG_LABELS[column.config]} · {column.model}</Heading>
      <dl className="mt-2 grid gap-x-3 gap-y-1 text-xs sm:grid-cols-[9rem_minmax(0,1fr)]">
        {[...rows, ["Input", `${info?.origin === "simulated" ? "simulated telemetry" : "real capture"}, manifest ${info?.manifest_sha256.slice(0, 12) ?? "?"}`] as [string, string]].map(
          ([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-text-muted">{label}</dt>
              <dd className="break-words text-text-primary">{value}</dd>
            </div>
          ),
        )}
      </dl>
    </section>
  );
}

function Workbench({ scores }: { scores: Scores }) {
  const router = useRouter();
  const params = useSearchParams();
  const all = columns(scores);
  const models = [...new Set(all.map((c) => c.model))];
  const model = params.get("model");
  const shownModels = models.includes(model ?? "") ? [model!] : models;
  const shown = all.filter((c) => shownModels.includes(c.model));
  const [picked, setPicked] = useState<{ case: string; column: string } | null>(null);
  const [onlyDisagreements, setOnlyDisagreements] = useState(false);
  const byColumn = new Map(shown.map((c) => [c.id, new Map(rowsOf(scores, c).map((r) => [r.case, r]))]));
  const failed = (name: string, column: Column) =>
    scores.failures.some((f) => f.case === name && f.diagnosis_id === `${column.config.toLowerCase()}-${column.model}-1`);
  const kind = (name: string, column: Column) => cellKind(byColumn.get(column.id)?.get(name), failed(name, column));
  const cases = scores.cases.filter((c) => !onlyDisagreements || new Set(shown.map((column) => kind(c.case, column))).size > 1);
  const selected = picked && shown.find((c) => c.id === picked.column);
  const repeats = scores.runs.filter((r) => (parseRunId(r.diagnosis_id)?.repeat ?? 1) > 1);

  return (
    <div className="flex min-w-0 flex-col gap-5">
      <header>
        <h1 className="text-xl font-semibold text-text-primary">Evaluation workbench</h1>
        <p className="max-w-[80ch] text-sm text-text-secondary">
          {scores.cases.length} held-out cases, frozen with the scoring rules before diagnosis was changed. All are simulated
          telemetry. Every count below comes from recorded runs; samples this small show behaviour, not rates.
        </p>
      </header>
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-1.5 text-xs text-text-muted">
          Model
          <select
            value={shownModels.length === 1 ? shownModels[0] : ""}
            onChange={(e) => router.replace(`/design-preview/workbench${e.target.value ? `?model=${encodeURIComponent(e.target.value)}` : ""}`, { scroll: false })}
            className="rounded-sm border border-rule-standard bg-surface-field px-2 py-1 font-mono text-xs text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
          >
            <option value="">All models</option>
            {models.map((m) => <option key={m}>{m}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-1.5 text-xs text-text-secondary">
          <input type="checkbox" checked={onlyDisagreements} onChange={(e) => setOnlyDisagreements(e.target.checked)} />
          Show only disagreements
        </label>
      </div>

      <section aria-label="Case by configuration" className="min-w-0 overflow-x-auto">
        <table className="w-full border-collapse text-xs">
          <thead>
            <tr className="border-b border-rule-standard text-left text-text-muted">
              <th className="py-1 pr-3 font-medium">Case</th>
              {shown.map((c) => (
                <th key={c.id} className="py-1 pr-3 font-medium">
                  {c.config}<span className="block font-mono">{c.model}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {cases.map((c) => (
              <tr key={c.case} className="border-b border-rule-quiet">
                <th scope="row" className="py-1 pr-3 text-left font-normal">
                  <span className="font-mono text-text-primary">{c.case}</span>
                  <span className="block text-text-muted">{categoryLabel(c.category)}</span>
                </th>
                {shown.map((column) => {
                  const result = kind(c.case, column);
                  const row = byColumn.get(column.id)?.get(c.case);
                  return (
                    <td key={column.id} className="py-1 pr-3">
                      <button
                        type="button"
                        aria-pressed={picked?.case === c.case && picked.column === column.id}
                        onClick={() => setPicked({ case: c.case, column: column.id })}
                        className={cn("w-full min-w-28 border-l-2 px-2 py-1 text-left hover:bg-surface-hover aria-pressed:bg-surface-selected focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring", CELL_RULE[result])}
                      >
                        <span className="text-text-primary"><span aria-hidden="true">{CELL_LABELS[result].symbol} </span>{CELL_LABELS[result].label}</span>
                        <span className="block font-mono text-text-muted">{row?.asserted_component?.replace("-service", "") ?? (row ? "no cause" : "")}</span>
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {!cases.length ? <p className="py-4 text-sm text-text-muted">Every shown column agrees on every case.</p> : null}
      </section>

      {selected && picked ? (
        <Detail row={byColumn.get(selected.id)?.get(picked.case)} caseName={picked.case} column={selected} scores={scores} />
      ) : (
        <p className="text-xs text-text-muted">Select a cell to see what that run asserted, what it cost and what produced it.</p>
      )}

      <section aria-label="Totals" className="min-w-0 overflow-x-auto">
        <Heading>Totals</Heading>
        <table className="mt-1 w-full border-collapse text-xs">
          <thead>
            <tr className="border-b border-rule-standard text-left text-text-muted">
              <th className="py-1 pr-3 font-medium">Measure</th>
              {shown.map((c) => (
                <th key={c.id} className="py-1 pr-3 font-medium">
                  {c.config}<span className="block font-mono">{c.model}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr className="border-b border-rule-quiet">
              <th scope="row" className="py-1 pr-3 text-left font-normal text-text-secondary">Cases run</th>
              {shown.map((c) => <td key={c.id} className="py-1 pr-3 font-mono text-text-primary">{rowsOf(scores, c).length} of {scores.cases.length}</td>)}
            </tr>
            {METRICS.map((metric) => (
              <tr key={metric.label} className="border-b border-rule-quiet">
                <th scope="row" className="py-1 pr-3 text-left font-normal text-text-secondary">
                  {metric.label}
                  {metric.better ? <span className="text-text-muted"> ({metric.better} is better)</span> : null}
                </th>
                {shown.map((c) => <td key={c.id} className="py-1 pr-3 font-mono text-text-primary">{metric.value(aggregate(rowsOf(scores, c)))}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section aria-label="Reading these numbers" className="max-w-[80ch] text-xs text-text-muted">
        <p>
          Configuration A and B see the same bundles with the same tools and are scored by the same code. Compare columns of one
          model to see the effect of the investigation design; compare models within one configuration to see the effect of the
          model. The judge is a separate, optional model call (gpt-6.1-terra, escalating to gpt-6.2-sol) from the same
          vendor as the GPT models judged, so treat its column as weaker evidence than the rest. {repeats.length ? `${repeats.length} repeated runs are stored and not counted above.` : "No case was repeated."}
          {" "}{scores.failures.length ? `${scores.failures.length} attempts failed to produce a run and are listed in their cells.` : ""}
        </p>
      </section>
    </div>
  );
}

function Loaded() {
  const scores = useQuery({ queryKey: ["heldout-scores"], queryFn: loadScores, staleTime: Infinity });
  if (scores.isPending) return <LoadingState label="Loading evaluation results" />;
  if (scores.isError) return <ErrorState title="The evaluation results did not load" description={scores.error.message} />;
  if (!scores.data.runs.length) return <EmptyState title="No held-out run is recorded yet" />;
  return <Workbench scores={scores.data} />;
}

/** The workbench compares cases, so it has no experiment picker of its own. */
export function EvaluationWorkbench() {
  return <PreviewShell design="workbench">{() => <Loaded />}</PreviewShell>;
}
