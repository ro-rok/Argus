import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type MetadataLabelProps = {
  label: string;
  value: ReactNode;
  className?: string;
};

/** A single "key   value" metadata row, e.g. "window   30 min" /
 * "provider   prometheus" -- the compact instrumentation rows inside
 * evidence cards and other technical surfaces (Visual Law 2). */
export function MetadataLabel({ label, value, className }: MetadataLabelProps) {
  return (
    <div className={cn("flex items-baseline justify-between gap-3 font-mono text-xs", className)}>
      <span className="text-text-muted inline-block first-letter:uppercase">{label}</span>
      <span className="text-text-secondary">{value}</span>
    </div>
  );
}
