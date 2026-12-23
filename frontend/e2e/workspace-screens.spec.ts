import { test, expect, type Page } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";
import { buildMockIncidentSnapshot } from "./utils/live-investigation-mocks";

/**
 * The investigation workspace surfaces: Dashboard, Investigate (search +
 * create), and the Theater's Evidence and Report views. Runs against
 * `next dev` with no backend. The live list endpoint is intercepted the same
 * way `incidents-corpus.spec.ts` does it, because these pages call it and an
 * unreachable backend would otherwise surface as a 502 console error. The
 * only live data here is a clearly labelled test fixture.
 */

async function mockLiveList(page: Page, body: unknown[]) {
  await page.route("**/api/argus/incidents", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  });
}

test.describe("Dashboard", () => {
  test("renders real corpus figures and an honest empty live state", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await mockLiveList(page, []);
    await page.goto("/dashboard");

    await expect(page.locator("h1")).toHaveText("Dashboard");
    await expect(page.getByRole("list", { name: "Accepted replays" }).getByRole("listitem")).toHaveCount(5);
    await expect(page.getByText("Nothing needs attention")).toBeVisible();
    await expect(page.getByText("No live investigations yet")).toBeVisible();

    guard.assertClean();
  });

  test("surfaces live investigations awaiting a decision first", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await mockLiveList(page, [
      buildMockIncidentSnapshot({ incident_id: "INC-E2E-RUNNING", status: "investigating" }),
      buildMockIncidentSnapshot({ incident_id: "INC-E2E-APPROVAL", status: "pending_approval", hypothesis: "pool exhausted", confidence: 0.71 }),
    ]);
    await page.goto("/dashboard");

    const attention = page.getByRole("list", { name: "Investigations needing attention" });
    await expect(attention.getByRole("listitem")).toHaveCount(2);
    await expect(attention.getByRole("listitem").first()).toContainText("INC-E2E-APPROVAL");
    await expect(attention.getByRole("listitem").first()).toContainText("71% confidence");

    guard.assertClean();
  });

  test("quick search hands the query to the Investigate page", async ({ page }) => {
    await mockLiveList(page, []);
    await page.goto("/dashboard");
    await page.getByRole("searchbox", { name: "Search investigations" }).fill("saturation");
    await page.getByRole("searchbox", { name: "Search investigations" }).press("Enter");
    await expect(page).toHaveURL(/\/investigate\?q=saturation/, { timeout: 20_000 });
    await expect(page.getByRole("list", { name: "Matching investigations" }).getByRole("listitem")).toHaveCount(1);
  });
});

test.describe("Investigate: search", () => {
  test("filters across sources and keeps filters in the URL", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await mockLiveList(page, [buildMockIncidentSnapshot({ incident_id: "INC-E2E-LIVE", status: "failed", service: "payment-service" })]);
    await page.goto("/investigate");

    const results = page.getByRole("list", { name: "Matching investigations" });
    await expect(results.getByRole("listitem")).toHaveCount(6);

    await page.getByRole("radio", { name: /Live/ }).click();
    await expect(page).toHaveURL(/source=live/);
    await expect(results.getByRole("listitem")).toHaveCount(1);

    await page.getByRole("radio", { name: /All/ }).click();
    await page.getByRole("searchbox", { name: "Search investigations" }).fill("REAL-INC-004");
    await expect(page).toHaveURL(/q=REAL-INC-004/);
    await expect(results.getByRole("listitem")).toHaveCount(1);

    await page.getByRole("searchbox", { name: "Search investigations" }).fill("no-such-investigation-term");
    await expect(page.getByText("No investigations match")).toBeVisible();

    guard.assertClean();
  });
});

test.describe("Investigation workspace views", () => {
  test("the Evidence view separates observations from the claims that cite them", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-005?view=evidence");

    await expect(page.getByRole("tab", { name: /^Evidence\s*\d+$/ })).toHaveAttribute("aria-selected", "true");
    await expect(page).toHaveURL(/view=evidence/);
    const list = page.getByRole("list", { name: "Evidence items" });
    await expect(list.getByRole("listitem")).toHaveCount(12);

    await page.getByRole("radio", { name: /Tool/ }).click();
    await expect(list.getByRole("listitem")).toHaveCount(9);

    // A cited tool observation shows the citing claim, labelled as model interpretation.
    await list.getByRole("button").filter({ hasText: "Cited by" }).first().click();
    await expect(page.getByRole("region", { name: "Claims citing this evidence" }).getByText("Model interpretation")).toBeVisible();

    guard.assertClean();
  });

  test("the Report view shows the evaluator verdict and never claims a review", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-005");
    await page.getByRole("tab", { name: "Report" }).click();

    await expect(page).toHaveURL(/view=report/);
    await expect(page.getByText("Derived, not reviewed")).toBeVisible();
    await expect(page.getByRole("heading", { name: /Evaluation against ground truth/ })).toBeVisible();
    await expect(page.getByText("Overall: fail")).toBeVisible();

    // Evidence references jump to the Evidence view with that item selected.
    await page.getByRole("button", { name: "Open evidence E4" }).first().click();
    await expect(page.getByRole("tab", { name: /^Evidence\s*\d+$/ })).toHaveAttribute("aria-selected", "true");
    await expect(page.getByRole("article", { name: "Evidence E4" })).toBeVisible();

    guard.assertClean();
  });

  test("tabs support arrow-key navigation", async ({ page }) => {
    await page.goto("/incidents/REAL-INC-003");
    const investigationTab = page.getByRole("tab", { name: "Investigation" });
    await investigationTab.focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("tab", { name: /^Timeline\s*\d+$/ })).toBeFocused();
    await expect(page.getByRole("tab", { name: /^Timeline\s*\d+$/ })).toHaveAttribute("aria-selected", "true");
    await page.keyboard.press("End");
    await expect(page.getByRole("tab", { name: "Report" })).toHaveAttribute("aria-selected", "true");
  });
});

