/**
 * 10.006 and 10.001. Run against the served dashboard with a disposable CAD
 * document directory. This test writes only its own newly created documents.
 * Set SZM_DASHBOARD_URL to the dashboard and SZM_CAD_SERVICE_URL to the kernel.
 */
import { expect, test, type Page } from '@playwright/test';

const dashboard = process.env.SZM_DASHBOARD_URL;
const service = process.env.SZM_CAD_SERVICE_URL ?? 'http://127.0.0.1:8010';

test.use({
  launchOptions: process.env.SZM_CHROMIUM_PATH
    ? { executablePath: process.env.SZM_CHROMIUM_PATH }
    : {},
});

async function workbench(page: Page) {
  await page.goto(dashboard!);
  await page.getByRole('button', { name: /CAD WORKBENCH/ }).click();
  await expect(page.getByRole('heading', { name: 'CAD WORKBENCH' })).toBeVisible();
  // The empty simulation timeline must leave room for real pointer clicks.
  const library = page.getByRole('button', { name: 'Std library' });
  await library.scrollIntoViewIfNeeded();
  await expect(library).toBeInViewport({ ratio: 1 });
  await library.click({ trial: true, timeout: 5000 });
}

async function measure(page: Page) {
  const response = page.waitForResponse(r => r.url().endsWith('/api/cad/assembly-report'));
  await page.getByRole('button', { name: /BOM & mass/ }).click();
  const report = await response;
  expect(report.status()).toBe(200);
  await expect(page.getByTestId('assembly-world-bounds')).toBeVisible();
  return report.json();
}

