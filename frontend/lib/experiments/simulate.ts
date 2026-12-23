/**
 * A seeded simulation of the four-service testbed.
 *
 * Every request is simulated once; log lines and metric series are both
 * derived from those requests, so they cannot disagree and nothing is made to
 * match a later search. The same configuration always produces the same bytes.
 * The output follows ARGUS_EXPERIMENT_V1, with `origin: "simulated"`.
 *
 * This file has no imports so that Node can also run it directly.
 */

export const SIMULATOR_VERSION = "argus-sim-1";
export const STEP_SECONDS = 5;
export const BASELINE_SECONDS = 60;
export const RECOVERY_SECONDS = 60;
/** How long after the fault starts the investigation "looks". */
export const OBSERVE_AFTER_SECONDS = 60;

export const SERVICES = ["gateway", "product-catalog-service", "checkout-service", "payment-service"] as const;
export type Service = (typeof SERVICES)[number];

/** caller -> callee */
export const DEPENDENCIES: ReadonlyArray<readonly [Service, Service]> = [
  ["gateway", "product-catalog-service"],
  ["gateway", "checkout-service"],
  ["checkout-service", "payment-service"],
];

export const SCENARIOS = {
  dependency_failure: {
    label: "Dependency failure",
    description: "Calls to the service are refused.",
    services: ["payment-service", "checkout-service", "product-catalog-service"],
  },
  network_latency: {
    label: "Network latency",
    description: "Delay on the network in front of the service. The service's own timings do not see it.",
    services: ["payment-service", "checkout-service", "product-catalog-service"],
  },
  cpu_saturation: {
    label: "CPU saturation",
    description: "The service runs out of CPU and answers slowly.",
    services: ["product-catalog-service", "payment-service", "checkout-service", "gateway"],
  },
  healthy: {
    label: "False positive (healthy)",
    description: "An alert fires on a brief blip while nothing is wrong.",
    services: ["checkout-service"],
  },
} as const satisfies Record<string, { label: string; description: string; services: readonly Service[] }>;

export type ScenarioId = keyof typeof SCENARIOS;
export const SEVERITIES = ["low", "medium", "high"] as const;
export type Severity = (typeof SEVERITIES)[number];

export interface SimulationConfig {
  scenario: ScenarioId;
  service: Service;
  severity: Severity;
  durationSeconds: number;
  seed: number;
}

export interface LogRecord {
  timestamp: string;
  level: string;
  service: Service;
  request_id: string;
  message: "http_request" | "dependency_call";
  event: "http_request" | "dependency_call";
  method: string;
  path?: string;
  status_code: number | string;
  duration_ms: number;
  dependency?: Service;
}

export type Series =
  | { service: Service; kind: "http"; requests: number[]; errors: number[]; duration_ms: number[] }
  | { service: Service; kind: "dependency"; dependency: Service; requests: number[]; errors: number[]; duration_ms: number[] }
  | { service: Service; kind: "utilization"; value: number[] };

export interface Simulation {
  experimentId: string;
  config: SimulationConfig;
  timestamps: string[];
  series: Series[];
  logs: LogRecord[];
  events: { at: string; type: string }[];
  alert: {
    incident_id: string;
    service: Service;
    alert_text: string;
    symptoms: string[];
    fired_at: string;
    observed_until: string;
  };
  groundTruth: {
    fault_type: ScenarioId;
    severity: Severity | null;
    expected_root_cause_component: Service | null;
    expected_symptom_component: Service;
    mechanism_summary: string;
  };
}

const CHECKOUT_TIMEOUT_MS = 3000;
const GATEWAY_TIMEOUT_MS = 5000;
const EPOCH_MS = Date.UTC(2026, 0, 1, 12, 0, 0);

/** mulberry32: small, seeded, integer arithmetic only. */
export function createRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function formatTime(offsetSeconds: number): string {
  return new Date(EPOCH_MS + offsetSeconds * 1000).toISOString().slice(0, 19);
}

