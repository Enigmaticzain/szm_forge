// 11.012 report-only replay driver on `webui` CadWorkbench (Assembly tools > BOM & mass).
// Exercises real browser controls of unmodified `webui` source:
//   - Saved CAD documents select (opens stored revision, geometry recomputed from saved parameters)
//   - Per-item BOM material dropdown: MAT-SS-17-4PH (7800), MAT-AL-6061-T6 (2700), Unknown density
//   - 📋 BOM & mass button -> /api/cad/assembly-report (captured both response JSON and visible DOM rows)
//   - SAVE AS r2 / r3 and REOPEN + RECOMPUTE buttons, fresh browser contexts (fresh profiles)
//   - Occurrence inspector card (Occurrence ID, Occurrence mass, BOM row link)
//   - Negative cases: non-finite/blank X placement rejected in UI, 0 / negative / >25000 densities
//     rejected with HTTP 422, stale revision 409, invalid AssemblySource shapes 422 — while retaining
//     the last good BOM result, saved revision 2, spec and on-disk JSON file bytes.
//
// Setup-only note: the starting saved assembly document (two 10 mm cubes, both 7800 kg/m3) is
// created once via the product's public POST /api/cad/documents route through the node backend
// on an isolated SZM_CAD_DOCUMENT_DIR, because CadWorkbench's visible item-placement fields move
// existing items rather than authoring arbitrary two-cube assembly definitions from an empty part.
// Every subsequent BOM/edit/save/reopen/unknown-density check runs through the UI.
//
// Environment:
//   SZM_REPO_ROOT          checkout root (default derived from this script path)
//   SZM_CADWB_URL          `webui` Vite dev origin (default http://127.0.0.1:18081)
//   SZM_NODE_BACKEND_URL   node backend origin proxying /api/cad/* (default http://127.0.0.1:18080)
//   SZM_CAD_DOC_DIR        sidecar SZM_CAD_DOCUMENT_DIR used by the stack (default fresh tmp folder)
//   OUT_DIR                output directory (default fresh os.tmpdir() folder)
//   SZM_CHROMIUM           optional Chromium binary path (default: Playwright's browser)
//   SZM_SWIFTSHADER        set to '1' for software WebGL2 (ANGLE SwiftShader) in headless Chromium

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = process.env.SZM_REPO_ROOT || path.resolve(scriptDir, '..', '..', '..');
const uiBase = (process.env.SZM_CADWB_URL || 'http://127.0.0.1:18081').replace(/\/+$/, '');
const nodeBase = (process.env.SZM_NODE_BACKEND_URL || 'http://127.0.0.1:18080').replace(/\/+$/, '');
const docDir = process.env.SZM_CAD_DOC_DIR || fs.mkdtempSync(path.join(os.tmpdir(), 'szm-11.012-docs-'));
fs.mkdirSync(docDir, { recursive: true });
const outDir = process.env.OUT_DIR || fs.mkdtempSync(path.join(os.tmpdir(), 'szm-11.012-cadwb-'));
fs.mkdirSync(path.join(outDir, 'project'), { recursive: true });
fs.mkdirSync(path.join(outDir, 'screens'), { recursive: true });
fs.mkdirSync(path.join(outDir, 'traces'), { recursive: true });

