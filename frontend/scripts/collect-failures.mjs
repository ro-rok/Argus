/**
 * Picks examples of investigations that went wrong, or rightly held back, from
 * the stored run records. The choice is mechanical: for each category and era,
 * the first matching run by source, experiment and run id. Records are read,
 * never changed, and no prompt text is copied.
 */
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = join(here, "..", "..");
const SOURCES = [
  { source: "experiments", root: join(repo, "experiments") },
  { source: "heldout", root: join(repo, "backend", "evaluations", "heldout", "ARGUS_HELDOUT_V1") },
];
const readJson = (path) => JSON.parse(readFileSync(path, "utf-8"));
const optional = (path) => (existsSync(path) ? readJson(path) : null);
const folders = (path) =>
  existsSync(path) ? readdirSync(path, { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name).sort() : [];

export function loadRuns() {
  const contaminated = readJson(join(here, "..", "lib", "contamination.json")).incidents;
  const runs = [];
  for (const { source, root } of SOURCES) {
    for (const experiment of folders(root)) {
      const base = join(root, experiment);
      const truth = optional(join(base, "ground_truth.json"));
      const incidentId = optional(join(base, "alert.json"))?.incident_id;
      for (const run of folders(join(base, "diagnoses"))) {
        const folder = join(base, "diagnoses", run);
        const audit = optional(join(folder, "audit.json"));
        if (!audit || !truth) continue;
        const summary = optional(join(folder, "hypothesis.json"));
        const evidence = readJson(join(folder, "evidence.json"));
        const trace = readJson(join(folder, "trace.json"));
        const gated = summary?.investigation_mode === "gated";
        const claim = (field) => audit.claims.find((c) => c.field === field);
        const root = claim("root_cause_component");
        const asserted = gated ? (summary.outcome?.root_cause_component ?? null) : (root?.value ?? null);
        const models = Object.keys(trace.usage?.by_model ?? {});
        runs.push({
          source,
          experiment,
          run,
          era: gated ? "gated" : "earlier",
          model: models.length ? models.join(", ") : null,
          expected: truth.expected_root_cause_component ?? null,
          expectsAbstention: truth.expected_outcome === "abstain",
          asserted,
          status: summary?.outcome?.status ?? null,
          outcomeLabel: summary?.outcome?.label ?? null,
          rootVerdict: root?.verdict ?? null,
          claims: audit.claims.map((c) => ({
            field: c.field,
            value: c.value ?? null,
            verdict: c.verdict,
            reason: c.reason,
            cited: c.evidence.map((e) => e.evidence_id),
          })),
          emptyLogSearches: evidence.tool_evidence
            .filter((e) => e.tool === "search_logs" && audit.empty_calls.includes(e.evidence_id))
            .map((e) => ({ evidence_id: e.evidence_id, args: e.args })),
          contamination: contaminated[incidentId] ?? null,
        });
      }
    }
  }
  return runs;
}

const named = (r) => Boolean(r.asserted);
const right = (r) => named(r) && r.expected !== null && r.asserted.includes(r.expected);

export const CATEGORIES = [
  {
    id: "unsupported",
    title: "Right service, evidence does not support it",
    rule: "The named root service matches ground truth, and the audit did not accept its citation as support.",
    match: (r) => right(r) && ["unsupported", "insufficient_evidence", "contradicted"].includes(r.rootVerdict),
  },
  {
    id: "wrong-root",
    title: "Wrong root service",
    rule: "There was a fault, and the run named a different service as its cause.",
    match: (r) => r.expected !== null && named(r) && !right(r),
  },
  {
    id: "healthy-false-positive",
    title: "Healthy system blamed",
    rule: "Nothing was wrong, and the run named a cause.",
    match: (r) => r.expected === null && !r.expectsAbstention && named(r),
  },
  {
    id: "empty-search",
    title: "Empty log search",
    rule: "A log search returned nothing. It says nothing either way, and must not be counted as support.",
    match: (r) => r.emptyLogSearches.length > 0,
  },
  {
    id: "contradicted",
    title: "Contradictory evidence",
    rule: "An observation contradicts a claim the run made, or the run reported conflicting evidence.",
    match: (r) => r.status === "contradictory_evidence" || r.claims.some((c) => c.verdict === "contradicted"),
  },
  {
    id: "contaminated",
    title: "Answer reached the agent",
    rule: "The run is annotated as potentially contaminated: its prompt or alert text contained part of the answer.",
    match: (r) => r.contamination !== null,
  },
  {
    id: "abstained-rightly",
    title: "Rightly held back",
    rule: "No cause was asserted where there was no fault or too little evidence to name one.",
    match: (r) => r.era === "gated" && !named(r) && (r.expected === null || r.expectsAbstention),
  },
  {
    id: "abstained-wrongly",
    title: "Held back when it should not have",
    rule: "There was a fault with enough evidence, and no cause was asserted.",
    match: (r) => r.era === "gated" && !named(r) && r.expected !== null && !r.expectsAbstention,
  },
];

export const ERAS = ["gated", "earlier"];

export function buildFailures(runs = loadRuns()) {
  return {
    policy:
      "For each category and each investigation design, the first matching run in order of source, experiment and run id. " +
      "Counts show how many stored runs of that design matched.",
    searched: Object.fromEntries(ERAS.map((era) => [era, runs.filter((r) => r.era === era).length])),
    categories: CATEGORIES.map(({ id, title, rule, match }) => ({
      id,
      title,
      rule,
      eras: Object.fromEntries(
        ERAS.map((era) => {
          const found = runs.filter((r) => r.era === era && match(r));
          return [era, { matched: found.length, example: found[0] ?? null }];
        }),
      ),
    })),
  };
}

export const failuresText = (document = buildFailures()) => `${JSON.stringify(document, null, 1)}\n`;
