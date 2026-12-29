import { expect, test, type Page, type Route } from '@playwright/test';
import { readFile } from 'node:fs/promises';

/**
 * 12.004 — search, preview and insert an asset from the normal desktop.
 *
 * The registry boundary (`/api/assets/*`) is fulfilled with the owned
 * synthetic fixture (one stageable bearing-like asset, one restricted
 * asset): no third-party payloads, no live provider. Everything above
 * that boundary is the real desktop: LibraryShelf search/preview/stage,
 * insertion into the active project as placed occurrences, undo, denied
 * entries that cannot mutate the model, and save/reopen of the placed
 * occurrences through the normal project file.
 */

const BEARING = {
  provider: 'owned-fixture',
  package_id: 'BRG-6204',
  revision: 'synthetic-1',
  path: 'fixtures/bearing-6204.usd',
  sha256: 'a'.repeat(64),
  status: 'complete',
  availability: { available: true, detail: 'offline fixture present' },
  required_bytes: { files: [{ path: 'fixtures/bearing-6204.usd', bytes: 62 }], total_bytes: 62 },
  missing_dependencies: [],
  restrictions: { export: 'allowed' },
  eligible: { view: true, export: true },
  stageable: true,
  stage_reason: null,
  diagnostics: [],
};

const RESTRICTED = {
  ...BEARING,
  package_id: 'RESTRICTED-9000',
  path: 'fixtures/restricted-9000.usd',
  sha256: 'b'.repeat(64),
  status: 'blocked',
  eligible: { view: false, export: false },
  stageable: false,
  stage_reason: 'redistribution denied by source rights',
};

async function fulfill(route: Route, body: unknown) {
  await route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });
}

test.beforeEach(async ({ page }) => {
  await page.route('**/api/assets/**', async route => {
    const url = new URL(route.request().url());
    const post = (route.request().postDataJSON() ?? {}) as Record<string, unknown>;
    if (url.pathname.endsWith('/providers')) {
      await fulfill(route, { providers: [{ name: 'owned-fixture' }] });
    } else if (url.pathname.endsWith('/query')) {
      const entries = [
        { provider: 'owned-fixture', package_id: 'BRG-6204', path: BEARING.path, format: '.usd', bytes: 62, available: true },
        { provider: 'owned-fixture', package_id: 'RESTRICTED-9000', path: RESTRICTED.path, format: '.usd', bytes: 10, available: true },
      ];
      const text = String(post.text ?? '');
      await fulfill(route, {
        entries: text ? entries.filter(e => e.package_id.toLowerCase().includes(text.toLowerCase())) : entries,
      });
    } else if (url.pathname.endsWith('/inspect')) {
      await fulfill(route, post.path === RESTRICTED.path ? RESTRICTED : BEARING);
    } else if (url.pathname.endsWith('/stage')) {
      await fulfill(route, { receipt_id: 'rcpt-e2e-1', status: 'staged', package_id: 'BRG-6204' });
    } else {
      await route.fulfill({ status: 404, body: '{}' });
    }
  });
});

async function saveProject(page: Page): Promise<Record<string, unknown>> {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const download = await downloading;
  return JSON.parse((await readFile(await download.path())).toString()) as Record<string, unknown>;
}

test('search, preview and insert a bearing twice; undo one; save and reopen offline', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Toggle asset library' }).click();
  await expect(page.getByLabel('Search assets')).toBeVisible();

  await page.getByLabel('Search assets').fill('BRG');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await page.getByRole('button', { name: /BRG-6204/ }).click();
  await expect(page.getByText('owned-fixture:BRG-6204@synthetic-1')).toBeVisible();
  await expect(page.getByText(/62 bytes/)).toBeVisible();

  await page.getByRole('button', { name: 'Insert into project' }).click();
  await expect(page.getByText('1 library occurrence placed')).toBeVisible();
  await page.getByRole('button', { name: 'Insert into project' }).click();
  await expect(page.getByText('2 library occurrences placed')).toBeVisible();

  // Undo removes exactly the last occurrence.
  await page.getByRole('button', { name: 'Undo last insertion' }).click();
  await expect(page.getByText('1 library occurrence placed')).toBeVisible();

  // Save through the normal project file; the surviving occurrence keeps
  // its stable source identity in the part name.
  const saved = await saveProject(page);
  const bodyParts = saved.bodyParts as Array<{ id: string; name: string }>;
  const placed = bodyParts.filter(p => p.id.startsWith('owned-fixture:BRG-6204'));
  expect(placed).toHaveLength(1);
  expect(placed[0].name).toContain('owned-fixture:BRG-6204@synthetic-1');

  // Reopen the saved bytes through the normal file dialog; the occurrence
  // (and only it) is still there, with no backend needed.
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.getByLabel('Project file').setInputFiles({
    name: 'asset-shelf.szm-project.json',
    buffer: Buffer.from(JSON.stringify(saved)),
    mimeType: 'application/json',
  });
  await expect(page.getByRole('dialog')).toHaveCount(0);
  const reopened = await saveProject(page);
  const reopenedParts = reopened.bodyParts as Array<{ id: string; name: string }>;
  expect(reopenedParts.filter(p => p.id === placed[0].id)).toHaveLength(1);
});

test('a denied entry cannot be inserted', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Toggle asset library' }).click();
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await page.getByRole('button', { name: /RESTRICTED-9000/ }).click();
  await expect(page.getByText(/Cannot be inserted: redistribution denied/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Insert into project' })).toBeDisabled();
  await expect(page.getByText(/library occurrences? placed/)).toHaveCount(0);
});
