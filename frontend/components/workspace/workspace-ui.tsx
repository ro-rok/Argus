"use client";

import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { Search, X } from "lucide-react";
import { MetaLabel } from "@/components/primitives/typography";
import { SEMANTIC_ROLE_CLASSES } from "@/lib/design/semantics";
import type { InvestigationSource } from "@/lib/workspace/investigation-index";
import { cn } from "@/lib/utils";

/**
 * Small shared building blocks for the dashboard, search, evidence, and
 * report surfaces. They compose the existing ARGUS tokens (rules, surfaces,
 * the frozen semantic palette) and add no new colour meaning: semantic hues
 * appear only where the thing shown actually carries that meaning.
 */

/** A bordered working region with a compact header row. */
export function Panel({
  title,
  description,
  count,
  actions,
  children,
  className,
  bodyClassName,
  id,
  "aria-label": ariaLabel,
}: {
  title: string;
  description?: ReactNode;
  count?: number | string | null;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
  id?: string;
  "aria-label"?: string;
}) {
  return (
    <section id={id} aria-label={ariaLabel ?? title} className={cn("min-w-0 rounded-lg border border-rule-standard bg-surface-field", className)}>
      <div className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-rule-quiet px-4 py-2.5">
        <div className="flex min-w-0 items-baseline gap-2">
          <h2 className="text-sm font-medium text-text-primary">{title}</h2>
          {count !== undefined && count !== null ? (
            <span className="font-mono text-xs tabular-nums text-text-muted">{count}</span>
          ) : null}
        </div>
        {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
        {description ? <p className="w-full text-xs leading-relaxed text-text-muted">{description}</p> : null}
      </div>
      <div className={cn("min-w-0", bodyClassName)}>{children}</div>
    </section>
  );
}

/** A definition list of label/value rows. Labels are mono metadata. */
export function KeyValueList({
  rows,
  className,
  layout = "stacked",
}: {
  rows: { label: string; value: ReactNode; mono?: boolean }[];
  className?: string;
  /** "stacked" puts the label above the value; "inline" uses two columns. */
  layout?: "stacked" | "inline";
}) {
  return (
    <dl className={cn(layout === "inline" ? "grid grid-cols-[minmax(7rem,auto)_minmax(0,1fr)] gap-x-4 gap-y-2" : "flex flex-col gap-3", className)}>
      {rows.map((row) => (
        <div key={row.label} className={layout === "inline" ? "contents" : "flex min-w-0 flex-col gap-1"}>
          <dt className="font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-text-muted">{row.label}</dt>
          <dd className={cn("min-w-0 break-words text-sm text-text-primary", row.mono && "font-mono text-xs text-text-secondary")}>{row.value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Live vs. accepted replay. Neutral styling on purpose: the source of a
 * record is provenance, not a semantic verdict. */
export function SourceTag({ source, className }: { source: InvestigationSource; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded-sm border px-1.5 py-px font-mono text-[0.625rem] uppercase tracking-[0.1em]",
        source === "live" ? "border-rule-emphasized text-text-primary" : "border-rule-standard text-text-muted",
        className,
      )}
    >
      {source === "live" ? "Live" : "Replay"}
    </span>
  );
}

const EVIDENCE_KIND_META = {
  tool_observation: { role: "observation", label: "Tool observation" },
  retrieved_context: { role: "context", label: "Retrieved context" },
} as const;

/** The two evidence kinds keep their frozen semantic colours (cyan
 * observation, violet context) plus a text label, so the distinction never
 * depends on colour alone. */
export function EvidenceKindTag({ kind, className }: { kind: keyof typeof EVIDENCE_KIND_META; className?: string }) {
  const meta = EVIDENCE_KIND_META[kind];
  const classes = SEMANTIC_ROLE_CLASSES[meta.role];
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1.5 font-mono text-[0.625rem] uppercase tracking-[0.1em]", classes.text, className)}>
      <span aria-hidden className={cn("size-1.5", kind === "tool_observation" ? "rounded-[1px]" : "rounded-full", classes.dot)} />
      {meta.label}
    </span>
  );
}

/** Accessible single-select segmented control (radiogroup semantics, roving
 * focus with arrow keys / Home / End). */
export function SegmentedControl<T extends string>({
  label,
  value,
  options,
  onChange,
  className,
}: {
  label: string;
  value: T;
  options: { value: T; label: string; count?: number | null }[];
  onChange: (value: T) => void;
  className?: string;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  function onKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let next = -1;
    if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (index + 1) % options.length;
    else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (index - 1 + options.length) % options.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = options.length - 1;
    if (next < 0) return;
    event.preventDefault();
    onChange(options[next].value);
    refs.current[next]?.focus();
  }

  return (
    <div role="radiogroup" aria-label={label} className={cn("inline-flex max-w-full flex-wrap gap-0.5 rounded-md border border-rule-standard bg-surface-annotation p-0.5", className)}>
      {options.map((option, index) => {
        const selected = option.value === value;
        return (
          <button
            key={option.value}
            ref={(node) => {
              refs.current[index] = node;
            }}
            type="button"
            role="radio"
            aria-checked={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(option.value)}
            onKeyDown={(event) => onKeyDown(event, index)}
            className={cn(
              "inline-flex h-7 items-center gap-1.5 rounded-[5px] px-2.5 text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
              selected ? "bg-surface-selected text-text-primary shadow-subtle" : "text-text-muted hover:bg-surface-hover hover:text-text-secondary",
            )}
          >
            {option.label}
            {option.count !== undefined && option.count !== null ? (
              <span className={cn("font-mono tabular-nums", selected ? "text-text-secondary" : "text-text-muted")}>{option.count}</span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}

/** Search field with a leading icon, an optional clear button, and an
 * optional keyboard hint. */
export function SearchField({
  value,
  onChange,
  onSubmit,
  placeholder,
  label,
  inputRef,
  className,
  hint,
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit?: (value: string) => void;
  placeholder: string;
  /** Accessible name. */
  label: string;
  inputRef?: React.Ref<HTMLInputElement>;
  className?: string;
  hint?: string;
}) {
  return (
    <div className={cn("group relative flex min-w-0 items-center", className)}>
      <Search aria-hidden className="pointer-events-none absolute left-3 size-4 text-text-muted transition-colors group-focus-within:text-text-secondary" />
      <input
        ref={inputRef}
        type="search"
        aria-label={label}
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter") onSubmit?.(value);
          if (event.key === "Escape" && value) {
            event.preventDefault();
            onChange("");
          }
        }}
        className="h-10 w-full min-w-0 rounded-md border border-rule-standard bg-surface-annotation pl-9 pr-20 text-sm text-text-primary placeholder:text-text-muted transition-colors hover:border-rule-emphasized focus-visible:border-rule-emphasized focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring/60 [&::-webkit-search-cancel-button]:hidden"
      />
      <div className="absolute right-2 flex items-center gap-1.5">
        {value ? (
          <button
            type="button"
            onClick={() => onChange("")}
            aria-label="Clear search"
            className="inline-flex size-6 items-center justify-center rounded-sm text-text-muted hover:bg-surface-hover hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
          >
            <X className="size-3.5" aria-hidden />
          </button>
        ) : null}
        {hint ? (
          <kbd className="hidden rounded-sm border border-rule-standard px-1.5 py-px font-mono text-[0.625rem] text-text-muted sm:inline">{hint}</kbd>
        ) : null}
      </div>
    </div>
  );
}

/** Numbered section heading used by document-shaped surfaces (report). */
export function NumberedHeading({ index, title, id, children }: { index: number; title: string; id?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-rule-standard pb-2">
      <h2 id={id} className="flex items-baseline gap-3 text-base font-medium text-text-primary">
        <span className="font-mono text-xs tabular-nums text-text-muted">{String(index).padStart(2, "0")}</span>
        {title}
      </h2>
      {children}
    </div>
  );
}

/** A compact provenance strip: "Observed fact" vs. "Model interpretation"
 * vs. "Evaluator result" vs. "Human decision". Text first; the rule colour
 * restates the semantic role only where one genuinely applies. */
export function ProvenanceLabel({
  kind,
  className,
}: {
  kind: "observed" | "retrieved" | "model" | "evaluator" | "human";
  className?: string;
}) {
  const meta = {
    observed: { label: "Observed fact", rule: "border-semantic-observation" },
    retrieved: { label: "Retrieved context", rule: "border-semantic-context" },
    model: { label: "Model interpretation", rule: "border-rule-emphasized" },
    evaluator: { label: "Evaluator result", rule: "border-rule-emphasized" },
    human: { label: "Human decision", rule: "border-semantic-human" },
  }[kind];
  return (
    <MetaLabel as="span" className={cn("inline-block border-l-2 pl-2 text-[0.625rem] text-text-secondary", meta.rule, className)}>
      {meta.label}
    </MetaLabel>
  );
}
