// Assignment 015. Use a disposable SZM_CAD_DOCUMENT_DIR: this writes real revisions.
// No request stubs. Requires the workbench, its proxy, OCCT and Playwright Chromium.
const assert = require('node:assert/strict');
const { readFile } = require('node:fs/promises');
const { chromium } = require('playwright-core');

async function verify(browser, url) {
  const page = await browser.newPage({ baseURL: url, locale: 'en-US', viewport: { width: 1520, height: 1000 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const text = value => page.getByText(value, { exact: true }).waitFor();
  const button = name => page.getByRole('button', { name, exact: typeof name === 'string' });
  const click = name => button(name).click();
  const fill = (label, value) => page.getByLabel(label, { exact: true }).fill(String(value));
  const documents = page.getByLabel('Saved CAD documents');
  const selection = page.getByLabel('Selected bore');
  const expectInvalidated = async () => {
    await selection.waitFor({ state: 'hidden' });
    assert.equal(await page.getByText(/^Volume:/).count(), 0, 'stale volume');
  };
  async function open() {
    await page.goto(url);
    await click(/CAD WORKBENCH/);
    await text('OCCT B-Rep');
  }
  async function reopen(id) {
    await documents.selectOption(id);
    await click('REOPEN + RECOMPUTE');
  }
  async function check(w, h, t, d, center, revision) {
    const volume = (w * h - Math.PI * (d / 2) ** 2) * t;
    await text(`Volume: ${volume.toLocaleString('en-US', { maximumFractionDigits: 6 })} mm³`);
    if (revision) await text(`Mass properties · r${revision}`);
    if (d) {
      await selection.waitFor();
      assert.equal(await selection.textContent(), `hole-1/wall · Ø${d} mm · center (${center.join(', ')}) mm`);
    } else {
      assert.equal(await selection.count(), 0);
    }
    console.log(`${revision ? 'r' + revision : 'draft'}: ${volume.toFixed(6)} mm³, ${d ? await selection.textContent() : 'suppressed'}`);
  }

  await open();
  await click('Plate + hole');
  await click('Recompute plate');
  await check(100, 60, 6, 9, [50, 30, 3]);
  await fill('CAD document name', `Clearance ${Date.now()}`);
  await click('SAVE NEW');
  await check(100, 60, 6, 9, [50, 30, 3], 1);
  await button('SAVE REVISION').waitFor();
  const id = await documents.inputValue();
  assert.ok(id);

  await fill('Width X (mm)', 120);
  await expectInvalidated();
  await fill('Diameter (mm)', 60);
  await click('Recompute plate');
  await page.getByRole('alert').filter({ hasText: 'leave material' }).waitFor();
  await expectInvalidated();
  await fill('Diameter (mm)', 9);
  await click('SAVE REVISION');
  await check(120, 60, 6, 9, [60, 30, 3], 2);
  await click(/Center · X\/Y midplanes/);
  await selection.waitFor({ state: 'hidden' });
  await click(/Hole · through all/);
  await check(120, 60, 6, 9, [60, 30, 3], 2);
  await open(); // discard all component state
  await reopen(id);
  await check(120, 60, 6, 9, [60, 30, 3], 2);
  await click('Suppress hole');
  await expectInvalidated();
  await click('SAVE REVISION');
  await check(120, 60, 6, 0, null, 3);
  await click('Unsuppress hole');
  await fill('Diameter (mm)', 11);
  await fill('Thickness (mm)', 8);
  await click('SAVE REVISION');
  await check(120, 60, 8, 11, [60, 30, 4], 4);
  await click('Delete center datum');
  await expectInvalidated();
  assert.ok(await button('Recompute plate').isDisabled());
  assert.ok(await button('STEP').isDisabled());
  await click('SAVE REVISION');
  await page.getByText(/Saved Clearance .*revision 5/).waitFor();
  await open();
  await reopen(id);
  await page.getByRole('alert').filter({ hasText: 'hole-1 needs repair: missing reference center-1' }).waitFor();
  await expectInvalidated();
  await click('Repair center datum');
  await click('SAVE REVISION');
  await check(120, 60, 8, 11, [60, 30, 4], 6);
  const [download] = await Promise.all([page.waitForEvent('download'), click('STEP')]);
  assert.match((await readFile(await download.path(), 'ascii')).slice(0, 80), /ISO-10303-21/);

  // Start instead from a real saved off-origin sketch, not the preset.
  await documents.selectOption('');
  await click('Sketch extrude');
  await fill('CAD document name', `Offset ${Date.now()}`);
  await fill('Fixed sketch holes', '');
  await fill('Sketch points', '-40.5,4.75; 32.75,4.75; 32.75,93.25; -40.5,93.25');
  await fill('Extrude height', 12.75);
  await click('SAVE NEW');
  await button('SAVE REVISION').waitFor();
  await reopen(await documents.inputValue());
  await click('Drill centered Ø9 mm hole');
  await check(73.25, 88.5, 12.75, 9, [-3.875, 49, 6.375]);
  await fill('Diameter (mm)', 13.5);
  await click('SAVE REVISION');
  await check(73.25, 88.5, 12.75, 13.5, [-3.875, 49, 6.375], 2);
  assert.deepEqual(errors, []);
}

(async () => {
  const url = process.argv[2];
  assert.ok(url, 'usage: node webui/scripts/verify-plate-hole.cjs <dashboard URL>');
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH,
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    await verify(browser, url);
    console.log(`PASS — Chromium ${browser.version()}`);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
