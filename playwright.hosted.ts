import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "tests/hosted", testMatch: "*.pw.ts", workers: 1, reporter: "list",
  outputDir: ".local/playwright-hosted",
  use: {baseURL: process.env.HOSTED_ORIGIN, channel: process.env.CHROME_CHANNEL || "chrome",
        ignoreHTTPSErrors: true, trace: "off", screenshot: "off", video: "off"},
});
