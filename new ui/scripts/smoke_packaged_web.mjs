import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const require = createRequire(fileURLToPath(new URL('../package.json', import.meta.url)));
const { chromium } = require('@playwright/test');
const baseUrl = process.env.SZM_PACKAGED_WEB_URL;
if (!baseUrl) throw new Error('Set SZM_PACKAGED_WEB_URL to the extracted package Node URL.');

const options = { headless: true };
if (process.env.CHROMIUM_PATH) options.executablePath = process.env.CHROMIUM_PATH;
const browser = await chromium.launch(options);
const context = await browser.newContext();
const page = await context.newPage();
page.setDefaultNavigationTimeout(60_000); // The bundled Workshop HTML is a 12 MiB single-file document.
const origin = new URL(baseUrl).origin;
const assetErrors = [];
let extrusionRequest = null;
let extrusionResponse = null;
const assetTypes = new Set(['document', 'script', 'stylesheet', 'image', 'font']);

page.on('response', response => {
  const request = response.request();
  if (new URL(response.url()).origin === origin
    && assetTypes.has(request.resourceType())
    && response.status() >= 400) {
    assetErrors.push(`${response.status()} ${response.url()}`);
  }
});
page.on('requestfailed', request => {
  if (new URL(request.url()).origin === origin && assetTypes.has(request.resourceType())) {
    assetErrors.push(`failed ${request.url()} (${request.failure()?.errorText ?? 'unknown'})`);
  }
});
page.on('pageerror', error => assetErrors.push(`page error: ${error.message}`));
page.on('request', request => {
  if (new URL(request.url()).pathname === '/api/sketch/extrude' && request.method() === 'POST') {
    extrusionRequest = request;
  }
});
page.on('response', response => {
  if (new URL(response.url()).pathname === '/api/sketch/extrude') extrusionResponse = response;
});

try {
  const workshop = await page.goto(`${origin}/workshop3d/`, { waitUntil: 'load' });
  if (!workshop || workshop.status() !== 200) throw new Error(`Workshop returned HTTP ${workshop?.status()}`);
  const splashIdentity = page.getByTestId('ui-build-identity');
  await splashIdentity.waitFor({ state: 'visible', timeout: 5000 });
  const splashText = (await splashIdentity.textContent())?.trim() ?? '';
  if (!/^UI [0-9a-f]{7,40}(\+modified)? · \d{4}-\d{2}-\d{2}$/i.test(splashText)) {
    throw new Error(`Startup splash has no valid UI build identity: ${splashText}`);
  }
  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 15000 });
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await page.getByTestId('settings-build-identity').waitFor({ state: 'visible' });
  const settingsIdentity = await page.getByTestId('settings-build-identity').textContent();
  if (settingsIdentity?.trim() !== `SZM Forge ${splashText}`) {
    throw new Error(`Settings build identity differs from startup splash: ${settingsIdentity}`);
  }
  await page.getByRole('button', { name: 'Close settings', exact: true }).click();
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
  await page.getByRole('button', { name: 'SKETCH', exact: true }).click();
  await page.getByRole('button', { name: /PLATE 100 × 60 mm/i }).click();
  await page.getByRole('spinbutton', { name: 'Extrusion depth (mm)' }).fill('6');
  await page.getByRole('button', { name: 'EXTRUDE' }).click();
  await page.getByText('Volume: 36000.0 mm³').waitFor({ state: 'visible', timeout: 30000 });

  if (!extrusionRequest || !extrusionResponse) throw new Error('Workshop did not send a network sketch extrusion request.');
  if (extrusionResponse.status() !== 200) throw new Error(`Node/CAD sketch extrusion returned HTTP ${extrusionResponse.status()}.`);
  const body = extrusionRequest.postDataJSON();
  if (body.distance !== 0.006 || body.distance_unit !== 'm' || body.sketch?.units !== 'mm') {
    throw new Error(`Unexpected network sketch DTO: ${JSON.stringify(body)}`);
  }
  const result = await extrusionResponse.json();
  if (Math.abs(result.volume_m3 - 0.000036) > 1e-12) {
    throw new Error(`Network sketch volume mismatch: ${JSON.stringify(result)}`);
  }

  const dashboard = await page.goto(`${origin}/`, { waitUntil: 'load' });
  if (!dashboard || dashboard.status() !== 200) throw new Error(`Dashboard returned HTTP ${dashboard?.status()}`);
  await page.locator('#root').waitFor({ state: 'attached' });
  const dashboardTitle = await page.title();
  if (!dashboardTitle) throw new Error('Dashboard document has no title.');
  if (assetErrors.length) throw new Error(`Packaged browser asset/runtime errors: ${assetErrors.join('; ')}`);
  console.log(JSON.stringify({
    dashboard_status: dashboard.status(),
    dashboard_title: dashboardTitle,
    workshop_status: workshop.status(),
    network_sketch_request: body,
    network_volume_m3: result.volume_m3,
    same_origin_asset_errors: assetErrors,
  }, null, 2));
} finally {
  await context.close();
  await browser.close();
}
