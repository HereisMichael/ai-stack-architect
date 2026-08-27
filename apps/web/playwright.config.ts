import { defineConfig } from "@playwright/test";


export default defineConfig({
  testDir: "./e2e",
  outputDir: "../../test-results/playwright",
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 2 : 0,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: process.env.AI_STACK_WEB_BASE_URL ?? "http://127.0.0.1:13000",
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    video: "retain-on-failure",
  },
});
