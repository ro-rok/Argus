"use client";

import { useEffect, useMemo } from "react";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { useIncident } from "@/lib/hooks/use-incident";
import { useInvestigationEventStream } from "@/lib/hooks/use-investigation-event-stream";
import { useApproveIncident } from "@/lib/hooks/use-approve-incident";
import { useEvidenceGraphUrlState } from "@/lib/hooks/use-evidence-graph-url-state";
import { isApiBaseUrlConfigured } from "@/lib/env/client";
import { projectFromEvents, projectLiveWindow } from "@/lib/investigation/event-reducer";
import { buildEvidenceGraphFromLiveProjection } from "@/lib/investigation/evidence-graph-projection";
import { InvestigationApiError } from "@/lib/api/investigations";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { InvestigationTheater } from "./investigation-theater";

export function LiveInvestigationTheater({ incidentId }: { incidentId: string }) {
  const incidentQuery = useIncident(incidentId);
  const streamEnabled = isApiBaseUrlConfigured();
  const { events, connectionState } = useInvestigationEventStream(incidentId, streamEnabled);

  const setActiveIncident = useInvestigationTheaterStore((state) => state.setActiveIncident);
  const cursorIndex = useInvestigationTheaterStore((state) => state.cursorIndex);

  useEffect(() => {
    setActiveIncident(incidentId);
  }, [incidentId, setActiveIncident]);
  useEvidenceGraphUrlState(incidentId);

  const approveMutation = useApproveIncident(incidentId);

  const headerLifecycleStatus = useMemo(
    () => projectFromEvents(events, { snapshot: incidentQuery.data, incidentId }).lifecycleStatus,
    [events, incidentQuery.data, incidentId],
  );

  const projection = useMemo(
    () => projectLiveWindow(events, cursorIndex, { snapshot: incidentQuery.data, incidentId }),
    [events, cursorIndex, incidentQuery.data, incidentId],
  );

  const evidenceGraph = useMemo(() => buildEvidenceGraphFromLiveProjection(projection), [projection]);

  if (!isApiBaseUrlConfigured()) {
    return <UnavailableState reason="The ARGUS backend is not configured for this deployment, so live investigations cannot be loaded." />;
  }

  if (incidentQuery.isLoading) {
    return <LoadingState label="Loading investigation…" />;
  }

  if (incidentQuery.isError) {
    const error = incidentQuery.error;
    if (error instanceof InvestigationApiError && error.status === 404) {
      return <ErrorState title="Investigation not found" description={`No investigation with ID "${incidentId}" exists.`} />;
    }
    return (
      <ErrorState
        title="This investigation could not be loaded"
        description={error instanceof InvestigationApiError ? error.message : "An unexpected error occurred while loading this investigation."}
      />
    );
  }

  return (
    <InvestigationTheater
      projection={projection}
      headerLifecycleStatus={headerLifecycleStatus}
      connectionState={connectionState}
      evidenceGraph={evidenceGraph}
      approvalMutation={{
        onApprove: (decision, reason) => approveMutation.mutate({ decision, reason }),
        isPending: approveMutation.isPending,
        errorMessage: approveMutation.isError
          ? approveMutation.error instanceof InvestigationApiError
            ? approveMutation.error.message
            : "Approval submission failed."
          : null,
      }}
    />
  );
}
