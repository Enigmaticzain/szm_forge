// Exercise the real Vite single-file build in two isolated browser contexts.
// Serve only the local HTML artifact. Backend calls must remain offline here.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { uiRequire } from '../../../experimental/core_engineering/ui/runtime.mjs';

const { chromium } = uiRequire('playwright');
if (!process.argv[2]) throw new Error('Supply the Vite build index.html');
const artifact = resolve(process.argv[2]);
const fixture = JSON.parse(readFileSync(new URL('../../fixtures/005-part-contract.v1.json', import.meta.url)));
const browser = await chromium.launch({ executablePath: process.env.SZM_CHROMIUM });
async function cycle(contents) {
  const page = await browser.newPage({viewport: {width: 1550, height: 1020}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const origin = 'http://127.0.0.1:7142/';
  await page.route('**/*', route => route.request().url() === origin
    ? route.fulfill({path: artifact, contentType: 'text/html'}) : route.abort());
  const click = name => page.getByRole('button', {name, exact: true}).click();
  try {
    await page.goto(origin);
    await click('IMPORT / ADD');
    const chooser = page.waitForEvent('filechooser');
    await click('Open project file');
    await (await chooser).setFiles({name: 'pair.szm-project.json', mimeType: 'application/json', buffer: contents});
    await page.getByRole('dialog').waitFor({state: 'hidden'});
    await click('EXECUTION');
    await click('SIMULATION');
    await page.getByText('Plate right · 2/2', {exact: true}).click();
    await page.getByText(/occ-plate-right · def-bolted-plate/).waitFor();
    const text = await page.locator('body').innerText();
    assert.match(text, /566\.64 g/);
    assert.match(text, /110\.00 mm, -60\.00 mm, -5\.00 mm/);
    assert.doesNotMatch(text, /2\.34 kg|847\.3 cm³|4430 kg\/m³/);
    await click('IMPORT / ADD');
    const downloaded = page.waitForEvent('download');
    await click('Save project file');
    const bytes = readFileSync(await (await downloaded).path());
    const actual = JSON.parse(bytes);
    for (const key of ['definitions', 'occurrences', 'results']) {
      assert.deepEqual(actual.partContract[key], fixture[key], key);
    }
    assert.deepEqual(errors, []);
    return bytes;
  } finally {
    await page.close();
  }
}
try {
  const first = await cycle(Buffer.from(JSON.stringify({version: 1, savedAt: 0, partContract: fixture})));
  await cycle(first);
  console.log('Chromium CAD-only file opened, inspected and downloaded twice with V1 data intact');
} finally {
  await browser.close();
}
