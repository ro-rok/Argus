import { describe, expect, it } from "vitest";
import { ACCOUNTS, RECORDED_INCIDENT_IDS } from "@/lib/recorded/accounts";
import { loadRecordedHome } from "@/lib/recorded/load-recorded";
import evidence001 from "../public/showcase/incidents/REAL-INC-001/evidence.json";
import replay001 from "../public/showcase/incidents/REAL-INC-001/replay.json";
import evidence002 from "../public/showcase/incidents/REAL-INC-002/evidence.json";
import replay002 from "../public/showcase/incidents/REAL-INC-002/replay.json";
import evidence003 from "../public/showcase/incidents/REAL-INC-003/evidence.json";
import replay003 from "../public/showcase/incidents/REAL-INC-003/replay.json";
import evidence004 from "../public/showcase/incidents/REAL-INC-004/evidence.json";
import replay004 from "../public/showcase/incidents/REAL-INC-004/replay.json";
import evidence005 from "../public/showcase/incidents/REAL-INC-005/evidence.json";
import replay005 from "../public/showcase/incidents/REAL-INC-005/replay.json";

const { runs, heldValue } = loadRecordedHome();
const run = (id: string) => runs.find((candidate) => candidate.id === id)!;

describe("recorded homepage data", () => {
  it("covers every recorded incident, in order", () => {
    expect(runs.map((entry) => entry.id)).toEqual([...RECORDED_INCIDENT_IDS]);
  });

  it.each([...RECORDED_INCIDENT_IDS])("%s keeps every step once, in recorded order", (id) => {
    const { steps, chapters } = run(id);
    expect(steps.map((step) => step.index)).toEqual(steps.map((_, index) => index));
    expect(chapters.flatMap((chapter) => chapter.steps).sort((a, b) => a - b)).toEqual(steps.map((step) => step.index));
  });

  it.each([...RECORDED_INCIDENT_IDS])("%s draws a joined pair only where the citation was found to hold", (id) => {
    for (const claim of run(id).claims) {
      if (claim.pair === "held") expect(claim.support.kind).toBe("supported");
      if (claim.pair === "blank") expect(claim.recordIds).toEqual([]);
      for (const recordId of claim.recordIds) {
        expect(run(id).records.some((record) => record.id === recordId), `${claim.field} cites ${recordId}`).toBe(true);
      }
    }
  });

  it("reports REAL-INC-005 as it was recorded: escalated, two of five correct, the dependency left empty", () => {
    const fifth = run("REAL-INC-005");
    expect(fifth.decision.key).toBe("escalated");
    expect(fifth.score).toMatchObject({ correct: 2, total: 5 });
    expect(fifth.claims.find((claim) => claim.field === "dependency_or_resource")?.value ?? null).toBeNull();
    expect(JSON.stringify(evidence005)).toContain(fifth.claims.find((claim) => claim.field === "failure_mechanism")!.recordIds[0]);
  });

  it("names the one checked citation that held", () => {
    expect(heldValue).toBeTruthy();
  });

  it("points every doubt in the written accounts at something in the record", () => {
    const sources: Record<string, { replay: { timeline_events: { sequence_index: number }[] }; evidence: unknown }> = {
      "REAL-INC-001": { replay: replay001, evidence: evidence001 },
      "REAL-INC-002": { replay: replay002, evidence: evidence002 },
      "REAL-INC-003": { replay: replay003, evidence: evidence003 },
      "REAL-INC-004": { replay: replay004, evidence: evidence004 },
      "REAL-INC-005": { replay: replay005, evidence: evidence005 },
    };
    for (const id of RECORDED_INCIDENT_IDS) {
      const { replay, evidence } = sources[id];
      for (const { text, ref } of ACCOUNTS[id].uncertain) {
        const found =
          "event" in ref
            ? replay.timeline_events.some((event) => event.sequence_index === ref.event)
            : "claim" in ref
              ? run(id).claims.some((claim) => claim.field === ref.claim)
              : JSON.stringify(evidence).includes(`${ref.evidence}"`);
        expect(found, `${id}: ${text}`).toBe(true);
      }
    }
  });
});
