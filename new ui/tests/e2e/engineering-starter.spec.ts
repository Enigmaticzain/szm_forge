import { expect, test, type Locator, type Page } from '@playwright/test';
import { join } from 'node:path';
import {
  GEAR_BASELINE,
  M8_SECTION,
  StarterMeasurements,
  expectedMassG,
  parseMm,
  parseNumeric,
  parseRpm,
  relativeError,
  widthMm,
  widthRatio,
} from './support/starterMeasurements';

/**
 * 7.003 · Replay the first visible engineering workflow from a clean profile.
 *
 * One reproducible product demonstration driven through normal controls
 * (File dialog, inspector, part picker, comparison controls, section viewer)
 * against a real local CAD service — no injected store values, no stubbed
 * solver results, outbound cloud calls blocked.
 *
 * Two operating modes:
 *  - Default (CI): when an input plan's control is not integrated yet, the
 *    dependent step is skipped with a `blocked` annotation naming the input,
 *    the step and the owner. Reachable controls always run and must pass.
 *  - SZM_STARTER_STRICT=1 (acceptance replay): the first missing control is a
 *    hard failure — the "earliest failing observable" the brief asks for.
 *
 * Env:
 *  - SZM_STARTER_STRICT=1        gates become hard failures
 *  - SZM_CHROMIUM_PATH           optional chromium executable for sandboxes
 *  - SZM_CAD_SERVICE_URL         default http://127.0.0.1:8010 (UI dev default)
 *  - SZM_STARTER_EVIDENCE_DIR    write sanitized screenshots for PR evidence
 *  - SZM_STARTER_REVISION        revision label used in gate messages
 */

const STRICT = process.env.SZM_STARTER_STRICT === '1';
const CAD_SERVICE = (process.env.SZM_CAD_SERVICE_URL ?? 'http://127.0.0.1:8010').replace(/\/$/, '');
const EVIDENCE_DIR = process.env.SZM_STARTER_EVIDENCE_DIR;
const REVISION = process.env.SZM_STARTER_REVISION ?? 'unspecified revision';

const LAUNCH_ARGS = ['--no-sandbox', '--disable-dev-shm-usage'];
const executablePath = process.env.SZM_CHROMIUM_PATH;
test.use({ launchOptions: { executablePath: executablePath || undefined, args: LAUNCH_ARGS } });

const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '::1', '[::1]']);

let measurements = new StarterMeasurements();
const blockedOrigins = new Set<string>();
/** Simulated service-off: abort the browser's CAD-kernel probes (T3). */
let blockCadProbes = false;

test.beforeEach(async ({ context }) => {
  measurements = new StarterMeasurements();
  blockedOrigins.clear();
  blockCadProbes = false;
  // Block every outbound cloud call while allowing the local service.
  await context.route('**/*', route => {
    const url = route.request().url();
    let parsed: URL;
    try {
      parsed = new URL(url);
    } catch {
      return route.continue();
    }
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return route.continue();
    if (!LOCAL_HOSTS.has(parsed.hostname)) {
      blockedOrigins.add(parsed.origin);
      return route.abort('blockedbyclient');
    }
    if (blockCadProbes && parsed.port === '8010' && /\/cad\/(capabilities|health)/.test(parsed.pathname)) {
      return route.abort('connectionrefused');
    }
    return route.continue();
  });
});

test.afterEach(async ({}, testInfo) => {
  if (measurements.list().length > 0) {
    const body = JSON.stringify(
      { revision: REVISION, strict: STRICT, measurements: measurements.list() },
      null,
      2,
    );
    await testInfo.attach('starter-measurements', { body, contentType: 'application/json' });
    if (EVIDENCE_DIR) {
      await measurements.writeTo(
        EVIDENCE_DIR,
        `starter-measurements-${testInfo.title.replace(/[^\w]+/g, '-').toLowerCase()}.json`,
      );
    }
  }
  if (blockedOrigins.size > 0) {
    await testInfo.attach('blocked-outbound-origins', {
      body: [...blockedOrigins].sort().join('\n'),
      contentType: 'text/plain',
    });
  }
});

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function shot(page: Page, name: string): Promise<void> {
  if (!EVIDENCE_DIR) return;
  await page.screenshot({ path: join(EVIDENCE_DIR, `${name}.png`) });
}

/** Node-side probe of the real local CAD service (never mocked). */
async function probeCadService(timeoutMs = 3000): Promise<string> {
  try {
    const response = await fetch(`${CAD_SERVICE}/cad/capabilities`, {
      signal: AbortSignal.timeout(timeoutMs),
    });
    if (!response.ok) return `reachable but HTTP ${response.status} at ${CAD_SERVICE}`;
    const data = (await response.json()) as Record<string, any>;
    const identity = data.kernel_identity ?? {};
    const backend = data.selected_backend ?? identity.selected_backend ?? 'unknown';
    const exact = Boolean(data.capabilities?.exact_brep ?? identity.exact_brep_available);
    return `reachable at ${CAD_SERVICE} (backend=${backend}, exact_brep=${exact})`;
  } catch (error) {
    return `unreachable at ${CAD_SERVICE} (${(error as Error).message})`;
  }
}

/**
 * Gate for a control that only exists once an input plan is integrated.
 * Default mode: skip with a blocked annotation. Strict mode: hard failure
 * naming the first failed step, the input, the owner and the service state.
 */
async function gateControl(
  control: Locator,
  opts: { step: string; title: string; input: string; owner: string },
): Promise<void> {
  const present = await control.isVisible({ timeout: 3000 }).catch(() => false);
  if (present) return;
  const message = [
    `first failed step: ${opts.step} — ${opts.title}`,
    `missing control on this build; input ${opts.input} is not integrated`,
    `owner: ${opts.owner}`,
    `CAD service: ${await probeCadService()}`,
    `tested revision: ${REVISION}`,
  ].join(' · ');
  if (STRICT) {
    expect(present, message).toBe(true);
    return;
  }
  test.info().annotations.push({ type: 'blocked', description: message });
  // eslint-disable-next-line no-console
  console.log(`[starter] BLOCKED ${message}`);
  test.skip();
}

