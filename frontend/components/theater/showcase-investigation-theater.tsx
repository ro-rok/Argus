"use client";

import { useEffect, useMemo } from "react";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { projectShowcaseWindow, projectFromReplayTranscript } from "@/lib/investigation/showcase-reducer";
import { ShowcaseAssetError } from "@/lib/api/showcase";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { InvestigationTheater } from "./investigation-theater";

export function ShowcaseInvestigationTheater({ incidentId }: { incidentId: string }) {
  const { replayQuery, evidenceQuery } = useShowcaseIncident(incidentId);
  const setActiveIncident = useInvestigationTheaterStore((state) => state.setActiveIncident);
  const cursorIndex = useInvestigationTheaterStore((state) => state.cursorIndex);

  useEffect(() => {
    setActiveIncident(incidentId);
  }, [incidentId, setActiveIncident]);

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

  return <InvestigationTheater projection={projection} headerLifecycleStatus={headerLifecycleStatus} />;
}
