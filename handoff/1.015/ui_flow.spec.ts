/**
 * 1.015 diagnostic / proposed acceptance fixture, not production integration.
 * Submitted: a9474cdccfae583483ab2ee634cef691738fd8b6 (#37).
 * Receiver:  86967f4b900bfefca1635a841a4810d6dd13e23f (#48).
 * Run the IDENTICAL file on both revisions with an external Playwright config
 * (baseURL points to webui/, workers=1, locale=en-US, viewport=1920x1080).
 * See report.md for an executable runner config and measured outcomes.
 *
 * No page.route, fake CAD responses, DOM injection or private React-state writes.
 * UI-only checks below prove authored state, not a drilled solid or bore picking.
 * Missing receiver actions are ordinary failing assertions, NOT expected failures.
 * The exact-service test is explicitly opt-in and writes a new document:
 * SZM_HOLE_EXACT=1 SZM_HOLE_DISPOSABLE=1 with a disposable CAD document store.
 */
import { expect, test, type Page, type TestInfo } from '@playwright/test';

const INPUTS = {
  submitted: 'a9474cdccfae583483ab2ee634cef691738fd8b6',
  receiver: '86967f4b900bfefca1635a841a4810d6dd13e23f',
};
const initial = { widthMm: 100, heightMm: 60, thicknessMm: 6, diameterMm: 9 };
const edited = { widthMm: 120, heightMm: 60, thicknessMm: 6, diameterMm: 11 };
const solidVolumeMm3 = (w: number, h: number, t: number, d: number) =>
  (w * h - Math.PI * (d / 2) ** 2) * t;
const volumeText = (value: number) =>
  `Volume: ${value.toLocaleString('en-US', { maximumFractionDigits: 6 })} mm³`;

const button = (page: Page, name: string | RegExp) =>
  page.getByRole('button', { name, exact: typeof name === 'string' });
const feature = (page: Page, name: RegExp) =>
  page.getByRole('button', { name }).filter({ has: page.locator('[title]') });
const hole = (page: Page) => feature(page, /Hole · (through all|suppressed).*hole-1/);
const datum = (page: Page) => feature(page, /Center · X\/Y midplanes.*center-1/);
const extrusion = (page: Page) => feature(page, /Plate extrusion.*extrude-1/);
const diameter = (page: Page) => page.getByLabel('Diameter (mm)', { exact: true });
const bore = (page: Page) => page.getByLabel('Selected bore', { exact: true });

async function openWorkbench(page: Page) {
  await page.goto('/');
  await button(page, /CAD WORKBENCH/).click();
  await expect(button(page, 'Box')).toBeVisible();
  await expect(page.getByLabel('Saved CAD documents', { exact: true })).toBeVisible();
}

async function openPlate(page: Page) {
  // Required user entry point. This must fail on the pinned receiver, which
  // has no plate kind. Never fall back to an unrelated sketch/cylinder tool.
  await expect(button(page, 'Plate + hole'), 'Missing plate/hole creation action').toBeVisible();
  await button(page, 'Plate + hole').click();
  await expect(diameter(page)).toHaveValue(String(initial.diameterMm));
  await expect(hole(page)).toHaveAttribute('aria-pressed', 'true');
}

async function recordState(page: Page, info: TestInfo, name: string) {
  await info.attach(name, {
    contentType: 'application/json',
    body: JSON.stringify({
      testedSha: process.env.SZM_HOLE_TESTED_SHA ?? 'unrecorded',
      pins: INPUTS,
      diameterMm: Number(await diameter(page).inputValue()),
      selectedHoleId: await hole(page).locator('[title]').getAttribute('title'),
      selected: await hole(page).getAttribute('aria-pressed'),
      suppressed: (await button(page, 'Unsuppress hole').count()) === 1,
    }, null, 2),
  });
}

