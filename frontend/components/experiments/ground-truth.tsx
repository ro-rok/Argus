"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { GroundTruth } from "@/lib/experiments/types";

/** Nothing about the cause is loaded until the viewer asks for it. */
export function GroundTruthReveal({
  truth,
  load,
  onReveal,
}: {
  truth: GroundTruth | null;
  load: () => Promise<GroundTruth>;
  onReveal: (truth: GroundTruth) => void;
}) {
  const [failed, setFailed] = useState(false);

  if (!truth) {
    return (
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="outline" size="sm" onClick={() => load().then(onReveal, () => setFailed(true))}>
          Reveal ground truth
        </Button>
        <p className="text-xs text-text-muted">
          {failed ? "Ground truth could not be loaded." : "The injected cause is hidden so you can judge the evidence first."}
        </p>
      </div>
    );
  }
  return (
    <section aria-label="Ground truth" className="border-l-2 border-semantic-human bg-surface-annotation py-2 pr-3 pl-4">
      <h2 className="text-xs text-text-muted">Ground truth</h2>
      <p className="mt-1 text-sm text-text-primary">{truth.mechanism_summary}</p>
      <p className="mt-1 font-mono text-xs text-text-secondary">
        root cause: {truth.expected_root_cause_component ?? "none"} · symptom: {truth.expected_symptom_component}
      </p>
    </section>
  );
}
