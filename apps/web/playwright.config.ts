import { defineConfig, devices } from "@playwright/test";

const webPort = process.env.GRC_E2E_WEB_PORT ?? "53100";
if (!/^[1-9][0-9]{1,4}$/.test(webPort) || Number(webPort) > 65535) {
  throw new Error("GRC_E2E_WEB_PORT must be a valid TCP port.");
}
const webOrigin = `http://127.0.0.1:${webPort}`;
const apiUrl = new URL(process.env.GRC_E2E_API_URL ?? "http://127.0.0.1:58001");
if (
  apiUrl.protocol !== "http:" ||
  apiUrl.hostname !== "127.0.0.1" ||
  !apiUrl.port ||
  apiUrl.href !== `${apiUrl.origin}/`
) {
  throw new Error("GRC_E2E_API_URL must be a plain HTTP origin on 127.0.0.1 with an explicit port.");
}

export default defineConfig({
  testDir: "./e2e",
  projects: [
    { name: "grc-alpha", testMatch: "grc.spec.ts" },
    { name: "grc-artifacts", testMatch: "grc-artifacts.spec.ts" },
    { name: "grc-ai", testMatch: "grc-ai.spec.ts" },
    { name: "vulnerability", testMatch: "vulnerability.spec.ts" },
  ],
  timeout: 120_000,
  expect: { timeout: 15_000 },
  use: {
    ...devices["Desktop Chrome"],
    baseURL: webOrigin,
    actionTimeout: 20_000,
    launchOptions: { executablePath: process.env.GRC_E2E_CHROMIUM_PATH },
  },
  webServer: {
    command: `npm run dev -- --hostname 127.0.0.1 --port ${webPort}`,
    url: `${webOrigin}/login`,
    timeout: 120_000,
    env: { NEXT_PUBLIC_API_URL: apiUrl.origin, NEXT_TELEMETRY_DISABLED: "1" },
  },
});
