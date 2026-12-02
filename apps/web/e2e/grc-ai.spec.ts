import { expect, test } from "@playwright/test";

test("owners edit the demo model policy and view persisted usage", async ({ page }) => {
  const email = process.env.GRC_E2E_REVIEWER_EMAIL;
  const password = process.env.GRC_E2E_REVIEWER_PASSWORD;
  if (!email || !password) throw new Error("Provide the local GRC E2E owner credentials.");

  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.getByRole("link", { name: "GRC", exact: true }).click();

  const settings = page.locator("summary").filter({ hasText: /^AI model settings$/ });
  await settings.click();
  await expect(page.getByText("This organization uses a demonstration model configuration.")).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Private inference only" })).toBeChecked();
  await expect(page.getByRole("combobox", { name: "Primary provider" })).toHaveValue("mock");

  const usage = page.getByRole("region", { name: "Daily AI usage" });
  await expect(usage.getByText("Tokens charged to budget")).toBeVisible();
  await expect(usage.getByText(/\d{4}-\d{2}-\d{2} UTC/)).toBeVisible();
  await page.getByRole("button", { name: "Check health", exact: true }).click();
  await expect(page.getByText("Reachable", { exact: true })).toBeVisible();

  const tokens = page.getByRole("spinbutton", { name: "Daily token budget" });
  const current = await tokens.inputValue();
  const updated = String(Number(current) - 1);
  expect(Number(updated)).toBeGreaterThanOrEqual(0);
  await tokens.fill(updated);
  await page.getByRole("button", { name: "Save model settings" }).click();
  await expect(page.getByText("Model settings saved.")).toBeVisible();
  await settings.click();
  await expect(tokens).toHaveCount(0);
  await settings.click();
  await expect(tokens).toHaveValue(updated);
  await tokens.fill(current);
  await page.getByRole("button", { name: "Save model settings" }).click();
  await expect(page.getByText("Model settings saved.")).toBeVisible();
});