async function openFilesDialog(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
}

async function saveProjectFile(page: Page): Promise<Buffer> {
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const download = await downloading;
  const { readFile } = await import('node:fs/promises');
  return readFile(await download.path());
}

async function openProjectInFreshProfile(page: Page, buffer: Buffer): Promise<void> {
  await openFilesDialog(page);
  await page.getByLabel('Project file').setInputFiles({
    name: 'starter-replay.szm-project.json',
    mimeType: 'application/json',
    buffer,
  });
  await expect(page.getByRole('dialog')).toHaveCount(0, { timeout: 30_000 });
}

async function enterGeometry(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
}

async function enterMeshEditor(page: Page): Promise<void> {
  await enterGeometry(page);
  await page.getByRole('button', { name: 'MESH', exact: true }).click();
}

/**
 * Enter body design on the COMPONENT DESIGN tab (BodyDesignLayout default):
 * scene objects + inspector width inputs. The MESH mode of the geometry
 * workspace hosts BodyDesignLayout; FULL BODY & MATERIALS is a sibling tab
 * (material BOM) that carries no size inputs on the issued product.
 */
async function enterBodyDesign(page: Page): Promise<void> {
  await enterMeshEditor(page);
  await page.getByRole('button', { name: 'COMPONENT DESIGN', exact: true }).click();
}

/** Switch BodyDesignLayout to the FULL BODY & MATERIALS tab (BOM + library). */
async function enterMaterialView(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'FULL BODY & MATERIALS' }).click();
}

async function enterCommandCenter(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'TOOLS & AI' }).click();
  await page.getByRole('button', { name: 'CMD CENTER', exact: true }).click();
}

async function enterAssistant(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'TOOLS & AI' }).click();
  await page.getByRole('button', { name: 'SZM AI', exact: true }).click();
}

async function enterMechanical(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();
}

/** Floating inspector panel for a part, anchored on its heading. */
function inspectorPanel(page: Page, partName: string): Locator {
  return page
    .getByRole('heading', { name: partName, exact: true })
    .locator('xpath=ancestor::div[1]');
}

/** WIDTH (X) input of the selected part's floating inspector panel. */
function widthInputFor(page: Page, partName: string): Locator {
  return inspectorPanel(page, partName).locator(
    'xpath=.//span[normalize-space()="WIDTH (X)" or normalize-space()="DIA (X)"]/following-sibling::input[1]',
  );
}

/** Width (mm) currently displayed for a part in the inspector. */
async function readWidthMm(page: Page, partName: string): Promise<number> {
  const raw = parseMm(await widthInputFor(page, partName).inputValue());
  return widthMm(raw);
}

/**
 * Read the "Part evidence" region (input 3.003): mass in g, volume in mm³
 * and density in kg/m³ as displayed by the product.
 */
async function readEvidence(
  page: Page,
): Promise<{ massG: number; volumeMm3: number; density: number; text: string }> {
  const region = page.getByRole('region', { name: 'Part evidence' });
  await expect(region).toBeVisible({ timeout: 15_000 });
  await expect(region).toContainText(/\d[\d,]*(?:\.\d+)? g\b/, { timeout: 20_000 });
  const text = ((await region.textContent()) ?? '').replace(/\s+/g, ' ');
  const massG = parseNumeric((text.match(/([\d,]+(?:\.\d+)?) g\b/) ?? [])[1] ?? '');
  const volumeMm3 = parseNumeric((text.match(/([\d,]+(?:\.\d+)?) mm³/) ?? [])[1] ?? '');
  const density = parseNumeric((text.match(/([\d,]+(?:\.\d+)?) kg\/m³/) ?? [])[1] ?? '');
  return { massG, volumeMm3, density, text };
}

/** Half of the last displayed digit — the most generous rounding the UI allows. */
function displayTolerance(displayed: number, text: string): number {
  const decimals = (text.match(/(\.\d+)/) ?? ['', ''])[1].length;
  const halfUlp = 0.5 * 10 ** -decimals;
  return Math.max(halfUlp, Math.abs(displayed) * 1e-3);
}

/** Capture the displayed build identity (startup splash). */
async function captureBuildIdentity(page: Page): Promise<void> {
  const identity = page.getByTestId('ui-build-identity');
  const visible = await identity.isVisible({ timeout: 8_000 }).catch(() => false);
  if (!visible) {
    measurements.record({
      step: 'S1',
      name: 'UI build identity',
      value: 'not displayed on this build',
      unit: '',
      source: 'data-testid=ui-build-identity',
    });
    test.info().annotations.push({
      type: 'note',
      description: '[S1] startup build identity not displayed on this build',
    });
    return;
  }
  const text = ((await identity.textContent()) ?? '').trim();
  expect(text, '[S1] build identity format').toMatch(/^UI [0-9a-f]{7,40}(\+modified)? · \d{4}-\d{2}-\d{2}$/i);
  measurements.record({
    step: 'S1',
    name: 'UI build identity',
    value: text,
    unit: '',
    source: 'data-testid=ui-build-identity',
  });
  await shot(page, '01-build-identity');
}

/**
 * Capture backend status: the status-bar engine chip plus the Command Center
 * "CAD kernel" health metric (a real probe of the local service).
 */