// A missing tested revision must not quietly produce revisionless evidence.
test.beforeAll(() => {
  expect(process.env.SZM_HOLE_TESTED_SHA, 'Record the checked-out full product SHA')
    .toMatch(/^[a-f0-9]{40}$/);
});
test.beforeEach(async ({ page }, info) => {
  // Skip the unavailable exact-service tier BEFORE opening any UI for it.
  test.skip(info.title.startsWith('exact service:') && process.env.SZM_HOLE_EXACT !== '1',
    'Not run without a real OCCT CAD service; UI-state passes cannot certify geometry.');
  // Each test has an independent Playwright context. No seeded project data.
  await openWorkbench(page);
});

test('control: receiver and submission expose a real CAD workbench', async ({ page }) => {
  await expect(button(page, 'Sketch extrude')).toBeVisible();
  await expect(button(page, /BUILD PART/)).toBeVisible();
  await expect(button(page, 'SAVE NEW')).toBeVisible();
  await expect(button(page, 'REOPEN + RECOMPUTE')).toBeDisabled();
});

test('control: toolbar Undo and Redo navigate views, not feature history', async ({ page }) => {
  await page.getByTitle('Undo view change', { exact: true }).click();
  await expect(button(page, 'Box')).toHaveCount(0);
  await page.getByTitle('Redo view change', { exact: true }).click();
  await expect(button(page, 'Box')).toBeVisible();
  // Do not use these controls as evidence that diameter/suppression can undo.
});

test('diameter: edit 9 to 11 mm without changing feature identity', async ({ page }, info) => {
  await openPlate(page);
  await expect(page.getByLabel('Width X (mm)', { exact: true })).toHaveValue('100');
  await expect(page.getByLabel('Height Y (mm)', { exact: true })).toHaveValue('60');
  await expect(page.getByLabel('Thickness (mm)', { exact: true })).toHaveValue('6');
  await diameter(page).fill(String(edited.diameterMm));
  await hole(page).click(); // Blur the input; no native input undo relied upon.
  await expect(diameter(page)).toHaveValue('11');
  await expect(hole(page).locator('[title]')).toHaveAttribute('title', 'hole-1');
  await recordState(page, info, 'diameter-authored-state');
});

test('reselection: extrusion then datum then same hole retains edited diameter', async ({ page }, info) => {
  await openPlate(page);
  await diameter(page).fill('11');
  for (const other of [extrusion(page), datum(page)]) {
    await other.click();
    await expect(other).toHaveAttribute('aria-pressed', 'true');
    await expect(hole(page)).toHaveAttribute('aria-pressed', 'false');
    await hole(page).click();
    await expect(hole(page)).toHaveAttribute('aria-pressed', 'true');
    await expect(other).toHaveAttribute('aria-pressed', 'false');
    await expect(diameter(page)).toHaveValue('11');
  }
  await recordState(page, info, 'reselected-hole');
});

test('suppression: same hole toggles off and on without losing diameter', async ({ page }, info) => {
  await openPlate(page);
  await diameter(page).fill('11');
  await button(page, 'Suppress hole').click();
  await expect(hole(page)).toHaveText(/Hole · suppressed.*hole-1/);
  await expect(button(page, 'Unsuppress hole')).toBeVisible();
  await expect(diameter(page)).toHaveValue('11');
  await recordState(page, info, 'suppressed-authored-state');
  await button(page, 'Unsuppress hole').click();
  await expect(hole(page)).toHaveText(/Hole · through all.*hole-1/);
  await expect(diameter(page)).toHaveValue('11');
  await recordState(page, info, 'unsuppressed-authored-state');
});

test('undo: Ctrl+Z reverts suppression then diameter, redo restores both', async ({ page }, info) => {
  await openPlate(page);
  await diameter(page).fill('11');
  await button(page, 'Suppress hole').click();
  await expect(button(page, 'Unsuppress hole')).toBeVisible();
  await hole(page).click(); // Focus a button: native number-input undo cannot pass this.
  await page.keyboard.press('Control+z');
  await recordState(page, info, 'after-feature-undo-attempt');
  // Deliberate acceptance requirement: no test.fail()/skip for absent undo.
  // Both pinned products lack a model command/history handler for this action.
  await expect(button(page, 'Suppress hole'), 'Undo must restore an unsuppressed hole without leaving CAD')
    .toBeVisible();
  await expect(diameter(page)).toHaveValue('11');
  await page.keyboard.press('Control+z');
  await expect(diameter(page)).toHaveValue('9');
  await page.keyboard.press('Control+Shift+z');
  await expect(diameter(page)).toHaveValue('11');
  await page.keyboard.press('Control+Shift+z');
  await expect(button(page, 'Unsuppress hole')).toBeVisible();
});

