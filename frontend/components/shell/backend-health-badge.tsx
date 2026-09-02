"use client";

import { useBackendHealth, type BackendHealthState } from "@/lib/hooks/use-backend-health";
import { SEMANTIC_ROLE_CLASSES, type SemanticRole } from "@/lib/design/semantics";
import { ResolveStatusBadge, StatusPulseDot } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";

const HEALTH_LABEL: Record<BackendHealthState, string> = {
  checking: "Checking",
  live: "Live",
  waking: "Waking",
  unavailable: "Unavailable",
  unknown: "Unknown",
};

const HEALTH_ROLE: Record<BackendHealthState, SemanticRole> = {
  live: "supported",
  checking: "insufficient",
  waking: "insufficient",
  unavailable: "unavailable",
  unknown: "unavailable",
};

/**
 * Reuses the same seven-role semantic palette as evidence status (Visual
 * Law 4 centralization) for a distinct, small "platform liveness"
 * vocabulary -- live/checking/waking/unavailable/unknown. Never fabricates
 * subsystem (Mongo/Redis/provider) health; this only reflects whether the
 * API process answered an HTTP request. See app/api/health/route.ts.
 *
 * Never blocks page render -- `useBackendHealth()` is a background query,
 * and this component starts in "checking" without waiting on anything.
 */
export function BackendHealthBadge({ className }: { className?: string }) {
  const { state } = useBackendHealth();
  const role = HEALTH_ROLE[state];
  const roleClasses = SEMANTIC_ROLE_CLASSES[role];
  const active = state === "checking" || state === "waking";

  return (
    <ResolveStatusBadge motionKey={state} className={className}>
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-md border-l-2 px-2 py-0.5 font-mono text-meta",
          roleClasses.bg,
          roleClasses.border,
          roleClasses.text,
        )}
      >
        <StatusPulseDot active={active} className={cn("size-1.5 rounded-full", roleClasses.dot)} />
        Backend&nbsp;{HEALTH_LABEL[state]}
      </span>
    </ResolveStatusBadge>
  );
}
