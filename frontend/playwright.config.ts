import { defineConfig, devices } from "@playwright/test";

// Run with `make e2e`, which starts the real stack and sets VCL_E2E_BASE_URL.
export default defineConfig({
  testDir: "./e2e",
  outputDir: "./e2e-results",
  forbidOnly: process.env.CI !== undefined,
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never", outputFolder: "e2e-report" }]],
  use: {
    actionTimeout: 15_000,
    launchOptions: { executablePath: process.env.VCL_VERIFY_CHROMIUM },
    ...devices["Desktop Chrome"],
    viewport: { width: 1440, height: 900 },
    baseURL: process.env.VCL_E2E_BASE_URL,
    locale: "zh-CN",
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
});