const issuedProductSha = '6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd';
const checkoutHead = execFileSync('git', ['-C', repoRoot, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
execFileSync('git', ['-C', repoRoot, 'diff', '--quiet', issuedProductSha, 'HEAD', '--', '.', ':!docs/reports/11.012'], { stdio: 'inherit' });

const requireNewUi = createRequire(path.join(repoRoot, 'new ui', 'package.json'));
const { chromium } = requireNewUi('@playwright/test');

const BOX = { kind: 'box', length: 10, width: 10, height: 10 };
const STEEL_ID = 'MAT-SS-17-4PH';
const ALU_ID = 'MAT-AL-6061-T6';

const approx = (actual, expected, tol = 1e-12, label = 'value') =>
  assert.ok(actual !== null && typeof actual === 'number' && Math.abs(actual - expected) <= tol,
    `${label}: expected ~${expected}, got ${actual}`);
const findRowForIndex = (json, i) => json.bom.find(r => r.item_indices.includes(i));

async function httpJson(url, method = 'GET', body) {
  const r = await fetch(url, {
    method,
    headers: body !== undefined ? { 'content-type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  return { status: r.status, json: await r.json().catch(() => null) };
}
const sha256File = p => crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const docFile = id => path.join(docDir, `${id}.json`);

const launchOptions = {
  headless: true,
  timeout: 60000,
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
  env: { ...process.env },
};
if (process.env.SZM_CHROMIUM) launchOptions.executablePath = process.env.SZM_CHROMIUM;
if (process.env.SZM_SWIFTSHADER === '1') {
  launchOptions.args.push(
    '--disable-setuid-sandbox', '--disable-gpu-sandbox', '--ignore-gpu-blocklist',
    '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
  );
}
const browser = await chromium.launch(launchOptions);
const pageErrors = [];
const openContexts = [];

async function makeWorkbenchContext(traceName) {
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 1250 } });
  openContexts.push(ctx);
  const page = await ctx.newPage();
  page.on('pageerror', e => pageErrors.push(String(e)));
  await ctx.tracing.start({ name: traceName, screenshots: true, snapshots: true, sources: false });
  await page.goto(uiBase + '/', { waitUntil: 'domcontentloaded' });
  const nav = page.getByRole('button', { name: /CAD WORKBENCH/ });
  await nav.waitFor({ state: 'visible', timeout: 60000 });
  await nav.click();
  await page.getByText('OCCT B-Rep', { exact: true }).waitFor({ state: 'visible', timeout: 30000 });
  await page.locator('select[aria-label="Saved CAD documents"]').waitFor({ state: 'visible', timeout: 30000 });
  return { ctx, page };
}

async function waitBomIdle(page) {
  await page.waitForFunction(() => {
    const b = Array.from(document.querySelectorAll('button')).find(x => x.textContent?.includes('BOM & mass'));
    return b && !b.disabled;
  }, null, { timeout: 90000 });
}

const bomCard = page => page.getByText(/^Bill of materials · 2 items ·/).locator('..');

async function readBomView(page) {
  const card = bomCard(page);
  await card.waitFor({ state: 'visible', timeout: 90000 });
  await waitBomIdle(page);
  const header = (await card.locator(':scope > div.mb-1').innerText()).replace(/\s+/g, ' ').trim();
  const text = (await card.innerText()).replace(/\s+/g, ' ').trim();
  const rows = [];
  for (const el of await card.locator(':scope > div.grid > div.contents').all()) {
    rows.push((await el.locator('span').allInnerTexts()).map(x => x.trim()));
  }
  const unknownBanner = await card.locator('div.text-amber-300').allInnerTexts();
  return { header, text, rows, unknownBanner, hasCom: text.includes('COM [') };
}

async function runBom(page, label, screenshotName, inspectLabels = []) {
  const respPromise = page.waitForResponse(
    r => r.url().includes('/api/cad/assembly-report') && r.request().method() === 'POST',
    { timeout: 120000 },
  );
  await page.getByRole('button', { name: /BOM & mass/ }).click({ timeout: 60000 });
  const resp = await respPromise;
  const reqBody = resp.request().postDataJSON();
  const json = await resp.json();
  const view = await readBomView(page);
  const inspectors = {};
  const panel = page.getByText('🔍 Occurrence inspector', { exact: true }).locator('..');
  for (const lbl of inspectLabels) {
    await panel.getByRole('button', { name: lbl, exact: true }).click();
    const occCard = panel.locator(':scope > div.rounded');
    await occCard.waitFor({ state: 'visible', timeout: 15000 });
    inspectors[lbl] = (await occCard.innerText()).replace(/\s+/g, ' ').trim();
  }
  if (screenshotName) {
    await cardScreenshot(page, screenshotName);
  }
  const rec = { label, requestBody: reqBody, httpStatus: resp.status(), response: json, visible: view, occurrenceInspector: inspectors };
  report.steps.push(rec);
  return rec;
}

async function cardScreenshot(page, name) {
  await bomCard(page).screenshot({ path: path.join(outDir, 'screens', name) });
}

const report = {
  task: '11.012',
  surface: 'webui CadWorkbench (App view cad-workbench): Assembly tools > BOM & mass, Per-item BOM material, Saved CAD documents, Occurrence inspector',
  productRevision: checkoutHead,
  issuedProductSha,
  productFilesMatchIssuedShaOutsideReportFolder: true,
  uiBase, nodeBase,
  setupNote: 'Seed document created once via product POST /api/cad/documents in isolated sidecar document directory; every BOM run, material edit, Unknown density selection, save and reopen afterwards is driven by clicking real UI controls in Chromium.',
  steps: [],
};

try {
  const health = await (await fetch(`${nodeBase}/api/cad/health`)).json();
  assert.equal(health.status, 'healthy');
  assert.equal(health.step_capable, true);
  assert.equal(health.kernel, 'opencascade');
  report.health = health;

  const seedBody = {
    name: '11.012-Two-10mm-Cubes',
    spec: {
      kind: 'assembly',
      items: [
        { id: 'cube-a', label: 'box-a', spec: BOX, material_id: STEEL_ID, density_kg_m3: 7800, x: 0, y: 0, z: 0 },
        { id: 'cube-b', label: 'box-b', spec: BOX, material_id: STEEL_ID, density_kg_m3: 7800, x: 20, y: 0, z: 0 },
      ],
    },
    material_id: STEEL_ID,
    density_kg_m3: 7800,
  };
  const created = await httpJson(`${nodeBase}/api/cad/documents`, 'POST', seedBody);
  assert.equal(created.status, 201, JSON.stringify(created.json));
  const docId = created.json.id;
  report.documentId = docId;
  const r1 = await httpJson(`${nodeBase}/api/cad/documents/${docId}`);
  assert.equal(r1.json.revision, 1);
  fs.writeFileSync(path.join(outDir, 'project/document-r1-two-steel-cubes.json'), JSON.stringify(r1.json, null, 2));

  // Context A: open r1 -> baseline 15.6 g -> UI edit box-b to aluminum -> unsaved 10.5 g -> SAVE AS r2 -> reopen r2.
  const A = await makeWorkbenchContext('11.012-cadwb-r1-to-r2');
  const page = A.page;
  await page.locator('select[aria-label="Saved CAD documents"]').selectOption(docId);
  await page.getByText(/^Reopened .*revision 1/).waitFor({ state: 'visible', timeout: 120000 });
  await page.getByRole('button', { name: /BOM & mass/ }).waitFor({ state: 'visible' });
  await waitBomIdle(page);
  assert.equal(await page.locator('select[aria-label="Material for box-a"]').inputValue(), STEEL_ID);
  assert.equal(await page.locator('select[aria-label="Material for box-b"]').inputValue(), STEEL_ID);

  const sInitial = await runBom(page, 'S1_initial_r1_two_steel_7800', 'bom-s1-15.6g.png', ['box-a', 'box-b']);
  assert.equal(sInitial.httpStatus, 200);
  assert.ok(sInitial.visible.header.includes('0.015600 kg'), sInitial.visible.header);
  assert.equal(sInitial.response.total.mass_complete, true);
  approx(sInitial.response.total.mass_kg * 1000, 15.6, 1e-9, 'initial grams');
  assert.equal(sInitial.response.bom.length, 1);
  approx(sInitial.response.items[0].volume_mm3, 1000, 1e-6);
  approx(sInitial.response.items[1].volume_mm3, 1000, 1e-6);
  assert.equal(sInitial.response.geometry_representation, 'exact_brep');
  assert.equal(sInitial.response.measurement_method, 'OpenCascade_GProp');
  assert.ok(sInitial.occurrenceInspector['box-a'].includes('Occurrence mass 0.007800 kg'));
  assert.ok(sInitial.occurrenceInspector['box-b'].includes('Occurrence mass 0.007800 kg'));
  const steelRowId = sInitial.response.bom[0].row_id;
  report.ids = { steelRowIdBaseline: steelRowId };

  await page.locator('select[aria-label="Material for box-b"]').selectOption(ALU_ID);
  assert.equal(await page.locator('select[aria-label="Material for box-b"]').inputValue(), ALU_ID);
  await page.getByText('Assembly changed · unsaved', { exact: true }).first().waitFor({ state: 'visible' });
  assert.equal(await page.getByText(/^Bill of materials ·/).count(), 0, 'stale complete BOM cleared on edit');

  const sEdited = await runBom(page, 'S2_unsaved_edit_box-b_aluminum_2700', 'bom-s2-10.5g.png', ['box-a', 'box-b']);
  assert.equal(sEdited.httpStatus, 200);
  assert.ok(sEdited.visible.header.includes('0.010500 kg'), sEdited.visible.header);
  assert.equal(sEdited.response.total.mass_complete, true);
  approx(sEdited.response.total.mass_kg * 1000, 10.5, 1e-9, 'edited grams');
  assert.equal(sEdited.response.bom.length, 2);
  assert.equal(findRowForIndex(sEdited.response, 0).row_id, steelRowId);
  approx(findRowForIndex(sEdited.response, 0).total_mass_kg * 1000, 7.8, 1e-9);
  approx(findRowForIndex(sEdited.response, 1).total_mass_kg * 1000, 2.7, 1e-9);
  const aluRowId = findRowForIndex(sEdited.response, 1).row_id;
  assert.notEqual(aluRowId, steelRowId);
  report.ids.aluRowId = aluRowId;
  assert.ok(sEdited.occurrenceInspector['box-b'].includes('Occurrence mass 0.002700 kg'));
  const flatEditedRows = sEdited.visible.rows.map(r => r.join(' | '));
  assert.ok(flatEditedRows.some(r => r.includes('MAT-SS-17-4PH') && r.includes('0.0078')));
  assert.ok(flatEditedRows.some(r => r.includes('MAT-AL-6061-T6') && r.includes('0.0027')));

  const putR2 = page.waitForResponse(r => r.url().includes(`/api/cad/documents/${docId}`) && r.request().method() === 'PUT', { timeout: 120000 });
  await page.getByRole('button', { name: 'SAVE AS r2', exact: true }).click();
  const putR2Resp = await putR2;
  const savedR2 = await putR2Resp.json();
  assert.equal(putR2Resp.status(), 200);
  assert.equal(savedR2.revision, 2);
  await page.getByText(/^Saved .*revision 2/).waitFor({ state: 'visible', timeout: 30000 });
  report.steps.push({ label: 'S3_saved_r2_via_UI', httpMethod: 'PUT', requestBody: putR2Resp.request().postDataJSON(), httpStatus: putR2Resp.status(), response: savedR2 });

  await page.getByRole('button', { name: 'REOPEN + RECOMPUTE', exact: true }).click();
  await page.getByText(/^Reopened .*revision 2/).waitFor({ state: 'visible', timeout: 120000 });
  const sReopenR2 = await runBom(page, 'S4_reopened_r2_10.5g', 'bom-s4-reopen-r2-10.5g.png', ['box-a', 'box-b']);
  assert.equal(sReopenR2.requestBody.document_id, docId);
  assert.equal(sReopenR2.requestBody.expected_revision, 2);
  assert.equal(sReopenR2.response.revision, 2);
  assert.ok(sReopenR2.visible.header.includes('0.010500 kg'));
  assert.equal(findRowForIndex(sReopenR2.response, 0).row_id, steelRowId);
  assert.equal(findRowForIndex(sReopenR2.response, 1).row_id, aluRowId);
  approx(sReopenR2.response.total.mass_kg * 1000, 10.5, 1e-9);
  fs.writeFileSync(path.join(outDir, 'project/document-r2-edited-aluminum.json'), JSON.stringify((await httpJson(`${nodeBase}/api/cad/documents/${docId}`)).json, null, 2));
  await A.ctx.tracing.stop({ path: path.join(outDir, 'traces/main-page-r1-to-r2.zip') });
  await A.ctx.close();

  // Context B (fresh browser profile): open r2, recompute 10.5 g, negatives, Unknown density, save r3, reopen r3, permute items.
  const B = await makeWorkbenchContext('11.012-cadwb-r2-to-unknown-r3');
  const pageB = B.page;
  await pageB.locator('select[aria-label="Saved CAD documents"]').selectOption(docId);
  await pageB.getByText(/^Reopened .*revision 2/).waitFor({ state: 'visible', timeout: 120000 });
  const sFreshR2 = await runBom(pageB, 'S5_fresh_browser_profile_r2', 'bom-s5-fresh-profile-10.5g.png', ['box-a', 'box-b']);
  assert.ok(sFreshR2.visible.header.includes('0.010500 kg'));
  assert.equal(findRowForIndex(sFreshR2.response, 0).row_id, steelRowId);
  assert.equal(findRowForIndex(sFreshR2.response, 1).row_id, aluRowId);
  assert.equal(sFreshR2.response.items[0].occurrence_id, 'cube-a');
  assert.equal(sFreshR2.response.items[1].occurrence_id, 'cube-b');

  const shaDocBeforeNeg = sha256File(docFile(docId));
  const docBeforeNeg = (await httpJson(`${nodeBase}/api/cad/documents/${docId}`)).json;
  const xInputB = pageB.locator('input[aria-label="X (mm) for cube-b"]');
  assert.equal(await xInputB.inputValue(), '20');
  await xInputB.fill('');
  await xInputB.blur();
  await pageB.getByText('Enter a finite placement. Previous value retained.', { exact: true }).waitFor({ state: 'visible', timeout: 10000 });
  assert.equal(await xInputB.inputValue(), '20');
  const bomKeptAfterBadPlacement = (await bomCard(pageB).innerText()).includes('Bill of materials · 2 items · 0.010500 kg');
  assert.ok(bomKeptAfterBadPlacement);

  const invalidCases = [
    { name: 'request density_kg_m3 = 0', body: { document_id: docId, expected_revision: 2, density_kg_m3: 0 }, want: 422 },
    { name: 'request density_kg_m3 = -5', body: { document_id: docId, expected_revision: 2, density_kg_m3: -5 }, want: 422 },
    { name: 'request density_kg_m3 = 30000 (> 25000)', body: { document_id: docId, expected_revision: 2, density_kg_m3: 30000 }, want: 422 },
    { name: 'item_densities override density_kg_m3 = 0', body: { document_id: docId, expected_revision: 2, item_densities: [{ index: 1, density_kg_m3: 0 }] }, want: 422 },
    { name: 'item_densities override density_kg_m3 = -100', body: { document_id: docId, expected_revision: 2, item_densities: [{ index: 1, density_kg_m3: -100 }] }, want: 422 },
    { name: 'item_densities override density_kg_m3 = 25001 (> 25000)', body: { document_id: docId, expected_revision: 2, item_densities: [{ index: 1, density_kg_m3: 25001 }] }, want: 422 },
    { name: 'item spec density_kg_m3 = 0 on unsaved spec', body: { spec: { kind: 'assembly', items: [seedBody.spec.items[0], { ...seedBody.spec.items[1], density_kg_m3: 0 }] } }, want: 422 },
    { name: 'item spec density_kg_m3 = -1 on unsaved spec', body: { spec: { kind: 'assembly', items: [seedBody.spec.items[0], { ...seedBody.spec.items[1], density_kg_m3: -1 }] } }, want: 422 },
    { name: 'stale expected_revision = 1 when stored is 2', body: { document_id: docId, expected_revision: 1 }, want: 409 },
    { name: 'both spec and document_id supplied', body: { spec: seedBody.spec, document_id: docId, expected_revision: 2 }, want: 422 },
    { name: 'missing both spec and document_id', body: {}, want: 422 },
  ];
  const apiResults = [];
  for (const c of invalidCases) {
    const out = await pageB.evaluate(async (body) => {
      const r = await fetch('/api/cad/assembly-report', {
        method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
      });
      return { status: r.status, json: await r.json().catch(() => null) };
    }, c.body);
    apiResults.push({ name: c.name, expectedStatus: c.want, status: out.status, detail: out.json?.detail ?? null });
    assert.equal(out.status, c.want, `${c.name}: expected ${c.want}, got ${out.status}`);
  }
  const afterNegDoc = await httpJson(`${nodeBase}/api/cad/documents/${docId}`);
  assert.equal(afterNegDoc.json.revision, 2);
  assert.deepEqual(afterNegDoc.json.spec, docBeforeNeg.spec);
  const diskUnchangedAfterNeg = sha256File(docFile(docId)) === shaDocBeforeNeg;
  assert.ok(diskUnchangedAfterNeg);
  const bomAfterNeg = await readBomView(pageB);
  assert.ok(bomAfterNeg.header.includes('0.010500 kg'));
  report.steps.push({
    label: 'S6_negative_cases_on_r2', httpStatus: null, visible: bomAfterNeg,
    details: {
      uiInvalidPlacement: { entered: 'empty (non-finite)', errorVisible: 'Enter a finite placement. Previous value retained.', inputAfterBlur: '20', previousX: '20', lastGoodBomHeaderKept: true },
      apiResults,
      storedRevisionUnchanged: afterNegDoc.json.revision,
      specUnchanged: true,
      diskFileSha256Before: shaDocBeforeNeg,
      diskFileUnchanged: diskUnchangedAfterNeg,
    },
  });

  // Unknown density via UI 'Unknown density' option on box-b:
  const matBOnB = pageB.locator('select[aria-label="Material for box-b"]');
  await matBOnB.selectOption('unknown');
  assert.equal(await matBOnB.inputValue(), 'unknown');
  await pageB.getByText('Assembly changed · unsaved', { exact: true }).first().waitFor({ state: 'visible' });
  assert.equal(await pageB.getByText(/^Bill of materials ·/).count(), 0);

  const sUnknownUnsaved = await runBom(pageB, 'S7_unknown_density_unsaved', 'bom-s7-unknown-unsaved.png', ['box-a', 'box-b']);
  assert.equal(sUnknownUnsaved.httpStatus, 200);
  assert.equal(sUnknownUnsaved.response.total.mass_kg, null);
  assert.equal(sUnknownUnsaved.response.total.mass_complete, false);
  assert.deepEqual(sUnknownUnsaved.response.total.unknown_density_item_indices, [1]);
  approx(sUnknownUnsaved.response.total.known_mass_kg * 1000, 7.8, 1e-9);
  assert.equal(sUnknownUnsaved.response.items[1].mass_kg, null);
  assert.equal(sUnknownUnsaved.response.items[1].density_kg_m3, null);
  assert.equal(sUnknownUnsaved.response.items[1].density_status, 'unknown');
  assert.equal(sUnknownUnsaved.response.system.center_of_mass_mm, null);
  assert.equal(sUnknownUnsaved.visible.header, 'Bill of materials · 2 items · mass unavailable (unknown density)');
  assert.ok(sUnknownUnsaved.visible.unknownBanner.some(t => t.includes('Unknown density: item indices 1')));
  const s7Flat = sUnknownUnsaved.visible.rows.map(r => r.join(' | '));
  assert.ok(s7Flat.some(r => r.includes('unknown') && r.split('|').slice(-2).map(s => s.trim()).every(s => s === '—')));
  assert.ok(s7Flat.some(r => r.includes('MAT-SS-17-4PH') && r.includes('0.0078')));
  assert.ok(!sUnknownUnsaved.visible.text.includes('0.010500') && !sUnknownUnsaved.visible.text.includes('0.0027'));
  assert.ok(sUnknownUnsaved.occurrenceInspector['box-b'].includes('Occurrence mass —'), sUnknownUnsaved.occurrenceInspector['box-b']);

  const putR3 = pageB.waitForResponse(r => r.url().includes(`/api/cad/documents/${docId}`) && r.request().method() === 'PUT', { timeout: 120000 });
  await pageB.getByRole('button', { name: 'SAVE AS r3', exact: true }).click();
  const putR3Resp = await putR3;
  const savedR3 = await putR3Resp.json();
  assert.equal(putR3Resp.status(), 200);
  assert.equal(savedR3.revision, 3);
  await pageB.getByText(/^Saved .*revision 3/).waitFor({ state: 'visible', timeout: 30000 });
  fs.writeFileSync(path.join(outDir, 'project/document-r3-unknown-density.json'), JSON.stringify(savedR3, null, 2));

  await pageB.getByRole('button', { name: 'REOPEN + RECOMPUTE', exact: true }).click();
  await pageB.getByText(/^Reopened .*revision 3/).waitFor({ state: 'visible', timeout: 120000 });
  const sUnknownReopen = await runBom(pageB, 'S8_unknown_density_reopened_r3', 'bom-s8-reopened-r3-unknown.png', ['box-b']);
  assert.equal(sUnknownReopen.httpStatus, 200);
  assert.equal(sUnknownReopen.response.revision, 3);
  assert.equal(sUnknownReopen.response.total.mass_kg, null);
  assert.equal(sUnknownReopen.response.total.mass_complete, false);
  assert.deepEqual(sUnknownReopen.response.total.unknown_density_item_indices, [1]);
  assert.equal(sUnknownReopen.visible.header, 'Bill of materials · 2 items · mass unavailable (unknown density)');

  const permItems = [savedR3.spec.items[1], savedR3.spec.items[0]];
  const permUnknown = await pageB.evaluate(async ({ items }) => {
    const r = await fetch('/api/cad/assembly-report', {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ spec: { kind: 'assembly', items }, density_kg_m3: null }),
    });
    return { status: r.status, json: await r.json() };
  }, { items: permItems });
  assert.equal(permUnknown.status, 200);
  assert.equal(permUnknown.json.total.mass_kg, null);
  assert.equal(permUnknown.json.total.mass_complete, false);
  assert.deepEqual(permUnknown.json.total.unknown_density_item_indices, [0]);
  approx(permUnknown.json.total.known_mass_kg * 1000, 7.8, 1e-9);
  report.steps.push({ label: 'S9_reordered_occurrences_unknown_still_incomplete', requestBody: { itemOrder: permItems.map(i => i.label) }, httpStatus: permUnknown.status, response: permUnknown.json, visible: null });
  await B.ctx.tracing.stop({ path: path.join(outDir, 'traces/fresh-r2-to-unknown-r3.zip') });
  await B.ctx.close();

  // Context C (another fresh browser profile): reopen stored r3 unknown-density document from disk.
  const C = await makeWorkbenchContext('11.012-cadwb-fresh-r3');
  await C.page.locator('select[aria-label="Saved CAD documents"]').selectOption(docId);
  await C.page.getByText(/^Reopened .*revision 3/).waitFor({ state: 'visible', timeout: 120000 });
  const sFreshR3 = await runBom(C.page, 'S10_fresh_context_reopened_r3_unknown', 'bom-s10-fresh-r3-unknown.png', []);
  assert.equal(sFreshR3.response.total.mass_kg, null);
  assert.equal(sFreshR3.response.total.mass_complete, false);
  assert.equal(sFreshR3.visible.header, 'Bill of materials · 2 items · mass unavailable (unknown density)');
  await C.ctx.tracing.stop({ path: path.join(outDir, 'traces/fresh-r3-unknown.zip') });
  await C.ctx.close();

  report.pageErrors = pageErrors;
  report.summary = {
    initialTotalKg: sInitial.response.total.mass_kg,
    initialTotalG: sInitial.response.total.mass_kg * 1000,
    editedTotalKg: sEdited.response.total.mass_kg,
    editedTotalG: sEdited.response.total.mass_kg * 1000,
    editedRowsVisibleCells: sEdited.visible.rows,
    reopenedR2TotalKg: sReopenR2.response.total.mass_kg,
    freshR2TotalKg: sFreshR2.response.total.mass_kg,
    steelRowId: steelRowId,
    steelRowIdUnchangedEverywhere: [sEdited, sReopenR2, sFreshR2].every(s => findRowForIndex(s.response, 0).row_id === steelRowId) &&
      findRowForIndex(sUnknownUnsaved.response, 0).row_id === steelRowId,
    aluRowId,
    documentRevisionsSaved: [1, 2, 3],
    unknownUnsaved: { header: sUnknownUnsaved.visible.header, rows: sUnknownUnsaved.visible.rows, mass_kg: sUnknownUnsaved.response.total.mass_kg, mass_complete: sUnknownUnsaved.response.total.mass_complete, known_mass_kg: sUnknownUnsaved.response.total.known_mass_kg, boxBInspector: sUnknownUnsaved.occurrenceInspector['box-b'] },
    unknownReopened: { header: sUnknownReopen.visible.header, rows: sUnknownReopen.visible.rows, mass_kg: sUnknownReopen.response.total.mass_kg, mass_complete: sUnknownReopen.response.total.mass_complete },
    unknownFreshContext: { header: sFreshR3.visible.header, mass_kg: sFreshR3.response.total.mass_kg, mass_complete: sFreshR3.response.total.mass_complete },
    negativeSummary: {
      uiInvalidPlacement: report.steps.find(s => s.label === 'S6_negative_cases_on_r2').details.uiInvalidPlacement,
      apiStatusCodes: apiResults.map(r => ({ name: r.name, status: r.status, expected: r.expectedStatus })),
      storedRevisionUnchangedAfterNegatives: 2,
      specUnchangedAfterNegatives: true,
      diskFileUnchangedAfterNegatives: diskUnchangedAfterNeg,
    },
    pageErrorCount: pageErrors.length,
  };
  fs.writeFileSync(path.join(outDir, 'cadwb-replay.json'), JSON.stringify(report, null, 2) + '\n');
  console.log('CADWB_REPLAY_COMPLETE', JSON.stringify(report.summary, null, 2));
} catch (err) {
  fs.writeFileSync(path.join(outDir, 'cadwb-replay-failed.json'), JSON.stringify({ error: String(err && err.stack || err), partial: report }, null, 2));
  console.error('CADWB_REPLAY_FAILED', err);
  process.exitCode = 1;
} finally {
  for (const ctx of openContexts) await ctx.close().catch(() => {});
  await browser.close().catch(() => {});
}
