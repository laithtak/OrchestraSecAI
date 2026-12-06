import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

test("uploads synthetic evidence and displays processed text without interpreting markup", async ({ page, request }) => {
  const email = process.env.GRC_E2E_AUTHOR_EMAIL;
  const password = process.env.GRC_E2E_AUTHOR_PASSWORD;
  const otherEmail = process.env.GRC_E2E_OTHER_EMAIL;
  const otherPassword = process.env.GRC_E2E_OTHER_PASSWORD;
  if (!email || !password || !otherEmail || !otherPassword) {
    throw new Error("Provide the local GRC E2E author and other tenant credentials.");
  }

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
  const uploaded = await upload;
  expect(uploaded.status()).toBe(201);
  const uploadedArtifact = await uploaded.json() as { id: string };

  const artifact = page.getByRole("list", { name: "Evidence files", exact: true })
    .getByRole("listitem").filter({ hasText: filename });
  await expect(artifact).toContainText("Restricted");
  await expect(artifact).toContainText("Latest evidence revision");
  await expect(artifact).toContainText(/Quarantined|Processing|Ready/);
  await expect(async () => {
    await page.getByRole("button", { name: "Refresh file status", exact: true }).click();
    await expect(artifact.getByText("Ready", { exact: true })).toBeVisible({ timeout: 1000 });
  }).toPass({ timeout: 90_000, intervals: [1000, 2000, 5000] });

  await artifact.getByRole("button", { name: "Preview extracted text", exact: true }).click();
  const preview = artifact.getByRole("region", { name: "Preview extracted text", exact: true });
  await expect(preview.locator("pre")).toHaveText(content);
  await expect(preview.locator("[data-evidence-fixture]")).toHaveCount(0);

  const download = page.waitForEvent("download");
  await artifact.getByRole("button", { name: "Download file", exact: true }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe(filename);
  expect(await readFile(await file.path(), "utf-8")).toBe(content);

  const artifactListUrl = new URL(uploaded.url());
  const assessmentPath = artifactListUrl.pathname.split("/evidence/")[0];
  const artifactUrl = `${artifactListUrl.origin}${assessmentPath}/artifacts/${uploadedArtifact.id}`;
  const login = await request.post(`${artifactListUrl.origin}/api/v1/auth/login`, {
    data: { email: otherEmail, password: otherPassword },
  });
  expect(login.ok()).toBe(true);
  const { access_token: outsiderToken } = await login.json() as { access_token: string };
  for (const endpoint of ["preview", "download"]) {
    const denied = await request.get(`${artifactUrl}/${endpoint}`, {
      headers: { Authorization: `Bearer ${outsiderToken}` },
    });
    expect(denied.status()).toBe(404);
  }
});
