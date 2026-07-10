/**
 * Data Integrity Law: a deliberate, honest placeholder for a field that is
 * legitimately empty (not missing/erroneous -- see UnavailableState for
 * that case). Never invents a fabricated value.
 */
export function EmptyValue({ srLabel = "No value" }: { srLabel?: string }) {
  return (
    <span className="font-mono text-text-muted" aria-hidden="true">
      <span className="sr-only">{srLabel}</span>—
    </span>
  );
}