test.describe("Approvals queue", () => {
  test("lists only investigations awaiting a decision and requires a confirm step", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await mockLiveList(page, [
      buildMockIncidentSnapshot({
        incident_id: "INC-E2E-GATE",
        status: "pending_approval",
        hypothesis: "pool exhausted",
        confidence: 0.64,
        interrupt: { question: "Approve rollback of checkout-service?", proposed_action: { type: "rollback_deploy", target: "checkout-service" } },
      }),
      buildMockIncidentSnapshot({ incident_id: "INC-E2E-DONE", status: "completed", approval_decision: "approved" }),
    ]);
    let approveCalls = 0;
    await page.route("**/api/argus/incidents/INC-E2E-GATE/approve", async (route) => {
      approveCalls += 1;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(buildMockIncidentSnapshot({ incident_id: "INC-E2E-GATE", status: "completed", approval_decision: "approved" })),
      });
    });

    await page.goto("/approvals");
    await expect(page.getByRole("list", { name: "Investigations awaiting a decision" }).getByRole("listitem")).toHaveCount(1);
    await expect(page.getByRole("list", { name: "Recent approval decisions" }).getByRole("listitem")).toHaveCount(1);
    await expect(page.getByText("Approve rollback of checkout-service?")).toBeVisible();

    await page.getByRole("button", { name: "Approve…" }).click();
    expect(approveCalls).toBe(0);
    await expect(page.getByText(/action execution is simulated/)).toBeVisible();
    await page.getByRole("button", { name: "Confirm approval" }).click();
    await expect(page.getByText("Decision recorded by the backend.")).toBeVisible();
    expect(approveCalls).toBe(1);

    guard.assertClean();
  });

  test("shows an honest empty state when nothing is waiting", async ({ page }) => {
    await mockLiveList(page, []);
    await page.goto("/approvals");
    await expect(page.getByText("No decisions waiting")).toBeVisible();
  });
});

test.describe("Services", () => {
  test("directory links to a service detail with ARGUS-claim roles", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await mockLiveList(page, []);
    await page.goto("/services");
    await expect(page.getByRole("list", { name: "Services" }).getByRole("listitem").first()).toBeVisible();
    await page.getByRole("link", { name: /^product-catalog-service/ }).click();
    await expect(page).toHaveURL(/\/services\/product-catalog-service/, { timeout: 20_000 });
    await expect(page.locator("h1")).toHaveText("product-catalog-service");
    await expect(page.getByRole("link", { name: "REAL-INC-005" }).first()).toBeVisible();
    guard.assertClean();
  });

  test("an unknown service shows a not-found state", async ({ page }) => {
    await mockLiveList(page, []);
    await page.goto("/services/no-such-service");
    await expect(page.getByText("Service not found")).toBeVisible();
  });
});

test.describe("Compare", () => {
  test("compares two accepted replays and can show differences only", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await mockLiveList(page, []);
    await page.goto("/compare?a=REAL-INC-003&b=REAL-INC-005");
    const table = page.getByRole("table", { name: /Comparison of REAL-INC-003 and REAL-INC-005/ });
    await expect(table).toBeVisible();
    await expect(table.getByRole("row", { name: /^Overall/ })).toContainText("Pass");
    await expect(table.getByRole("row", { name: /^Overall/ })).toContainText("Fail");

    await page.getByLabel(/Differences only/).check();
    await expect(page).toHaveURL(/diff=1/);
    await expect(table.getByRole("row", { name: /^Production model/ })).toHaveCount(0);
    guard.assertClean();
  });
});

test.describe("Workspace: Timeline and Forensics", () => {
  test("the timeline ledger filters records and can view an earlier point", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-005?view=timeline");
    const ledger = page.getByRole("list", { name: "Event ledger" });
    await expect(ledger.getByRole("listitem")).toHaveCount(22);

    await page.getByLabel("With evidence only").check();
    const withEvidence = await ledger.getByRole("listitem").count();
    expect(withEvidence).toBeGreaterThan(0);
    expect(withEvidence).toBeLessThan(22);
    await page.getByLabel("With evidence only").uncheck();

    await ledger.getByRole("listitem").nth(3).getByRole("button", { name: "View as of here" }).click();
    await expect(page.locator("header").getByText("Historical investigation state")).toBeVisible();
    await expect(ledger.getByRole("listitem")).toHaveCount(4);
    guard.assertClean();
  });

  test("forensics shows the accepted package at the latest point and withholds it historically", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-005?view=forensics");
    await expect(page.getByRole("heading", { name: /Forensic questions/ })).toBeVisible();
    await expect(page.getByText("Rag primed incorrect mechanism")).toBeVisible();

    await page.getByRole("tab", { name: /^Timeline/ }).click();
    await page.getByRole("list", { name: "Event ledger" }).getByRole("listitem").nth(2).getByRole("button", { name: "View as of here" }).click();
    await page.getByRole("tab", { name: "Forensics" }).click();
    await expect(page.getByText(/only shown at the latest point in the timeline/)).toBeVisible();
    guard.assertClean();
  });
});
