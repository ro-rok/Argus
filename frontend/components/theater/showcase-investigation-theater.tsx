"use client";

import { useEffect, useMemo } from "react";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useRealInc005Falsification } from "@/lib/hooks/use-showcase-comparisons";
import { useEvidenceGraphUrlState } from "@/lib/hooks/use-evidence-graph-url-state";
import { projectShowcaseWindow, projectFromReplayTranscript } from "@/lib/investigation/showcase-reducer";
import { buildEvidenceGraphFromReplay } from "@/lib/investigation/evidence-graph-projection";
import { unavailable } from "@/lib/investigation/projection-types";
import { ShowcaseAssetError } from "@/lib/api/showcase";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { InvestigationTheater } from "./investigation-theater";

export function ShowcaseInvestigationTheater({ incidentId }: { incidentId: string }) {
  const { replayQuery, evidenceQuery } = useShowcaseIncident(incidentId);
  // REAL-INC-005 is the only incident with a bundled per-incident V3
  // falsification artifact today; the builder itself gates on incident_id
  // before ever applying it, so fetching unconditionally here (cached,
  // staleTime: Infinity) is safe and avoids a third conditional data path.
  const falsificationQuery = useRealInc005Falsification();
  const setActiveIncident = useInvestigationTheaterStore((state) => state.setActiveIncident);
  const cursorIndex = useInvestigationTheaterStore((state) => state.cursorIndex);

  useEffect(() => {
    setActiveIncident(incidentId);
  }, [incidentId, setActiveIncident]);
  useEvidenceGraphUrlState(incidentId);

  const headerLifecycleStatus = useMemo(
    () => (replayQuery.data ? projectFromReplayTranscript(replayQuery.data).lifecycleStatus : "unknown" as const),
    [replayQuery.data],
  );

  const projection = useMemo(() => {
    if (!replayQuery.data) return null;
    return projectShowcaseWindow(replayQuery.data, cursorIndex, {
      evidenceAppendix: evidenceQuery.data,
    });
  }, [replayQuery.data, evidenceQuery.data, cursorIndex]);

  const evidenceGraph = useMemo(() => {
    if (!replayQuery.data || !evidenceQuery.data) {
      return unavailable("Evidence graph source artifacts are still loading.");
    }
    return buildEvidenceGraphFromReplay(replayQuery.data, evidenceQuery.data, falsificationQuery.data ?? null);
  }, [replayQuery.data, evidenceQuery.data, falsificationQuery.data]);

  if (replayQuery.isLoading) {
    return <LoadingState label="Loading replay transcript…" />;
  }

  if (replayQuery.isError || !projection) {
    return (
      <ErrorState
        title="This replay transcript could not be loaded"
        description={
          replayQuery.error instanceof ShowcaseAssetError
            ? replayQuery.error.message
            : `No showcase replay is bundled for "${incidentId}".`
        }
      />
    );
  }

  return <InvestigationTheater projection={projection} headerLifecycleStatus={headerLifecycleStatus} evidenceGraph={evidenceGraph} />;
}
