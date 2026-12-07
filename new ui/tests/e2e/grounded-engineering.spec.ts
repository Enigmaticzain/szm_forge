import { readFile } from 'node:fs/promises';
import { test, expect } from '@playwright/test';

test('previews and confirms a typed CAD primitive through the saved project', async ({ page }, testInfo) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'TOOLS & AI' }).click();
  await page.getByRole('button', { name: 'SZM AI', exact: true }).click();
  const panel = page.getByRole('region', { name: 'Grounded engineering' });
  await panel.getByRole('textbox').fill('Create box 100 x 50 x 20 mm');
  await panel.getByRole('button', { name: 'Preview request' }).click();
  await expect(panel.getByText(/100000 mm³ analytical volume/)).toBeVisible();
  await expect(panel.getByText(/SHA-256 [a-f0-9]{64}/)).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('box-preview.png') });
  await panel.getByRole('button', { name: 'Confirm box insertion' }).click();
  await expect(panel.getByRole('status')).toContainText('Added scene part');
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const doc = JSON.parse((await readFile(await (await download).path())).toString());
  expect(doc.bodyParts).toHaveLength(1);
  expect(doc.bodyParts[0]).toMatchObject({ id: expect.any(String), type: 'box', size: { x: 100, y: 50, z: 20 } });
  expect(doc.parts).toEqual([]);
  await panel.getByRole('button', { name: 'Undo box insertion' }).click();
  await expect(panel.getByRole('status')).toHaveText('Box insertion undone.');
  await panel.getByRole('textbox').fill('Inspect project');
  await panel.getByRole('button', { name: 'Preview request' }).click();
  await expect(panel.getByText('No scene parts in this snapshot.')).toBeVisible();
});
