import { beforeEach, describe, expect, it } from "vitest";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";

function resetStore() {
  useInvestigationTheaterStore.setState({
    activeIncidentId: null,
    cursorIndex: null,
    isPlaying: false,
    playbackSpeed: 1,
    selectedEvidenceId: null,
    selectedRecordId: null,
    expandedPanels: {},
    view: "investigation",
    selectedClaimField: null,
  });
}

describe("useInvestigationTheaterStore", () => {
  beforeEach(resetStore);

  it("resets all local UI state when the active incident changes", () => {
    useInvestigationTheaterStore.getState().setActiveIncident("inc-a");
    useInvestigationTheaterStore.getState().setCursorIndex(3);
    useInvestigationTheaterStore.getState().selectEvidence("ev-1");
    useInvestigationTheaterStore.getState().play();

    useInvestigationTheaterStore.getState().setActiveIncident("inc-b");

    const state = useInvestigationTheaterStore.getState();
    expect(state.cursorIndex).toBeNull();
    expect(state.selectedEvidenceId).toBeNull();
    expect(state.isPlaying).toBe(false);
  });

  it("is a no-op when setting the same active incident again (does not clobber in-progress scrubbing)", () => {
    useInvestigationTheaterStore.getState().setActiveIncident("inc-a");
    useInvestigationTheaterStore.getState().setCursorIndex(2);

    useInvestigationTheaterStore.getState().setActiveIncident("inc-a");

    expect(useInvestigationTheaterStore.getState().cursorIndex).toBe(2);
  });

  it("stepForward advances the cursor by one within bounds", () => {
    useInvestigationTheaterStore.getState().setCursorIndex(0);
    useInvestigationTheaterStore.getState().stepForward(5);
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBe(1);
  });

  it("stepForward jumps to the live tip (null) once it reaches the end", () => {
    useInvestigationTheaterStore.getState().setCursorIndex(3);
    useInvestigationTheaterStore.getState().stepForward(5); // index 4 is the last (length-1) -> live tip
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBeNull();
  });

  it("stepBackward from index 0 is a safe no-op (stays at the start)", () => {
    useInvestigationTheaterStore.getState().setCursorIndex(0);
    useInvestigationTheaterStore.getState().stepBackward(5);
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBe(0);
  });

  it("stepBackward decrements the cursor by one within bounds", () => {
    useInvestigationTheaterStore.getState().setCursorIndex(3);
    useInvestigationTheaterStore.getState().stepBackward(5);
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBe(2);
  });

  it("stepBackward from the live tip moves to the second-to-last entry, not a no-op (secondary playback fix)", () => {
    useInvestigationTheaterStore.getState().stepBackward(5); // cursorIndex starts null (live tip); last index is 4
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBe(3);
  });

  it("stepBackward always pauses playback, even when it moves the cursor", () => {
    useInvestigationTheaterStore.getState().play();
    useInvestigationTheaterStore.getState().stepBackward(5);
    const state = useInvestigationTheaterStore.getState();
    expect(state.cursorIndex).toBe(3);
    expect(state.isPlaying).toBe(false);
  });

  it("jumpToStart/jumpToLive set the expected cursor and stop playback", () => {
    useInvestigationTheaterStore.getState().play();
    useInvestigationTheaterStore.getState().jumpToStart();
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBe(0);
    expect(useInvestigationTheaterStore.getState().isPlaying).toBe(false);

    useInvestigationTheaterStore.getState().play();
    useInvestigationTheaterStore.getState().jumpToLive();
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBeNull();
    expect(useInvestigationTheaterStore.getState().isPlaying).toBe(false);
  });

  it("togglePlay flips isPlaying", () => {
    expect(useInvestigationTheaterStore.getState().isPlaying).toBe(false);
    useInvestigationTheaterStore.getState().togglePlay();
    expect(useInvestigationTheaterStore.getState().isPlaying).toBe(true);
    useInvestigationTheaterStore.getState().togglePlay();
    expect(useInvestigationTheaterStore.getState().isPlaying).toBe(false);
  });

  it("setPlaybackSpeed only accepts the defined speed set (typed) and updates state", () => {
    useInvestigationTheaterStore.getState().setPlaybackSpeed(4);
    expect(useInvestigationTheaterStore.getState().playbackSpeed).toBe(4);
  });

  it("togglePanel flips a specific panel's expanded state independently of others", () => {
    useInvestigationTheaterStore.getState().togglePanel("evidence");
    expect(useInvestigationTheaterStore.getState().expandedPanels.evidence).toBe(true);
    expect(useInvestigationTheaterStore.getState().expandedPanels.timeline).toBeUndefined();
    useInvestigationTheaterStore.getState().togglePanel("evidence");
    expect(useInvestigationTheaterStore.getState().expandedPanels.evidence).toBe(false);
  });

  it("setView switches between investigation and evidence_graph", () => {
    expect(useInvestigationTheaterStore.getState().view).toBe("investigation");
    useInvestigationTheaterStore.getState().setView("evidence_graph");
    expect(useInvestigationTheaterStore.getState().view).toBe("evidence_graph");
  });

  it("selectRecord sets/clears the inspected record id without touching the scrub cursor or other selections", () => {
    useInvestigationTheaterStore.getState().setCursorIndex(4);
    useInvestigationTheaterStore.getState().selectEvidence("ev-1");
    useInvestigationTheaterStore.getState().selectRecord("evt-9");
    let state = useInvestigationTheaterStore.getState();
    expect(state.selectedRecordId).toBe("evt-9");
    expect(state.cursorIndex).toBe(4);
    expect(state.selectedEvidenceId).toBe("ev-1");

    useInvestigationTheaterStore.getState().selectRecord(null);
    state = useInvestigationTheaterStore.getState();
    expect(state.selectedRecordId).toBeNull();
    expect(state.cursorIndex).toBe(4);
  });

  it("changing the active incident clears the inspected record id along with the rest of the UI state", () => {
    useInvestigationTheaterStore.getState().setActiveIncident("inc-a");
    useInvestigationTheaterStore.getState().selectRecord("evt-3");
    useInvestigationTheaterStore.getState().setActiveIncident("inc-d");
    expect(useInvestigationTheaterStore.getState().selectedRecordId).toBeNull();
  });

  it("selectClaim sets/clears the selected claim field independently of selectedEvidenceId", () => {
    useInvestigationTheaterStore.getState().selectEvidence("ev-1");
    useInvestigationTheaterStore.getState().selectClaim("failure_mechanism");
    const state = useInvestigationTheaterStore.getState();
    expect(state.selectedClaimField).toBe("failure_mechanism");
    expect(state.selectedEvidenceId).toBe("ev-1");
  });

  it("changing the active incident resets view and selectedClaimField along with the rest of the UI state (M10.4)", () => {
    useInvestigationTheaterStore.getState().setActiveIncident("inc-a");
    useInvestigationTheaterStore.getState().setView("evidence_graph");
    useInvestigationTheaterStore.getState().selectClaim("failure_mechanism");

    useInvestigationTheaterStore.getState().setActiveIncident("inc-c");

    const state = useInvestigationTheaterStore.getState();
    expect(state.view).toBe("investigation");
    expect(state.selectedClaimField).toBeNull();
  });
});
