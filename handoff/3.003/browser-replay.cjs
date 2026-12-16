#!/usr/bin/env node
// Normal-entry browser replay for 3.003. Uses the UI's locked Playwright dependency.
const assert = require('node:assert/strict');
const path = require('node:path');
const playwrightRoot = process.env.SZM_PLAYWRIGHT_ROOT || path.resolve(__dirname, '../../new ui');
const { chromium } = require(require.resolve('playwright', { paths: [playwrightRoot] }));

const base = process.env.SZM_REPLAY_URL || 'http://127.0.0.1:3000';
const executablePath = process.env.SZM_CHROMIUM_EXECUTABLE;
const args = ['--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader', '--use-gl=angle', '--use-angle=swiftshader'];

function cadResponse(length) {
  return response => {
    if (!response.url().endsWith('/api/cad/mass-properties') || response.request().method() !== 'POST') return false;
    const body = response.request().postDataJSON();
    return body.spec?.length === length && body.density_kg_m3 === 7800;
  };
}

async function main() {
  const browser = await chromium.launch({ ...(executablePath ? { executablePath } : {}), args, headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();
    const pageErrors = [];
    page.on('pageerror', error => pageErrors.push(error.message));
    await page.goto(base, { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: /Design review/ }).click({ timeout: 20000 });
    await page.getByRole('button', { name: 'MESH', exact: true }).waitFor();
    await page.getByRole('button', { name: 'Block', exact: true }).click();
    const pending = page.getByText('SET INITIAL SIZE (mm)', { exact: true }).locator('..');
    for (const label of ['WIDTH (X)', 'HEIGHT (Y)', 'DEPTH (Z)']) {
      await pending.getByText(label, { exact: true }).locator('..').locator('input').fill('10');
    }
    await page.getByRole('button', { name: 'SPAWN', exact: true }).click();
    await page.getByRole('button', { name: 'Box 1', exact: true }).click();
    const evidence = page.getByRole('region', { name: 'Part evidence' });
    await evidence.waitFor();
    await evidence.getByText(/select a material/i).waitFor();
    const firstPromise = page.waitForResponse(cadResponse(10), { timeout: 15000 });
    await evidence.getByRole('combobox', { name: 'Material' }).selectOption('MAT-SS-17-4PH');
    const first = await firstPromise;
    assert.equal(first.status(), 200);
    const rawBefore = await first.json();
    await evidence.getByText('7.8 g', { exact: true }).waitFor();
    const beforeFingerprint = await evidence.getAttribute('data-fingerprint');
    assert.equal(rawBefore.volume_mm3, 1000);
    assert.equal(rawBefore.mass_kg, 0.0078);
    assert.equal(rawBefore.density_kg_m3, 7800);
    assert.equal(rawBefore.units.volume, 'mm^3');
    assert.equal(rawBefore.units.mass, 'kg');
    assert.ok(['OpenCascade_GProp', 'mesh_integration'].includes(rawBefore.measurement_method));
    assert.equal(await evidence.getByText('1000 mm³', { exact: true }).count(), 1);
    assert.equal(await evidence.getByText('7.8 g', { exact: true }).getAttribute('title'), 'CAD API: 0.0078 kg');
    assert.equal(await evidence.getByText('Machine Creation KB Part 1', { exact: true }).count(), 1);

    const secondPromise = page.waitForResponse(cadResponse(20), { timeout: 15000 });
    await page.getByRole('spinbutton', { name: 'WIDTH (X)' }).fill('20');
    const second = await secondPromise;
    assert.equal(second.status(), 200);
    const rawAfter = await second.json();
    await evidence.getByText('15.6 g', { exact: true }).waitFor();
    const afterFingerprint = await evidence.getAttribute('data-fingerprint');
    assert.equal(rawAfter.volume_mm3, 2000);
    assert.equal(rawAfter.mass_kg, 0.0156);
    assert.equal(await evidence.getByText('2000 mm³', { exact: true }).count(), 1);
    assert.notEqual(beforeFingerprint, afterFingerprint);
    await page.waitForFunction(() => {
      try {
        const saved = JSON.parse(localStorage.getItem('szm_forge_project_v1'));
        const part = saved?.bodyParts?.[0];
        return part?.size?.x === 20 && part.materialId === 'MAT-SS-17-4PH' && part.lengthUnit === 'mm';
      } catch { return false; }
    }, null, { timeout: 10000 });
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: /Design review/ }).click({ timeout: 20000 });
    await page.getByRole('button', { name: 'MESH', exact: true }).waitFor();
    const thirdPromise = page.waitForResponse(cadResponse(20), { timeout: 15000 });
    await page.getByRole('button', { name: 'Box 1', exact: true }).click();
    const third = await thirdPromise;
    assert.equal(third.status(), 200);
    const rawReopened = await third.json();
    await evidence.getByText('15.6 g', { exact: true }).waitFor();
    const reopenedFingerprint = await evidence.getAttribute('data-fingerprint');
    assert.equal(rawReopened.volume_mm3, 2000);
    assert.equal(rawReopened.mass_kg, 0.0156);
    assert.equal(reopenedFingerprint, afterFingerprint);
    assert.equal(await evidence.getByRole('combobox', { name: 'Material' }).inputValue(), 'MAT-SS-17-4PH');
    assert.equal(await page.getByRole('spinbutton', { name: 'WIDTH (X)' }).inputValue(), '20.0');
    assert.deepEqual(pageErrors, []);
    console.log(JSON.stringify({
      browser: browser.version(),
      before: { displayedVolume: '1000 mm³', displayedMass: '7.8 g', rawVolume: rawBefore.volume_mm3, rawMassKg: rawBefore.mass_kg, units: rawBefore.units, method: rawBefore.measurement_method, fingerprint: beforeFingerprint },
      after: { displayedVolume: '2000 mm³', displayedMass: '15.6 g', rawVolume: rawAfter.volume_mm3, rawMassKg: rawAfter.mass_kg, units: rawAfter.units, method: rawAfter.measurement_method, fingerprint: afterFingerprint },
      reopened: { displayedVolume: '2000 mm³', displayedMass: '15.6 g', rawVolume: rawReopened.volume_mm3, rawMassKg: rawReopened.mass_kg, materialId: 'MAT-SS-17-4PH', fingerprint: reopenedFingerprint },
      pageErrors,
    }, null, 2));
    await context.close();
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
