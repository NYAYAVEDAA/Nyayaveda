import {defineConfig} from "@playwright/test";
export default defineConfig({
  testDir: "./e2e", timeout: 120000,
  reporter: [["list"], ["html", { outputFolder: "playwright-report", open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:5173",
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    launchOptions: {executablePath: process.env.CHROMIUM_PATH || undefined}
  },
  webServer: [
    {
      command: "python scripts/test_server.py",
      cwd: "../backend",
      url: "http://127.0.0.1:8000/health",
      timeout: 90000,
      reuseExistingServer: false,
      env: {
        ...process.env,
        TESSDATA_PREFIX: process.env.TESSDATA_PREFIX || "",
      },
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --strictPort",
      url: "http://127.0.0.1:5173/login",
      reuseExistingServer: false,
    }
  ]
});
