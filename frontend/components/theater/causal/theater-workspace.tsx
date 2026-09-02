"use client";

import { useMemo } from "react";
import { InspectorSurface } from "@/components/primitives/surfaces";
import { UnavailableState } from "@/components/status/unavailable-state";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import type { IncidentPresentationProjection } from "@/lib/investigation/projection-types";
import { MetaLabel } from "@/components/primitives/typography";
import type { ApprovalMutationHandlers } from "../approval-panel";
import { CompletionPanel } from "../completion-panel";
import { CausalField } from "./causal-field";
import { MobileChronologyRail } from "./mobile-chronology-rail";
import { TheaterInspector } from "./theater-inspector";
import { ApprovalGate } from "./approval-gate";
import { PlaybackRail } from "./playback-rail";
import { EvidenceIndex } from "./evidence-index";

/**
 * Phase 2 workspace: replaces the previous stacked panel rhythm with a
 * coordinated instrument — chronological field + persistent inspector on a
 * shared row, an explicit human-authority boundary band, a compact evidence
 * index, and the precise playback rail. Every element consumes the same
 * `IncidentPresentationProjection`; nothing here owns investigation state.
 * Below `sm` the horizontal field is replaced by a vertical chronological
 * rail, and the inspector falls into normal document flow.
 */
export function TheaterWorkspace({
  projection,
  isHistorical,
  approvalMutation,
}: {
  projection: IncidentPresentationProjection;
  isHistorical: boolean;
  approvalMutation?: ApprovalMutationHandlers;
}) {
  const { isEngineering } = usePresentationMode();
  const cursorIndex = useInvestigationTheaterStore((state) => state.cursorIndex);
  const selectedRecordId = useInvestigationTheaterStore((state) => state.selectedRecordId);
  const selectedEvidenceId = useInvestigationTheaterStore((state) => state.selectedEvidenceId);
  const selectRecord = useInvestigationTheaterStore((state) => state.selectRecord);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);

  const timeline = projection.timeline;
  const effectiveCursorOrdinal = cursorIndex ?? Math.max(timeline.length - 1, 0);
  const lastSeq = timeline.length > 0 ? timeline[timeline.length - 1].sequence : 0;
  const frontierLabel = isHistorical ? `As of seq ${lastSeq}` : `Latest available · seq ${lastSeq}`;

  const showApprovalGate = useMemo(
    () => projection.approval.available || projection.actionProposal.available,
    [projection.approval, projection.actionProposal],
  );

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex min-w-0 flex-col gap-6 lg:grid lg:items-start lg:gap-6 lg:grid-cols-[minmax(0,1fr)_22rem] xl:grid-cols-[minmax(0,1fr)_26rem]">
        <div className="flex min-w-0 flex-col gap-6">
          <div className="hidden min-w-0 sm:block">
            <CausalField
              projection={projection}
              effectiveCursorOrdinal={effectiveCursorOrdinal}
              isHistorical={isHistorical}
              frontierLabel={frontierLabel}
              selectedRecordId={selectedRecordId}
              selectedEvidenceId={selectedEvidenceId}
              onSelectRecord={selectRecord}
              onSelectEvidence={selectEvidence}
            />
          </div>
          <EvidenceIndex evidence={projection.evidence} />

          {showApprovalGate ? <ApprovalGate projection={projection} approvalMutation={approvalMutation} /> : null}

          <section className="min-w-0 overflow-hidden rounded-lg border border-rule-standard bg-surface-field p-4 [&_pre]:max-w-full [&_pre]:whitespace-pre-wrap [&_pre]:break-words">
            <MetaLabel as="h3" className="mb-3">Outcome and recovery</MetaLabel>
            <CompletionPanel finalState={projection.finalState} recovery={projection.recovery} />
          </section>
        </div>

        <InspectorSurface className="order-first min-w-0 p-4 lg:order-none lg:sticky lg:top-20 lg:self-start">
          <TheaterInspector
            projection={projection}
            selectedRecordId={selectedRecordId}
            selectedEvidenceId={selectedEvidenceId}
            onSelectRecord={selectRecord}
            onSelectEvidence={selectEvidence}
          />
        </InspectorSurface>
      </div>

      <PlaybackRail entries={timeline} />

      {isEngineering && !projection.capabilities.engineeringDetailAvailable ? (
        <UnavailableState reason="Engineering detail is not available for this investigation source." />
      ) : null}

      {/* Kept LAST in DOM so a duplicated record summary never shadows the
          desktop-visible copy for a `.first()` locator; CSS `order` floats it
          to the top on mobile, where the horizontal field is hidden. */}
      <div className="order-first min-w-0 sm:hidden">
        <MobileChronologyRail
          projection={projection}
          isHistorical={isHistorical}
          frontierLabel={frontierLabel}
          selectedRecordId={selectedRecordId}
          onSelectRecord={selectRecord}
        />
      </div>
    </div>
  );
}
