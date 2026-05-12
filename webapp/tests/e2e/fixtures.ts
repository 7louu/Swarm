import { test as base, expect, type APIRequestContext, type BrowserContext, type Page } from "@playwright/test";

type Fixtures = {
  apiBaseUrl: string;
  uniqueEmail: string;
  apiRequest: APIRequestContext;
  authedContext: BrowserContext;
  authedPage: Page;
};

export const test = base.extend<Fixtures>({
  apiBaseUrl: async ({}, use) => {
    const port = process.env.PLAYWRIGHT_API_PORT ?? "8100";
    await use(process.env.PLAYWRIGHT_API_BASE_URL ?? `http://127.0.0.1:${port}`);
  },
  uniqueEmail: async ({}, use) => {
    const stamp = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    await use(`pw-${stamp}@example.com`);
  },
  apiRequest: async ({ playwright, apiBaseUrl }, use) => {
    const ctx = await playwright.request.newContext({ baseURL: apiBaseUrl });
    await use(ctx);
    await ctx.dispose();
  },
  authedContext: async ({ browser, apiRequest, uniqueEmail }, use) => {
    await signupViaApi(apiRequest, uniqueEmail);
    const cookies = await loginViaApi(apiRequest, uniqueEmail);
    const context = await browser.newContext();
    await context.addCookies(cookies);
    await use(context);
    await context.close();
  },
  authedPage: async ({ authedContext }, use) => {
    const page = await authedContext.newPage();
    await use(page);
    await page.close();
  },
});

export { expect };

export async function signupViaApi(
  request: APIRequestContext,
  email: string,
  password = "Password123!",
) {
  const response = await request.post("/api/auth/signup", {
    data: { email, password, display_name: email.split("@")[0] },
  });
  if (!response.ok()) {
    throw new Error(`signup failed: ${response.status()} ${await response.text()}`);
  }
}

type Cookie = Parameters<BrowserContext["addCookies"]>[0][number];
type SameSite = NonNullable<Cookie["sameSite"]>;

const ALLOWED_COOKIES = new Set(["swarm_session", "swarm_refresh"]);

function normalizeSameSite(value: unknown): SameSite {
  if (value === "Strict" || value === "Lax" || value === "None") {
    return value;
  }
  return "Lax";
}

export async function loginViaApi(
  request: APIRequestContext,
  email: string,
  password = "Password123!",
): Promise<Cookie[]> {
  const response = await request.post("/api/auth/login", {
    data: { email, password },
  });
  if (!response.ok()) {
    throw new Error(`login failed: ${response.status()} ${await response.text()}`);
  }
  const storage = await request.storageState();
  const cookies = storage.cookies
    .filter((cookie) => ALLOWED_COOKIES.has(cookie.name))
    .map<Cookie>((cookie) => ({
      name: cookie.name,
      value: cookie.value,
      // The API may bind cookies to "localhost" while the browser context
      // navigates to 127.0.0.1; we rewrite the domain so the browser sends
      // them on subsequent requests. Only safe because we filter the allow-list above.
      domain: "127.0.0.1",
      path: cookie.path || "/",
      httpOnly: cookie.httpOnly,
      // Test runs are plain http; never preserve the secure flag.
      secure: false,
      sameSite: normalizeSameSite(cookie.sameSite),
      // Session cookies (no Max-Age) come back as -1, which addCookies accepts as "session".
      expires: cookie.expires,
    }));

  if (cookies.length === 0) {
    throw new Error(
      `login succeeded but no auth cookies (${[...ALLOWED_COOKIES].join(", ")}) were returned`,
    );
  }
  return cookies;
}
