import { expect, test } from "@playwright/test";

async function loginAs(page: import("@playwright/test").Page, email: string, password = "StrongPass123!") {
  await page.goto("/login");
  await page.getByLabel(/email/i).fill(email);
  await page.getByLabel(/password/i).fill(password);
  await page.getByRole("button", { name: /sign in/i }).click();
}

test.describe("ResolvIQ Full Browser E2E", () => {
  test("1. Cardholder login, dispute submission, notifications, responsive layouts, and logout", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await loginAs(page, "e2e_ch@resolviq.com");
    await page.waitForURL(/\/cardholder/, { timeout: 10000 });
    await expect(page.getByText(/Welcome/i)).toBeVisible();

    // Role-based navigation -> Raise Dispute
    await page.getByRole("link", { name: "Raise Dispute" }).click();
    const row = page
      .locator("tr", { hasText: "E2E Coffee Shop" })
      .filter({ has: page.locator("button:not([disabled])") })
      .first();
    await expect(row).toBeVisible({ timeout: 10000 });
    await row.locator("button").first().click();

    // Step 2: Select Reason Code (Duplicate Charge) -> Continue
    await expect(page.getByText(/Step 2: Select Dispute Reason/i)).toBeVisible();
    await page.getByText(/Duplicate/i).first().click();
    await page.getByRole("button", { name: "Continue", exact: true }).click();

    // Step 3: Reason-specific details -> Continue
    await expect(page.getByText(/Step 3:/i)).toBeVisible();
    await page.getByRole("button", { name: "Continue", exact: true }).click();

    // Step 4: Fill description + attach required duplicate statement -> Review Submission
    await page.locator("textarea").first().fill("Charged twice at E2E Coffee Shop.");
    await page.locator('input[type="file"]').first().setInputFiles({
      name: "duplicate-statement.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("Statement showing duplicate charge at E2E Coffee Shop."),
    });
    await page.getByRole("button", { name: "Review Submission", exact: true }).click();

    // Step 5: Submit Dispute -> Confirm dialog
    await expect(page.getByText(/Step 5: Review Dispute Details/i)).toBeVisible();
    await page.getByRole("button", { name: "Submit Dispute", exact: true }).click();
    const confirmBtn = page.getByRole("button", { name: /Confirm/i });
    if (await confirmBtn.isVisible({ timeout: 2000 }).catch(() => false)) {
      await confirmBtn.click();
    }
    await expect(page.getByText(/Dispute Submitted Successfully/i)).toBeVisible({ timeout: 10000 });

    // Role-based navigation -> Notifications & responsive checks
    await page.getByRole("link", { name: "Notifications" }).click();
    await expect(page.getByRole("heading", { name: /notification center/i })).toBeVisible();

    await page.setViewportSize({ width: 768, height: 1024 });
    await expect(page.getByRole("heading", { name: /notification center/i })).toBeVisible();

    await page.setViewportSize({ width: 375, height: 812 });
    await expect(page.getByLabel("Toggle navigation menu")).toBeVisible();

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.getByRole("button", { name: /sign out/i }).click();
    await page.waitForURL(/\/login/, { timeout: 10000 });
  });

  test("2. Analyst workflow: dashboard, case queue, and internal note", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await loginAs(page, "e2e_an@resolviq.com");
    await page.waitForURL(/\/analyst/, { timeout: 10000 });

    await page.getByRole("link", { name: "Case Queue" }).click();
    await expect(page.getByText(/DSP-/i).first()).toBeVisible({ timeout: 10000 });

    // Open first case in queue -> Open Investigation Workspace
    await page.getByRole("link", { name: /DSP-/i }).first().click();
    await page.getByRole("link", { name: /Open Investigation Workspace/i }).click();
    await expect(page.getByText(/Internal Analyst Notes/i)).toBeVisible({ timeout: 10000 });

    const noteInput = page.locator("textarea").first();
    await noteInput.fill("E2E analyst verification note.");
    await page.getByRole("button", { name: "Add Internal Note" }).click();
    await expect(
      page.getByRole("paragraph").filter({ hasText: "E2E analyst verification note." }).first(),
    ).toBeVisible({ timeout: 10000 });
  });

  test("3. Supervisor workflow: dashboard and pending write-off approvals", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await loginAs(page, "e2e_sup@resolviq.com");
    await page.waitForURL(/\/supervisor/, { timeout: 10000 });

    await expect(page.getByText(/Supervisor/i).first()).toBeVisible();
    await expect(page.getByText("APR-E2E-001")).toBeVisible({ timeout: 10000 });
  });

  test("4. Operations Manager workflow: analytics, reports preview, and CSV download", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await loginAs(page, "e2e_ops@resolviq.com");
    await page.waitForURL(/\/operations/, { timeout: 10000 });

    await page.getByRole("link", { name: "Analytics" }).click();
    await expect(page.getByRole("heading", { name: /Analytics & Performance/i })).toBeVisible({
      timeout: 10000,
    });

    await page.getByRole("link", { name: "Reports & CSV" }).click();
    await expect(page.getByRole("heading", { name: /Operational Reports & CSV Exports/i })).toBeVisible();
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /Export CSV/i }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toContain(".csv");
  });
});