async function captureBackendStatus(page: Page, serviceExpectedUp: boolean): Promise<void> {
  const chip = page.locator('span', { hasText: /^(BACKEND LIVE|DEMO MODE)$/ }).first();
  await expect(chip).toBeVisible({ timeout: 15_000 });
  const chipText = ((await chip.textContent()) ?? '').trim();
  measurements.record({
    step: 'S2',
    name: 'Status bar engine chip',
    value: chipText,
    unit: '',
    source: 'status bar · BackendContext.connected',
  });

  await enterCommandCenter(page);
  const label = page.getByText('CAD kernel', { exact: true });
  const hasKernelRow = await label
    .waitFor({ state: 'attached', timeout: 5_000 })
    .then(() => true)
    .catch(() => false);
  if (!hasKernelRow) {
    // The CAD-kernel probe row exists on the issued product (86967f4b) but
    // not on every build; record its absence instead of failing the capture.
    measurements.record({
      step: 'S2',
      name: 'CAD kernel metric',
      value: 'not displayed on this build',
      unit: '',
      source: 'Command Center health metrics',
    });
    test.info().annotations.push({
      type: 'note',
      description: '[S2] CAD kernel health metric not displayed on this build',
    });
    await shot(page, '02-command-center');
    return;
  }
  const value = label.locator('xpath=following-sibling::span[1]');
  // CHECKING resolves once the probe times out (~5 s); allow headroom.
  await expect(value).not.toHaveText('CHECKING', { timeout: 25_000 });
  const kernelValue = ((await value.textContent()) ?? '').trim();
  const sub = label.locator('xpath=ancestor::div[1]/following-sibling::p[1]');
  const kernelSub = (await sub.count()) > 0 ? ((await sub.textContent()) ?? '').trim() : '';
  measurements.record({
    step: 'S2',
    name: 'CAD kernel metric',
    value: kernelValue,
    unit: '',
    source: `Command Center · ${kernelSub}`,
  });
  if (serviceExpectedUp) {
    expect(['EXACT B-REP', 'MESH FALLBACK'], '[S2] live CAD kernel state').toContain(kernelValue);
  } else {
    expect(kernelValue, '[S2] unavailable CAD kernel state').toBe('UNREACHABLE');
  }
  await shot(page, serviceExpectedUp ? '02-cad-kernel-live' : '02-cad-kernel-unreachable');
}

interface SavedPart {
  id: string;
  name: string;
  size: { x: number; y: number; z: number };
  materialId?: string;
  position: { x: number; y: number; z: number };
}

function partsOf(raw: Buffer): SavedPart[] {
  return JSON.parse(raw.toString('utf8')).bodyParts as SavedPart[];
}

// ---------------------------------------------------------------------------
// T1 · Success case — the full starter workflow from a clean profile
// ---------------------------------------------------------------------------

