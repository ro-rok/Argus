/** The published held-out scores (`ARGUS_HELDOUT_V1`), shaped for comparison. */

export interface Rate {
  count: number;
  of: number;
}

export interface ScoreRow {
  case: string;
  diagnosis_id: string;
  mode: "baseline" | "gated";
  models: string[];
  prompt_version: string | null;
  started_at: string | null;
  category: string | null;
  expected_component: string | null;
  expected_outcome: "cause" | "no_fault" | "abstain";
  status: string | null;
  asserted_component: string | null;
  asserted_mechanism: string | null;
  root_cause_correct: boolean | null;
  mechanism_correct: boolean | null;
  evidence_supported: boolean | null;
  healthy_false_positive: boolean | null;
  appropriate_abstention: boolean | null;
  incorrect_abstention: boolean | null;
  confident_and_wrong: boolean;
  claims_asserted: number;
  claims_unsupported: number;
  claims_needing_judgment: number;
  causal_claims_judged: number | null;
  causal_claims_accepted: number | null;
  tool_calls: number;
  tool_calls_completed: number;
  model_calls: number;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number;
  duration_seconds: number | null;
}

export interface Scores {
  protocol: string;
  cases: { case: string; origin: string; category: string | null; manifest_sha256: string; config: Record<string, unknown> | null }[];
  failures: { case: string; diagnosis_id: string; error: string; detail: string; at: string }[];
  runs: ScoreRow[];
}

export async function loadScores(): Promise<Scores> {
  const response = await fetch("/evaluations/heldout.json");
  if (!response.ok) throw new Error(`Request failed (${response.status}).`);
  return response.json() as Promise<Scores>;
}

/** `b-gpt-6-luna-2` is configuration B, model gpt-6-luna, repeat 2. */
export function parseRunId(id: string) {
  const match = /^([ab])-(.+)-(\d+)$/.exec(id);
  return match ? { config: match[1].toUpperCase() as "A" | "B", model: match[2], repeat: Number(match[3]) } : null;
}

export const CONFIG_LABELS = { A: "A: earlier investigation", B: "B: evidence-gated" } as const;

export interface Column {
  id: string;
  config: "A" | "B";
  model: string;
}

/** One column per configuration and model; repeats are reported separately. */
export function columns(scores: Scores): Column[] {
  const found = new Map<string, Column>();
  for (const row of scores.runs) {
    const parsed = parseRunId(row.diagnosis_id);
    if (!parsed || parsed.repeat !== 1) continue;
    const id = `${parsed.config}|${parsed.model}`;
    found.set(id, { id, config: parsed.config, model: parsed.model });
  }
  return [...found.values()].sort((a, b) => a.model.localeCompare(b.model) || a.config.localeCompare(b.config));
}

export function rowsOf(scores: Scores, column: Column, repeat = 1): ScoreRow[] {
  return scores.runs.filter((row) => {
    const parsed = parseRunId(row.diagnosis_id);
    return parsed?.config === column.config && parsed.model === column.model && parsed.repeat === repeat;
  });
}

const rate = (rows: ScoreRow[], key: keyof ScoreRow): Rate => {
  const applicable = rows.filter((row) => row[key] !== null);
  return { count: applicable.filter((row) => row[key]).length, of: applicable.length };
};
const total = (rows: ScoreRow[], key: keyof ScoreRow) => rows.reduce((sum, row) => sum + (Number(row[key]) || 0), 0);

export function aggregate(rows: ScoreRow[]) {
  return {
    runs: rows.length,
    rootCause: rate(rows, "root_cause_correct"),
    mechanism: rate(rows, "mechanism_correct"),
    supported: rate(rows, "evidence_supported"),
    falsePositives: rate(rows, "healthy_false_positive"),
    abstainedRightly: rate(rows, "appropriate_abstention"),
    abstainedWrongly: rate(rows, "incorrect_abstention"),
    confidentAndWrong: rate(rows, "confident_and_wrong"),
    unsupportedClaims: { count: total(rows, "claims_unsupported"), of: total(rows, "claims_asserted") },
    needsJudgment: total(rows, "claims_needing_judgment"),
    judged: { count: total(rows, "causal_claims_accepted"), of: total(rows, "causal_claims_judged") },
    completedCalls: { count: total(rows, "tool_calls_completed"), of: total(rows, "tool_calls") },
    modelCalls: total(rows, "model_calls"),
    tokens: total(rows, "input_tokens") + total(rows, "output_tokens"),
    costUsd: total(rows, "estimated_cost_usd"),
    meanSeconds: rows.length ? total(rows, "duration_seconds") / rows.length : null,
  };
}

export type CellKind = "right" | "wrong" | "abstained" | "failed" | "not_run";

/** What one run did on one case, judged by what that case calls for. */
export function cellKind(row: ScoreRow | undefined, failed: boolean): CellKind {
  if (!row) return failed ? "failed" : "not_run";
  if (row.asserted_component === null) return row.expected_outcome === "cause" ? "abstained" : "right";
  if (row.expected_outcome === "no_fault") return "wrong";
  if (row.asserted_component !== row.expected_component) return "wrong";
  return row.expected_outcome === "abstain" && row.status === "confirmed_cause" ? "wrong" : "right";
}

export const CELL_LABELS: Record<CellKind, { symbol: string; label: string }> = {
  right: { symbol: "✓", label: "right" },
  wrong: { symbol: "✕", label: "wrong" },
  abstained: { symbol: "∅", label: "abstained" },
  failed: { symbol: "!", label: "failed to run" },
  not_run: { symbol: "·", label: "not run" },
};
