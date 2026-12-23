"use client";

import { create } from "zustand";

/**
 * M10.2 Phase B/D: PURE local UI state for the Investigation Theater --
 * timeline scrub cursor, playback state/speed, selected evidence,
 * expanded panels. This store never holds investigation data itself (no
 * events, no projection, no incident fields) -- it only holds where the
 * user is looking. The actual investigation state at a given cursor is
 * always recomputed by re-running the pure reducers
 * (`lib/investigation/{event,showcase}-reducer.ts`) over a prefix of the
 * real, backend-confirmed event/timeline array; this store is never
 * synchronized with or copied from React Query investigation data.
 */

export const PLAYBACK_SPEEDS = [1, 2, 4, 8] as const;
export type PlaybackSpeed = (typeof PLAYBACK_SPEEDS)[number];

/** M10.4: which top-level Theater surface is active for the current
 * incident. Still PURE UI state -- every view (the causal field, the
 * evidence ledger, the evidence graph, and the findings report) is derived
 * from the same canonical presentation/graph projections, never a second
 * data model. */
export const THEATER_VIEWS = ["investigation", "timeline", "evidence", "evidence_graph", "forensics", "report"] as const;
export type TheaterView = (typeof THEATER_VIEWS)[number];

type TheaterUIState = {
  activeIncidentId: string | null;
  /** `null` means "the live tip" -- render every timeline entry currently
   * known. A number is a 0-based index into the timeline array: render
   * entries `[0, cursorIndex]` inclusive. */
  cursorIndex: number | null;
  isPlaying: boolean;
  playbackSpeed: PlaybackSpeed;
  selectedEvidenceId: string | null;
  /** Phase 2 Causal Field: the timeline record the user is inspecting in the
   * persistent Inspector. PURE local UI state -- identical in kind to
   * `selectedEvidenceId` / `selectedClaimField`: it holds an id string only,
   * never projection/event data. The record itself is always re-derived from
   * `projection.timeline`. It is deliberately NOT the scrub cursor (that
   * stays `cursorIndex`): selecting a record for inspection must not move the
   * observation frontier. A selection that falls outside the current as-of
   * prefix is cleared by the field (see `causal-field.tsx`), the same way a
   * stale `?claim=` is cleared in `evidence-graph-view.tsx`. */
  selectedRecordId: string | null;
  expandedPanels: Record<string, boolean>;
  view: TheaterView;
  /** M10.4 Evidence Graph: the selected causal-assertion field (e.g.
   * "failure_mechanism"), shared with `selectedEvidenceId` for bidirectional
   * claim<->evidence highlighting rather than a second selection model. */
  selectedClaimField: string | null;

  setActiveIncident: (incidentId: string) => void;
  setCursorIndex: (index: number | null) => void;
  stepForward: (timelineLength: number) => void;
  stepBackward: (timelineLength: number) => void;
  jumpToStart: () => void;
  jumpToLive: () => void;
  play: () => void;
  pause: () => void;
  togglePlay: () => void;
  setPlaybackSpeed: (speed: PlaybackSpeed) => void;
  selectEvidence: (evidenceId: string | null) => void;
  selectRecord: (recordId: string | null) => void;
  togglePanel: (panelId: string) => void;
  setView: (view: TheaterView) => void;
  selectClaim: (assertionField: string | null) => void;
};

const INITIAL_UI_STATE = {
  cursorIndex: null as number | null,
  isPlaying: false,
  playbackSpeed: 1 as PlaybackSpeed,
  selectedEvidenceId: null as string | null,
  selectedRecordId: null as string | null,
  expandedPanels: {} as Record<string, boolean>,
  view: "investigation" as TheaterView,
  selectedClaimField: null as string | null,
};

export const useInvestigationTheaterStore = create<TheaterUIState>()((set, get) => ({
  activeIncidentId: null,
  ...INITIAL_UI_STATE,

  setActiveIncident: (incidentId) => {
    if (get().activeIncidentId === incidentId) return;
    set({ activeIncidentId: incidentId, ...INITIAL_UI_STATE });
  },

  setCursorIndex: (index) => set({ cursorIndex: index }),

  stepForward: (timelineLength) =>
    set((state) => {
      const current = state.cursorIndex ?? timelineLength - 1;
      const next = current + 1;
      if (next >= timelineLength - 1) {
        return { cursorIndex: null, isPlaying: false };
      }
      return { cursorIndex: next };
    }),

  // M10.2 SSE-correction pass (secondary playback review): "Previous" from
  // the live tip (`cursorIndex === null`) used to be a silent no-op even
  // though the control is not disabled there (only `atStart` disables it,
  // in `playback-controls.tsx`) -- clicking a visibly-enabled button and
  // seeing nothing happen is a real, local UX defect, not a stylistic
  // preference. It now steps back to the second-to-last timeline entry
  // (`timelineLength - 2`), i.e. one step behind the live tip, exactly
  // mirroring `stepForward`'s existing `timelineLength`-aware signature.
  stepBackward: (timelineLength: number) =>
    set((state) => {
      const current = state.cursorIndex ?? timelineLength - 1;
      if (current <= 0) return { cursorIndex: 0, isPlaying: false };
      return { cursorIndex: current - 1, isPlaying: false };
    }),

  jumpToStart: () => set({ cursorIndex: 0, isPlaying: false }),
  jumpToLive: () => set({ cursorIndex: null, isPlaying: false }),

  play: () => set({ isPlaying: true }),
  pause: () => set({ isPlaying: false }),
  togglePlay: () => set((state) => ({ isPlaying: !state.isPlaying })),
  setPlaybackSpeed: (speed) => set({ playbackSpeed: speed }),

  selectEvidence: (evidenceId) => set({ selectedEvidenceId: evidenceId }),
  selectRecord: (recordId) => set({ selectedRecordId: recordId }),
  togglePanel: (panelId) =>
    set((state) => ({
      expandedPanels: { ...state.expandedPanels, [panelId]: !state.expandedPanels[panelId] },
    })),

  setView: (view) => set({ view }),
  selectClaim: (assertionField) => set({ selectedClaimField: assertionField }),
}));