test('success case: full engineering starter workflow from a clean profile', async ({ page, context, browser }) => {
  test.setTimeout(240_000);

  // Clean profile: a fresh context with no cookies or stored origins.
  const storageBefore = await context.storageState();
  expect(storageBefore.cookies, '[S0] clean profile has no cookies').toHaveLength(0);
  expect(storageBefore.origins, '[S0] clean profile has no stored origins').toHaveLength(0);

  // S1 — displayed build identity.
  const response = await page.goto('/');
  expect(response?.status(), '[S0] app serves').toBe(200);
  await captureBuildIdentity(page);
  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 20_000 });

  // S2 — backend status with the real local CAD service expected to be up.
  const serviceState = await probeCadService();
  measurements.record({ step: 'S2', name: 'CAD service probe', value: serviceState, unit: '', source: `${CAD_SERVICE}/cad/capabilities` });
  await captureBackendStatus(page, serviceState.startsWith('reachable'));

  // S3 — gate: the File dialog must offer the mixed-unit example (input 3.002).
  await openFilesDialog(page);
  const exampleButton = page.getByRole('button', { name: 'Open example project' });
  await gateControl(exampleButton, {
    step: 'S3',
    title: 'open the example from the File dialog',
    input: '3.002',
    owner: 'Desktop onboarding engineer',
  });
  await exampleButton.click();
  await expect(page.getByRole('dialog')).toHaveCount(0, { timeout: 45_000 });
  await expect(page.getByText('Mixed-unit example opened')).toBeVisible({ timeout: 15_000 });
  await shot(page, '03-example-opened');

  // S4 — physical 10:1 width ratio before any editing.
  await enterMeshEditor(page);
  const manualBlock = page.getByRole('button', { name: 'Manual Block 100 mm', exact: true });
  const importedCube = page.getByRole('button', { name: 'Imported Cube 10 mm', exact: true });
  await expect(manualBlock).toBeVisible();
  await expect(importedCube).toBeVisible();
  await enterBodyDesign(page);
  await page.getByText('Manual Block 100 mm', { exact: true }).first().click();
  const blockWidth = await readWidthMm(page, 'Manual Block 100 mm');
  await page.getByText('Imported Cube 10 mm', { exact: true }).first().click();
  const cubeWidth = await readWidthMm(page, 'Imported Cube 10 mm');
  const ratioBefore = widthRatio(blockWidth, cubeWidth);
  measurements.record({ step: 'S4', name: 'Manual block width before editing', value: String(blockWidth), unit: 'mm', source: 'inspector WIDTH (X)' });
  measurements.record({ step: 'S4', name: 'Imported cube width before editing', value: String(cubeWidth), unit: 'mm', source: 'inspector WIDTH (X)' });
  measurements.record({ step: 'S4', name: 'Width ratio before editing', value: ratioBefore.toFixed(4), unit: ':1', expected: '10 :1', source: 'inspector WIDTH (X)' });
  expect(ratioBefore, '[S4] physical 10:1 width ratio before editing').toBeCloseTo(10, 3);

  // S5 — gate: selection inspector part evidence with a material picker (3.003).
  await page.getByText('Manual Block 100 mm', { exact: true }).first().click();
  const evidenceRegion = page.getByRole('region', { name: 'Part evidence' });
  await gateControl(evidenceRegion, {
    step: 'S5',
    title: 'show measured mass in the selection inspector',
    input: '3.003',
    owner: 'CAD inspector engineer',
  });
  const materialPicker = evidenceRegion.getByRole('combobox', { name: 'Material' });
  await expect(materialPicker).toBeVisible();
  const options = await materialPicker.locator('option').evaluateAll(items =>
    items.map(item => ({ value: (item as HTMLOptionElement).value, label: (item as HTMLOptionElement).textContent ?? '' }))
      .filter(option => option.value && option.label),
  );
  expect(options.length, '[S5] catalogue offers a material').toBeGreaterThan(0);
  const chosen = options.find(option => /aisi 1020/i.test(option.label)) ?? options[0];
  await materialPicker.selectOption(chosen.value);
  const evidenceV1 = await readEvidence(page);
  const analyticV1 = expectedMassG(evidenceV1.volumeMm3, evidenceV1.density);
  measurements.record({
    step: 'S5',
    name: 'Selected material',
    value: chosen.label,
    unit: '',
    source: 'inspector Material picker',
  });
  measurements.record({
    step: 'S5',
    name: 'Inspector mass (v1)',
    value: String(evidenceV1.massG),
    unit: 'g',
    expected: String(analyticV1),
    source: `Part evidence · density ${evidenceV1.density} kg/m³ · volume ${evidenceV1.volumeMm3} mm³`,
  });
  expect(
    Math.abs(evidenceV1.massG - analyticV1),
    `[S5] displayed mass equals volume × density (${evidenceV1.volumeMm3} mm³ × ${evidenceV1.density} kg/m³)`,
  ).toBeLessThanOrEqual(displayTolerance(evidenceV1.massG, String(evidenceV1.massG)));
  expect(evidenceV1.text, '[S5] evidence cites density source').toMatch(/catalogue|steel|aluminium|aluminum|fixture/i);

  // S6 — gate: the assistant part picker answers the same mass locally (4.002).
  await enterAssistant(page);
  const partPicker = page.getByRole('combobox', { name: 'Part for local mass questions' });
  await gateControl(partPicker, {
    step: 'S6',
    title: 'ask the assistant what the selected part weighs',
    input: '4.002',
    owner: 'Assistant interface engineer',
  });
  const pickerOptions = await partPicker.locator('option').evaluateAll(items =>
    items.map(item => (item as HTMLOptionElement).textContent ?? ''),
  );
  const blockOption = pickerOptions.find(label => label.includes('Manual Block 100 mm'));
  expect(blockOption, '[S6] picker lists the example block').toBeTruthy();
  await partPicker.selectOption({ label: blockOption! });
  const chatInput = page.getByPlaceholder('Ask Forge AI to analyze, optimize, or generate...');
  const questionV1 = 'What does this part weigh?';
  await chatInput.fill(questionV1);
  await chatInput.press('Enter');
  // The typing indicator also renders a FORGE AI label, so poll the newest
  // chat bubble instead: it must stop being the user's own question.
  const replyBubbleV1 = page.locator('div.whitespace-pre-wrap').last();
  await expect
    .poll(async () => ((await replyBubbleV1.textContent()) ?? '').trim(), { timeout: 30_000 })
    .not.toBe(questionV1);
  const answerText = ((await replyBubbleV1.textContent()) ?? '').trim();
  const answerMass = parseNumeric((answerText.match(/weighs ([\d,]+(?:\.\d+)?) g/) ?? [])[1] ?? 'NaN');
  measurements.record({
    step: 'S6',
    name: 'Assistant mass answer (v1)',
    value: String(answerMass),
    unit: 'g',
    expected: String(evidenceV1.massG),
    source: 'SZM AI · local calculation',
  });
  expect(answerText, '[S6] answer marks a local calculation').toMatch(/LOCAL CALCULATION|weighs/i);
  expect(answerMass, '[S6] assistant matches the inspector mass').toBeCloseTo(evidenceV1.massG, 1);

  // S7 — edit the supported primitive; the mass doubles and the answer updates.
  await enterBodyDesign(page);
  await page.getByText('Manual Block 100 mm', { exact: true }).first().click();
  const widthInput = widthInputFor(page, 'Manual Block 100 mm');
  await expect(widthInput).toBeEnabled();
  const widthBefore = parseMm(await widthInput.inputValue());
  await widthInput.fill('200');
  await expect(widthInput).toHaveValue('200.0');
  const evidenceV2 = await readEvidence(page);
  const analyticV2 = expectedMassG(evidenceV2.volumeMm3, evidenceV2.density);
  measurements.record({
    step: 'S7',
    name: 'Block width after edit',
    value: String(parseMm(await widthInput.inputValue())),
    unit: 'mm',
    expected: '200 mm',
    source: 'inspector WIDTH (X)',
  });
  measurements.record({
    step: 'S7',
    name: 'Inspector mass (v2 after edit)',
    value: String(evidenceV2.massG),
    unit: 'g',
    expected: String(analyticV2),
    source: `Part evidence · volume ${evidenceV2.volumeMm3} mm³`,
  });
  expect(widthBefore, '[S7] edited primitive started at 100 mm').toBeCloseTo(100, 3);
  expect(evidenceV2.volumeMm3, '[S7] doubled width doubles the volume').toBeCloseTo(evidenceV1.volumeMm3 * 2, 0);
  expect(
    evidenceV2.massG,
    '[S7] expected mass change is ×2',
  ).toBeCloseTo(evidenceV1.massG * 2, Math.max(0, (String(evidenceV1.massG).split('.')[1] ?? '').length));
  expect(Math.abs(evidenceV2.massG - analyticV2)).toBeLessThanOrEqual(displayTolerance(evidenceV2.massG, String(evidenceV2.massG)));

  // The updated answer: ask again after the edit.
  await enterAssistant(page);
  const partPickerAgain = page.getByRole('combobox', { name: 'Part for local mass questions' });
  if (await partPickerAgain.isVisible({ timeout: 5_000 }).catch(() => false)) {
    const againOptions = await partPickerAgain.locator('option').evaluateAll(items =>
      items.map(item => (item as HTMLOptionElement).textContent ?? ''),
    );
    const againBlock = againOptions.find(label => label.includes('Manual Block 100 mm'));
    if (againBlock) await partPickerAgain.selectOption({ label: againBlock });
  }
  const recalc = page.getByRole('button', { name: 'Recalculate with current inputs' });
  if (await recalc.isVisible({ timeout: 3_000 }).catch(() => false)) {
    await recalc.click();
  }
  const questionV2 = 'What does this part weigh? Now?';
  await chatInput.fill(questionV2);
  await chatInput.press('Enter');
  const replyBubbleV2 = page.locator('div.whitespace-pre-wrap').last();
  await expect
    .poll(async () => ((await replyBubbleV2.textContent()) ?? '').trim(), { timeout: 30_000 })
    .not.toBe(questionV2);
  const answerV2Text = ((await replyBubbleV2.textContent()) ?? '').trim();
  const answerV2Mass = parseNumeric((answerV2Text.match(/weighs ([\d,]+(?:\.\d+)?) g/) ?? [])[1] ?? 'NaN');
  measurements.record({
    step: 'S7',
    name: 'Assistant mass answer (v2 after edit)',
    value: String(answerV2Mass),
    unit: 'g',
    expected: String(evidenceV2.massG),
    source: 'SZM AI · local calculation',
  });
  expect(answerV2Mass, '[S7] updated answer reflects the edited mass').toBeCloseTo(evidenceV2.massG, 1);
  await shot(page, '07-updated-answer');

  // S8 — save and reopen: the edited saved values survive a fresh profile.
  await enterBodyDesign(page);
  await openFilesDialog(page);
  const saved = await saveProjectFile(page);
  const savedParts = partsOf(saved);
  const savedBlock = savedParts.find(part => part.name === 'Manual Block 100 mm');
  expect(savedBlock, '[S8] saved document contains the edited block').toBeTruthy();
  expect(savedBlock!.size.x, '[S8] saved width is the edited 200 mm').toBeCloseTo(200, 6);
  measurements.record({
    step: 'S8',
    name: 'Saved block width',
    value: String(savedBlock!.size.x),
    unit: 'mm',
    expected: '200 mm',
    source: 'downloaded project file · bodyParts',
  });

  const baseURL = new URL(page.url()).origin;
  // Keep the original page open — the gear study below reuses it; the fresh
  // profile requirement applies to `reopened` (its own new context).
  const reopened = await browser.newPage({ baseURL });
  try {
    const reopenedStorage = await reopened.context().storageState();
    expect(reopenedStorage.cookies, '[S8] reopen uses a fresh profile').toHaveLength(0);
    await reopened.goto('/');
    await openProjectInFreshProfile(reopened, saved);
    await enterBodyDesign(reopened);
    await reopened.getByText('Manual Block 100 mm', { exact: true }).first().click();
    const reopenedWidth = await readWidthMm(reopened, 'Manual Block 100 mm');
    measurements.record({
      step: 'S8',
      name: 'Reopened block width',
      value: String(reopenedWidth),
      unit: 'mm',
      expected: '200 mm',
      source: 'inspector WIDTH (X) after reopen',
    });
    expect(reopenedWidth, '[S8] edited width survives reopen').toBeCloseTo(200, 3);
    const reopenedEvidence = await readEvidence(reopened);
    measurements.record({
      step: 'S8',
      name: 'Inspector mass after reopen',
      value: String(reopenedEvidence.massG),
      unit: 'g',
      expected: String(evidenceV2.massG),
      source: 'Part evidence recomputed on reopen',
    });
    expect(
      reopenedEvidence.massG,
      '[S8] mass recomputes to the edited value after reopen',
    ).toBeCloseTo(evidenceV2.massG, Math.max(0, (String(evidenceV2.massG).split('.')[1] ?? '').length));
    await shot(reopened, '08-reopened-edited-values');
  } finally {
    await reopened.close();
  }

  // S9 — compare gear outputs: 240 vs 360 RPM at 1440 RPM input (5.003).
  await page.goto('/');
  await enterMechanical(page);
  const compareButton = page.getByRole('button', { name: 'Compare ratio' });
  await gateControl(compareButton, {
    step: 'S9',
    title: 'compare two gear ratios with a pinned baseline',
    input: '5.003',
    owner: 'Mechanical visualization engineer',
  });
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(`${GEAR_BASELINE.baselineOutputRpm} RPM`);
  await compareButton.click();
  await expect(page.getByText(/Base rev/i)).toBeVisible();
  const previewInput = page.getByLabel('Preview output teeth (G4)');
  await previewInput.fill(String(GEAR_BASELINE.previewTeeth));
  const baselineOutput = parseRpm((await page.getByLabel('Baseline output speed').textContent()) ?? '');
  const previewOutput = parseRpm((await page.getByLabel('Preview output speed').textContent()) ?? '');
  const baselineReduction = await page.getByLabel('Baseline reduction').textContent();
  const previewReduction = await page.getByLabel('Preview reduction').textContent();
  measurements.record({
    step: 'S9',
    name: 'Baseline output speed (G4=48T)',
    value: String(baselineOutput),
    unit: 'RPM',
    expected: String(GEAR_BASELINE.baselineOutputRpm),
    source: 'Comparison · Baseline output speed',
  });
  measurements.record({
    step: 'S9',
    name: 'Preview output speed (G4=32T)',
    value: String(previewOutput),
    unit: 'RPM',
    expected: String(GEAR_BASELINE.previewOutputRpm),
    source: 'Comparison · Preview output speed',
  });
  expect(baselineOutput, '[S9] baseline 240 RPM').toBe(GEAR_BASELINE.baselineOutputRpm);
  expect(previewOutput, '[S9] preview 360 RPM').toBe(GEAR_BASELINE.previewOutputRpm);
  expect((baselineReduction ?? '').trim(), '[S9] baseline reduction 6:1').toBe(`${GEAR_BASELINE.baselineReduction}:1`);
  expect((previewReduction ?? '').trim(), '[S9] preview reduction 4:1').toBe(`${GEAR_BASELINE.previewReduction}:1`);
  await page.getByRole('button', { name: 'Apply preview' }).click();
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(`${GEAR_BASELINE.previewOutputRpm} RPM`);
  await shot(page, '09-gear-comparison');

  // S10 — inspect the M8 axial section: measured 1.25 mm pitch (6.003).
  await enterBodyDesign(page);
  const sectionButton = page.getByRole('button', { name: 'Inspect thread axial section' });
  await gateControl(sectionButton, {
    step: 'S10',
    title: 'inspect the M8 axial thread section',
    input: '6.003',
    owner: 'Fastener geometry engineer',
  });
  await sectionButton.click();
  const measuredPitch = page.getByTestId('measured-pitch');
  await expect(measuredPitch).toBeVisible({ timeout: 30_000 });
  const preset = page.getByLabel('Supported size preset');
  if (await preset.count()) await preset.selectOption(M8_SECTION.size).catch(() => undefined);
  const updateSection = page.getByRole('button', { name: 'Update section' });
  if (await updateSection.isVisible().catch(() => false)) await updateSection.click();
  await expect(measuredPitch).toHaveText(/^\d+\.\d{4} mm$/, { timeout: 30_000 });
  const pitchText = ((await measuredPitch.textContent()) ?? '').trim();
  const pitchMm = parseMm(pitchText);
  measurements.record({
    step: 'S10',
    name: 'Measured thread pitch (M8)',
    value: String(pitchMm),
    unit: 'mm',
    expected: String(M8_SECTION.pitchMm),
    source: 'section viewer · measured-pitch',
  });
  expect(pitchMm, '[S10] measured 1.25 mm pitch').toBeCloseTo(M8_SECTION.pitchMm, 4);
  await shot(page, '10-m8-section');
});

