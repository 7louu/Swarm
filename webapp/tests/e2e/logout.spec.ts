import { test, expect } from "./fixtures";

test("logging out via API returns the user to /login", async ({ authedPage, apiBaseUrl }) => {
  await authedPage.goto("/home");

  await authedPage.evaluate(async (base: string) => {
    await fetch(`${base}/api/auth/logout`, { method: "POST", credentials: "include" });
  }, apiBaseUrl);

  await authedPage.goto("/home");
  await expect(authedPage).toHaveURL(/\/login/, { timeout: 15_000 });
});
