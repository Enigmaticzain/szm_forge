import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests/replay-11008',
  fullyParallel: false,
  workers: 1,
  timeout: 600_000,
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:3000',
    viewport: { width: 1440, height: 900 },
    trace: 'off',
    launchOptions: {
      executablePath: '/tmp/chromium',
      args: ['--no-sandbox', '--headless=shell', '--disable-dev-shm-usage'],
    },
  },
  projects: [{ name: 'chromium' }],
});