export function normalizeConfig(input: SimulationConfig): SimulationConfig {
  const scenario = input.scenario in SCENARIOS ? input.scenario : "healthy";
  const allowed: readonly Service[] = SCENARIOS[scenario].services;
  const duration = Math.round(Number(input.durationSeconds) / STEP_SECONDS) * STEP_SECONDS;
  return {
    scenario,
    service: allowed.includes(input.service) ? input.service : allowed[0],
    severity: SEVERITIES.includes(input.severity) ? input.severity : "medium",
    durationSeconds: Math.min(300, Math.max(60, Number.isFinite(duration) ? duration : 120)),
    seed: Math.min(0xffffffff, Math.max(0, Math.floor(Number(input.seed) || 0))),
  };
}

const LEVEL: Record<Severity, number> = { low: 0, medium: 1, high: 2 };
const REFUSED_SHARE = [0.35, 0.7, 1] as const;
const ADDED_LATENCY_MS = [800, 2800, 9000] as const;
const CPU_PERCENT = [70, 88, 98] as const;
const CPU_EXTRA_MS = [40, 220, 900] as const;

const round2 = (value: number) => Math.round(value * 100) / 100;

export function simulate(input: SimulationConfig): Simulation {
  const config = normalizeConfig(input);
  const random = createRandom(config.seed);
  const level = LEVEL[config.severity];
  const faulted: Service | null = config.scenario === "healthy" ? null : config.service;

  const total = BASELINE_SECONDS + config.durationSeconds + RECOVERY_SECONDS;
  const stepCount = total / STEP_SECONDS;
  const faultStart = BASELINE_SECONDS;
  const faultEnd = faultStart + config.durationSeconds;
  const observedOffset = faultStart + Math.min(config.durationSeconds, OBSERVE_AFTER_SECONDS);

  const zeros = () => Array.from({ length: stepCount }, () => 0);
  const http = new Map(SERVICES.map((s) => [s, { requests: zeros(), errors: zeros(), duration_ms: zeros() }]));
  const dependencies = new Map(
    DEPENDENCIES.map(([a, b]) => [`${a}>${b}`, { requests: zeros(), errors: zeros(), duration_ms: zeros() }]),
  );
  const logs: LogRecord[] = [];
  let requestCounter = 0;

  const faultActive = (offset: number) => faulted !== null && offset >= faultStart && offset < faultEnd;

  function serve(service: Service, path: string, method: string, offset: number, step: number, requestId: string) {
    let duration = service === "product-catalog-service" ? 1 + random() * 2 : 1 + random() * 1.5;
    let status = 200;
    if (faultActive(offset) && service === faulted && config.scenario === "cpu_saturation") {
      duration += CPU_EXTRA_MS[level] * (0.7 + random() * 0.6);
    }

    for (const [caller, callee] of DEPENDENCIES) {
      if (caller !== service) continue;
      if (service === "gateway" && (path === "/checkout") !== (callee === "checkout-service")) continue;
      const call = callDependency(service, callee, offset, step, requestId);
      duration += call.durationMs;
      if (call.status !== 200) status = call.status;
    }

    // One healthy-scenario blip: a single slow, failed checkout or two.
    if (config.scenario === "healthy" && service === "checkout-service" && offset >= faultStart + 20 && offset < faultStart + 22) {
      status = 500;
    }

    const bucket = http.get(service)!;
    bucket.requests[step] += 1;
    bucket.duration_ms[step] += duration;
    if (status >= 400) bucket.errors[step] += 1;
    logs.push({
      timestamp: formatTime(offset), level: "INFO", service, request_id: requestId, message: "http_request",
      event: "http_request", method, path, status_code: status, duration_ms: round2(duration),
    });
    return { status, durationMs: duration };
  }

  function callDependency(caller: Service, callee: Service, offset: number, step: number, requestId: string) {
    const path = callee === "payment-service" ? "/charge" : callee === "checkout-service" ? "/checkout" : "/products";
    const method = path === "/products" ? "GET" : "POST";
    const timeout = caller === "checkout-service" ? CHECKOUT_TIMEOUT_MS : GATEWAY_TIMEOUT_MS;
    const hit = faultActive(offset) && callee === faulted;

    let logged: number | string;
    let status: number;
    let durationMs: number;
    if (hit && config.scenario === "dependency_failure" && random() < REFUSED_SHARE[level]) {
      // The request never reaches the callee.
      [logged, status, durationMs] = ["connection_error", 502, 1 + random() * 4];
    } else {
      const delay = hit && config.scenario === "network_latency" ? ADDED_LATENCY_MS[level] * (0.8 + random() * 0.4) : 0;
      const answer = serve(callee, path, method, offset, step, requestId);
      const elapsed = answer.durationMs + delay + 0.5 + random();
      if (elapsed > timeout) {
        [logged, status, durationMs] = ["timeout", 504, timeout];
      } else {
        logged = answer.status;
        status = answer.status >= 400 ? 502 : 200;
        durationMs = elapsed;
      }
    }

    const bucket = dependencies.get(`${caller}>${callee}`)!;
    bucket.requests[step] += 1;
    bucket.duration_ms[step] += durationMs;
    if (status !== 200) bucket.errors[step] += 1;
    logs.push({
      timestamp: formatTime(offset), level: "INFO", service: caller, request_id: requestId, message: "dependency_call",
      event: "dependency_call", method, dependency: callee, status_code: logged, duration_ms: round2(durationMs),
    });
    return { status, durationMs };
  }

  const utilization = new Map(SERVICES.map((s) => [s, zeros()]));
  for (let step = 0; step < stepCount; step += 1) {
    for (let second = 0; second < STEP_SECONDS; second += 1) {
      const offset = step * STEP_SECONDS + second;
      for (const [path, method] of [["/products", "GET"], ["/checkout", "POST"]] as const) {
        requestCounter += 1;
        serve("gateway", path, method, offset, step, `sim-${config.seed}-${requestCounter}`);
      }
    }
    for (const service of SERVICES) {
      const saturated =
        config.scenario === "cpu_saturation" && service === faulted && faultActive(step * STEP_SECONDS);
      utilization.get(service)![step] = round2(saturated ? CPU_PERCENT[level] + random() * 2 : 6 + random() * 8);
    }
  }

  const tidy = (bucket: { requests: number[]; errors: number[]; duration_ms: number[] }) => ({
    requests: bucket.requests,
    errors: bucket.errors,
    duration_ms: bucket.duration_ms.map(round2),
  });
  const series: Series[] = [
    ...SERVICES.map((service): Series => ({ service, kind: "http", ...tidy(http.get(service)!) })),
    ...DEPENDENCIES.map(([service, dependency]): Series => ({
      service, kind: "dependency", dependency, ...tidy(dependencies.get(`${service}>${dependency}`)!),
    })),
    ...SERVICES.map((service): Series => ({ service, kind: "utilization", value: utilization.get(service)! })),
  ];

  logs.sort((a, b) => (a.timestamp < b.timestamp ? -1 : a.timestamp > b.timestamp ? 1 : a.service.localeCompare(b.service)));

  const alertService = alertingService(config);
  // The alert says what the alerting service actually showed while faulted.
  const alerting = http.get(alertService)!;
  const faultSteps = [faultStart / STEP_SECONDS, observedOffset / STEP_SECONDS] as const;
  const sum = (values: number[]) => values.slice(...faultSteps).reduce((a, b) => a + b, 0);
  const symptom =
    faulted === null || sum(alerting.errors) / Math.max(1, sum(alerting.requests)) >= 0.05 ? "error rate" : "latency";
  const experimentId =
    `sim-${config.scenario.replace(/_/g, "-")}-${config.service.replace(/-service$/, "")}-` +
    `${config.severity}-${config.durationSeconds}-${config.seed}`;

  return {
    experimentId,
    config,
    timestamps: Array.from({ length: stepCount }, (_, i) => formatTime((i + 1) * STEP_SECONDS - 1)),
    series,
    logs,
    events:
      faulted === null
        ? [{ at: formatTime(observedOffset), type: "alert_ready" }]
        : [
            { at: formatTime(faultStart), type: "fault_injected" },
            { at: formatTime(observedOffset), type: "alert_ready" },
            { at: formatTime(faultEnd), type: "fault_removed" },
          ],
    alert: {
      // Neutral on purpose: the agent sees this identifier.
      incident_id: `EXP-S${(config.seed >>> 0).toString(16).toUpperCase()}-${config.durationSeconds}`,
      service: alertService,
      alert_text: `PagerDuty: ${alertService} ${symptom} above threshold -- service: ${alertService}, env: testbed`,
      symptoms: [`${alertService} ${symptom} above threshold`],
      fired_at: formatTime(observedOffset),
      observed_until: formatTime(observedOffset),
    },
    groundTruth: {
      fault_type: config.scenario,
      severity: faulted === null ? null : config.severity,
      expected_root_cause_component: faulted,
      expected_symptom_component: alertService,
      mechanism_summary: mechanism(config),
    },
  };
}

