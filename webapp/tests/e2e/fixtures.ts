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
  authedContext: async ({ browser, apiRequest, uniqueEmail, apiBaseUrl }, use) => {
    await signupViaApi(apiRequest, uniqueEmail);
    const cookies = await loginViaApi(apiRequest, uniqueEmail);
    const context = await browser.newContext();
    await context.addCookies(cookies);
    const patch = await context.request.patch(`${apiBaseUrl}/api/auth/me`, {
      data: { onboarding_completed: true },
    });
    if (!patch.ok()) {
      throw new Error(`onboarding patch failed: ${patch.status()} ${await patch.text()}`);
    }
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

  const setCookieHeaders = response
    .headersArray()
    .filter((h) => h.name.toLowerCase() === "set-cookie")
    .map((h) => h.value);

  const cookies: Cookie[] = [];
  for (const header of setCookieHeaders) {
    const [nameValue, ...attrs] = header.split(";").map((p) => p.trim());
    const eqIdx = nameValue.indexOf("=");
    if (eqIdx === -1) continue;
    const name = nameValue.slice(0, eqIdx).trim();
    const value = nameValue.slice(eqIdx + 1).trim();

    if (!ALLOWED_COOKIES.has(name)) continue;

    let path = "/";
    let httpOnly = false;
    let sameSite: SameSite = "Lax";
    let expires = -1;

    for (const attr of attrs) {
      const lower = attr.toLowerCase();
      if (lower.startsWith("path=")) {
        path = attr.slice(5);
      } else if (lower === "httponly") {
        httpOnly = true;
      } else if (lower.startsWith("samesite=")) {
        sameSite = normalizeSameSite(attr.slice(9));
      } else if (lower.startsWith("max-age=")) {
        const maxAge = parseInt(attr.slice(8), 10);
        if (!isNaN(maxAge)) expires = Math.floor(Date.now() / 1000) + maxAge;
      } else if (lower.startsWith("expires=")) {
        const d = new Date(attr.slice(8));
        if (!isNaN(d.getTime())) expires = Math.floor(d.getTime() / 1000);
      }
    }

    cookies.push({
      name,
      value,
      // Pin to 127.0.0.1 regardless of what Domain= the server advertised,
      // so the browser context sends the cookie to the right test host.
      domain: "127.0.0.1",
      path,
      httpOnly,
      secure: false,
      sameSite,
      expires,
    });
  }

  if (cookies.length === 0) {
    throw new Error(
      `login succeeded but no auth cookies (${[...ALLOWED_COOKIES].join(", ")}) were returned`,
    );
  }
  return cookies;
}