test('exact service: diameter, bore reselection, suppression and fresh-page reopen', async ({ page }, info) => {
  test.skip(process.env.SZM_HOLE_EXACT !== '1',
    'Not run without a real OCCT CAD service; UI-state passes cannot certify geometry.');
  expect(process.env.SZM_HOLE_DISPOSABLE, 'Use a disposable SZM_CAD_DOCUMENT_DIR; this creates revisions')
    .toBe('1');
  await openPlate(page);
  await expect(page.getByText('OCCT B-Rep', { exact: true })).toBeVisible();
  await button(page, 'Recompute plate').click();
  await expect(page.getByText(volumeText(solidVolumeMm3(100, 60, 6, 9)), { exact: true })).toBeVisible();
  await expect(bore(page)).toHaveText('hole-1/wall · Ø9 mm · center (50, 30, 3) mm');

  await page.getByLabel('Width X (mm)', { exact: true }).fill('120');
  await diameter(page).fill('11');
  await expect(bore(page)).toBeHidden();
  await expect(page.getByText(/^Volume:/)).toHaveCount(0);
  await button(page, 'Recompute plate').click();
  await expect(page.getByText(volumeText(solidVolumeMm3(120, 60, 6, 11)), { exact: true })).toBeVisible();
  await expect(bore(page)).toHaveText('hole-1/wall · Ø11 mm · center (60, 30, 3) mm');
  await datum(page).click();
  await expect(bore(page)).toBeHidden();
  await hole(page).click();
  await expect(bore(page)).toContainText('hole-1/wall · Ø11 mm');

  await button(page, 'Suppress hole').click();
  await expect(bore(page)).toBeHidden();
  await expect(page.getByText(/^Volume:/)).toHaveCount(0);
  await button(page, 'Recompute plate').click();
  await expect(page.getByText(volumeText(120 * 60 * 6), { exact: true })).toBeVisible();
  await expect(bore(page)).toBeHidden();
  await button(page, 'Unsuppress hole').click();
  await button(page, 'Recompute plate').click();
  await expect(bore(page)).toHaveText('hole-1/wall · Ø11 mm · center (60, 30, 3) mm');

  const name = `review-1.015-${Date.now()}-${info.workerIndex}`;
  await page.getByLabel('CAD document name', { exact: true }).fill(name);
  await button(page, 'SAVE NEW').click();
  await expect(button(page, 'SAVE REVISION')).toBeVisible();
  const documents = page.getByLabel('Saved CAD documents', { exact: true });
  const id = await documents.inputValue();
  expect(id).not.toBe('');
  await recordState(page, info, 'saved-hole-state');
  await info.attach('saved-document', { contentType: 'application/json', body: JSON.stringify({ id, name }) });
  await page.reload(); // Discard all component state; do not merely change selection.
  await button(page, /CAD WORKBENCH/).click();
  await page.getByLabel('Saved CAD documents', { exact: true }).selectOption(id);
  await button(page, 'REOPEN + RECOMPUTE').click();
  await expect(diameter(page)).toHaveValue('11');
  await expect(hole(page)).toHaveAttribute('aria-pressed', 'true');
  await expect(bore(page)).toHaveText('hole-1/wall · Ø11 mm · center (60, 30, 3) mm');
  await expect(page.getByText(volumeText(solidVolumeMm3(120, 60, 6, 11)), { exact: true })).toBeVisible();
  // Feature undo remains an independent mandatory test above, never implied by reopening.
});
