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

type TheaterUIState = {
  activeIncidentId: string | null;
  /** `null` means "the live tip" -- render every timeline entry currently
   * known. A number is a 0-based index into the timeline array: render
   * entries `[0, cursorIndex]` inclusive. */
  cursorIndex: number | null;
  isPlaying: boolean;
  playbackSpeed: PlaybackSpeed;
  selectedEvidenceId: string | null;
  expandedPanels: Record<string, boolean>;

  setActiveIncident: (incidentId: string) => void;
  setCursorIndex: (index: number | null) => void;
  stepForward: (timelineLength: number) => void;
  stepBackward: () => void;
  jumpToStart: () => void;
  jumpToLive: () => void;
  play: () => void;
  pause: () => void;
  togglePlay: () => void;
  setPlaybackSpeed: (speed: PlaybackSpeed) => void;
  selectEvidence: (evidenceId: string | null) => void;
  togglePanel: (panelId: string) => void;
};

const INITIAL_UI_STATE = {
  cursorIndex: null as number | null,
  isPlaying: false,
  playbackSpeed: 1 as PlaybackSpeed,
  selectedEvidenceId: null as string | null,
  expandedPanels: {} as Record<string, boolean>,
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

  stepBackward: () =>
    set((state) => {
      const current = state.cursorIndex;
      if (current === null) return { cursorIndex: null, isPlaying: false };
      return { cursorIndex: Math.max(0, current - 1), isPlaying: false };
    }),

  jumpToStart: () => set({ cursorIndex: 0, isPlaying: false }),
  jumpToLive: () => set({ cursorIndex: null, isPlaying: false }),

  play: () => set({ isPlaying: true }),
  pause: () => set({ isPlaying: false }),
  togglePlay: () => set((state) => ({ isPlaying: !state.isPlaying })),
  setPlaybackSpeed: (speed) => set({ playbackSpeed: speed }),

  selectEvidence: (evidenceId) => set({ selectedEvidenceId: evidenceId }),
  togglePanel: (panelId) =>
    set((state) => ({
      expandedPanels: { ...state.expandedPanels, [panelId]: !state.expandedPanels[panelId] },
    })),
}));
