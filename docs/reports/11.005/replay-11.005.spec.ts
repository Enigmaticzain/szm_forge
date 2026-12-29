import { expect, test, type Page } from '@playwright/test';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

// 11.005 report-only replay. Mirrors tests/e2e/cad-units-usd.spec.ts
// (the issued product test) and adds the brief's negative controls:
// invalid (cleared) POS X edit, corrupt project open, corrupt STEP import,
// and a cancelled STEP import. Artifacts go to $REPLAY_11005_OUT when set.

const OUT = process.env.REPLAY_11005_OUT || '';

async function enterGeometry(page: Page) {
  await page.goto('/');
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
}

async function openImportDialog(page: Page) {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
}

async function downloadProjectFile(page: Page): Promise<Buffer> {
  await openImportDialog(page);
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const download = await downloadPromise;
  const buf = await readFile(await download.path());
  // Save closes the dialog (saveProject -> setImportDialogOpen(false))
  await expect(page.getByRole('dialog')).toHaveCount(0);
  return buf;
}

async function semantics(buf: Buffer) {
  const project = JSON.parse(buf.toString());
  return {
    parts: project.bodyParts.map((p: any) => ({
      id: p.id, name: p.name, type: p.type, lengthUnit: p.lengthUnit ?? null,
      size: p.size, position: p.position,
    })),
  };
}

