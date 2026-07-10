/**
 * M10.3: the small architecture teaser diagram. Static, hand-authored
 * presentation copy derived directly from the confirmed-real-vs-simulated
 * component table in design-doc.md's M10.0 addendum and
 * docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md -- not fetched, since
 * this is documentation-derived copy rather than a runtime artifact. The
 * transport is stated as SSE only: the design doc's original architecture
 * diagram showed WebSocket, but that line is explicitly superseded by the
 * M10.0 addendum, so WS is omitted here entirely (Gate #21).
 */

export type ArchitectureNodeStatus = "real" | "simulated";

export interface ArchitectureNode {
  id: string;
  label: string;
  description: string;
  status: ArchitectureNodeStatus;
}

export const ARCHITECTURE_TEASER_NODES: ArchitectureNode[] = [
  {
    id: "alert",
    label: "Alert",
    description: "A PagerDuty-style alert starts an investigation.",
    status: "real",
  },
  {
    id: "fastapi",
    label: "FastAPI",
    description: "Accepts the request; a separate ARQ worker process runs the investigation.",
    status: "real",
  },
  {
    id: "queue",
    label: "Redis / ARQ",
    description: "Durable async job queue between the API and the investigation worker.",
    status: "real",
  },
  {
    id: "graph",
    label: "LangGraph investigation",
    description: "A 14-node graph: triage, evidence gathering, hypothesis, validation, and more.",
    status: "real",
  },
  {
    id: "prometheus",
    label: "Prometheus metrics",
    description: "Real metrics provider, queried during every accepted incident.",
    status: "real",
  },
  {
    id: "logs",
    label: "Structured logs",
    description: "Real structured log search against the chaos testbed.",
    status: "real",
  },
  {
    id: "deploys",
    label: "Deploy history",
    description: "Simulated -- no real CI/CD integration exists yet.",
    status: "simulated",
  },
  {
    id: "rag",
    label: "Atlas Hybrid RAG",
    description: "MongoDB Atlas vector + keyword search over runbooks, fused with reciprocal rank fusion.",
    status: "real",
  },
  {
    id: "hypothesis",
    label: "Causal hypothesis",
    description: "A structured root-cause hypothesis: symptom vs. root cause, mechanism, dependency, consequence.",
    status: "real",
  },
  {
    id: "validation",
    label: "Evidence validation",
    description: "Checks that every causal field cites a structurally valid evidence ID.",
    status: "real",
  },
  {
    id: "semantic",
    label: "Semantic grounding",
    description: "An additional semantic-judge pass that checks whether cited evidence actually supports the claim -- opt-in, off by default in production.",
    status: "real",
  },
  {
    id: "approval",
    label: "Human approval",
    description: "Remediation is gated behind a human decision before any action executes.",
    status: "real",
  },
  {
    id: "recovery",
    label: "Recovery verification",
    description: "Confirms recovery against real post-restoration metrics.",
    status: "real",
  },
];

export const ARCHITECTURE_TRANSPORT_NOTE =
  "Investigation progress streams to the browser over a durable, resumable SSE event log -- not a WebSocket.";
