import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';

test.use({ reducedMotion: 'reduce' });

test('gearbox operating outputs and schematic follow the same tooth counts', async ({ page, browser }, testInfo) => {
  test.setTimeout(60_000);
  await page.goto('/');
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();

  await expect(page.getByRole('heading', { name: 'Gearbox study' })).toBeVisible();
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('240 RPM');
  await expect(page.getByLabel('Output torque at assumed efficiency')).toHaveText('57 N·m');
  await expect(page.getByLabel('Output power at assumed efficiency')).toHaveText('1,432.57 W');

  await page.getByLabel('Output gear teeth (G4)').fill('32');
  await expect(page.getByLabel('Reduction', { exact: true })).toHaveText('4:1');
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('360 RPM');
  await expect(page.getByLabel('Output torque at assumed efficiency')).toHaveText('38 N·m');
  const gear = page.getByRole('button', { name: /Gear G4/ });
  await gear.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('64 mm', { exact: true })).toBeVisible();

  const toothOutline = gear.locator('path[stroke-width="0.6"]');
  const restingOutline = await toothOutline.getAttribute('d');
  await page.getByTitle('Play (Space)').click();
  await expect(toothOutline).not.toHaveAttribute('d', restingOutline!);
  await page.getByTitle('Pause (Space)').click();
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('360 RPM');

  await page.getByLabel('Input speed (RPM)').fill('720');
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('180 RPM');
  await expect(page.getByLabel('Output power at assumed efficiency')).toHaveText('716.28 W');
  await expect(page.getByText('OUTPUT: 180.0 RPM', { exact: true })).toBeVisible();

  await page.screenshot({ path: testInfo.outputPath('gearbox-study.png') });
  await page.getByLabel('Assumed efficiency (%)').fill('101');
  await expect(page.getByRole('alert')).toContainText('between 0 and 100%');
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveCount(0);
  await expect(page.getByText('Operating speed unavailable', { exact: true })).toBeVisible();

  await page.getByLabel('Assumed efficiency (%)').fill('95');
  await expect(page.getByText('Study revision 2', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const saved = await readFile(await (await downloading).path());
  const snapshot = JSON.parse(saved.toString());
  expect(snapshot.gearboxStudy).toMatchObject({
    id: expect.any(String), revision: 2, outputTeeth: 32, inputRpm: 720, efficiency: 0.95,
  });
  expect(snapshot.parts).toEqual([]);
  const reopened = await browser.newPage({ baseURL: new URL(page.url()).origin });
  try {
    await reopened.goto('/');
    await reopened.getByRole('button', { name: 'IMPORT / ADD' }).click();
    await reopened.getByLabel('Project file').setInputFiles({
      name: 'gearbox.szm-project.json', mimeType: 'application/json', buffer: saved,
    });
    await expect(reopened.getByRole('dialog')).toHaveCount(0);
    await reopened.getByRole('button', { name: 'CREATION MODULES' }).click();
    await reopened.getByRole('button', { name: 'MECHANICAL', exact: true }).click();
    await expect(reopened.getByText('Study revision 2', { exact: true })).toBeVisible();
    await expect(reopened.getByLabel('Output speed', { exact: true })).toHaveText('180 RPM');
    await reopened.getByLabel('Input speed (RPM)').fill('1440');
    await expect(reopened.getByText('Study revision 3', { exact: true })).toBeVisible();
    await expect(reopened.getByLabel('Output speed', { exact: true })).toHaveText('360 RPM');
    await reopened.getByRole('button', { name: 'IMPORT / ADD' }).click();
    const secondDownload = reopened.waitForEvent('download');
    await reopened.getByRole('button', { name: 'Save project file' }).click();
    const second = JSON.parse((await readFile(await (await secondDownload).path())).toString());
    expect(second.gearboxStudy.id).toBe(snapshot.gearboxStudy.id);
  } finally {
    await reopened.close();
  }
  await page.getByRole('button', { name: 'Reset', exact: true }).click();
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('240 RPM');
});
