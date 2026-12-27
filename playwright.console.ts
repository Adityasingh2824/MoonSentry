import {defineConfig} from "@playwright/test";

export default defineConfig({
  testDir:"tests/console", testMatch:"**/*.pw.ts", workers:1, timeout:150000,
  outputDir:".local/playwright", reporter:"list",
  use:{baseURL:"http://127.0.0.1:3000",channel:process.env.CHROME_CHANNEL || "chrome",
       viewport:{width:1440,height:1024},trace:"off"},
});
