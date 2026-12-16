import { expect, test } from "@playwright/test";

const TEST_PASSWORD = process.env.E2E_TEST_PASSWORD;
if (!TEST_PASSWORD) {
  throw new Error("E2E_TEST_PASSWORD environment variable must be set to run multi-role E2E tests.");
}

async function loginAs(page: import("@playwright/test").Page, email: string) {
  await page.goto("/login");
  await page.getByLabel(/email/i).fill(email);
  await page.getByLabel(/password/i).fill(TEST_PASSWORD!);
  await page.getByRole("button", { name: /sign in/i }).click();
}

test.describe("Multi-Role Authentication, Routing & RBAC (All 5 Roles)", () => {
  test("1. CARDHOLDER: common login, badge, /cardholder workspace, nav, and logout", async ({ page }) => {
    await loginAs(page, "e2e_ch@resolviq.com");
    await page.waitForURL(/\/cardholder/, { timeout: 10000 });
    await expect(page.getByText("CARDHOLDER", { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("link", { name: "My Cards" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Raise Dispute" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Admin Console" })).toHaveCount(0);
    await page.screenshot({ path: "../docs/screenshots/dashboard-cardholder.png" });

    await page.getByRole("button", { name: /sign out/i }).click();
    await page.waitForURL(/\/login/, { timeout: 10000 });
  });

  test("2. DISPUTE_ANALYST: common login, badge, /analyst workspace, case queue, investigation, and logout", async ({
    page,
  }) => {
    await loginAs(page, "e2e_an@resolviq.com");
    await page.waitForURL(/\/analyst/, { timeout: 10000 });
    await expect(page.getByText("DISPUTE_ANALYST", { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: /Analyst Dashboard/i })).toBeVisible();
    await page.screenshot({ path: "../docs/screenshots/dashboard-analyst.png" });

    await page.getByRole("link", { name: "Case Queue", exact: true }).click();
    await expect(page.getByRole("link", { name: /DSP-/i }).first()).toBeVisible({ timeout: 10000 });
    await page.getByRole("link", { name: /DSP-/i }).first().click();
    await page.getByRole("link", { name: /Open Investigation Workspace/i }).click();
    await expect(page.getByText(/Internal Analyst Notes/i)).toBeVisible({ timeout: 10000 });

    await page.getByRole("button", { name: /sign out/i }).click();
    await page.waitForURL(/\/login/, { timeout: 10000 });
  });

  test("3. DISPUTE_SUPERVISOR: common login, badge, /supervisor workspace, approvals, workload, and logout", async ({
    page,
  }) => {
    await loginAs(page, "e2e_sup@resolviq.com");
    await page.waitForURL(/\/supervisor/, { timeout: 10000 });
    await expect(page.getByText("DISPUTE_SUPERVISOR", { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: /Supervisor Workspace/i })).toBeVisible();
    await expect(page.getByText("APR-E2E-001")).toBeVisible({ timeout: 10000 });
    await page.screenshot({ path: "../docs/screenshots/dashboard-supervisor.png" });

    await page.getByRole("link", { name: "Team Workload" }).click();
    await expect(page).toHaveURL(/\/supervisor\/workload/);

    await page.getByRole("button", { name: /sign out/i }).click();
    await page.waitForURL(/\/login/, { timeout: 10000 });
  });

  test("4. OPERATIONS_MANAGER: common login, badge, /operations workspace, analytics, reports, CSV, and logout", async ({
    page,
  }) => {
    await loginAs(page, "e2e_ops@resolviq.com");
    await page.waitForURL(/\/operations/, { timeout: 10000 });
    await expect(page.getByText("OPERATIONS_MANAGER", { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: /Operations Management Dashboard/i })).toBeVisible();
    await page.screenshot({ path: "../docs/screenshots/dashboard-operations.png" });

    await page.getByRole("link", { name: "Analytics" }).click();
    await expect(page.getByRole("heading", { name: /Analytics & Performance/i })).toBeVisible();

    await page.getByRole("link", { name: "Reports & CSV" }).click();
    const dlPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /Export CSV/i }).click();
    const dl = await dlPromise;
    expect(dl.suggestedFilename()).toContain(".csv");

    await page.getByRole("button", { name: /sign out/i }).click();
    await page.waitForURL(/\/login/, { timeout: 10000 });
  });

  test("5. ADMINISTRATOR: common login, badge, /admin console, users, reason codes, SLA, system config, refresh persistence, and logout", async ({
    page,
  }) => {
    await loginAs(page, "e2e_admin@resolviq.com");
    await page.waitForURL(/\/admin/, { timeout: 10000 });
    await expect(page.getByText("ADMINISTRATOR", { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "Administration Console" })).toBeVisible();
    await expect(page.getByText("e2e_admin@resolviq.com")).toBeVisible({ timeout: 10000 });
    await page.screenshot({ path: "../docs/screenshots/dashboard-admin.png" });

    // Tabs: Reason Code Configuration, SLA Configuration, System Configuration
    await page.getByRole("button", { name: "Reason Code Configuration" }).click();
    await expect(page.getByRole("cell", { name: "FRAUD", exact: true })).toBeVisible({ timeout: 10000 });

    await page.getByRole("button", { name: "SLA Configuration" }).click();
    await expect(page.getByText(/SLA Duration/i)).toBeVisible({ timeout: 10000 });

    await page.getByRole("button", { name: "System Configuration" }).click();
    await expect(page.getByText(/Write-Off Approval Threshold/i)).toBeVisible({ timeout: 10000 });

    // Browser reload restores session cleanly on /admin
    await page.reload();
    await expect(page.getByRole("heading", { name: "Administration Console" })).toBeVisible({
      timeout: 10000,
    });

    await page.getByRole("button", { name: /sign out/i }).click();
    await page.waitForURL(/\/login/, { timeout: 10000 });
  });

  test("6. Security: unauthenticated redirects & cross-role URL access denied", async ({ page }) => {
    for (const protectedPath of ["/cardholder", "/analyst", "/supervisor", "/operations", "/admin"]) {
      await page.goto(protectedPath);
      await page.waitForURL(/\/login/, { timeout: 10000 });
    }

    // Cardholder cannot access analyst, supervisor, operations, or admin URLs
    await loginAs(page, "e2e_ch@resolviq.com");
    await page.waitForURL(/\/cardholder/, { timeout: 10000 });
    for (const forbiddenPath of ["/analyst", "/supervisor", "/operations", "/admin"]) {
      await page.goto(forbiddenPath);
      await page.waitForURL(/\/access-denied/, { timeout: 10000 });
    }
  });
});
