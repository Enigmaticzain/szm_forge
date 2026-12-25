/**
 * 11.008 · live CAD inspector replay (report-only; scratch copy of the spec
 * committed under docs/reports/11.008/replay/). Uses the real Vite app, the real
 * node proxy route (/api/cad/* -> 127.0.0.1:8010) and the real CAD service.
 */
import { expect, test, type Page, type Route } from '@playwright/test';
import { execSync, spawn } from 'node:child_process';
import { copyFileSync, mkdirSync, readFileSync, writeFileSync, openSync, rmSync, cpSync, existsSync } from 'node:fs';
import path from 'node:path';
import { chooseWorkspace, openProjectFile, saveProjectFile, parseProjectFile } from '../e2e/support/assemblyAccounting';

const WT = path.resolve(process.cwd(), '..');
const REPORT = path.join(WT, 'docs/reports/11.008');
const STATE = path.join(REPORT, 'state');
const TRACES = path.join(REPORT, 'traces');
const FIXTURE = path.join(REPORT, 'fixtures/rotated-members.szm-project.json');
const CAD_PORT = 8010;
const CAD_URL = `http://127.0.0.1:${CAD_PORT}`;
const RUN_DIR = WT;                 // original service location
const MOVED_DIR = '/tmp/cad-moved'; // relocated service location
const SERVICE_PATTERN = `uvicorn cad_service.main:app --host 0.0.0.0 --port ${CAD_PORT}`;
const REFRESH_TITLE = 'Request live assembly values from the CAD service (POST /cad/assembly-report)';
const DISCONNECT_TITLE = 'Kill the CAD service: pending and live values are discarded; estimates remain';

const log = (name: string, value: unknown) => {
  mkdirSync(STATE, { recursive: true });
  writeFileSync(path.join(STATE, `${name}.json`), JSON.stringify(value, null, 2));
};

function killService(): void {
  // Bracket trick keeps pkill from matching its own shell command line.
  execSync(`pkill -f "uvicorn cad_service.main:app --host 0.0.0.0 --port 80[1]0" || true`);
}

async function health(): Promise<any | null> {
  try {
    const r = await fetch(`${CAD_URL}/cad/health`, { signal: AbortSignal.timeout(2000) });
    return r.ok ? r.json() : null;
  } catch {
    return null;
  }
}

async function waitFor(cond: () => Promise<boolean>, ms = 20000): Promise<void> {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    if (await cond()) return;
    await new Promise(r => setTimeout(r, 250));
  }
  throw new Error('timed out waiting for condition');
}

function startService(dir: string, logName: string): void {
  const out = openSync(path.join(STATE, logName), 'a');
  const child = spawn('/tmp/venv/cad/bin/uvicorn', ['cad_service.main:app', '--host', '0.0.0.0', '--port', String(CAD_PORT)], {
    cwd: dir, detached: true, stdio: ['ignore', out, out],
  });
  child.unref();
}

async function chooseExecution(page: Page, label: string): Promise<void> {
  await page.getByRole('button', { name: 'EXECUTION', exact: true }).click();
  await page.getByRole('button', { name: label, exact: true }).click();
}

function treeNode(page: Page, label: string) {
  return page.getByRole('button', { name: label, exact: true });
}

function refreshButton(page: Page) {
  return page.getByTitle(REFRESH_TITLE, { exact: true });
}

function chip(page: Page) {
  return page.getByTestId('assembly-service-chip');
}

async function refreshAndCapture(page: Page) {
  const responsePromise = page.waitForResponse(r => r.url().includes('/api/cad/assembly-report'));
  await refreshButton(page).click();
  const response = await responsePromise;
  return {
    status: response.status(),
    request: response.request().postDataJSON(),
    body: await response.json().catch(() => null),
  };
}

