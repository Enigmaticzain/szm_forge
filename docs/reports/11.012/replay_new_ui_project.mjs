// 11.012 report-only replay driver on `new ui` (desktop source app).
// Creates two 10 mm boxes via UI clicks, assigns materials via UI dropdowns, saves real
// .szm-project.json files via "Save project file", reopens them in fresh browser contexts,
// edits one material, removes material density, reorders occurrences, and checks BOM mass
// against the real CAD sidecar (POST /cad/assembly-report) and visible Part evidence.
//
// Does not edit any product file. Uses unmodified new ui helper assemblyAccounting.ts.
//
// Required services (started by the reviewer on the product checkout):
//   - `new ui` Vite dev server (default http://127.0.0.1:3000), /api/cad proxied to sidecar.
//   - CAD sidecar (cad_service.main) with exact OpenCascade kernel (default http://127.0.0.1:8010).
// Environment overrides:
//   SZM_REPO_ROOT     checkout root (default: derived from this file's location)
//   SZM_NEW_UI_URL    `new ui` origin (default http://127.0.0.1:3000)
//   SZM_CAD_BASE_URL  CAD sidecar origin (default http://127.0.0.1:8010)
//   OUT_DIR           output directory (default: fresh os.tmpdir() folder)
//   SZM_CHROMIUM      optional path to a Chromium/Chrome binary (default: Playwright's browser)
//   SZM_SWIFTSHADER   set to '1' to use software WebGL2 (ANGLE SwiftShader) in headless runs

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = process.env.SZM_REPO_ROOT || path.resolve(scriptDir, '..', '..', '..');
const baseURL = process.env.SZM_NEW_UI_URL || 'http://127.0.0.1:3000';
const cadBase = (process.env.SZM_CAD_BASE_URL || 'http://127.0.0.1:8010').replace(/\/+$/, '');
process.env.SZM_CAD_BASE_URL = cadBase;
const outDir = process.env.OUT_DIR || fs.mkdtempSync(path.join(os.tmpdir(), 'szm-11.012-newui-'));
fs.mkdirSync(path.join(outDir, 'project'), { recursive: true });
fs.mkdirSync(path.join(outDir, 'screens'), { recursive: true });
fs.mkdirSync(path.join(outDir, 'traces'), { recursive: true });

