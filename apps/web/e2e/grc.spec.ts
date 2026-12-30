import { readFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import { expect, test, type Page, type Response } from "@playwright/test";

const apiOrigin = new URL(process.env.GRC_E2E_API_URL ?? "http://127.0.0.1:58001").origin;

function account(role: "AUTHOR" | "REVIEWER" | "OTHER") {
  const email = process.env[`GRC_E2E_${role}_EMAIL`];
  const password = process.env[`GRC_E2E_${role}_PASSWORD`];
  if (!email || !password) throw new Error(`Provide the local GRC E2E credentials for ${role}.`);
  return { email, password };
}

async function signIn(page: Page, credentials: ReturnType<typeof account>) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(credentials.email);
  await page.getByLabel("Password").fill(credentials.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.getByRole("link", { name: "GRC", exact: true }).click();
  await expect(page.getByRole("heading", { name: "GRC workspace" })).toBeVisible();
}

async function expectSuccessful(response: Response) {
  expect(response.ok(), `${response.request().method()} ${new URL(response.url()).pathname} returned ${response.status()}`).toBe(true);
}

async function submit(page: Page, label: string, path: string) {
  const response = page.waitForResponse((candidate) => (
    candidate.request().method() === "POST" && new URL(candidate.url()).pathname === path
  ));
  await page.getByRole("button", { name: label, exact: true }).click();
  const result = await response;
  await expectSuccessful(result);
  return result;
}

async function chooseFirst(select: ReturnType<Page["getByLabel"]>) {
  await expect.poll(async () => select.locator("option").count()).toBeGreaterThan(1);
  return (await select.selectOption({ index: 1 }))[0];
}

function metric(page: Page, title: string) {
  return page.locator("dl > div").filter({ has: page.getByText(title, { exact: true }) });
}

test("records a conclusion, approves it with a different user, and invalidates it after supersession", async ({ browser, baseURL }) => {
  const author = await browser.newPage({ baseURL });
  const reviewer = await browser.newPage({ baseURL });
  const outsider = await browser.newPage({ baseURL });
  for (const page of [author, reviewer, outsider]) page.setDefaultTimeout(20_000);
  const title = `GRC browser fixture ${randomUUID()}`;
  const base = "/api/v1/grc";

  try {
    await signIn(author, account("AUTHOR"));
    await author.getByRole("combobox", { name: "Framework", exact: true })
      .selectOption({ label: "Synthetic GRC Demonstration" });
    await author.getByRole("combobox", { name: "Framework version", exact: true })
      .selectOption({ label: "1" });
    await expect(author.getByText(/This framework is for demonstration/).first()).toBeVisible();
    await author.getByLabel("Assessment title").fill(title);
    const created = await submit(author, "Create assessment", `${base}/assessments`);
    const { id: assessmentId } = await created.json() as { id: string };
    const path = `${base}/assessments/${assessmentId}`;
    await expect(author.getByRole("heading", { name: title })).toBeVisible();
    await expect(metric(author, "Readiness")).toContainText("0%");

    await author.getByLabel("Evidence title").fill("Synthetic access review");
    await author.getByLabel("Source reference").fill("urn:fixture:access-review:v1");
    await author.getByLabel("Evidence summary").fill("Synthetic reviewers checked user access.");
    await submit(author, "Register evidence", `${path}/evidence`);
    await expect(author.getByText("Synthetic access review", { exact: true })).toBeVisible();

    const [controlId] = await author.getByRole("combobox", { name: "Control", exact: true })
      .selectOption({ label: "DEMO-01 · Access review" });
    await chooseFirst(author.getByLabel("Select a current evidence revision"));
    await author.getByLabel("Rationale", { exact: true }).fill("The access review confirms the synthetic requirement.");
    const submitted = await submit(author, "Submit conclusion", `${path}/controls/${controlId}/conclusions`);
    const { id: conclusionId } = await submitted.json() as { id: string };
    await expect(author.getByText("Awaiting review")).toBeVisible();
    await expect(author.getByRole("button", { name: "Approve conclusion" })).toHaveCount(0);
    await expect(metric(author, "Readiness")).toContainText("0%");

    await signIn(reviewer, account("REVIEWER"));
    await reviewer.getByRole("button", { name: `Open assessment: ${title}` }).click();
    await expect(reviewer.getByRole("heading", { name: title })).toBeVisible();
    await reviewer.getByRole("combobox", { name: "Control", exact: true }).selectOption(controlId);
    await reviewer.getByLabel("Review note").fill("Independent review confirmed the registered evidence.");
    await submit(reviewer, "Approve conclusion", `${path}/conclusions/${conclusionId}/review`);
    await expect(reviewer.getByText("Approved", { exact: true }).first()).toBeVisible();
    await expect(metric(reviewer, "Readiness")).toContainText("Applicable · 3");
    await expect(metric(reviewer, "Readiness").locator("dd").first()).toHaveText("33.3%");
    await expect(metric(reviewer, "Evidence coverage").locator("dd").first()).toHaveText("33.3%");

    const download = reviewer.waitForEvent("download");
    await reviewer.getByRole("button", { name: "Export assessment CSV" }).click();
    const report = await download;
    expect(report.suggestedFilename()).toBe(`assessment-${assessmentId}.csv`);
    const csv = await readFile(await report.path(), "utf8");
    expect(csv).toContain("evidence_revision_ids");
    expect(csv).toContain(conclusionId);
    expect(csv).toContain("DEMO-01");
    expect(csv).toContain("DEMO-03");

    const revisionSummary = author.locator("summary").filter({ hasText: /^Register new revision$/ });
    await revisionSummary.click();
    const revisionForm = author.locator("details").filter({ has: revisionSummary });
    await revisionForm.getByLabel("Source reference").fill("urn:fixture:access-review:v2");
    await revisionForm.getByLabel("Evidence summary").fill("A new synthetic review still needs assessment.");
    const superseded = author.waitForResponse((candidate) => {
      const requestPath = new URL(candidate.url()).pathname;
      return candidate.request().method() === "POST" &&
        requestPath.startsWith(`${path}/evidence/`) && requestPath.endsWith("/revisions");
    });
    await revisionForm.getByRole("button", { name: "Register new revision", exact: true }).click();
    await expectSuccessful(await superseded);
    await author.locator("summary").filter({ hasText: /^Evidence revision history$/ }).click();
    await expect(author.getByText("Revision 1 · urn:fixture:access-review:v1", { exact: true })).toBeVisible();
    await reviewer.getByRole("button", { name: "Refresh", exact: true }).click();
    await expect(metric(reviewer, "Readiness").locator("dd").first()).toHaveText("0%");
    await expect(metric(reviewer, "Evidence coverage").locator("dd").first()).toHaveText("0%");
    await expect(reviewer.getByRole("table").getByText("Insufficient evidence")).toBeVisible();

    await signIn(outsider, account("OTHER"));
    await expect(outsider.getByRole("heading", { name: "Assessments", exact: true })).toBeVisible();
    await expect(outsider.getByRole("button", { name: `Open assessment: ${title}` })).toHaveCount(0);
    const statuses = await outsider.evaluate(async ({ origin, endpoint }) => {
      const headers = { Authorization: `Bearer ${localStorage.getItem("access_token")}` };
      const urls = [endpoint, `${endpoint}/evidence`];
      const responses = await Promise.all(urls.map((url) => fetch(`${origin}${url}`, { headers })));
      return responses.map((response) => response.status);
    }, { origin: apiOrigin, endpoint: path });
    expect(statuses).toEqual([404, 404]);
    await outsider.getByRole("combobox", { name: "Language", exact: true }).selectOption("ar");
    const arabicHeading = outsider.getByRole("heading", { name: "مساحة عمل الحوكمة والمخاطر والامتثال" });
    await expect(outsider.locator('[lang="ar"][dir="rtl"]').filter({ has: arabicHeading })).toBeVisible();
  } catch (error) {
    for (const [role, page] of [["author", author], ["reviewer", reviewer], ["outsider", outsider]] as const) {
      await test.info().attach(`${role}-workspace`, {
        body: await page.locator("main").ariaSnapshot({ timeout: 1000 }).catch(() => "Workspace unavailable"),
        contentType: "text/plain",
      });
    }
    throw error;
  } finally {
    await Promise.all([author.close(), reviewer.close(), outsider.close()]);
  }
});

test("registers an owned risk and reads persisted server scores", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(process.env.GRC_E2E_AUTHOR_EMAIL!);
  await page.getByLabel("Password").fill(process.env.GRC_E2E_AUTHOR_PASSWORD!);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.goto("/grc");
  const register = page.getByText("Organization risk register", { exact: true });
  await register.click();
  const title = "Backup review " + Date.now();
  await page.getByLabel("Risk title").fill(title);
  await page.getByLabel("Risk description").fill("Synthetic recovery delay");
  await page.getByLabel("Risk treatment").fill("Schedule a restore drill");
  for (const [name, value] of Object.entries({
    "Likelihood": "4", "Impact": "5", "Residual likelihood": "2", "Residual impact": "3",
  })) {
    await page.getByRole("combobox", { name, exact: true }).selectOption(value);
  }
  await page.getByRole("button", { name: "Register risk with me as owner" }).click();
  const record = page.getByRole("listitem").filter({ hasText: title });
  await expect(record).toContainText("Inherent risk 20/25");
  await page.reload();
  await register.click();
  await expect(record).toContainText("Residual risk 6/25");
});
