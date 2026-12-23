/** Shapes of the published `ARGUS_EXPERIMENT_V1` files the frontend reads. */

export type Origin = "recorded_real" | "recorded_real_legacy" | "simulated";

export const ORIGIN_LABELS: Record<Origin, string> = {
  recorded_real: "Real capture",
  recorded_real_legacy: "Real, partial record",
  simulated: "Simulated, generated telemetry",
};

export interface LogRecord {
  timestamp: string;
  level?: string;
  service: string;
  message?: string;
  status_code?: number | string;
  dependency?: string;
  path?: string;
  duration_ms?: number;
  [key: string]: unknown;
}

export interface Series {
  service: string;
  kind: "http" | "dependency" | "utilization";
  dependency?: string;
  requests?: (number | null)[];
  errors?: (number | null)[];
  duration_ms?: (number | null)[];
  value?: (number | null)[];
}

export interface Metrics {
  step_seconds: number;
  timestamps: string[];
  series: Series[];
}

export interface ExperimentEvent {
  at?: string;
  type: string;
  service?: string;
  metric?: string;
  metric_semantic?: string;
  value?: number | null;
  observed_value?: number | null;
  unit?: string | null;
  satisfied?: boolean;
  lines?: string[];
}

export interface Alert {
  incident_id: string;
  service: string;
  alert_text: string;
  symptoms: string[];
  fired_at: string;
  observed_until: string;
}

export interface Manifest {
  experiment_id: string;
  origin: Origin;
  captured_at: string;
  duration_seconds?: number;
  git_commit?: string;
  environment?: Record<string, unknown>;
  scenario?: { id: string };
  reproducibility?: Record<string, unknown>;
  outcome?: Record<string, unknown>;
  telemetry: Record<string, { available: boolean; reason?: string; lines?: number; series?: number }>;
  files: Record<string, { sha256: string; size_bytes: number }>;
}

export interface GroundTruth {
  fault_type: string;
  expected_root_cause_component: string | null;
  expected_symptom_component: string;
  mechanism_summary: string;
}

export interface Experiment {
  manifest: Manifest;
  alert: Alert;
  metrics: Metrics | null;
  logs: LogRecord[];
  events: ExperimentEvent[];
}

export type Verdict =
  | "supported"
  | "unsupported"
  | "contradicted"
  | "insufficient_evidence"
  | "needs_semantic_judgment";

export const VERDICT_LABELS: Record<Verdict, string> = {
  supported: "Supported",
  unsupported: "Unsupported",
  contradicted: "Contradicted",
  insufficient_evidence: "Insufficient evidence",
  needs_semantic_judgment: "Needs semantic judgment",
};

export interface Claim {
  field: string;
  value: string | null;
  verdict: Verdict;
  reason: string;
  evidence: { evidence_id: string; kind: string; relationship: string }[];
}

export interface Audit {
  claims: Claim[];
  computed?: string;
  warnings: string[];
  failed_calls: string[];
  empty_calls: string[];
  rejected_calls: string[];
  first_observed_anomaly: { detail: string; evidence_id: string; service: string } | null;
}

export interface ToolEvidence {
  evidence_id: string;
  tool: string;
  args: Record<string, unknown>;
  result: unknown;
  status: string;
}

export interface RetrievedEvidence {
  evidence_id: string;
  service?: string;
  section?: string;
  summary?: string;
  text?: string;
}

export interface SemanticJudgment {
  estimated_cost_usd: number;
  judged_at: string;
  claims: { field: string; status: string; reason: string; answers: { model: string; status: string }[] }[];
}

export interface JudgeRequestDocument {
  contract_version: string;
  default_model: string;
  allowed_models: string[];
  max_output_tokens: number;
  response_schema: Record<string, unknown>;
  requests: { field: string; value: string; prompt: string }[];
}

export interface TimelineStep {
  label: string;
  detail: string | null;
  offsetSeconds: number | null;
}

export interface Usage {
  estimated_cost_usd: number;
  by_model: Record<string, { calls: number; input_tokens: number; output_tokens: number }>;
}

export interface Diagnosis {
  id: string;
  audit: Audit;
  toolEvidence: ToolEvidence[];
  retrieved: RetrievedEvidence[];
  timeline: TimelineStep[];
  usage: Usage | null;
  durationSeconds: number | null;
  semantic: SemanticJudgment | null;
  judgeRequest: JudgeRequestDocument | null;
  evaluation: Record<string, unknown>;
}

export interface DiagnosisSummary {
  id: string;
  models: string;
  promptVersion: string;
  verdicts: Partial<Record<Verdict, number>>;
  rootCauseOutcome: string;
  toolCalls: number;
  inputTokens: number | null;
  outputTokens: number | null;
  costUsd: number | null;
  durationSeconds: number | null;
  hasJudgeRequest: boolean;
  hasSemantic: boolean;
}

export interface LibraryEntry {
  id: string;
  origin: Origin;
  capturedAt: string;
  service: string;
  alertText: string;
  incidentId: string;
  hasLogs: boolean;
  hasMetrics: boolean;
  diagnoses: DiagnosisSummary[];
}
