import { test, expect } from "./fixtures";

test("regular user is redirected away from the admin users page", async ({ authedPage }) => {
  await authedPage.goto("/users");
  await expect(authedPage).not.toHaveURL(/\/users\/?$/, { timeout: 10_000 });
});
