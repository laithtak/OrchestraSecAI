import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

test("uploads synthetic evidence and displays processed text without interpreting markup", async ({ page }) => {
  const email = process.env.GRC_E2E_AUTHOR_EMAIL;
  const password = process.env.GRC_E2E_AUTHOR_PASSWORD;
  if (!email || !password) throw new Error("Provide the local GRC E2E author credentials.");

  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.getByRole("link", { name: "GRC", exact: true }).click();
  await page.getByRole("combobox", { name: "Framework", exact: true })
    .selectOption({ label: "Synthetic GRC Demonstration" });
  await page.getByRole("combobox", { name: "Framework version", exact: true }).selectOption({ label: "1" });

  const title = `GRC artifact browser fixture ${randomUUID()}`;
  await page.getByLabel("Assessment title").fill(title);
  await page.getByRole("button", { name: "Create assessment", exact: true }).click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await page.getByLabel("Evidence title").fill("Synthetic backup verification");
  await page.getByLabel("Source reference").fill("urn:fixture:backup-verification");
  await page.getByLabel("Evidence summary").fill("Browser fixture for uploaded evidence");
  await page.getByRole("button", { name: "Register evidence", exact: true }).click();
  await page.locator("summary").filter({ hasText: /^Evidence files$/ }).click();
  await expect(page.getByText("No evidence files have been uploaded.")).toBeVisible();

  const content = '<em data-evidence-fixture="literal">Synthetic backup review record.</em>';
  const filename = "synthetic-evidence.txt";
  await page.getByLabel("Evidence file", { exact: true }).setInputFiles({
    name: filename,
    mimeType: "text/plain",
    buffer: Buffer.from(content),
  });
  await page.getByRole("combobox", { name: "Classification", exact: true }).selectOption("restricted");
  const upload = page.waitForResponse((response) => (
    response.request().method() === "POST" && new URL(response.url()).pathname.endsWith("/artifacts")
  ));
  await page.getByRole("button", { name: "Upload evidence file", exact: true }).click();
  expect((await upload).status()).toBe(201);

  const artifact = page.getByRole("list", { name: "Evidence files", exact: true })
    .getByRole("listitem").filter({ hasText: filename });
  await expect(artifact).toContainText("Restricted");
  await expect(artifact).toContainText("Latest evidence revision");
  await expect(artifact).toContainText(/Quarantined|Processing|Ready/);
  await expect(async () => {
    await page.getByRole("button", { name: "Refresh file status", exact: true }).click();
    await expect(artifact.getByText("Ready", { exact: true })).toBeVisible({ timeout: 1000 });
  }).toPass({ timeout: 45_000, intervals: [1000, 2000, 5000] });

  await artifact.getByRole("button", { name: "Preview extracted text", exact: true }).click();
  const preview = artifact.getByRole("region", { name: "Preview extracted text", exact: true });
  await expect(preview.locator("pre")).toHaveText(content);
  await expect(preview.locator("[data-evidence-fixture]")).toHaveCount(0);

  const download = page.waitForEvent("download");
  await artifact.getByRole("button", { name: "Download file", exact: true }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe(filename);
  expect(await readFile(await file.path(), "utf-8")).toBe(content);
});
