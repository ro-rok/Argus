import { VERDICT_LABELS, type Verdict } from "@/lib/experiments/types";
import { cn } from "@/lib/utils";

const STYLE: Record<Verdict, { symbol: string; rule: string }> = {
  supported: { symbol: "✓", rule: "border-semantic-supported" },
  unsupported: { symbol: "✕", rule: "border-semantic-insufficient" },
  contradicted: { symbol: "✕✕", rule: "border-semantic-failed" },
  insufficient_evidence: { symbol: "∅", rule: "border-semantic-insufficient" },
  needs_semantic_judgment: { symbol: "?", rule: "border-semantic-context" },
};

/** A verdict as a word and a symbol; the coloured rule is secondary. */
export function VerdictMark({ verdict }: { verdict: Verdict }) {
  const style = STYLE[verdict] ?? STYLE.needs_semantic_judgment;
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1.5 border-l-2 pl-2 text-xs font-medium text-text-primary", style.rule)}>
      <span aria-hidden="true">{style.symbol}</span>
      {VERDICT_LABELS[verdict] ?? verdict}
    </span>
  );
}

export const fieldLabel = (field: string) => field.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