function alertingService({ scenario, service }: SimulationConfig): Service {
  if (scenario === "healthy") return "checkout-service";
  if (scenario === "cpu_saturation") return service;
  return DEPENDENCIES.find(([, callee]) => callee === service)![0];
}

function mechanism({ scenario, service, severity }: SimulationConfig): string {
  const level = LEVEL[severity];
  if (scenario === "healthy") return "No fault. A single brief blip of failed checkouts raised the alert.";
  if (scenario === "dependency_failure") {
    return `${Math.round(REFUSED_SHARE[level] * 100)}% of calls to ${service} were refused before reaching it.`;
  }
  if (scenario === "network_latency") return `About ${ADDED_LATENCY_MS[level]} ms of network delay in front of ${service}.`;
  return `${service} ran at about ${CPU_PERCENT[level]}% of its CPU limit and answered slowly.`;
}

/** The bundle's files as text, without the manifest. */
export function bundleFiles(simulation: Simulation): Record<string, string> {
  const json = (value: unknown) => `${JSON.stringify(value)}\n`;
  return {
    "alert.json": json(simulation.alert),
    "logs.jsonl": simulation.logs.map((record) => JSON.stringify(record)).join("\n") + "\n",
    "metrics.json": json({ step_seconds: STEP_SECONDS, timestamps: simulation.timestamps, series: simulation.series }),
    "deploys.json": json({ records: [] }),
    "events.json": json({ events: simulation.events }),
    "ground_truth.json": json(simulation.groundTruth),
  };
}

