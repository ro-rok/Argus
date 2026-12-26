import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

const tab = (name: string) => ({ name: new RegExp(`^${name}`) });

test.describe("Recorded run: one run in three views", () => {
  test("opens on the recorded answer, then shows the evidence and the full timeline", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/recorded-run");
    await expect(page.locator("h1")).toHaveCount(1);
    const scene = page.locator(".scene");
    await expect(scene.getByRole("heading", { name: /The right service/ })).toBeVisible();
    await expect(scene.getByText("Escalated by ARGUS").first()).toBeVisible();

    await page.getByRole("tab", tab("Evidence")).click();
    await expect(scene.getByRole("list", { name: "What ARGUS answered" }).getByRole("listitem")).toHaveCount(5);
    await expect(scene.getByText("Nothing cited")).toBeVisible();

    await page.getByRole("tab", tab("Timeline")).click();
    const steps = scene.getByRole("group", { name: "Steps in recorded order" }).getByRole("button");
    await expect(steps).toHaveCount(22);
    await steps.nth(2).click();
    await expect(steps.nth(2)).toHaveAttribute("aria-current", "step");
    await expect(scene.getByText("Step 3", { exact: true })).toBeVisible();
    guard.assertClean();
  });

  test("scrolling moves through the three views and back", async ({ page }) => {
    await page.goto("/recorded-run");
    await expect(page.locator(".scene")).toHaveAttribute("data-ready", "true");
    const length = await page.evaluate(() => {
      const wrap = document.querySelector<HTMLElement>(".stage-wrap")!;
      const stage = document.querySelector<HTMLElement>(".stage")!;
      return wrap.offsetHeight - stage.offsetHeight;
    });
    for (const [part, name] of [[0.5, "Evidence"], [1, "Timeline"], [0, "Answer"]] as const) {
      await page.evaluate((top) => window.scrollTo({ top, behavior: "instant" }), length * part);
      await expect(page.getByRole("tab", tab(name))).toHaveAttribute("aria-selected", "true");
    }
  });

  test("the keyboard reaches every view, and hidden views take no focus", async ({ page }) => {
    await page.goto("/recorded-run");
    await page.getByRole("tab", tab("Answer")).focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("tab", tab("Evidence"))).toBeFocused();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("tab", tab("Timeline"))).toBeFocused();
    await expect(page.locator('[data-layer="claims"]')).toHaveAttribute("inert", "");
    await expect(page.locator('[data-layer="history"]')).not.toHaveAttribute("inert", "");
    // The steps can take focus once the view has finished arriving.
    await expect(page.locator(".scene")).toHaveAttribute("data-settled", "true");
    await page.locator(".plate.on").focus();
    await expect(page.locator(".plate.on")).toBeFocused();
    await page.keyboard.press("Home");
    await expect(page.locator(".plate").first()).toBeFocused();
  });

  test("the list view holds the same run without the scene", async ({ page }) => {
    await page.goto("/recorded-run");
    await page.getByRole("button", { name: "Show as a list" }).click();
    await expect(page.locator(".scene")).toHaveCount(0);
    await page.getByRole("tab", tab("Timeline")).click();
    await expect(page.locator(".fl-steps button")).toHaveCount(22);
  });

  test("with reduced motion the views switch in place and nothing depends on scrolling", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/recorded-run");
    const slack = await page.evaluate(
      () => document.querySelector<HTMLElement>(".stage-wrap")!.offsetHeight - document.querySelector<HTMLElement>(".stage")!.offsetHeight,
    );
    expect(slack).toBeLessThanOrEqual(1);
    await page.getByRole("tab", tab("Timeline")).click();
    await expect(page.locator(".scene")).toHaveAttribute("data-settled", "true");
    await expect(page.locator(".plate").first()).toBeVisible();
  });

  test("the theme choice is applied before paint and survives a reload", async ({ page }) => {
    await page.goto("/recorded-run");
    await expect(page.locator("html")).toHaveClass(/\bdark\b/);
    await page.getByRole("button", { name: "Light theme" }).click();
    await expect(page.locator("html")).toHaveClass(/\blight\b/);
    await page.reload();
    await expect(page.locator("html")).toHaveClass(/\blight\b/);
    await expect(page.getByRole("button", { name: "Light theme" })).toHaveAttribute("aria-pressed", "true");
  });
});