test.describe('installed CAD dashboard', () => {
  test.skip(!dashboard, 'Set SZM_DASHBOARD_URL for the packaged dashboard. The Workshop dev server has no CAD workbench.');

  test('keeps the timeline status readable on a short screen', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 400 });
    await workbench(page);
    const timeline = page.getByTestId('simulation-timeline-unavailable');
    await expect(timeline).toHaveCSS('overflow-y', 'auto');
    await timeline.evaluate(element => { element.scrollTop = element.scrollHeight; });
    await expect(timeline.locator('p')).toBeInViewport({ ratio: 1 });
  });

  test('preserves both 10 mm local sizes across a world move in either insertion order', async ({ page, request }) => {
    const cube = (id: string, x: number) => ({
      id, label: id, x, spec: { kind: 'box', length: 10, width: 10, height: 10 },
    });
    const a = cube('cube-a', 0);
    const b = cube('cube-b', 100);
    for (const items of [[a, b], [b, a]]) {
      const created = await request.post(dashboard + '/api/cad/documents', {
        data: { name: 'World bounds control', spec: { kind: 'assembly', items } },
      });
      expect(created.ok()).toBeTruthy();
      const { id, revision } = await created.json();
      await workbench(page);
      await page.getByLabel('Saved CAD documents').selectOption(id);
      const move = page.getByLabel('X (mm) for cube-b');
      await expect(move).toHaveValue('100');
      const before = await measure(page);
      expect(before.document_id).toBe(id);
      expect(before.revision).toBe(revision);
      expect(before.system.bounds.size_mm).toEqual([110, 10, 10]);
      await expect(page.getByTestId('assembly-world-bounds')).toContainText('110.0 × 10.0 × 10.0');
      await move.fill('40');
      await move.press('Tab');
      await expect(page.getByTestId('assembly-world-bounds')).toHaveCount(0);
      const after = await measure(page);
      expect(after.document_id).toBeNull();
      expect(after.system.bounds.size_mm).toEqual([50, 10, 10]);
      await expect(page.getByTestId('assembly-world-bounds')).toContainText('50.0 × 10.0 × 10.0');
      await page.getByText(/placed occurrences/).click();
      await expect(page.getByTestId('assembly-local-size')).toHaveText(['10.0 × 10.0 × 10.0', '10.0 × 10.0 × 10.0']);
    }
  });

  test('rejects overflow and rotates an unequal box in the world frame', async ({ request }) => {
    const item = { label: 'witness', rz: 90, spec: { kind: 'box', length: 30, width: 10, height: 5 } };
    const response = await request.post(service + '/cad/assembly-report', {
      data: { spec: { kind: 'assembly', items: [item] } },
    });
    expect(response.status()).toBe(200);
    const { system, items } = await response.json();
    expect(items[0].local_size_mm).toEqual([30, 10, 5]);
    [10, 30, 5].forEach((v, i) => expect(system.bounds.size_mm[i]).toBeCloseTo(v, 6));
    // The proxy reserializes numbers. Exercise the raw nonfinite input at the kernel.
    const raw = JSON.stringify({ spec: { kind: 'assembly', items: [{ ...item, x: 'huge' }] } }).replace('"huge"', '1e999');
    for (const path of ['assembly-report', 'assembly-bounds']) {
      const result = await request.post(service + '/cad/' + path, {
        headers: { 'content-type': 'application/json' }, data: raw,
      });
      expect(result.status()).toBe(422);
    }
  });

  test('edits one mounting definition and persists the surviving occurrence ID', async ({ page }) => {
    await workbench(page);
    await page.getByRole('button', { name: 'Std library' }).click();
    await page.getByRole('button', { name: 'Insert plate with linked bolts' }).click();
    const pitch = page.getByLabel('Pitch (mm)', { exact: true });
    await expect(pitch).toHaveValue('40');
    const first = await measure(page);
    expect(first.items).toHaveLength(3);
    expect(first.items[2].world_matrix[0][3] - first.items[1].world_matrix[0][3]).toBeCloseTo(40);
    await pitch.fill('45');
    await pitch.press('Tab');
    await expect(page.getByTestId('assembly-world-bounds')).toHaveCount(0);
    const second = await measure(page);
    expect(second.items[2].world_matrix[0][3] - second.items[1].world_matrix[0][3]).toBeCloseTo(45);
    // The committed state changes only after the service rebuilds both the cuts and fasteners.
    await page.getByLabel('Suppress position 2').click();
    await expect(page.getByLabel('Suppress position 2')).toBeChecked({ timeout: 20_000 });
    await expect(page.getByTestId('assembly-world-bounds')).toHaveCount(0);
    await page.getByRole('button', { name: 'SAVE NEW' }).click();
    await page.getByRole('button', { name: 'REOPEN + RECOMPUTE' }).click();
    const restored = await measure(page);
    expect(restored.document_id).toBeTruthy();
    expect(restored.items).toHaveLength(2);
    expect(restored.items[1].occurrence_id).toBe(first.items[1].occurrence_id);
    await expect(page.getByLabel('Suppress position 2')).toBeChecked();
    await page.getByLabel('Mounting layout').selectOption('polar');
    await expect(page.getByLabel('Mounting layout')).toHaveValue('polar', { timeout: 20_000 });
    await page.getByLabel('Suppress position 2').click();
    await expect(page.getByLabel('Suppress position 2')).not.toBeChecked({ timeout: 20_000 });
    const circle = await measure(page);
    expect(circle.items).toHaveLength(5);
    for (const [index, [x, y]] of [[25, 4], [5, 24], [-15, 4], [5, -16]].entries()) {
      const matrix = circle.items[index + 1].world_matrix;
      expect(matrix[0][3]).toBeCloseTo(x);
      expect(matrix[1][3]).toBeCloseTo(y);
    }
    await page.getByRole('combobox', { name: 'Positions', exact: true }).selectOption('3');
    await expect(page.getByRole('combobox', { name: 'Positions', exact: true })).toHaveValue('3', { timeout: 20_000 });
    await page.getByRole('button', { name: 'Undo mounting edit' }).click();
    await expect(page.getByRole('combobox', { name: 'Positions', exact: true })).toHaveValue('4', { timeout: 20_000 });
  });
});
