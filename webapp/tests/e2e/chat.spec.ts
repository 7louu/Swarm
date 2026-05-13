import { test, expect } from "./fixtures";

test("authenticated user can open the chat page", async ({ authedPage }) => {
  await authedPage.goto("/chat");
  await expect(authedPage).toHaveURL(/\/chat/);
  await expect(authedPage.getByRole("textbox").first()).toBeVisible({ timeout: 15_000 });
});