test.describe.serial('11.008 live CAD inspector replay', () => {
  const findings: Record<string, unknown> = {};

  test.beforeAll(() => {
    rmSync(path.join(STATE, 'cad-service-stdout.log'), { force: true });
    mkdirSync(TRACES, { recursive: true });
    if (!existsSync(MOVED_DIR)) {
      mkdirSync(MOVED_DIR, { recursive: true });
    }
  });

  test.afterAll(() => {
    log('findings', findings);
  });

  test('C0 identity: service and UI start from the issued source', async () => {
    const h = await health();
    expect(h).not.toBeNull();
    findings.serviceHealthBeforeMove = h;
    log('service-health-before-move', h);
  });

  test('C1 selection, live identity, material, mass and world extents, then service-off and recovery', async ({ page, context }) => {
    test.setTimeout(240_000);
    const bytes = readFileSync(FIXTURE);

    console.log('STEP load-start');
    await page.goto('/');
    await chooseWorkspace(page, 'GEOMETRY');
    await openProjectFile(page, 'rotated-members.szm-project.json', bytes);
    await chooseExecution(page, 'SIMULATION'); // only SIMULATION renders the project tree + ASSEMBLY INSPECTOR
    await expect(treeNode(page, 'beam-2 · 2/2')).toBeVisible();
    await page.screenshot({ path: path.join(STATE, '01-loaded.png') });

    // Choose ONLY the second, rotated occurrence through the project tree.
    await treeNode(page, 'beam-2 · 2/2').click();

    const live1 = await refreshAndCapture(page);
    log('live-response-1', live1);
    expect(live1.status).toBe(200);
    await expect(chip(page)).toContainText('CAD LIVE · REV');
    await page.screenshot({ path: path.join(STATE, '02-live-current.png') });
    const inspector1 = await page.locator('body').innerText();
    log('inspector-text-live', { hasOccurrenceId: inspector1.includes('member:m-beam-2') });

    // ---- Identity / material / mass / world extents vs the real response ----
    console.log('STEP 1 ---- Identity / material / mass / world extents vs');
    const req = live1.request;
    const item = live1.body.items.find((i: any) => i.occurrence_id === 'member:m-beam-2');
    expect(item, 'response row for the selected occurrence').toBeDefined();
    expect(req.spec.items[1].rx).toBe(0);
    expect(req.spec.items[1].ry).toBe(60); // second occurrence is the rotated one
    expect(item.index).toBe(1);
    expect(item.label).toBe('beam-2');
    expect(item.material_id).toBe('MAT-STEEL-STRUCT');
    expect(item.volume_mm3).toBeCloseTo(300 * 20 * 50, 3);
    const density = item.density_kg_m3;
    expect(density).toBeGreaterThan(0);
    expect(item.mass_kg).toBeCloseTo(3e-4 * density, 9); // independent: 0.3*0.02*0.05 m^3 x density
    // COM at the authored centre cx=0.35 m (rotation about the centre keeps it).
    expect(item.center_of_mass_mm[0]).toBeCloseTo(350, 3);
    expect(item.center_of_mass_mm[1]).toBeCloseTo(0, 3);
    expect(item.center_of_mass_mm[2]).toBeCloseTo(0, 3);
    // Independent world AABB for a 300x20x50 mm box rotated 60 deg about Y.
    const c = Math.cos(Math.PI / 3), s = Math.sin(Math.PI / 3);
    const wx = (0.3 * c + 0.05 * s);   // full world X extent (m)
    const wz = (0.3 * s + 0.05 * c);   // full world Z extent (m)
    expect(item.bbox_size_mm[0]).toBeCloseTo(wx * 1000, 2);
    expect(item.bbox_size_mm[1]).toBeCloseTo(20, 3);
    expect(item.bbox_size_mm[2]).toBeCloseTo(wz * 1000, 2);
    const bomRow = live1.body.bom.find((r: any) => r.row_id === item.bom_row_id);
    expect(bomRow?.quantity).toBe(1);
    expect(live1.body.document_id ?? null).toBeNull(); // inline spec path: no document identity echoed
    expect(live1.body.revision ?? null).toBeNull();      // inline spec path: no server-side revision (null)

    const observed = {
      occurrenceId: item.occurrence_id, label: item.label, materialId: item.material_id,
      densityKgM3: density, massKg: item.mass_kg, volumeMm3: item.volume_mm3,
      comMm: item.center_of_mass_mm, bboxSizeMm: item.bbox_size_mm,
      expected: { massKg: 3e-4 * density, bboxSizeMm: [wx * 1000, 20, wz * 1000], comMm: [350, 0, 0] },
      bomRow: { row_id: bomRow.row_id, quantity: bomRow.quantity, total_mass_kg: bomRow.total_mass_kg },
      document_id: live1.body.document_id ?? null,
      responseKeys: Object.keys(live1.body).sort(),
    };
    findings.c1Identity = observed;
    log('c1-identity-vs-live', observed);

    // Independent second fetch straight to the service (no UI, no proxy).
    const direct = await fetch(`${CAD_URL}/cad/assembly-report`, {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(req),
    });
    const directJson = await direct.json();
    const directItem = directJson.items.find((i: any) => i.occurrence_id === 'member:m-beam-2');
    expect(directItem.mass_kg).toBeCloseTo(item.mass_kg, 12);
    expect(directItem.center_of_mass_mm).toEqual(item.center_of_mass_mm);
    log('independent-direct-response', { status: direct.status, item: directItem, system: directJson.system });

    // ---- Service-off (1): kill WITHOUT telling the UI ----
    console.log('STEP 2 ---- Service-off (1): kill WITHOUT telling the UI');
    killService();
    await waitFor(async () => (await health()) === null);
    const chipAfterKillNoRequest = await chip(page).innerText();
    const liveAfterKillNoRequest = await page.getByText('LIVE (SERVICE) · REVISION-MATCHED').locator('..').innerText();
    findings.serviceOffNoRequest = { chip: chipAfterKillNoRequest, liveSection: liveAfterKillNoRequest.slice(0, 400) };
    log('service-off-no-request', findings.serviceOffNoRequest);
    await page.screenshot({ path: path.join(STATE, '03-killed-no-request.png') });

    // ---- Service-off (2): request while down must not show values as current ----
    console.log('STEP 3 ---- Service-off (2): request while down must not');
    await refreshButton(page).click();
    const downResponse = await Promise.race([
      page.waitForResponse(r => r.url().includes('/api/cad/assembly-report')).then(r => ({ status: r.status() })),
      new Promise<{ status: string }>(r => setTimeout(() => r({ status: 'timeout' }), 20000)),
    ]);
    await page.waitForTimeout(500);
    const chipDown = await chip(page).innerText();
    const liveDownText = await page.getByText('LIVE (SERVICE) · REVISION-MATCHED').locator('..').innerText();
    const alertDown = await page.getByRole('alert').allInnerTexts();
    findings.serviceDown = { refreshResponse: downResponse, chip: chipDown, alerts: alertDown, liveSection: liveDownText.slice(0, 400), };
    log('service-down-refresh', findings.serviceDown);
    await page.screenshot({ path: path.join(STATE, '04-down-refresh.png') });
    expect(liveDownText).not.toContain(`${item.mass_kg.toFixed(0)}`);
    expect(chipDown).not.toContain('CAD LIVE · REV');

    // ---- Move the service and restart it from the new location ----
    console.log('STEP 4 ---- Move the service and restart it from the new');
    rmSync(path.join(MOVED_DIR, 'cad_service'), { recursive: true, force: true });
    cpSync(path.join(RUN_DIR, 'cad_service'), path.join(MOVED_DIR, 'cad_service'), { recursive: true });
    startService(MOVED_DIR, 'cad-service-moved.log');
    await waitFor(async () => (await health()) !== null, 60000);
    const hAfter = await health();
    findings.serviceHealthAfterMove = hAfter;
    log('service-health-after-move', hAfter);

    // ---- Recovery: only a recomputed request makes values current again ----
    console.log('STEP 5 ---- Recovery: only a recomputed request makes val');
    const live2 = await refreshAndCapture(page);
    log('live-response-2-after-restart', live2);
    await expect(chip(page)).toContainText('CAD LIVE · REV');
    const item2 = live2.body.items.find((i: any) => i.occurrence_id === 'member:m-beam-2');
    expect(item2.mass_kg).toBeCloseTo(item.mass_kg, 12);
    expect(item2.center_of_mass_mm).toEqual(item.center_of_mass_mm);
    await page.screenshot({ path: path.join(STATE, '05-restarted-live.png') });

    // ---- Held stale response: a pre-disconnect response arrives late ----
    console.log('STEP 6 ---- Held stale response: a pre-disconnect respons');
    let heldRoute: Route | null = null;
    await page.route('**/api/cad/assembly-report', async route => {
      if (!heldRoute) { heldRoute = route; return; }   // hold the first request
      await route.continue();
    });
    await refreshButton(page).click();
    await waitFor(async () => heldRoute !== null, 10000);
    await page.getByTitle(DISCONNECT_TITLE, { exact: true }).click();
    await expect(chip(page)).toContainText('CAD OFFLINE');
    // Let the held request reach the (now-healthy) service and deliver late.
    await (heldRoute as unknown as Route).continue();
    await page.waitForTimeout(1500);
    await page.unroute('**/api/cad/assembly-report');
    const chipLate = await chip(page).innerText();
    const liveLate = await page.getByText('LIVE (SERVICE) · REVISION-MATCHED').locator('..').innerText();
    findings.lateStaleAfterDisconnect = { chip: chipLate, liveSection: liveLate.slice(0, 400) };
    log('late-stale-after-disconnect', findings.lateStaleAfterDisconnect);
    expect(chipLate).toContain('CAD OFFLINE');
    expect(liveLate).not.toContain('Bounds (svc)');
    await page.screenshot({ path: path.join(STATE, '06-late-stale-discarded.png') });

    // ---- Navigation survives; recomputed values become current again ----
    console.log('STEP 7 ---- Navigation survives; recomputed values become');
    await treeNode(page, 'beam-2 · 2/2').click();
    await chooseWorkspace(page, 'MECHANICAL');
    await chooseExecution(page, 'SIMULATION');
    const live3 = await refreshAndCapture(page);
    await expect(chip(page)).toContainText('CAD LIVE · REV');
    expect(live3.body.items.find((i: any) => i.occurrence_id === 'member:m-beam-2').mass_kg).toBeCloseTo(item.mass_kg, 12);
    await page.screenshot({ path: path.join(STATE, '07-navigated-live.png') });

    // ---- Save, then reopen in a fresh browser profile ----
    console.log('STEP 8 ---- Save, then reopen in a fresh browser profile');
    const savedBytes = await saveProjectFile(page);
    writeFileSync(path.join(STATE, 'saved-project.szm-project.json'), savedBytes);
    const saved = parseProjectFile(savedBytes);
    findings.savedProject = { members: saved.bodyParts.length, rawKeys: Object.keys(JSON.parse(savedBytes.toString('utf8'))) };
    log('saved-project-summary', findings.savedProject);

    const fresh = await context.browser()!.newContext({ baseURL: 'http://localhost:3000', viewport: { width: 1440, height: 900 } });
    const p2 = await fresh.newPage();
    await p2.goto('/');
    await chooseWorkspace(p2, 'GEOMETRY');
    await openProjectFile(p2, 'saved.szm-project.json', savedBytes);
    await chooseExecution(p2, 'SIMULATION');
    await treeNode(p2, 'beam-2 · 2/2').click();
    await p2.waitForTimeout(1500); // let any selection-triggered request settle; record, do not assume
    const reopenedLive = await p2.getByText('LIVE (SERVICE) · REVISION-MATCHED').locator('..').innerText();
    findings.reopen = { chipBeforeRefresh: await chip(p2).innerText(), liveSection: reopenedLive.slice(0, 300) };
    log('reopen-before-refresh', findings.reopen);
    const live4 = await refreshAndCapture(p2);
    findings.reopenAfterRefreshChip = await chip(p2).innerText();
    expect(live4.body.items.find((i: any) => i.occurrence_id === 'member:m-beam-2').mass_kg).toBeCloseTo(item.mass_kg, 12);
    await expect(chip(p2)).toContainText('CAD LIVE · REV');
    await p2.screenshot({ path: path.join(STATE, '08-reopened-live.png') });

  });
});