// ---------------------------------------------------------------------------
// T2 · Reachable controls on any build (runs everywhere, no input gating)
// ---------------------------------------------------------------------------

test('reachable controls: build identity, status, 10:1 widths, material, persistence, gear speeds', async ({ page, context, browser }) => {
  test.setTimeout(240_000);

  const storageBefore = await context.storageState();
  expect(storageBefore.cookies, '[S0] clean profile has no cookies').toHaveLength(0);
  expect(storageBefore.origins, '[S0] clean profile has no stored origins').toHaveLength(0);

  const response = await page.goto('/');
  expect(response?.status(), '[S0] app serves').toBe(200);
  await captureBuildIdentity(page);
  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 20_000 });

  const serviceState = await probeCadService();
  measurements.record({ step: 'S2', name: 'CAD service probe', value: serviceState, unit: '', source: `${CAD_SERVICE}/cad/capabilities` });
  await captureBackendStatus(page, serviceState.startsWith('reachable'));

  // Two blocks: 100 mm and 10 mm → physical 10:1 ratio before any edit.
  await enterMeshEditor(page);
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await page.getByRole('button', { name: 'SPAWN' }).click();
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Block', exact: true }).click();
    const pendingPanel = page.getByRole('heading', { name: /SET INITIAL SIZE/ }).locator('xpath=ancestor::div[1]');
  await pendingPanel.locator('xpath=.//span[normalize-space()="WIDTH (X)"]/following-sibling::input[1]').fill('10');
  await pendingPanel.getByRole('button', { name: 'SPAWN' }).click();
  await expect(page.getByRole('button', { name: 'Box 2', exact: true })).toBeVisible();

  await enterBodyDesign(page);
  await page.getByRole('button', { name: 'Box 1', exact: true }).click();
  const box1Width = await readWidthMm(page, 'Box 1');
  await page.getByRole('button', { name: 'Box 2', exact: true }).click();
  const box2Width = await readWidthMm(page, 'Box 2');
  const ratioBefore = widthRatio(box1Width, box2Width);
  measurements.record({ step: 'S4', name: 'Box 1 width', value: String(box1Width), unit: 'mm', source: 'inspector WIDTH (X)' });
  measurements.record({ step: 'S4', name: 'Box 2 width', value: String(box2Width), unit: 'mm', source: 'inspector WIDTH (X)' });
  measurements.record({ step: 'S4', name: 'Width ratio before editing', value: ratioBefore.toFixed(4), unit: ':1', expected: '10 :1', source: 'inspector WIDTH (X)' });
  expect(ratioBefore, '[S4] physical 10:1 width ratio before editing').toBeCloseTo(10, 3);

  // Edit the small block: 10 → 20 mm (ratio becomes 5:1).
  const box2WidthInput = widthInputFor(page, 'Box 2');
  await expect(box2WidthInput).toBeEnabled();
  await box2WidthInput.fill('20');
  await expect(box2WidthInput).toHaveValue('20.0');
  const editedRatio = widthRatio(box1Width, 20);
  measurements.record({
    step: 'S7',
    name: 'Width ratio after editing Box 2 to 20 mm',
    value: editedRatio.toFixed(4),
    unit: ':1',
    expected: '5 :1',
    source: 'inspector WIDTH (X)',
  });
  expect(editedRatio, '[S7] edited ratio 5:1').toBeCloseTo(5, 3);

  // Material with a known density on Box 1 (existing catalogue control).
  await enterMaterialView(page);
  await page.getByText('Box 1', { exact: true }).click();
  await page.getByText('Al 7075-T6', { exact: true }).click();
  await expect(page.getByText('Al 7075-T6', { exact: true })).toHaveCount(2);
  measurements.record({ step: 'S5', name: 'Selected material', value: 'Al 7075-T6', unit: '', source: 'FULL BODY & MATERIALS catalogue' });

  // Save → reopen in a fresh profile: values survive.
  await openFilesDialog(page);
  const saved = await saveProjectFile(page);
  const savedParts = partsOf(saved);
  const savedBox1 = savedParts.find(part => part.name === 'Box 1');
  const savedBox2 = savedParts.find(part => part.name === 'Box 2');
  expect(savedBox1, '[S8] Box 1 saved').toBeTruthy();
  expect(savedBox2, '[S8] Box 2 saved').toBeTruthy();
  expect(savedBox1!.size.x, '[S8] Box 1 saved at 100 mm').toBeCloseTo(100, 6);
  expect(savedBox2!.size.x, '[S8] Box 2 saved at the edited 20 mm').toBeCloseTo(20, 6);
  expect(savedBox1!.materialId, '[S8] Box 1 material saved').toBe('m2');
  measurements.record({
    step: 'S8',
    name: 'Saved widths (Box 1 / Box 2)',
    value: `${savedBox1!.size.x} / ${savedBox2!.size.x}`,
    unit: 'mm',
    expected: '100 / 20',
    source: 'downloaded project file · bodyParts',
  });

  const baseURL = new URL(page.url()).origin;
  // Keep the original page open — the gear study below reuses it; the fresh
  // profile requirement applies to `reopened` (its own new context).
  const reopened = await browser.newPage({ baseURL });
  try {
    const reopenedStorage = await reopened.context().storageState();
    expect(reopenedStorage.cookies, '[S8] reopen uses a fresh profile').toHaveLength(0);
    await reopened.goto('/');
    await openProjectInFreshProfile(reopened, saved);
    await enterBodyDesign(reopened);
    await reopened.getByRole('button', { name: 'Box 1', exact: true }).click();
    const reopenedBox1 = await readWidthMm(reopened, 'Box 1');
    await reopened.getByRole('button', { name: 'Box 2', exact: true }).click();
    const reopenedBox2 = await readWidthMm(reopened, 'Box 2');
    measurements.record({
      step: 'S8',
      name: 'Reopened widths (Box 1 / Box 2)',
      value: `${reopenedBox1} / ${reopenedBox2}`,
      unit: 'mm',
      expected: '100 / 20',
      source: 'inspector WIDTH (X) after reopen',
    });
    expect(reopenedBox1, '[S8] Box 1 width survives reopen').toBeCloseTo(100, 3);
    expect(reopenedBox2, '[S8] edited Box 2 width survives reopen').toBeCloseTo(20, 3);
    await enterMaterialView(reopened);
    await expect(reopened.getByText('Al 7075-T6', { exact: true })).toHaveCount(2);
    await shot(reopened, '11-reopened-reachable-values');
  } finally {
    await reopened.close();
  }

  // Gear study: 240 RPM at G4=48, 360 RPM at G4=32, then persistence.
  await page.goto('/');
  await enterMechanical(page);
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(`${GEAR_BASELINE.baselineOutputRpm} RPM`);
  measurements.record({
    step: 'S9',
    name: 'Output speed at G4=48T',
    value: String(GEAR_BASELINE.baselineOutputRpm),
    unit: 'RPM',
    expected: String(GEAR_BASELINE.baselineOutputRpm),
    source: 'Gearbox study · Output speed',
  });
  await page.getByLabel('Output gear teeth (G4)').fill(String(GEAR_BASELINE.previewTeeth));
  await expect(page.getByLabel('Reduction', { exact: true })).toHaveText(`${GEAR_BASELINE.previewReduction}:1`);
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(`${GEAR_BASELINE.previewOutputRpm} RPM`);
  measurements.record({
    step: 'S9',
    name: 'Output speed at G4=32T',
    value: String(GEAR_BASELINE.previewOutputRpm),
    unit: 'RPM',
    expected: String(GEAR_BASELINE.previewOutputRpm),
    source: 'Gearbox study · Output speed',
  });

  await openFilesDialog(page);
  const savedStudy = await saveProjectFile(page);
  const study = JSON.parse(savedStudy.toString()).gearboxStudy;
  expect(study, '[S9] gear study saved').toBeTruthy();
  expect(study.outputTeeth, '[S9] saved study keeps G4=32').toBe(GEAR_BASELINE.previewTeeth);
  const reopenedStudyPage = await browser.newPage({ baseURL });
  try {
    await reopenedStudyPage.goto('/');
    await openProjectInFreshProfile(reopenedStudyPage, savedStudy);
    await enterMechanical(reopenedStudyPage);
    await expect(reopenedStudyPage.getByLabel('Output speed', { exact: true })).toHaveText(`${GEAR_BASELINE.previewOutputRpm} RPM`);
    measurements.record({
      step: 'S9',
      name: 'Reopened output speed at G4=32T',
      value: String(GEAR_BASELINE.previewOutputRpm),
      unit: 'RPM',
      expected: String(GEAR_BASELINE.previewOutputRpm),
      source: 'Gearbox study after reopen',
    });
  } finally {
    await reopenedStudyPage.close();
  }
  await shot(page, '12-gear-study-reachable');
});

