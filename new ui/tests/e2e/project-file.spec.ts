import { expect, test, type Page } from '@playwright/test';
import { readFile } from 'node:fs/promises';

async function enterGeometry(page: Page) {
  await page.goto('/');
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
}

async function openFile(page: Page, name: string, buffer: Buffer) {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.getByLabel('Project file').setInputFiles({ name, buffer, mimeType: 'application/json' });
}

async function saveFile(page: Page) {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const download = await downloading;
  return readFile(await download.path());
}

test('creates a part, shares it with assembly, and reopens its project in a fresh browser', async ({ page, browser }) => {
  test.setTimeout(60_000);
  await enterGeometry(page);
  await page.getByRole('button', { name: 'MESH', exact: true }).click();
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await page.getByRole('button', { name: 'SPAWN' }).click();
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();

  await page.getByRole('button', { name: 'ASSEMBLY', exact: true }).click();
  await expect(page.getByText('Box 1', { exact: true })).toBeVisible();
  const original = await saveFile(page);
  const project = JSON.parse(original.toString());
  expect(project.bodyParts).toHaveLength(1);
  expect(project.bodyParts[0]).toMatchObject({
    id: expect.any(String), name: 'Box 1', size: { x: 100, y: 100, z: 100 },
  });

  const baseURL = new URL(page.url()).origin;
  await page.close();
  const reopened = await browser.newPage({ baseURL });
  try {
    await enterGeometry(reopened);
    await openFile(reopened, 'benchmark.szm-project.json', original);
    await expect(reopened.getByRole('dialog')).toHaveCount(0);
    await expect(reopened.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
    await reopened.getByRole('button', { name: 'ASSEMBLY', exact: true }).click();
    await expect(reopened.getByText('Box 1', { exact: true })).toBeVisible();

    await openFile(reopened, 'invalid.szm-project.json', Buffer.from('null'));
    await expect(reopened.getByRole('alert')).toContainText('corrupted');
    await reopened.keyboard.press('Escape');
    await expect(reopened.getByRole('dialog')).toHaveCount(0);
    await expect(reopened.getByRole('button', { name: 'IMPORT / ADD' })).toBeFocused();
    const roundTrip = JSON.parse((await saveFile(reopened)).toString());
    expect(roundTrip.bodyParts).toEqual(project.bodyParts);
  } finally {
    await reopened.close();
  }
});