test('11.005 mixed units: 100mm manual + 10mm STEP, 50mm move, save/reopen, USD, negative controls', async ({ page, browser }, testInfo) => {
  test.setTimeout(300_000);
  const notes: Record<string, unknown> = {};
  await enterGeometry(page);
  await page.getByRole('button', { name: 'MESH', exact: true }).click();
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await page.getByRole('button', { name: 'SPAWN' }).click();
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();

  const manualPosX = page.getByText('POS X', { exact: true }).locator('..').locator('input[type="number"]');
  await manualPosX.fill('50');
  await manualPosX.press('Tab');
  await expect(manualPosX).toHaveValue('50.0');

  // Negative control A (invalid/cleared edit): clearing POS X must not move the part.
  await manualPosX.fill('');
  await manualPosX.press('Tab');
  await expect(manualPosX).toHaveValue('50.0');
  notes.invalidEditControl = 'cleared POS X -> input reverted to 50 (mm-frame inspector value)';

  const stepFixture = join(process.cwd(), 'node_modules/occt-import-js/test/testfiles/cube-10x10mm/Cube 10x10.stp');
  const stepBytes = await readFile(stepFixture);
  await openImportDialog(page);
  await page.locator('input[type="file"][accept=".step,.stp,.stl,.dxf"]').setInputFiles({
    name: 'Cube 10x10.stp', buffer: stepBytes, mimeType: 'application/step',
  });
  await page.getByRole('button', { name: 'ADD TO SCENE' }).click();
  await expect(page.getByText(/Imported STEP: 1 solid/)).toBeVisible({ timeout: 60_000 });

  const projectFile = await downloadProjectFile(page);
  const before = await semantics(projectFile);
  notes.beforeNegativeControls = before;
  expect(before.parts).toHaveLength(2);
  expect(before.parts[0]).toMatchObject({ name: 'Box 1', lengthUnit: 'mm', size: { x: 100, y: 100, z: 100 }, position: { x: 50, y: 0, z: 0 } });
  expect(before.parts[1].lengthUnit).toBe('m');
  for (const a of ['x', 'y', 'z'] as const) expect(before.parts[1].size[a]).toBeCloseTo(0.01, 6);
  const idsBefore = before.parts.map(p => p.id);
  expect(idsBefore.every(id => typeof id === 'string' && id.length > 0)).toBe(true);

  // Negative control B (corrupt project open): invalid JSON body must be rejected, dialog shows alert, scene unchanged.
  await openImportDialog(page);
  await page.getByLabel('Project file').setInputFiles({
    name: 'corrupt.szm-project.json', buffer: Buffer.from('{"bodyParts": 123, not json'), mimeType: 'application/json',
  });
  await expect(page.getByRole('alert').first()).toBeVisible({ timeout: 30_000 });
  notes.corruptProjectAlert = (await page.getByRole('alert').first().innerText()).trim();
  await page.getByRole('button', { name: 'CANCEL', exact: true }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();

  // Negative control C (corrupt STEP import): garbage .stp must fail the ISO-10303-21 header check.
  await openImportDialog(page);
  await page.locator('input[type="file"][accept=".step,.stp,.stl,.dxf"]').setInputFiles({
    name: 'corrupt.stp', buffer: Buffer.from('this is not a STEP file at all'), mimeType: 'application/step',
  });
  await page.getByRole('button', { name: 'ADD TO SCENE' }).click();
  await expect(page.getByText(/Import failed/).first()).toBeVisible({ timeout: 30_000 });
  notes.corruptStepToast = (await page.getByText(/Import failed/).first().innerText()).trim();
  await page.getByRole('button', { name: 'CANCEL', exact: true }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);

  // Negative control D (cancelled STEP import): select the valid STEP, then CANCEL; nothing is added.
  await openImportDialog(page);
  await page.locator('input[type="file"][accept=".step,.stp,.stl,.dxf"]').setInputFiles({
    name: 'Cube 10x10.stp', buffer: stepBytes, mimeType: 'application/step',
  });
  await page.getByRole('button', { name: 'CANCEL', exact: true }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  notes.cancelledImport = 'valid STEP selected then CANCEL clicked; dialog closed, no ADD TO SCENE';

  const afterNegatives = await semantics(await downloadProjectFile(page));
  notes.afterNegativeControls = afterNegatives;
  expect(afterNegatives).toEqual(before);

  if (OUT) {
    await mkdir(OUT, { recursive: true });
    await writeFile(join(OUT, 'project-saved.szm-project.json'), projectFile);
  }

  // Fresh-browser save/reopen.
  const baseURL = new URL(page.url()).origin;
  await page.close();
  const reopened = await browser.newPage({ baseURL });
  try {
    await enterGeometry(reopened);
    await openImportDialog(reopened);
    await reopened.getByLabel('Project file').setInputFiles({
      name: 'cad-units.szm-project.json', buffer: projectFile, mimeType: 'application/json',
    });
    await expect(reopened.getByRole('dialog')).toHaveCount(0);
    await expect(reopened.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
    const importedName = before.parts[1].name as string;
    await expect(reopened.getByRole('button', { name: importedName, exact: true })).toBeVisible();
    notes.reopenedImportedPartVisible = importedName;

    const reopenedSemantics = await semantics(await downloadProjectFile(reopened));
    notes.afterReopen = reopenedSemantics;
    expect(reopenedSemantics.parts.map(p => p.id)).toEqual(idsBefore);
    expect(reopenedSemantics).toEqual(before);

    const exportPromise = reopened.waitForEvent('download');
    await reopened.getByRole('button', { name: 'EXPORT USD' }).click();
    const usdDownload = await exportPromise;
    const usda = await readFile(await usdDownload.path(), 'utf8');
    notes.usdaContains = {
      metersPerUnit1: usda.includes('metersPerUnit = 1'),
      translate005: usda.includes('float3 xformOp:translate = (0.05, 0, 0)'),
      boxPrim: usda.includes('def Xform "Box_1"'),
    };
    expect(usda).toContain('metersPerUnit = 1');
    expect(usda).toContain('float3 xformOp:translate = (0.05, 0, 0)');
    expect(usda).toContain('def Xform "Box_1"');
    if (OUT) {
      await writeFile(join(OUT, 'export-11.005-browser.usda'), usda, 'utf8');
      await writeFile(join(OUT, 'replay-observations.json'), JSON.stringify(notes, null, 2) + '\n', 'utf8');
    }
    console.log('11.005 REPLAY', JSON.stringify(notes));
  } finally {
    await reopened.close();
  }
  void testInfo;
});