const issuedProductSha = '6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd';
const checkoutHead = execFileSync('git', ['-C', repoRoot, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
// Product files must be identical to issued 6515c4fb (only docs/reports/11.012 may differ on PR branch).
execFileSync('git', ['-C', repoRoot, 'diff', '--quiet', issuedProductSha, 'HEAD', '--', '.', ':!docs/reports/11.012'], { stdio: 'inherit' });

const requireNewUi = createRequire(path.join(repoRoot, 'new ui', 'package.json'));
const { chromium, request: pwRequest } = requireNewUi('@playwright/test');
const H = await import(pathToFileURL(path.join(repoRoot, 'new ui', 'tests/e2e/support/assemblyAccounting.ts')).href);

const STEEL = H.REPLAY_MATERIALS.steel.id;   // MAT-SS-17-4PH -> 7800 kg/m3
const ALU = H.REPLAY_MATERIALS.aluminum.id;  // MAT-AL-6061-T6 -> 2700 kg/m3
assert.equal(STEEL, 'MAT-SS-17-4PH');
assert.equal(ALU, 'MAT-AL-6061-T6');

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
const contexts = [];
const record = {
  task: '11.012',
  surface: 'new ui (desktop source) Geometry / Part evidence DOM + saved .szm-project.json + cad_service POST /cad/assembly-report',
  issuedProductSha,
  checkoutHead,
  productFilesMatchIssuedShaOutsideReportFolder: true,
  baseURL,
  cadBase,
  observations: [],
};

function log(step, detail) {
  record.observations.push({ step, ...detail });
  console.log(`[new-ui] ${step}: ${JSON.stringify(detail).slice(0, 300)}`);
}

async function selectPart(page, name) {
  await page.getByRole('button', { name, exact: true }).first().click();
}

async function readPartEvidenceReady(page, name) {
  await selectPart(page, name);
  const region = page.getByRole('region', { name: 'Part evidence' });
  await region.waitFor({ state: 'visible', timeout: 20000 });
  await region.locator('[role="status"]').getByText('Measured solid properties.', { exact: true }).waitFor({ timeout: 45000 });
  const text = (await region.innerText()).replace(/\s+/g, ' ').trim();
  const statusText = (await region.locator('[role="status"]').innerText()).replace(/\s+/g, ' ').trim();
  const massG = Number((statusText.match(/([0-9.]+) g/) || [])[1]);
  const dm = text.match(/Density:\s*([0-9.]+)\s*kg\/m³/);
  const sel = region.locator('select[aria-label="Material"]');
  return { materialSelect: await sel.inputValue(), massG, density: dm ? Number(dm[1]) : null, text, statusText };
}

async function openInFreshContext(fileName, bytes) {
  const ctx = await browser.newContext({ baseURL, viewport: { width: 1440, height: 900 } });
  contexts.push(ctx);
  const page = await ctx.newPage();
  page.on('pageerror', e => pageErrors.push(String(e)));
  await H.enterGeometry(page);
  await H.openProjectFile(page, fileName, bytes);
  await page.getByRole('button', { name: 'Box 1', exact: true }).waitFor({ state: 'visible', timeout: 20000 });
  await page.getByRole('button', { name: 'Box 2', exact: true }).waitFor({ state: 'visible', timeout: 20000 });
  return { ctx, page };
}

const request = await pwRequest.newContext({ baseURL: cadBase, timeout: 120000 });

try {
  // Profile A: author Box 1 & Box 2 (10x10x10 mm) in MAT-SS-17-4PH steel (7800 kg/m3) through real UI.
  const ctxA = await browser.newContext({ baseURL, viewport: { width: 1440, height: 900 } });
  contexts.push(ctxA);
  const pageA = await ctxA.newPage();
  pageA.on('pageerror', e => pageErrors.push(String(e)));
  await pageA.context().tracing.start({ screenshots: true, snapshots: true, sources: false, name: '11.012-new-ui-author' });
  await H.enterGeometry(pageA);
  await H.createTenMmBox(pageA, 'Box 1');
  await H.selectPartMaterial(pageA, 'Box 1', STEEL);
  await H.createTenMmBox(pageA, 'Box 2');
  await H.selectPartMaterial(pageA, 'Box 2', STEEL);
  await H.setPartPositionX(pageA, 'Box 2', 20);

  const beforeBytes = await H.saveProjectFile(pageA);
  fs.writeFileSync(path.join(outDir, 'project/bom-11.012-before.szm-project.json'), beforeBytes);
  const beforeProj = H.parseProjectFile(beforeBytes);
  const p1Id = beforeProj.bodyParts[0].id;
  const p2Id = beforeProj.bodyParts[1].id;
  const aEv1 = await readPartEvidenceReady(pageA, 'Box 1');
  const aEv2 = await readPartEvidenceReady(pageA, 'Box 2');
  assert.equal(aEv1.massG, 7.8);
  assert.equal(aEv2.massG, 7.8);
  await pageA.getByRole('region', { name: 'Part evidence' }).screenshot({ path: path.join(outDir, 'screens/newui-box1-steel-7.8g.png') });
  await ctxA.tracing.stop({ path: path.join(outDir, 'traces/author.zip') });
  log('authored_2_steel_boxes_ui', { partIds: [p1Id, p2Id], domMassGrams: [aEv1.massG, aEv2.massG], domSumGrams: aEv1.massG + aEv2.massG, status: aEv1.statusText });

  // Profile B: open saved project in fresh context, baseline report, edit Box 2 to aluminum, save.
  const B = await openInFreshContext('bom-11.012-before.szm-project.json', beforeBytes);
  const pageB = B.page;
  const baselineBytes = await H.saveProjectFile(pageB);
  const baselineProject = H.parseProjectFile(baselineBytes);
  const bEv1 = await readPartEvidenceReady(pageB, 'Box 1');
  const bEv2 = await readPartEvidenceReady(pageB, 'Box 2');
  const beforeReport = await H.assemblyReportForProject(request, baselineProject);
  assert.ok(Math.abs(beforeReport.total.mass_kg * 1000 - 15.6) < 1e-9);
  assert.equal(beforeReport.total.mass_complete, true);
  fs.writeFileSync(path.join(outDir, 'evidence-baseline-report.json'), JSON.stringify(beforeReport, null, 2));
  log('baseline_bom', { domMassGrams: [bEv1.massG, bEv2.massG], bomTotalKg: beforeReport.total.mass_kg, bomRowIds: beforeReport.bom.map(r => r.row_id) });

  await H.selectPartMaterial(pageB, 'Box 2', ALU);
  const afterBytes = await H.saveProjectFile(pageB);
  fs.writeFileSync(path.join(outDir, 'project/bom-11.012-edited.szm-project.json'), afterBytes);
  const afterProject = H.parseProjectFile(afterBytes);
  const aAfterEv1 = await readPartEvidenceReady(pageB, 'Box 1');
  const aAfterEv2 = await readPartEvidenceReady(pageB, 'Box 2');
  await pageB.getByRole('region', { name: 'Part evidence' }).screenshot({ path: path.join(outDir, 'screens/newui-box2-alu-2.7g.png') });
  const afterReport = await H.assemblyReportForProject(request, afterProject);
  fs.writeFileSync(path.join(outDir, 'evidence-after-report.json'), JSON.stringify(afterReport, null, 2));
  assert.ok(Math.abs(afterReport.total.mass_kg * 1000 - 10.5) < 1e-9);
  assert.equal(afterReport.total.mass_complete, true);
  const editedRow1 = H.rowForOccurrence(afterProject, afterReport, p1Id).row;
  const editedRow2 = H.rowForOccurrence(afterProject, afterReport, p2Id).row;
  log('edited_box2_to_aluminum_ui', { domMassGrams: [aAfterEv1.massG, aAfterEv2.massG], domSumGrams: aAfterEv1.massG + aAfterEv2.massG, bomTotalKg: afterReport.total.mass_kg });

  // Profile C: fresh browser context opens edited saved project; verify IDs, material revs, unknown density, reorder.
  const C = await openInFreshContext('bom-11.012-edited.szm-project.json', afterBytes);
  const pageC = C.page;
  const reopenedBytes = await H.saveProjectFile(pageC);
  fs.writeFileSync(path.join(outDir, 'project/bom-11.012-reopened.szm-project.json'), reopenedBytes);
  const reopenedProject = H.parseProjectFile(reopenedBytes);
  const rEv1 = await readPartEvidenceReady(pageC, 'Box 1');
  const rEv2 = await readPartEvidenceReady(pageC, 'Box 2');
  const reopenedReport = await H.assemblyReportForProject(request, reopenedProject);
  const reopenedRow1 = H.rowForOccurrence(reopenedProject, reopenedReport, p1Id).row;
  const reopenedRow2 = H.rowForOccurrence(reopenedProject, reopenedReport, p2Id).row;

  // Missing density via product's helper (omits item density_kg_m3 for item index 1 on /assembly-report).
  const missingReport = await H.assemblyReportForProject(request, reopenedProject, [p2Id]);
  fs.writeFileSync(path.join(outDir, 'evidence-missing-density-report.json'), JSON.stringify(missingReport, null, 2));
  assert.equal(missingReport.total.mass_kg, null);
  assert.equal(missingReport.total.mass_complete, false);
  assert.deepEqual(missingReport.total.unknown_density_item_indices, [1]);
  assert.ok(Math.abs(missingReport.total.known_mass_kg * 1000 - 7.8) < 1e-9);
  assert.equal(missingReport.items[1].mass_kg, null);

  // Visible per-part Material cleared ('Select material') in new ui Part evidence panel:
  await selectPart(pageC, 'Box 2');
  await pageC.locator('section[aria-label="Part evidence"]').locator('select[aria-label="Material"]').selectOption('');
  await pageC.locator('section[aria-label="Part evidence"] [role="status"]').getByText('No material selected; select a material to calculate mass.', { exact: true }).waitFor({ timeout: 20000 });
  const missingMaterialStatus = (await pageC.locator('section[aria-label="Part evidence"] [role="status"]').innerText()).replace(/\s+/g, ' ').trim();
  await pageC.getByRole('region', { name: 'Part evidence' }).screenshot({ path: path.join(outDir, 'screens/newui-box2-no-material-mass-unavailable.png') });
  assert.ok(missingMaterialStatus.includes('Mass —') && missingMaterialStatus.includes('Density: Unavailable'), missingMaterialStatus);

  // Reorder occurrence list in assembly report (swap items order, preserve each label=partId):
  const permPayload = H.assemblyReportPayload(reopenedProject, []);
  permPayload.spec.items = [{ ...permPayload.spec.items[1], label: p2Id }, { ...permPayload.spec.items[0], label: p1Id }];
  const permResp = await request.post(`${cadBase}/cad/assembly-report`, { data: permPayload });
  assert.ok(permResp.ok());
  const permReport = await permResp.json();
  assert.ok(Math.abs(permReport.total.mass_kg * 1000 - 10.5) < 1e-9);

  // Reorder saved bodyParts array and reopen it in a fresh context (reorder + reopen occurrences):
  const swappedBytes = Buffer.from(JSON.stringify({ ...reopenedProject, bodyParts: [reopenedProject.bodyParts[1], reopenedProject.bodyParts[0]] }, null, 2), 'utf8');
  const D = await openInFreshContext('bom-11.012-reordered.szm-project.json', swappedBytes);
  const swappedSaved = H.parseProjectFile(await H.saveProjectFile(D.page));
  assert.deepEqual(swappedSaved.bodyParts.map(p => p.id), [p2Id, p1Id]);
  const swappedReopenedReport = await H.assemblyReportForProject(request, swappedSaved);
  assert.ok(Math.abs(swappedReopenedReport.total.mass_kg * 1000 - 10.5) < 1e-9);

  fs.writeFileSync(path.join(outDir, 'new-ui-replay.json'), JSON.stringify({
    ...record,
    summary: {
      partIds: [p1Id, p2Id],
      occurrenceInstanceIdsBaseline: baselineProject.partContract?.occurrences?.map(o => o.instanceId),
      occurrenceInstanceIdsEdited: afterProject.partContract?.occurrences?.map(o => o.instanceId),
      occurrenceInstanceIdsReopened: reopenedProject.partContract?.occurrences?.map(o => o.instanceId),
      domGramsBox1Box2Baseline: [bEv1.massG, bEv2.massG],
      domGramsBox1Box2Edited: [aAfterEv1.massG, aAfterEv2.massG],
      domGramsBox1Box2Reopened: [rEv1.massG, rEv2.massG],
      domStatusBaseline: [bEv1.statusText, bEv2.statusText],
      domStatusReopened: [rEv1.statusText, rEv2.statusText],
      serviceBomBaselineKg: beforeReport.total.mass_kg,
      serviceBomEditedKg: afterReport.total.mass_kg,
      serviceBomReopenedKg: reopenedReport.total.mass_kg,
      bomRowsEdited: afterReport.bom.map(r => ({ item_labels: r.item_labels, row_id: r.row_id, quantity: r.quantity, density_kg_m3: r.density_kg_m3, material_id: r.material_id, unit_mass_kg: r.unit_mass_kg, total_mass_kg: r.total_mass_kg })),
      rowIdsEdited: [editedRow1.row_id, editedRow2.row_id],
      rowIdsReopened: [reopenedRow1.row_id, reopenedRow2.row_id],
      steelRowIdStableAcrossBaselineEditReopen: beforeReport.bom[0].row_id === editedRow1.row_id && reopenedRow1.row_id === editedRow1.row_id,
      aluminumRowIdStableAcrossSaveReopen: editedRow2.row_id === reopenedRow2.row_id,
      materialRevisionsEdited: [H.materialRevision(afterProject, p1Id), H.materialRevision(afterProject, p2Id)],
      materialRevisionsReopened: [H.materialRevision(reopenedProject, p1Id), H.materialRevision(reopenedProject, p2Id)],
      materialIdsInDomReopened: [rEv1.materialSelect, rEv2.materialSelect],
      missingDensityService: {
        mass_kg: missingReport.total.mass_kg, mass_complete: missingReport.total.mass_complete, known_mass_kg: missingReport.total.known_mass_kg,
        unknown_density_item_indices: missingReport.total.unknown_density_item_indices, itemsMassKg: missingReport.items.map(i => i.mass_kg),
        bomRows: missingReport.bom.map(r => ({ item_labels: r.item_labels, row_id: r.row_id, quantity: r.quantity, unit_mass_kg: r.unit_mass_kg, total_mass_kg: r.total_mass_kg, density_kg_m3: r.density_kg_m3 })),
        centerOfMass: missingReport.system?.center_of_mass_mm ?? null,
      },
      missingMaterialVisiblePartEvidenceStatus: missingMaterialStatus,
      reorderPermutedServiceTotalKg: permReport.total.mass_kg,
      reorderedSavedBodyPartsIds: swappedSaved.bodyParts.map(p => p.id),
      reorderedAndReopenedServiceTotalKg: swappedReopenedReport.total.mass_kg,
      pageErrors,
    },
  }, null, 2) + '\n');

  console.log('NEW_UI_REPLAY_COMPLETE');
} finally {
  await request.dispose().catch(() => {});
  await browser.close().catch(() => {});
}
