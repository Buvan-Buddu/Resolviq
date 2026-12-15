import { expect, test } from "@playwright/test";

test("platform foundation shell loads", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Platform Foundation" })).toBeVisible();
});
