/** A plain module, so both server and client components can read it. */
export const DESIGNS = [
  { id: "mission-control", name: "Mission Control", blurb: "The dependency map, telemetry and findings on one screen." },
  { id: "forensics", name: "Incident Forensics", blurb: "Claim by claim, with the calls and lines behind each one." },
  { id: "sandbox", name: "Chaos Sandbox", blurb: "Break a service or replay a real capture, then inspect it." },
  { id: "workbench", name: "Evaluation Workbench", blurb: "Configurations and models compared on held-out cases." },
  { id: "showcase", name: "Engineering Showcase", blurb: "One real incident, guided, in about a minute." },
] as const;
export type DesignId = (typeof DESIGNS)[number]["id"];
