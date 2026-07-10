import { CardTitle } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import type { Maybe, NodePresentation } from "@/lib/investigation/projection-types";
import { cn } from "@/lib/utils";

const NODE_STATUS_TO_DESIGN_STATUS: Record<NodePresentation["status"], string> = {
  pending: "not_assessable",
  running: "running",
  completed: "completed",
  failed: "failed",
  skipped: "skipped",
};

export function NodeGraphPanel({ nodes, currentNodeName, className }: { nodes: Maybe<NodePresentation[]>; currentNodeName: string | null; className?: string }) {
  if (!nodes.available) {
    return (
      <div className={className}>
        <CardTitle className="mb-3">Execution graph</CardTitle>
        <UnavailableState reason={nodes.reason} />
      </div>
    );
  }

  return (
    <div className={className}>
      <CardTitle className="mb-3">Execution graph</CardTitle>
      <ol className="flex flex-col gap-1" aria-label="Investigation graph nodes">
        {nodes.value.map((node) => (
          <li
            key={node.name}
            className={cn(
              "flex items-center justify-between gap-3 rounded-md border px-3 py-1.5",
              node.name === currentNodeName ? "border-border-strong bg-surface" : "border-transparent",
            )}
          >
            <span className="font-mono text-sm text-text-secondary">
              {node.name.replace(/_/g, " ")}
              {node.startCount > 1 ? <span className="ml-1.5 text-xs text-text-muted">x{node.startCount}</span> : null}
            </span>
            <StatusBadge status={NODE_STATUS_TO_DESIGN_STATUS[node.status]} />
          </li>
        ))}
      </ol>
    </div>
  );
}
