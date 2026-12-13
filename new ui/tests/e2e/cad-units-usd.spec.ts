import { expect, test, type Page } from '@playwright/test';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

async function enterGeometry(page: Page) {
  await page.goto('/');
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
}

async function openProjectFile(page: Page, buffer: Buffer) {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.getByLabel('Project file').setInputFiles({
    name: 'cad-units.szm-project.json', buffer, mimeType: 'application/json',
  });
  await expect(page.getByRole('dialog')).toHaveCount(0);
}

async function downloadProjectFile(page: Page) {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const download = await downloadPromise;
  return readFile(await download.path());
}

test('preserves manual mm and imported STEP metres through fresh-browser save/reopen and USD export', async ({ page, browser }, testInfo) => {
  // A no-retry desktop trace reached the final historical-file reopen at 115s:
  // first-load OCCT-WASM parsing plus two fresh-browser exports run at 1–3 FPS
  // on this integrated-GPU host. Keep a finite measured 180s bound without sleeps.
  test.setTimeout(180_000);
  await enterGeometry(page);
  await page.getByRole('button', { name: 'MESH', exact: true }).click();
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await page.getByRole('button', { name: 'SPAWN' }).click();
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
  const manualPosX = page.getByText('POS X', { exact: true }).locator('..').locator('input[type="number"]');
  await manualPosX.fill('50');
  await manualPosX.press('Tab');

  const stepFixture = join(process.cwd(), 'node_modules/occt-import-js/test/testfiles/cube-10x10mm/Cube 10x10.stp');
  const stepBytes = await readFile(stepFixture);
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.locator('input[type="file"][accept=".step,.stp,.stl,.dxf"]').setInputFiles({
    name: 'Cube 10x10.stp', buffer: stepBytes, mimeType: 'application/step',
  });
  await page.getByRole('button', { name: 'ADD TO SCENE' }).click();
  // The first local OCCT-WASM parse took 23.3s on the integrated-GPU test host;
  // wait for its semantic completion state, not a fixed sleep or a 5s toast window.
  await expect(page.getByText(/Imported STEP: 1 solid/)).toBeVisible({ timeout: 30_000 });

  const projectFile = await downloadProjectFile(page);
  const project = JSON.parse(projectFile.toString());
  expect(project.bodyParts).toHaveLength(2);
  expect(project.bodyParts[0]).toMatchObject({
    name: 'Box 1', lengthUnit: 'mm', size: { x: 100, y: 100, z: 100 }, position: { x: 50 },
  });
  const importedControl = project.bodyParts[1];
  expect(importedControl.lengthUnit).toBe('m');
  for (const axis of ['x', 'y', 'z'] as const) expect(importedControl.size[axis]).toBeCloseTo(0.01, 6);
  let importedPrim = importedControl.name.replace(/[^A-Za-z0-9_]/g, '_').replace(/^_+|_+$/g, '');
  if (/^[0-9]/.test(importedPrim)) importedPrim = `_${importedPrim}`;

  const baseURL = new URL(page.url()).origin;
  await page.close();
  const reopened = await browser.newPage({ baseURL });
  try {
    await enterGeometry(reopened);
    await openProjectFile(reopened, projectFile);
    await expect(reopened.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();

    const exportPromise = reopened.waitForEvent('download');
    await reopened.getByRole('button', { name: 'EXPORT USD' }).click();
    const usdDownload = await exportPromise;
    const usda = await readFile(await usdDownload.path(), 'utf8');
    expect(usda).toContain('metersPerUnit = 1');
    expect(usda).toContain('float3 xformOp:translate = (0.05, 0, 0)');
    expect(usda).toContain(`def Xform "${importedPrim}"`);
    expect(usda).toContain('def Xform "Box_1"');
    const usdPath = testInfo.outputPath('assignment-003-browser.usda');
    await writeFile(usdPath, usda, 'utf8');

    const historicalProject = JSON.parse(projectFile.toString());
    delete historicalProject.bodyParts[0].lengthUnit;
    await openProjectFile(reopened, Buffer.from(JSON.stringify(historicalProject)));
    const historicalExport = reopened.waitForEvent('download');
    await reopened.getByRole('button', { name: 'EXPORT USD' }).click();
    await historicalExport;
    const warning = reopened.getByRole('alert');
    await expect(warning).toContainText('"Box 1" has no recorded length unit');

    console.log('Assignment 003 browser round-trip:', JSON.stringify({
      reopenedParts: project.bodyParts.map(({ name, lengthUnit, size, position }) => ({ name, lengthUnit, size, position })),
      usdPath,
      historicalPartWarning: '"Box 1" has no recorded length unit',
    }));
  } finally {
    await reopened.close();
  }
});