// ---------------------------------------------------------------------------
// T3 · Failure case — the local CAD service is off
// ---------------------------------------------------------------------------

test('failure case: CAD service off shows clear unavailable states and keeps editing working', async ({ page }) => {
  test.setTimeout(180_000);

  // Simulate the service being turned off for the browser (the acceptance
  // replay additionally stops the real uvicorn process — see the walkthrough).
  blockCadProbes = true;

  await page.goto('/');
  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 20_000 });

  // Clear unavailable state in the Command Center (surface exists on the
  // issued product; record its absence on builds without the probe row).
  await enterCommandCenter(page);
  const label = page.getByText('CAD kernel', { exact: true });
  const hasKernelRow = await label
    .waitFor({ state: 'attached', timeout: 5_000 })
    .then(() => true)
    .catch(() => false);
  if (!hasKernelRow) {
    measurements.record({
      step: 'F1',
      name: 'CAD kernel with service off',
      value: 'not displayed on this build',
      unit: '',
      source: 'Command Center health metrics',
    });
    test.info().annotations.push({
      type: 'note',
      description: '[F1] CAD kernel metric absent — unavailable-state assertion applies only where the surface exists',
    });
    await shot(page, '20-service-off-command-center');
  } else {
    const value = label.locator('xpath=following-sibling::span[1]');
    await expect(value, '[F1] CAD kernel reports UNREACHABLE when the service is off').toHaveText('UNREACHABLE', { timeout: 30_000 });
    const sub = label.locator('xpath=ancestor::div[1]/following-sibling::p[1]');
    const detail = (await sub.count()) > 0 ? ((await sub.textContent()) ?? '').trim() : '';
    measurements.record({ step: 'F1', name: 'CAD kernel with service off', value: 'UNREACHABLE', unit: '', source: `Command Center · ${detail}` });
    expect(detail, '[F1] unavailable state explains the failure').toMatch(/not reachable|unreachable|refused|failed/i);
    await shot(page, '20-service-off-unreachable');
  }

  // Editing stays intact without the service.
  await enterMeshEditor(page);
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await page.getByRole('button', { name: 'SPAWN' }).click();
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
  await enterBodyDesign(page);
  await page.getByRole('button', { name: 'Box 1', exact: true }).click();
  const widthInput = widthInputFor(page, 'Box 1');
  await expect(widthInput).toBeEnabled();
  await widthInput.fill('42');
  await expect(widthInput).toHaveValue('42.0');
  measurements.record({ step: 'F2', name: 'Edited width with service off', value: '42', unit: 'mm', source: 'inspector WIDTH (X)' });

  await openFilesDialog(page);
  const saved = await saveProjectFile(page);
  const savedBox = partsOf(saved).find(part => part.name === 'Box 1');
  expect(savedBox?.size.x, '[F2] save works with the service off').toBeCloseTo(42, 6);
  measurements.record({ step: 'F2', name: 'Saved width with service off', value: String(savedBox?.size.x), unit: 'mm', source: 'downloaded project file' });

  // The assistant still answers locally (no model call) without the service.
  await enterAssistant(page);
  const chatInput = page.getByPlaceholder('Ask Forge AI to analyze, optimize, or generate...');
  const question = 'What does this part weigh?';
  await chatInput.fill(question);
  await chatInput.press('Enter');
  // Poll the newest chat bubble — the typing indicator's FORGE AI label is
  // not a reply; the bubble must stop being the user's own question.
  const replyBubble = page.locator('div.whitespace-pre-wrap').last();
  await expect
    .poll(async () => ((await replyBubble.textContent()) ?? '').trim(), { timeout: 30_000 })
    .not.toBe(question);
  const reply = ((await replyBubble.textContent()) ?? '').trim();
  expect(reply.length, '[F3] assistant replies locally with the service off').toBeGreaterThan(20);
  expect(reply, '[F3] reply is the assistant answer, not the echoed question').not.toBe(question);
  measurements.record({ step: 'F3', name: 'Assistant reply with service off', value: reply.slice(0, 120), unit: '', source: 'SZM AI local fallback' });
  await shot(page, '21-service-off-assistant');
});

