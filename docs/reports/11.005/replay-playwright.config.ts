import { defineConfig, devices } from '@playwright/test';
// Disposable replay-only config for the Arena sandbox: the stock
// playwright browser CDN is unreachable here, so launch the npm-bundled
// Chromium (@sparticuz/chromium via CHROMIUM_EXECUTABLE_PATH) instead.
// No product file uses this config.
export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  retries: 0,
  workers: 1,
  timeout: 300_000,
  reporter: [['list']],
  use: {
    baseURL: process.env.SZM_PLAYWRIGHT_BASE_URL ?? 'http://localhost:3000',
    navigationTimeout: 120_000,
    trace: 'retain-on-failure',
    launchOptions: {
      executablePath: process.env.CHROMIUM_EXECUTABLE_PATH || '/tmp/chromium',
      args: ['--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader'],
    },
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: process.env.SZM_PLAYWRIGHT_BASE_URL ? undefined : {
    command: 'npm run dev -- --host 127.0.0.1 --port 3000 --strictPort',
    url: 'http://localhost:3000',
    reuseExistingServer: false,
    timeout: 120 * 1000,
  },
});
