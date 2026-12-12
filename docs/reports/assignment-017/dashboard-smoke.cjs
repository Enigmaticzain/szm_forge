// Run with NODE_PATH pointing to a playwright-core installation, against the
// Vite dashboard + its real Node proxy and CAD service. Use a scratch doc store.
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
    args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  try {
    const page = await browser.newPage();
    await page.goto(process.env.DASHBOARD_URL || 'http://127.0.0.1:3000');
    await page.getByRole('button', { name: /CAD WORKBENCH/ }).click();
    await page.getByRole('button', { name: 'Std library' }).click();
    const inspector = page.getByRole('region', { name: 'Thread inspector' });
    const insert = async (designation) => {
      await page.getByRole('button', { name: 'Insert standard part' }).click();
      await inspector.getByText(designation, { exact: true }).waitFor();
    };
    const expectText = async (text) => { await inspector.getByText(text).waitFor(); };
    const setClass = (value) => page.getByLabel('Declared thread class (blank = unknown)').selectOption(value);
    await setClass('6g');
    await insert('M8 × 1.25');
    await expectText('Pitch 1.25 mm · Lead 1.25 mm · Included flank angle 60°');
    await inspector.getByText('Dimensions, display measurements and sources').click();
    await expectText(/Measured overall display mesh bounds/);
    await inspector.getByRole('button', { name: 'Pin as mating reference' }).click();

    await page.getByLabel('Standard part', { exact: true }).selectOption('hex_nut');
    await page.getByLabel('Thread geometry').selectOption('simplified');
    await setClass('6H');
    // Same designation on both parts; wait for the new inspector model, not the old bolt.
    await insert('M8 × 1.25');
    await expectText('Rendered geometry: simplified mesh proxy');
    const compare = () => inspector.getByRole('button', { name: 'Compare threads' }).click();
    await compare();
    await expectText('Nominally compatible');
    console.log('PASS right-hand M8×1.25 6g/6H; simplified nut mates nominally');

    await page.getByLabel('Thread size', { exact: true }).selectOption('M8x1');
    await insert('M8 × 1');
    await compare();
    await expectText(/pitch: 1.25 mm vs 1 mm/);
    await page.getByLabel('Thread size', { exact: true }).selectOption('M8');
    await page.getByLabel('Left-hand', { exact: true }).check();
    await insert('M8 × 1.25');
    await compare();
    await expectText(/hand: right vs left/);
    await page.getByLabel('Left-hand', { exact: true }).uncheck();
    await setClass('');
    await insert('M8 × 1.25');
    await expectText(/Declared thread class: unknown/);
    await compare();
    await expectText('Fit undetermined');
    console.log('PASS fine pitch, opposite hand, unknown class');

    const created = page.waitForResponse(res => res.url().endsWith('/api/cad/documents') && res.request().method() === 'POST');
    await page.getByRole('button', { name: 'SAVE NEW' }).click();
    const response = await created;
    assert.equal(response.status(), 201);
    const saved = await response.json();
    assert.equal(saved.spec.display, 'simplified');
    await page.reload();
    await page.getByRole('button', { name: /CAD WORKBENCH/ }).click();
    await page.getByLabel('Saved CAD documents').selectOption(saved.id);
    await page.getByRole('button', { name: 'REOPEN + RECOMPUTE' }).click();
    await expectText('Rendered geometry: simplified mesh proxy');
    await expectText(/Declared thread class: unknown/);
    console.log('PASS save/reload/reopen restores thread inspector from authored spec');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
