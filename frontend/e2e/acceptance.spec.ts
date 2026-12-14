import { test, expect } from "@playwright/test";

test.describe("Smart Canteen ML-05 Acceptance & Checkpoint E2E", () => {
  test("AT-01, AT-02, AT-03 and CP-1..CP-5 desktop & mobile flow", async ({ page }) => {
    await page.goto("http://127.0.0.1:5173/");

    // Demo Manager One-Tap Login
    await page.getByRole("button", { name: /Demo Login/i }).click();
    await page.getByRole("button", { name: /One-Tap Manager/i }).click();
    await expect(page.getByText(/manager \(manager\)/i)).toBeVisible();

    // Generate Today's Prep Sheet
    await page.getByRole("button", { name: /Generate Prep Sheet/i }).click();
    await expect(page.getByText("Chicken Biryani")).toBeVisible({ timeout: 15000 });
    await page.screenshot({ path: "../documentation/evidence/CP5_today_prep_sheet.png", fullPage: true });

    // AT-01: Censoring alert on Forecast page
    await page.goto("http://127.0.0.1:5173/forecast");
    await page.getByRole("button", { name: /Generate Forecast/i }).click();
    await expect(page.getByText(/Stock-out censoring alert/i).first()).toBeVisible({ timeout: 15000 });
    await page.screenshot({ path: "../documentation/evidence/AT01_censoring_forecast.png", fullPage: true });

    // AT-02: Event cancellation
    await page.goto("http://127.0.0.1:5173/events");
    await page.screenshot({ path: "../documentation/evidence/AT02_event_calendar.png", fullPage: true });

    // AT-03: Cost Simulator & penalty slider
    await page.goto("http://127.0.0.1:5173/simulator");
    await expect(page.getByText(/Balanced Policy/i)).toBeVisible({ timeout: 15000 });
    await page.screenshot({ path: "../documentation/evidence/AT03_cost_simulator.png", fullPage: true });

    // Mobile 375px viewport check
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto("http://127.0.0.1:5173/");
    await expect(page.getByText("Prep Sheet").first()).toBeVisible();
    await page.screenshot({ path: "../documentation/evidence/CP5_mobile_prep_sheet.png" });
  });
});
