"use client";

import { MetaLabel, Caption } from "@/components/primitives/typography";
import { StatMeasure } from "@/components/primitives/stat-measure";
import { StructuralRule } from "@/components/primitives/surfaces";
import { useIncidentCorpus } from "@/lib/hooks/use-incident-corpus";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import { LiveIncidentsSection } from "@/components/theater/incidents-list";

/**
 * Phase 5: the standing corpus header for `/incidents`. It answers "what is
 * in this corpus?" once, above the view switcher: how many accepted
 * incidents, how many distinct fault classes, and where the records come
 * from. The live-investigations feed is folded in here as a clearly
 * subordinate region rather than a second, co-equal page header.
 *
 * Counts are derived from the same `useIncidentCorpus()` results the All
 * Incidents view renders, so the header can never disagree with the list
 * beneath it. Nothing here is computed beyond counting available entries.
 */
export function IncidentsCorpusOverview() {
  const hasMounted = useHasMounted();
  const { isLoading, results } = useIncidentCorpus();

  const acceptedEntries = results.flatMap((result) => (result.status === "available" ? [result.entry] : []));
  const acceptedCount = acceptedEntries.length;
  const faultClassCount = new Set(
    acceptedEntries.flatMap((entry) => (entry.faultClass.available ? [entry.faultClass.value.id] : [])),
  ).size;

  const pending = !hasMounted || isLoading;
  const dash = pending ? "—" : String(acceptedCount);
  const faultDash = pending ? "—" : String(faultClassCount);

  return (
    <section aria-label="Corpus overview" className="flex flex-col gap-8">
      <div className="grid gap-x-10 gap-y-6 sm:grid-cols-[auto_auto_minmax(0,1fr)] sm:items-start">
        <StatMeasure label="Accepted incidents" value={dash} caption="Real chaos faults, investigated end to end" />
        <StatMeasure
          label="Fault classes represented"
          value={faultDash}
          caption="Distinct failure modes exercised"
        />
        <div className="flex flex-col border-t border-rule-emphasized pt-3">
          <MetaLabel className="text-[0.65rem] text-text-secondary">Provenance</MetaLabel>
          <Caption className="mt-1 text-xs">
            Every record is an accepted investigation replay from the showcase manifest&rsquo;s accepted incident set &mdash;
            real chaos faults, real Prometheus metrics, real structured logs. No synthetic or placeholder entries.
          </Caption>
        </div>
      </div>

      <StructuralRule />

      <LiveIncidentsSection />
    </section>
  );
}