// ---------------------------------------------------------------------------
// T4 · Independent check — the real solver, called directly (anti-stub proof)
// ---------------------------------------------------------------------------

test('independent check: real CAD service solves mass for a 10 mm cube at 7800 kg/m³', async ({}, testInfo) => {
  test.setTimeout(60_000);

  const state = await probeCadService();
  measurements.record({ step: 'X1', name: 'CAD service probe', value: state, unit: '', source: `${CAD_SERVICE}/cad/capabilities` });
  if (!state.startsWith('reachable')) {
    const message = `real CAD service unavailable — ${state}; start it with: uvicorn cad_service.main:app --port 8010`;
    if (STRICT) expect(state.startsWith('reachable'), message).toBe(true);
    test.info().annotations.push({ type: 'blocked', description: message });
    test.skip();
  }

  const solve = async (x: number, y: number, z: number, density: number) => {
    const response = await fetch(`${CAD_SERVICE}/cad/mass-properties`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ spec: { kind: 'box', length: x, width: y, height: z }, density_kg_m3: density }),
      signal: AbortSignal.timeout(15_000),
    });
    expect(response.ok, '[X1] mass-properties answers').toBeTruthy();
    return response.json() as Promise<Record<string, any>>;
  };

  const cube = await solve(10, 10, 10, 7800);
  const massKg = Number(cube.mass_kg ?? cube.mass?.kg ?? cube.mass);
  expect(Number.isFinite(massKg), '[X1] response carries a numeric mass').toBeTruthy();
  expect(cube.units?.mass, '[X1] response declares kg units').toBe('kg');
  expect(typeof cube.measurement_method, '[X1] response names the method used').toBe('string');
  expect(typeof cube.kernel, '[X1] response names the kernel').toBe('string');
  const expectedKg = 10 * 10 * 10 * 7800 * 1e-9;
  const error = relativeError(massKg, expectedKg);
  measurements.record({
    step: 'X1',
    name: 'Service mass for 10 mm cube at 7800 kg/m³',
    value: String(massKg),
    unit: 'kg',
    expected: String(expectedKg),
    source: `POST ${CAD_SERVICE}/cad/mass-properties · method=${cube.measurement_method} · kernel=${cube.kernel}`,
  });
  expect(error, `[X1] mass within 0.1% of analytic (${expectedKg} kg)`).toBeLessThanOrEqual(1e-3);

  const doubled = await solve(10, 10, 20, 7800);
  const doubledKg = Number(doubled.mass_kg ?? doubled.mass?.kg ?? doubled.mass);
  measurements.record({
    step: 'X1',
    name: 'Service mass for doubled 10×10×20 mm cube',
    value: String(doubledKg),
    unit: 'kg',
    expected: String(expectedKg * 2),
    source: `POST ${CAD_SERVICE}/cad/mass-properties · method=${doubled.measurement_method}`,
  });
  expect(relativeError(doubledKg, expectedKg * 2), '[X1] doubled volume doubles the mass').toBeLessThanOrEqual(1e-3);
  await testInfo.attach('solver-provenance', {
    body: JSON.stringify({
      kernel: cube.kernel,
      measurementMethod: cube.measurement_method,
      representation: cube.geometry_representation,
      exact: cube.exact,
      importError: cube.kernel_identity?.import_error ?? null,
    }, null, 2),
    contentType: 'application/json',
  });
});
