import { defineConfig, devices } from "@playwright/test";

// e2e 由 Playwright 直接转译 TS（无 import.meta.env），
// 在 Node 侧钉住与 .env.demo 一致的演示口令基值。
process.env.VITE_DEMO_PASSWORD_BASE = "demo";

export default defineConfig({
  testDir: "./tests",
  testMatch: "reader-flow.spec.ts",
  fullyParallel: false,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "desktop",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1280, height: 900 },
      },
    },
    {
      name: "mobile",
      use: { ...devices["iPhone 13"], viewport: { width: 375, height: 812 } },
    },
  ],
  webServer: {
    command: "pnpm dev --host 127.0.0.1 --mode demo",
    url: "http://127.0.0.1:5173",
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
