import { test, expect, signupViaApi } from "./fixtures";

test("existing user can log in via the form", async ({ page, apiRequest, uniqueEmail }) => {
  await signupViaApi(apiRequest, uniqueEmail);

  await page.goto("/login");
  await page.getByLabel(/email/i).fill(uniqueEmail);
  await page.getByLabel(/password/i).fill("Password123!");
  await page.getByRole("button", { name: /sign in|log in/i }).click();

  await expect(page).not.toHaveURL(/\/login/, { timeout: 15_000 });
});

test("invalid credentials surface an error", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel(/email/i).fill("nobody@example.com");
  await page.getByLabel(/password/i).fill("WrongPassword1!");
  await page.getByRole("button", { name: /sign in|log in/i }).click();

  await expect(page).toHaveURL(/\/login/);
  await expect(
    page.getByRole("alert").or(page.getByText(/invalid|incorrect|wrong|not found/i)),
  ).toBeVisible({ timeout: 10_000 });
});
