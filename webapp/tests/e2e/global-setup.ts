import { request } from "@playwright/test";

const TIMEOUT_MS = Number(process.env.PLAYWRIGHT_API_READY_TIMEOUT_MS ?? 90_000);
const POLL_INTERVAL_MS = 500;
const LOG_INTERVAL_MS = 5_000;

async function globalSetup() {
  const apiBaseUrl =
    process.env.PLAYWRIGHT_API_BASE_URL ??
    `http://127.0.0.1:${process.env.PLAYWRIGHT_API_PORT ?? 8100}`;

  const ctx = await request.newContext({ baseURL: apiBaseUrl });
  const started = Date.now();
  const deadline = started + TIMEOUT_MS;
  let lastError: unknown = null;
  let lastLog = 0;

  // eslint-disable-next-line no-console
  console.log(`[playwright] waiting for API at ${apiBaseUrl}/health (timeout ${TIMEOUT_MS}ms)`);

  while (Date.now() < deadline) {
    try {
      const response = await ctx.get("/health", { timeout: 2_000 });
      if (response.ok()) {
        await ctx.dispose();
        // eslint-disable-next-line no-console
        console.log(`[playwright] API ready after ${Date.now() - started}ms`);
        return;
      }
      lastError = `status ${response.status()}`;
    } catch (err) {
      lastError = err instanceof Error ? err.message : String(err);
    }
    if (Date.now() - lastLog > LOG_INTERVAL_MS) {
      // eslint-disable-next-line no-console
      console.log(`[playwright] still waiting (${Math.round((Date.now() - started) / 1000)}s) last=${String(lastError)}`);
      lastLog = Date.now();
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
  }

  await ctx.dispose();
  throw new Error(
    `Swarm API at ${apiBaseUrl} is not reachable after ${TIMEOUT_MS}ms. ` +
      `Start it with scripts/test-api.ps1 before running Playwright. Last error: ${String(lastError)}`,
  );
}

export default globalSetup;