async function digest(text: string): Promise<{ sha256: string; size_bytes: number }> {
  const bytes = new TextEncoder().encode(text);
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  const hex = Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, "0")).join("");
  return { sha256: hex, size_bytes: bytes.length };
}

export async function exportBundle(simulation: Simulation): Promise<Record<string, string>> {
  const files = bundleFiles(simulation);
  const listed: Record<string, { sha256: string; size_bytes: number }> = {};
  for (const [name, text] of Object.entries(files)) listed[name] = await digest(text);
  const manifest = {
    schema_version: "ARGUS_EXPERIMENT_V1",
    experiment_id: simulation.experimentId,
    origin: "simulated",
    title: `Simulated: ${SCENARIOS[simulation.config.scenario].label.toLowerCase()} on ${simulation.config.service}`,
    replayable: true,
    captured_at: simulation.timestamps[0],
    reproducibility: { generator: SIMULATOR_VERSION, config: simulation.config },
    telemetry: {
      logs: { available: true, lines: simulation.logs.length },
      metrics: { available: true, series: simulation.series.length, step_seconds: STEP_SECONDS },
      traces: { available: false, reason: "The simulator generates no distributed traces." },
    },
    models: [],
    files: listed,
  };
  return { ...files, "manifest.json": `${JSON.stringify(manifest, null, 1)}\n` };
}
