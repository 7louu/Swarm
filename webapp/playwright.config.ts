import { defineConfig, devices } from "@playwright/test";

const WEBAPP_PORT = Number(process.env.PLAYWRIGHT_WEBAPP_PORT ?? 3100);
const API_PORT = Number(process.env.PLAYWRIGHT_API_PORT ?? 8100);
const BASE_URL = `http://127.0.0.1:${WEBAPP_PORT}`;
const API_BASE_URL = `http://127.0.0.1:${API_PORT}`;

export default defineConfig({
  testDir: "./tests/e2e",
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI
    ? [["list"], ["junit", { outputFile: "playwright-report/junit.xml" }]]
    : "list",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  globalSetup: "./tests/e2e/global-setup.ts",
  use: {
    baseURL: BASE_URL,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
    extraHTTPHeaders: {
      "x-playwright": "1",
    },
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: process.env.PLAYWRIGHT_SKIP_WEBSERVER
    ? undefined
    : {
        command: `pnpm exec next dev -p ${WEBAPP_PORT}`,
        url: `${BASE_URL}/login`,
        reuseExistingServer: !process.env.CI,
        timeout: 180_000,
        stdout: "pipe",
        stderr: "pipe",
        env: {
          NEXT_PUBLIC_API_URL: API_BASE_URL,
        },
      },
});
