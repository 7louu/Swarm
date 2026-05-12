import { test, expect } from "./fixtures";

test("signup form submits and leaves the signup page", async ({ page, uniqueEmail }) => {
  await page.goto("/signup");
  await expect(page).toHaveURL(/\/signup/);

  await page.getByLabel(/^email$/i).fill(uniqueEmail);
  await page.getByLabel(/^password$/i).fill("Password123!");
  await page.getByRole("button", { name: /sign up|create account/i }).click();

  await expect(page.getByText(/check your email|welcome|home/i)).toBeVisible({ timeout: 15_000 });
});

test("signup with a weak password keeps the user on /signup", async ({ page, uniqueEmail }) => {
  await page.goto("/signup");
  await page.getByLabel(/^email$/i).fill(uniqueEmail);
  await page.getByLabel(/^password$/i).fill("short");
  await page.getByRole("button", { name: /sign up|create account/i }).click();
  await expect(page).toHaveURL(/\/signup/);
});
