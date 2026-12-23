import Link from "next/link";
import { StartInvestigationForm } from "@/components/theater/start-investigation-form";
import { LIFECYCLE } from "@/components/theater/pre-investigation-context";

/** The investigation creation surface: the existing, contract-exact
 * `StartInvestigationForm` (only the fields `POST /alerts/ingest` accepts),
 * framed with the real lifecycle it kicks off, disclosed on demand. */
export function NewInvestigationPanel() {
  return (
    <section aria-labelledby="new-investigation-title" className="min-w-0 rounded-lg border border-rule-emphasized bg-surface-inspector">
      <div className="flex flex-col gap-1 border-b border-rule-quiet px-4 py-3">
        <h2 id="new-investigation-title" className="text-sm font-medium text-text-primary">
          New investigation
        </h2>
        <p className="text-xs leading-relaxed text-text-muted">
          Submit a real operational alert. ARGUS gathers evidence, forms a hypothesis, and stops for a human decision before
          changing anything.
        </p>
      </div>
      <div className="p-4">
        <StartInvestigationForm />
      </div>
      <details className="group border-t border-rule-quiet px-4 py-3 text-sm">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-2 rounded-sm text-xs font-medium text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring [&::-webkit-details-marker]:hidden">
          What happens after you start
          <span aria-hidden className="font-mono text-text-muted transition-transform duration-200 group-open:rotate-45">+</span>
        </summary>
        <ol className="mt-3 flex flex-col gap-1.5">
          {LIFECYCLE.map((step, index) => (
            <li key={step} className="flex gap-2.5 text-xs leading-relaxed text-text-secondary">
              <span className="font-mono tabular-nums text-text-muted">{String(index + 1).padStart(2, "0")}</span>
              <span>{step}</span>
            </li>
          ))}
        </ol>
        <p className="mt-3 text-xs text-text-muted">
          Prefer to inspect a finished run first?{" "}
          <Link href="/incidents" className="text-text-primary underline underline-offset-4 hover:text-text-secondary">
            Browse the accepted corpus
          </Link>
          .
        </p>
      </details>
    </section>
  );
}
