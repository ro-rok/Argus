import annotations from "@/lib/contamination.json";

const INCIDENTS: Record<string, string> = annotations.incidents;

/**
 * Discloses that a recorded run's prompt contained part of its answer. Renders
 * nothing for unaffected incidents, so callers can pass any id.
 */
export function ContaminationNotice({ incidentId }: { incidentId: string }) {
  const note = INCIDENTS[incidentId];
  if (!note) return null;
  return (
    <aside role="note" aria-label={`Evaluation caveat for ${incidentId}`} className="border-l-2 border-semantic-insufficient pl-3 text-sm text-text-secondary">
      <strong className="font-medium text-text-primary">{incidentId}: </strong>
      {note} {annotations.found}
    </aside>
  );
}
