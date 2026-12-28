export default {
  testDir: '/tmp/szm-product-11.012/new ui/tests/e2e',
  testMatch: 'assembly-accounting.spec.ts',
  timeout: 300000,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: 'http://127.0.0.1:3000',
    viewport: { width: 1440, height: 900 },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    launchOptions: {
      executablePath: '/tmp/chromium-webgl/chromium',
      args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu-sandbox', '--disable-dev-shm-usage', '--ignore-gpu-blocklist', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
      env: {
        ...process.env,
        LD_LIBRARY_PATH: '/tmp/chromium-webgl:/tmp/sparticuz/libs/lib',
        VK_ICD_FILENAMES: '/tmp/chromium-webgl/vk_swiftshader_icd.json',
      },
    },
  },
};
