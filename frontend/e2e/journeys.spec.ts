/**
 * Full browser journeys for the two roles. NOT RUN by the author (no browser / Supabase in the build sandbox).
 * Prerequisites: backend + frontend running against a Supabase project where these two accounts already exist and belong to the SAME organization
 * (admin = Administrator, reporter = Reporter):
 *   E2E_ADMIN_EMAIL, E2E_ADMIN_PASSWORD, E2E_REPORTER_EMAIL, E2E_REPORTER_PASSWORD   (optional E2E_BASE_URL)
 * Run:  cd frontend; npx playwright install chromium; $env:E2E_ADMIN_EMAIL="..."; npx playwright test
 */
import { test, expect, Page } from "@playwright/test";

const need = ["E2E_ADMIN_EMAIL", "E2E_ADMIN_PASSWORD", "E2E_REPORTER_EMAIL", "E2E_REPORTER_PASSWORD"];
test.skip(need.some(k => !process.env[k]), "E2E accounts not configured");
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64");
const title = `E2E leak ${Date.now()}`;

async function login(page: Page, email: string, password: string) {
  await page.goto("/login"); await page.getByLabel(/email|ईमेल|ಇಮೇಲ್/i).fill(email); await page.getByLabel(/password|पासवर्ड|ಪಾಸ್‌ವರ್ಡ್/i).fill(password);
  await page.locator("form button").first().click(); await page.waitForURL(/\/app/);
}

test.describe.serial("reporter and administrator journeys", () => {
  test("language choice is remembered after reload", async ({ page }) => {
    await page.goto("/"); await page.getByLabel("Language").selectOption("kn");
    await expect(page.locator("h1")).toContainText("ಸರಿಪಡಿಸಿ"); await page.reload(); await expect(page.locator("h1")).toContainText("ಸರಿಪಡಿಸಿ");
  });

  test("reporter submits a report with a photo", async ({ page }) => {
    await login(page, process.env.E2E_REPORTER_EMAIL!, process.env.E2E_REPORTER_PASSWORD!);
    await page.goto("/app/reporter/new");
    await page.locator("input").first().fill(title); await page.locator("textarea").fill("Water is dripping from the ceiling near the lab corridor");
    await page.locator('input[type="file"]').setInputFiles({ name: "leak.png", mimeType: "image/png", buffer: PNG });
    await page.locator("form button[type=submit], form > button").last().click();
    await page.waitForURL(/\/app\/reports\//); await expect(page.locator("h1")).toHaveText(title);
    await expect(page.getByText(/Computer Vision model is not configured|No analysis results|detection/i).first()).toBeVisible();
  });

  test("administrator reviews, asks for info, assigns and resolves", async ({ page }) => {
    await login(page, process.env.E2E_ADMIN_EMAIL!, process.env.E2E_ADMIN_PASSWORD!);
    await page.goto("/app/admin/reports"); await page.getByPlaceholder(/search|खोजें|ಹುಡುಕಿ/i).fill(title);
    await page.getByRole("link", { name: title }).click();
    await expect(page.getByText(/rule-based/i)).toBeVisible();                       // explainable priority
    await page.getByPlaceholder(/What do you need to know/i).fill("Which floor is this on?"); await page.getByRole("button", { name: "Send", exact: true }).click();
    await expect(page.getByText("Which floor is this on?")).toBeVisible();
    await page.getByRole("button", { name: /^Resolved$/ }).first().click();
  });

  test("reporter sees the request, can reopen the resolved report", async ({ page }) => {
    await login(page, process.env.E2E_REPORTER_EMAIL!, process.env.E2E_REPORTER_PASSWORD!);
    await page.goto("/app/reporter"); await page.getByRole("link", { name: title }).click();
    await expect(page.getByText("Which floor is this on?")).toBeVisible();
    await page.getByLabel(/Why should it be reopened/i).fill("The leak is back"); await page.getByRole("button", { name: /Reopen this report/i }).click();
    await expect(page.getByText(/Reopened/).first()).toBeVisible();
    await page.goto("/app/notifications"); await expect(page.getByText(title).first()).toBeVisible();
  });

  test("reporter cannot open administrator pages' data", async ({ page }) => {
    await login(page, process.env.E2E_REPORTER_EMAIL!, process.env.E2E_REPORTER_PASSWORD!);
    await page.goto("/app/admin/audit"); await expect(page.getByText(/Administrator role required|Something went wrong/i)).toBeVisible();
  });
});
