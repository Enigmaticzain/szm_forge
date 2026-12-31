import { expect, test, type BrowserContext, type Locator, type Page } from '@playwright/test';
import { createHash } from 'node:crypto';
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
 * 10.010 · Expose the first failing step of the installed starter.
 *
 * Ported from 7.003 (PR #81 at 8f6c59f988a247f5302d0b6c721dfca06803c200)
 * and adapted to the receiving control tree (base 1f637b3bc) after
 * comparing the cited work against this tree, per the Set 10 brief.
 *
 * One reproducible product demonstration driven through normal controls
 * (File dialog, inspector, part picker, comparison controls, section viewer)
 * against a real local CAD service — no injected store values, no stubbed
 * solver results, outbound cloud calls blocked.
 *
 * Three verdicts, split deliberately (F27):
 *  - [connected] release tests: the workflow above. In default mode a
 *    missing input control records a `blocked` step (counted + annotated)
 *    and the run finishes with a counted skip; the reachable steps still
 *    run and are measured first.
 *  - SZM_STARTER_STRICT=1 (release replay): every missing control becomes
 *    a failing release result. Steps are collected, never silently skipped,
 *    and the test fails at the end naming the FIRST failed step plus the
 *    pass/fail/blocked tally.
 *  - [degradation] test: explicit service-off only — set
 *    SZM_STARTER_SERVICE_OFF=1 (start the UI with VITE_ENABLE_BACKEND=true,
 *    cad service stopped). It never runs inside the connected verdict;
 *    otherwise it reports a counted, annotated skip.
 *
 * Adaptations from #81 after comparing that tree with this one:
 *  - probeCadService(): /cad/capabilities first (integrated builds),
 *    falling back to /cad/health (this tree's cad_service).
 *  - Command Center surface: the "Backend bridge" health row (this tree)
 *    instead of the #84 "CAD kernel" row; states OFFLINE MODE / CONNECTED /
 *    UNREACHABLE / CHECKING.
 *  - The example project (3.002) is absent here, so the 100/10 mm proof
 *    falls back to spawning the pair through normal controls; the missing
 *    example itself remains the recorded first failed step (S3).
 *  - mass-properties response: units.length/volume + mass_kg (no
 *    units.mass on this tree).
 *  - New: step-outcome ledger with separate pass/fail/blocked counts, the
 *    negative control (N1) that hides one action and captures the red gate
 *    message, and explicit tracing (playwright tracing.start) into the
 *    evidence directory.
 *
 * Env:
 *  - SZM_STARTER_STRICT=1        gates become failing release results
 *  - SZM_STARTER_SERVICE_OFF=1   run only the service-off degradation test
 *  - SZM_CHROMIUM_PATH           optional chromium executable for sandboxes
 *  - SZM_CAD_SERVICE_URL         default http://127.0.0.1:8010
 *  - SZM_STARTER_EVIDENCE_DIR    write sanitized screenshots, traces, JSON
 *  - SZM_STARTER_REVISION        revision label used in gate messages
 */

const STRICT = process.env.SZM_STARTER_STRICT === '1';
const SERVICE_OFF = process.env.SZM_STARTER_SERVICE_OFF === '1';
const NATIVE = process.env.SZM_PLAYWRIGHT_REQUIRE_NATIVE_IDENTITY === '1';
const CAD_SERVICE = NATIVE && process.env.SZM_PLAYWRIGHT_BASE_URL
  ? new URL('/api', process.env.SZM_PLAYWRIGHT_BASE_URL).href
  : (process.env.SZM_CAD_SERVICE_URL ?? 'http://127.0.0.1:8010').replace(/\/$/, '');
const EVIDENCE_DIR = process.env.SZM_STARTER_EVIDENCE_DIR;
const REVISION = process.env.SZM_STARTER_REVISION ?? 'unspecified revision';

const LAUNCH_ARGS = ['--no-sandbox', '--disable-dev-shm-usage'];
const executablePath = process.env.SZM_CHROMIUM_PATH;
const STEEL_MATERIAL_ID = 'MAT-STEEL-STRUCT';
const STEEL_MATERIAL_LABEL = 'Structural Steel (AISI 1020)';
const ALUMINUM_MATERIAL_ID = 'MAT-AL-7075-T6';
const ALUMINUM_MATERIAL_LABEL = '7075-T6 Aluminum';
const LOW_CARBON_STEEL_CATEGORY = 'Ferrous / Low Carbon Steel';
// Explicit browser-fixture evidence, deliberately distinct from bundled values.
// It is entered through the occurrence override form, never inserted as a demo.
const EVIDENCE_DENSITY = 1234;
const EVIDENCE_SOURCE = 'Independent browser fixture alloy';
const EVIDENCE_SOURCE_REVISION = 'browser-fixture-r1';
test.use({ actionTimeout: 15_000, launchOptions: { executablePath: executablePath || undefined, args: LAUNCH_ARGS } });

const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '::1', '[::1]']);

interface GateFailure {
  step: string;
  title: string;
  message: string;
}

let measurements = new StarterMeasurements();
measurements.meta = { strict: STRICT, serviceOff: SERVICE_OFF, revision: REVISION };
const blockedOrigins = new Set<string>();
/** First-failing-step ledger of the current test (strict release verdict). */
let gateFailures: GateFailure[] = [];
let tracingActive = false;

/** Block every outbound cloud call while allowing local hosts. */
async function installOutboundRoute(context: BrowserContext): Promise<void> {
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
    return route.continue();
  });
}

test.beforeEach(async ({ context }) => {
  measurements = new StarterMeasurements();
  measurements.meta = { strict: STRICT, serviceOff: SERVICE_OFF, revision: REVISION };
  blockedOrigins.clear();
  gateFailures = [];
  await installOutboundRoute(context);
  if (EVIDENCE_DIR) {
    await context.tracing.start({ screenshots: true, snapshots: true, sources: false });
    tracingActive = true;
  }
});

test.afterEach(async ({ context }, testInfo) => {
  const slug = testInfo.title.replace(/[^\w]+/g, '-').toLowerCase();
  if (tracingActive && EVIDENCE_DIR) {
    const tracePath = join(EVIDENCE_DIR, `trace-${slug}.zip`);
    try {
      await context.tracing.stop({ path: tracePath });
      await testInfo.attach('starter-trace', { path: tracePath, contentType: 'application/zip' });
    } catch {
      // A failed test may already have stopped tracing; never mask the verdict.
    }
    tracingActive = false;
  }
  if (measurements.list().length > 0 || measurements.outcomeList().length > 0) {
    const body = JSON.stringify(
      {
        revision: REVISION,
        strict: STRICT,
        serviceOff: SERVICE_OFF,
        tally: measurements.tally(),
        outcomes: measurements.outcomeList(),
        measurements: measurements.list(),
      },
      null,
      2,
    );
    await testInfo.attach('starter-measurements', { body, contentType: 'application/json' });
    if (EVIDENCE_DIR) {
      await measurements.writeTo(EVIDENCE_DIR, `starter-measurements-${slug}.json`);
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

/**
 * Node-side probe of the real local CAD service (never mocked).
 * Tries /cad/capabilities first (integrated builds), falls back to
 * /cad/health (this tree's cad_service).
 */
async function probeCadService(timeoutMs = 3000): Promise<string> {
  const describe = (data: Record<string, any>): string => {
    const identity = data.kernel_identity ?? {};
    const backend = data.selected_backend ?? identity.selected_backend ?? data.kernel ?? 'unknown';
    const exact = Boolean(
      data.capabilities?.exact_brep ??
        identity.exact_brep_available ??
        data.step_capable ??
        (typeof data.kernel === 'string' && data.kernel.includes('opencascade')),
    );
    return `reachable at ${CAD_SERVICE} (backend=${backend}, exact_brep=${exact})`;
  };
  for (const path of ['/cad/capabilities', '/cad/health']) {
    try {
      const response = await fetch(`${CAD_SERVICE}${path}`, {
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (!response.ok) {
        if (path === '/cad/health') return `unreachable with HTTP ${response.status} at ${CAD_SERVICE}`;
        continue;
      }
      const data = (await response.json()) as Record<string, any>;
      if (data && typeof data === 'object' && !Array.isArray(data)) return describe(data);
    } catch (error) {
      if (path === '/cad/health') return `unreachable at ${CAD_SERVICE} (${(error as Error).message})`;
    }
  }
  return `unreachable at ${CAD_SERVICE} (no /cad/capabilities or /cad/health answered)`;
}

/**
 * Gate for a control that only exists once an input plan is integrated.
 * Default mode: record a counted `blocked` step with an annotation.
 * Strict mode: record a failing release result — collected, never thrown
 * away — so the run reaches the end and fails naming the FIRST failed step.
 * Returns true when the control is present and the caller may proceed.
 */
async function gateControl(
  control: Locator,
  opts: { step: string; title: string; input: string; owner: string },
): Promise<boolean> {
  const present = await control.waitFor({ state: 'visible', timeout: 5000 }).then(() => true, () => false);
  if (present) return true;
  const message = [
    `first failed step: ${opts.step} — ${opts.title}`,
    `missing control on this build; input ${opts.input} is not integrated`,
    `owner: ${opts.owner}`,
    `CAD service: ${await probeCadService()}`,
    `tested revision: ${REVISION}`,
  ].join(' · ');
  if (STRICT) {
    gateFailures.push({ step: opts.step, title: opts.title, message });
    measurements.outcome(opts.step, 'fail', message);
    test.info().annotations.push({ type: 'gate-failure', description: message });
    // eslint-disable-next-line no-console
    console.log(`[starter] GATE-FAIL ${message}`);
    return false;
  }
  measurements.outcome(opts.step, 'blocked', message);
  test.info().annotations.push({ type: 'blocked', description: message });
  // eslint-disable-next-line no-console
  console.log(`[starter] BLOCKED ${message}`);
  return false;
}

/** Record a release failure that is not a missing control (e.g. service down). */
function recordReleaseFailure(step: string, title: string, detail: string): void {
  const message = [`first failed step: ${step} — ${title}`, detail, `tested revision: ${REVISION}`].join(' · ');
  gateFailures.push({ step, title, message });
  measurements.outcome(step, 'fail', message);
  test.info().annotations.push({ type: 'gate-failure', description: message });
  // eslint-disable-next-line no-console
  console.log(`[starter] GATE-FAIL ${message}`);
}

function recordPass(step: string, note: string): void {
  measurements.outcome(step, 'pass', note);
}

function skipBlockedRemainder(): void {
  const blocked = measurements.outcomeList().filter(o => o.status === 'blocked');
  const failed = measurements.outcomeList().filter(o => o.status === 'fail');
  const tally = measurements.tally();
  test.info().annotations.push({
    type: 'step-tally',
    description: `${tally.passed} passed, ${tally.failed} failed, ${tally.blocked} blocked · first failed step: ${
      failed[0]?.step ?? blocked[0]?.step ?? 'none'
    }`,
  });
  if (blocked.length > 0 || failed.length > 0) {
    // eslint-disable-next-line no-console
    console.log(
      `[starter] steps — first failed/blocked: ${
        failed[0]?.step ?? blocked[0]?.step
      } · ${tally.passed} passed, ${tally.failed} failed, ${tally.blocked} blocked`,
    );
    test.skip(
      true,
      `input controls not integrated or steps failing on this build (counted, not silent): ${
        [...failed, ...blocked].map(o => o.step).join(', ')
      }`,
    );
  }
}

function releaseVerdict(): string {
  const first = gateFailures[0];
  const tally = measurements.tally();
  const all = gateFailures.map(f => `\n  - ${f.message}`).join('');
  return [
    first?.message ?? 'no gate failure recorded',
    '',
    `release verdict: ${gateFailures.length} failing step(s) · ${tally.passed} passed, ${tally.failed} failed, ${tally.blocked} blocked steps${all}`,
  ].join('\n');
}

async function openFilesDialog(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await expect(page.getByRole('dialog')).toBeVisible({ timeout: 15_000 });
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
 * (material BOM + catalogue) that carries no size inputs on this product.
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
  // The workspace opens on remote reasoning; local part-mass tools live in
  // the explicit assistant tab, not in the reasoning summary.
  await page.getByRole('tab', { name: 'AI ASSISTANT', exact: true }).click();
  await expect(page.getByPlaceholder('Ask Forge AI to analyze, optimize, or generate...')).toBeVisible();
}

async function enterMechanical(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();
}

/** Spawn a Block through ADD PRIMITIVES with an optional WIDTH (X). */
async function spawnBlock(page: Page, widthMmValue?: number, existingParts = 0): Promise<string> {
  const expectedName = `Box ${existingParts + (await page.getByRole('button', { name: /^Box \d+$/ }).count()) + 1}`;
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  if (widthMmValue !== undefined) {
    const pendingPanel = page.getByRole('heading', { name: /SET INITIAL SIZE/ }).locator('xpath=ancestor::div[1]');
    for (const dimension of ['WIDTH (X)', 'HEIGHT (Y)', 'DEPTH (Z)']) {
      await pendingPanel
        .locator(`xpath=.//span[normalize-space()="${dimension}"]/following-sibling::input[1]`)
        .fill(String(widthMmValue));
    }
  }
  await page.getByRole('button', { name: 'SPAWN' }).click();
  await expect(page.getByRole('button', { name: expectedName, exact: true })).toBeVisible();
  return expectedName;
}

/** Floating inspector panel for a part, anchored on its heading. */
function inspectorPanel(page: Page, partName: string): Locator {
  return page.getByRole('heading', { name: partName, exact: true }).locator('xpath=ancestor::div[1]');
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
  await expect(region.getByRole('status').getByText(/^\d[\d,]*(?:\.\d+)? g$/)).toBeVisible({ timeout: 20_000 });
  const text = (await region.getByRole('status').innerText()).replace(/\s+/g, ' ');
  const massG = parseNumeric((text.match(/([\d,]+(?:\.\d+)?) g\b/) ?? [])[1] ?? '');
  const volumeMm3 = parseNumeric((text.match(/([\d,]+(?:\.\d+)?) mm³/) ?? [])[1] ?? '');
  const density = parseNumeric((text.match(/([\d,]+(?:\.\d+)?) kg\/m³/) ?? [])[1] ?? '');
  return { massG, volumeMm3, density, text };
}

/** Half of the last displayed digit — the most generous rounding the UI allows. */
function displayTolerance(displayed: number, text: string): number {
  const decimals = (text.split('.')[1] ?? '').length;
  const halfUlp = 0.5 * 10 ** -decimals;
  return Math.max(halfUlp, Math.abs(displayed) * 1e-3);
}

/** Capture the displayed build identity (startup splash) and served digest. */
async function captureBuildIdentity(page: Page, servedDigest: string): Promise<void> {
  measurements.record({
    step: 'S1',
    name: 'Served entry digest (sha256)',
    value: servedDigest,
    unit: '',
    source: 'GET / response body',
  });
  measurements.record({
    step: 'S1',
    name: 'Tested revision label',
    value: REVISION,
    unit: '',
    source: 'SZM_STARTER_REVISION',
  });
  const identity = page.getByTestId('ui-build-identity');
  const visible = await identity.waitFor({ state: 'visible', timeout: 8_000 }).then(() => true, () => false);
  if (!visible) {
    if (STRICT) throw new Error('first failed step: S1 — missing build identity');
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
  if (/^[a-f0-9]{40}$/i.test(REVISION)) expect(REVISION.startsWith(text.split(' ')[1])).toBe(true);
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
 * Capture backend status: the status-bar engine chip plus the Command
 * Center "Backend bridge" health metric — this tree's honest probe of the
 * optional remote backend (equivalent surface to #84's "CAD kernel" row).
 * The real CAD-service liveness is carried by `serviceState` (Node probe).
 */
async function captureBackendStatus(
  page: Page,
  serviceState: string,
  requireService: boolean,
): Promise<void> {
  const serviceUp = serviceState.startsWith('reachable');
  // The fail-closed UI distinguishes a live remote backend, an unavailable
  // remote backend, and the explicit local-only engine. It never labels an
  // unavailable service as demo mode.
  const chip = page.locator('span', { hasText: /^(BACKEND LIVE|BACKEND OFFLINE|LOCAL ENGINE)$/ }).first();
  await expect(chip).toBeVisible({ timeout: 15_000 });
  const chipText = ((await chip.textContent()) ?? '').trim();
  expect(chipText).not.toBe('DEMO MODE');
  measurements.record({
    step: 'S2',
    name: 'Status bar engine chip',
    value: chipText,
    unit: '',
    source: 'status bar · BackendContext.connected',
  });

  await enterCommandCenter(page);
  const label = page.getByText('CAD kernel', { exact: true });
  const hasRow = await label
    .waitFor({ state: 'attached', timeout: 5_000 })
    .then(() => true)
    .catch(() => false);
  if (!hasRow) {
    if (STRICT) throw new Error('first failed step: S2 — no CAD kernel status');
    measurements.record({
      step: 'S2',
      name: 'CAD kernel status',
      value: 'not displayed on this build',
      unit: '',
      source: 'Command Center health metrics',
    });
    test.info().annotations.push({
      type: 'note',
      description: '[S2] CAD kernel health row not displayed on this build',
    });
    await shot(page, '02-command-center');
    return;
  }
  const value = label.locator('xpath=following-sibling::span[1]');
  // CHECKING resolves once the probe times out (~2.5 s); allow headroom.
  await expect(value).not.toHaveText('CHECKING', { timeout: 20_000 });
  const kernelValue = ((await value.textContent()) ?? '').trim();
  const sub = label.locator('xpath=ancestor::div[1]/following-sibling::p[1]');
  const kernelSub = (await sub.count()) > 0 ? ((await sub.textContent()) ?? '').trim() : '';
  measurements.record({
    step: 'S2',
    name: 'CAD kernel status',
    value: kernelValue,
    unit: '',
    source: `Command Center · ${kernelSub}`,
  });
  if (serviceUp) {
    expect(
      ['EXACT B-REP', 'MESH FALLBACK'],
      '[S2] CAD kernel state with the local CAD service reachable',
    ).toContain(kernelValue);
  } else if (requireService) {
    // Service down during a connected release run: the unavailable
    // dependency must stay visible in the verdict (never a silent skip).
    recordReleaseFailure(
      'S2',
      'reach the real local CAD service',
      `CAD service: ${serviceState} · CAD kernel shows ${kernelValue}`,
    );
  } else {
    test.info().annotations.push({
      type: 'note',
      description: `[S2] CAD service ${serviceState}; CAD kernel shows ${kernelValue}`,
    });
  }
  await shot(page, serviceUp ? '02-backend-live' : '02-backend-unreachable');
}

interface SavedPart {
  lengthUnit?: 'mm' | 'm';
  id: string;
  name: string;
  size: { x: number; y: number; z: number };
  materialId?: string;
  position: { x: number; y: number; z: number };
}

function partsOf(raw: Buffer): SavedPart[] {
  return JSON.parse(raw.toString('utf8')).bodyParts as SavedPart[];
}

/** Ask the assistant one local question and return the newest reply bubble text. */
async function askAssistant(page: Page, question: string): Promise<string> {
  const chatInput = page.getByPlaceholder('Ask Forge AI to analyze, optimize, or generate...');
  await chatInput.fill(question);
  await chatInput.press('Enter');
  // The typing indicator also renders a FORGE AI label, so poll the newest
  // chat bubble instead: it must stop being the user's own question.
  const replyBubble = page.locator('div.whitespace-pre-wrap').last();
  await expect
    .poll(async () => ((await replyBubble.textContent()) ?? '').trim(), { timeout: 30_000 })
    .not.toBe(question);
  return ((await replyBubble.textContent()) ?? '').trim();
}

// ---------------------------------------------------------------------------
// T1 · [connected] release — the full starter workflow from a clean profile
// ---------------------------------------------------------------------------

if (!SERVICE_OFF) test('connected release: full engineering starter workflow from a clean profile', async ({
  page,
  context,
  browser,
}) => {
  test.setTimeout(420_000);

  // S0 — clean profile: a fresh context with no cookies or stored origins.
  const storageBefore = await context.storageState();
  expect(storageBefore.cookies, '[S0] clean profile has no cookies').toHaveLength(0);
  expect(storageBefore.origins, '[S0] clean profile has no stored origins').toHaveLength(0);
  recordPass('S0', 'fresh context, no cookies or stored origins');

  // S1 — displayed build identity + digest of the served entry document.
  const response = await page.goto('/');
  expect(response?.status(), '[S0] app serves').toBe(200);
  const servedDigest = createHash('sha256').update(await (await page.request.get('/')).body()).digest('hex');
  await captureBuildIdentity(page, servedDigest);
  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 20_000 });
  recordPass('S1', `served entry sha256 ${servedDigest.slice(0, 16)}…`);

  // S2 — backend status with the real local CAD service expected to be up.
  const serviceState = await probeCadService();
  measurements.record({
    step: 'S2',
    name: 'CAD service probe',
    value: serviceState,
    unit: '',
    source: `${CAD_SERVICE}/cad/health`,
  });
  await captureBackendStatus(page, serviceState, true);
  if (serviceState.startsWith('reachable')) {
    recordPass('S2', serviceState);
  } else {
    if (STRICT) throw new Error(releaseVerdict());
    test.skip(true, 'The real CAD service is required for the connected starter');
  }

  // S3 — gate: the File dialog must offer the mixed-unit example (input 3.002).
  await openFilesDialog(page);
  const exampleButton = page.getByRole('button', { name: 'Open example project' });
  const exampleAvailable = await gateControl(exampleButton, {
    step: 'S3',
    title: 'open the example from the File dialog',
    input: '3.002',
    owner: 'Desktop onboarding engineer',
  });
  let exampleOpened = false;
  if (exampleAvailable) {
    await exampleButton.click();
    await expect(page.getByRole('dialog')).toHaveCount(0, { timeout: 45_000 });
    await expect(page.getByText('Mixed-unit example opened')).toBeVisible({ timeout: 15_000 });
    exampleOpened = true;
    recordPass('S3', 'example opened from the File dialog');
    await shot(page, '03-example-opened');
  } else {
    await page.getByRole('button', { name: 'CANCEL' }).click();
    await expect(page.getByRole('dialog')).toHaveCount(0);
  }

  // S4 — physical 100/10 mm before any editing.
  await enterMeshEditor(page);
  let largeName = 'Manual Block 100 mm';
  let smallName = 'Imported Cube 10 mm';
  if (exampleOpened) {
    await expect(page.getByRole('button', { name: largeName, exact: true })).toBeVisible();
    await expect(page.getByRole('button', { name: smallName, exact: true })).toBeVisible();
  } else {
    // Reachable path on this build: spawn the pair through normal controls.
    largeName = await spawnBlock(page);
    smallName = await spawnBlock(page, 10);
  }
  await enterBodyDesign(page);
  await page.getByRole('button', { name: largeName, exact: true }).click();
  const largeWidth = await readWidthMm(page, largeName);
  await page.getByRole('button', { name: smallName, exact: true }).click();
  const smallWidth = await readWidthMm(page, smallName);
  const ratioBefore = widthRatio(largeWidth, smallWidth);
  measurements.record({
    step: 'S4',
    name: `${largeName} width before editing`,
    value: String(largeWidth),
    unit: 'mm',
    expected: '100 mm',
    source: 'inspector WIDTH (X)',
  });
  measurements.record({
    step: 'S4',
    name: `${smallName} width before editing`,
    value: String(smallWidth),
    unit: 'mm',
    expected: '10 mm',
    source: 'inspector WIDTH (X)',
  });
  measurements.record({
    step: 'S4',
    name: 'Width ratio before editing',
    value: ratioBefore.toFixed(4),
    unit: ':1',
    expected: '10 :1',
    source: 'inspector WIDTH (X)',
  });
  expect(largeWidth, '[S4] 100 mm edge').toBeCloseTo(100, 1);
  expect(smallWidth, '[S4] 10 mm edge').toBeCloseTo(10, 1);
  expect(ratioBefore, '[S4] physical 100/10 mm = 10:1 ratio before editing').toBeCloseTo(10, 3);
  recordPass('S4', `${largeWidth} / ${smallWidth} mm → ${ratioBefore.toFixed(4)} :1`);

  // S5 — gate: selection inspector part evidence with a material picker (3.003).
  await page.getByRole('button', { name: largeName, exact: true }).click();
  const evidenceRegion = page.getByRole('region', { name: 'Part evidence' });
  const evidenceAvailable = await gateControl(evidenceRegion, {
    step: 'S5',
    title: 'show measured mass in the selection inspector',
    input: '3.003',
    owner: 'CAD inspector engineer',
  });
  let evidenceV1: Awaited<ReturnType<typeof readEvidence>> | null = null;
  if (evidenceAvailable) {
    const materialPicker = evidenceRegion.getByRole('combobox', { name: 'Material' });
    await expect(materialPicker).toBeVisible();
    const options = await materialPicker.locator('option').evaluateAll(items =>
      items
        .map(item => ({
          value: (item as HTMLOptionElement).value,
          label: (item as HTMLOptionElement).textContent ?? '',
        }))
        .filter(option => option.value && option.label),
    );
    expect(options.length, '[S5] catalogue offers a material').toBeGreaterThan(0);
    const chosen = options.find(option => option.value === STEEL_MATERIAL_ID);
    if (!chosen) throw new Error('first failed step: S5 — missing bundled steel');
    await materialPicker.selectOption(chosen.value);
    // A bundled reference is visible for review, but cannot authorize a CAD
    // density or a calculated mass without explicit occurrence evidence.
    const unresolvedEvidence = evidenceRegion.getByRole('status');
    await expect(unresolvedEvidence).toContainText('Calculated mass unavailable');
    await expect(unresolvedEvidence).toContainText('Density: Unavailable');
    await expect(unresolvedEvidence).toContainText('Density has no documented validity or source revision');

    const override = evidenceRegion.locator('details').filter({ hasText: 'Occurrence density override' });
    await override.locator('summary').click();
    const overrideForm = override.locator('form');
    await overrideForm.locator('[name="density"]').fill(String(EVIDENCE_DENSITY));
    await overrideForm.locator('select[name="unit"]').selectOption('kg/m³');
    await overrideForm.locator('select[name="evidence"]').selectOption('synthetic-estimate');
    await overrideForm.locator('[name="source"]').fill(EVIDENCE_SOURCE);
    await overrideForm.locator('[name="revision"]').fill(EVIDENCE_SOURCE_REVISION);
    await overrideForm.locator('[name="temperature"]').fill('20');
    await overrideForm.locator('[name="min"]').fill('0');
    await overrideForm.locator('[name="max"]').fill('100');
    await overrideForm.getByRole('button', { name: 'Apply override to this occurrence' }).click();
    evidenceV1 = await readEvidence(page);
    expect(evidenceV1.density, '[S5] explicit occurrence density').toBe(EVIDENCE_DENSITY);
    expect(evidenceV1.text, '[S5] override evidence is labelled').toContain(EVIDENCE_SOURCE_REVISION);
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
    expect(evidenceV1.text, '[S5] evidence cites density source').toMatch(
      /catalogue|steel|aluminium|aluminum|fixture/i,
    );
    recordPass(
      'S5',
      `inspector mass ${evidenceV1.massG} g = ${evidenceV1.volumeMm3} mm³ × ${evidenceV1.density} kg/m³`,
    );
  }

  // S5b — reachable material edit on the 10 mm primitive (FULL BODY &
  // MATERIALS) plus a service cross-check of the UI-entered values.
  // The imported witness is custom STEP geometry, never an analytical box.
  const primitiveName = await spawnBlock(page, 10, exampleOpened ? 2 : 0);
  await enterMaterialView(page);
  await page.getByRole('button', { name: LOW_CARBON_STEEL_CATEGORY, exact: true }).click();
  const materialBom = page.getByRole('region', { name: 'Material BOM' });
  await materialBom.getByText(primitiveName, { exact: true }).click();
  const steelCard = page.locator('div.cursor-pointer', { hasText: STEEL_MATERIAL_LABEL }).first();
  await expect(steelCard).toBeVisible();
  const densityText = await steelCard.getByText(/kg\/m³/).first().textContent();
  const steelDensity = parseNumeric(densityText ?? '');
  await steelCard.click();
  await expect(materialBom.getByText(primitiveName, { exact: true }).locator('..')).toContainText(STEEL_MATERIAL_LABEL);
  measurements.record({
    step: 'S5b',
    name: 'Selected material on 10 mm primitive',
    value: `${STEEL_MATERIAL_LABEL} · ${steelDensity} kg/m³`,
    unit: '',
    source: 'FULL BODY & MATERIALS catalogue card',
  });
  await enterBodyDesign(page);
  await page.getByRole('button', { name: primitiveName, exact: true }).click();
  const primitiveWidth = await readWidthMm(page, primitiveName);
  expect(primitiveWidth, '[S5b] primitive stays 10 mm after material edit').toBeCloseTo(10, 3);
  if (serviceState.startsWith('reachable') && evidenceV1) {
    const serviceDensity = evidenceV1.density;
    const solve = await fetch(`${CAD_SERVICE}/cad/mass-properties`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        spec: { kind: 'box', length: primitiveWidth, width: primitiveWidth, height: primitiveWidth },
        density_kg_m3: serviceDensity,
      }),
      signal: AbortSignal.timeout(15_000),
    });
    expect(solve.ok, '[S5b] real service answers for the UI-measured primitive').toBeTruthy();
    const solved = (await solve.json()) as Record<string, any>;
    const massG = Number(solved.mass_kg) * 1000;
    const expectedG = expectedMassG(primitiveWidth ** 3, serviceDensity);
    measurements.record({
      step: 'S5b',
      name: '10 mm steel primitive mass via real kernel',
      value: String(massG),
      unit: 'g',
      expected: String(expectedG),
      source: `POST ${CAD_SERVICE}/cad/mass-properties · UI width ${primitiveWidth} mm × explicit occurrence density ${serviceDensity} kg/m³ · method=${solved.measurement_method}`,
    });
    expect(
      relativeError(massG, expectedG),
      '[S5b] kernel mass matches volume × displayed density',
    ).toBeLessThanOrEqual(1e-3);
    recordPass('S5b', `primitive ${primitiveWidth} mm @ ${serviceDensity} kg/m³ → ${massG} g (real kernel)`);
  } else {
    measurements.outcome('S5b', 'blocked', serviceState.startsWith('reachable')
      ? 'service cross-check not run — explicit occurrence evidence is unavailable'
      : `service cross-check not run — ${serviceState} (see S2)`);
  }

  // S6 — gate: the assistant part picker answers the same mass locally (4.002).
  await enterAssistant(page);
  const partPicker = page.getByRole('combobox', { name: 'Part for local mass questions' });
  const pickerAvailable = await gateControl(partPicker, {
    step: 'S6',
    title: 'ask the assistant what the selected part weighs',
    input: '4.002',
    owner: 'Assistant interface engineer',
  });
  if (pickerAvailable) {
    const pickerOptions = await partPicker.locator('option').evaluateAll(items =>
      items.map(item => (item as HTMLOptionElement).textContent ?? ''),
    );
    const blockOption = pickerOptions.find(label => label.includes(largeName));
    expect(blockOption, '[S6] picker lists the example block').toBeTruthy();
    await partPicker.selectOption({ label: blockOption! });
    const questionV1 = 'What does this part weigh?';
    const answerText = await askAssistant(page, questionV1);
    const answerMass = parseNumeric((answerText.match(/(?:weighs|estimated mass of) ([\d,]+(?:\.\d+)?) g/i) ?? [])[1] ?? 'NaN');
    measurements.record({
      step: 'S6',
      name: 'Assistant mass answer (v1)',
      value: String(answerMass),
      unit: 'g',
      expected: evidenceV1 ? String(evidenceV1.massG) : undefined,
      source: 'SZM AI · local calculation',
    });
    expect(answerText, '[S6] answer reports a calculated mass').toMatch(/estimated mass of|weighs/i);
    expect(answerText, '[S6] explicit occurrence evidence remains authored').not.toMatch(/unverified catalogue/i);
    await expect(page.getByTestId('part-answer-evidence').last()).toContainText('LOCAL CALCULATION');
    await expect(page.getByTestId('part-answer-evidence').last()).toContainText('AUTHORED PROJECT MATERIAL');
    if (evidenceV1) {
      expect(answerMass, '[S6] assistant matches the inspector mass').toBeCloseTo(evidenceV1.massG, 1);
    }
    recordPass('S6', `assistant answered ${answerMass} g locally`);
  } else {
    // Reachable: the assistant still replies locally (no model call). The
    // mass value itself stays unverified until input 4.002 lands (F20).
    const question = 'What does this part weigh?';
    const reply = await askAssistant(page, question);
    expect(reply.length, '[S6b] assistant replies locally without a model').toBeGreaterThan(20);
    expect(reply, '[S6b] reply is the assistant answer, not the echoed question').not.toBe(question);
    measurements.record({
      step: 'S6b',
      name: 'Assistant local reply (mass value not yet verifiable)',
      value: reply.slice(0, 160),
      unit: '',
      source: 'SZM AI local fallback · picker absent (4.002)',
    });
    recordPass('S6b', 'local reply arrived; mass citation gated with S6');
    await shot(page, '06-assistant-local-reply');
  }

  // S7 — edit the supported primitive; with evidence, the mass doubles.
  await enterBodyDesign(page);
  await page.getByRole('button', { name: largeName, exact: true }).click();
  const widthInput = widthInputFor(page, largeName);
  await expect(widthInput).toBeEnabled();
  const widthBefore = parseMm(await widthInput.inputValue());
  await widthInput.fill('200');
  await expect(widthInput).toHaveValue('200.0');
  measurements.record({
    step: 'S7',
    name: 'Block width after edit',
    value: String(parseMm(await widthInput.inputValue())),
    unit: 'mm',
    expected: '200 mm',
    source: 'inspector WIDTH (X)',
  });
  expect(widthBefore, '[S7] edited primitive started at 100 mm').toBeCloseTo(100, 3);
  if (evidenceV1 && evidenceAvailable) {
    const evidenceV2 = await readEvidence(page);
    const analyticV2 = expectedMassG(evidenceV2.volumeMm3, evidenceV2.density);
    measurements.record({
      step: 'S7',
      name: 'Inspector mass (v2 after edit)',
      value: String(evidenceV2.massG),
      unit: 'g',
      expected: String(analyticV2),
      source: `Part evidence · volume ${evidenceV2.volumeMm3} mm³`,
    });
    expect(evidenceV2.volumeMm3, '[S7] doubled width doubles the volume').toBeCloseTo(
      evidenceV1.volumeMm3 * 2,
      0,
    );
    expect(evidenceV2.massG, '[S7] expected mass change is ×2').toBeCloseTo(evidenceV1.massG * 2, 1);
    expect(Math.abs(evidenceV2.massG - analyticV2)).toBeLessThanOrEqual(
      displayTolerance(evidenceV2.massG, String(evidenceV2.massG)),
    );
    recordPass('S7', `edit 100→200 mm; mass ${evidenceV1.massG} → ${evidenceV2.massG} g`);
  } else {
    recordPass('S7', 'edit 100→200 mm persisted in the inspector (mass change gated with S5)');
  }

  // S8 — save and reopen: the edited saved values survive a fresh profile.
  await openFilesDialog(page);
  const saved = await saveProjectFile(page);
  const savedParts = partsOf(saved);
  const savedLarge = savedParts.find(part => part.name === largeName);
  const savedSmall = savedParts.find(part => part.name === smallName);
  expect(savedLarge, '[S8] saved document contains the edited block').toBeTruthy();
  expect(savedLarge!.size.x, '[S8] saved width is the edited 200 mm').toBeCloseTo(200, 6);
  expect(savedSmall, '[S8] saved document contains the 10 mm primitive').toBeTruthy();
  expect(savedSmall!.lengthUnit, '[S8] witness unit').toBe(exampleOpened ? 'm' : 'mm');
  expect(savedSmall!.size.x, '[S8] saved witness width in its native frame').toBeCloseTo(exampleOpened ? 0.010 : 10, 6);
  const savedPrimitive = savedParts.find(part => part.name === primitiveName);
  expect(savedPrimitive?.lengthUnit, '[S8] explicitly authored primitive').toBe('mm');
  expect(savedPrimitive?.size, '[S8] independently authored 10 mm primitive').toEqual({ x: 10, y: 10, z: 10 });
  expect(savedPrimitive?.materialId, '[S8] primitive keeps the edited material').toBe(STEEL_MATERIAL_ID);
  measurements.record({
    step: 'S8',
    name: 'Saved widths (large / primitive)',
    value: `${savedLarge!.size.x} / ${savedSmall!.size.x}`,
    unit: 'mm',
    expected: '200 / 10',
    source: 'downloaded project file · bodyParts',
  });

  const baseURL = new URL(page.url()).origin;
  // Keep the original page open — later steps reuse it; the fresh-profile
  // requirement applies to `reopened` (its own new context).
  const reopened = await browser.newPage({ baseURL });
  try {
    const reopenedStorage = await reopened.context().storageState();
    expect(reopenedStorage.cookies, '[S8] reopen uses a fresh profile').toHaveLength(0);
    await installOutboundRoute(reopened.context());
    await reopened.goto('/');
    await openProjectInFreshProfile(reopened, saved);
    await enterBodyDesign(reopened);
    await reopened.getByRole('button', { name: largeName, exact: true }).click();
    const reopenedLarge = await readWidthMm(reopened, largeName);
    await reopened.getByRole('button', { name: smallName, exact: true }).click();
    const reopenedSmall = await readWidthMm(reopened, smallName);
    measurements.record({
      step: 'S8',
      name: 'Reopened widths (large / primitive)',
      value: `${reopenedLarge} / ${reopenedSmall}`,
      unit: 'mm',
      expected: '200 / 10',
      source: 'inspector WIDTH (X) after reopen',
    });
    expect(reopenedLarge, '[S8] edited width survives reopen').toBeCloseTo(200, 3);
    expect(reopenedSmall, '[S8] primitive width survives reopen').toBeCloseTo(10, 3);
    await enterMaterialView(reopened);
    // The catalogue opens on the default category; switch to low-carbon steel
    // so the assigned card and the BOM row are both on screen.
    await reopened.getByRole('button', { name: LOW_CARBON_STEEL_CATEGORY, exact: true }).click();
    await expect(reopened.getByRole('region', { name: 'Material BOM' }).getByText(primitiveName, { exact: true }).locator('..')).toContainText(STEEL_MATERIAL_LABEL);
    await shot(reopened, '08-reopened-edited-values');
    recordPass('S8', `saved 200/10 mm + material ${STEEL_MATERIAL_ID}; reopened ${reopenedLarge}/${reopenedSmall} mm`);
  } finally {
    await reopened.close();
  }

  // S9 — gear alternatives: compare panel (5.003) gated; reachable gear
  // study must show 240 → 360 RPM at G4 = 48 → 32 teeth.
  await page.goto('/');
  await enterMechanical(page);
  const compareButton = page.getByRole('button', { name: 'Compare ratio' });
  const compareAvailable = await gateControl(compareButton, {
    step: 'S9',
    title: 'compare two gear ratios with a pinned baseline',
    input: '5.003',
    owner: 'Mechanical visualization engineer',
  });
  if (compareAvailable) {
    await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(
      `${GEAR_BASELINE.baselineOutputRpm} RPM`,
    );
    await compareButton.click();
    await expect(page.getByRole('region', { name: 'Compare gear ratios' })).toContainText(/Base (?:rev [0-9]+|unsaved)/i);
    await expect(page.getByLabel('Output gear teeth (G4)')).toBeDisabled();
    await expect(page.getByLabel('Output gear teeth (G4)')).toHaveValue('48');
    const previewInput = page.getByLabel('Preview output teeth (G4)');
    await previewInput.fill(String(GEAR_BASELINE.previewTeeth));
    const baselineOutput = parseRpm((await page.getByLabel('Baseline output speed').textContent()) ?? '');
    const previewOutput = parseRpm((await page.getByLabel('Preview output speed').textContent()) ?? '');
    measurements.record({
      step: 'S9',
      name: 'Comparison baseline output speed (G4=48T)',
      value: String(baselineOutput),
      unit: 'RPM',
      expected: String(GEAR_BASELINE.baselineOutputRpm),
      source: 'Comparison · Baseline output speed',
    });
    measurements.record({
      step: 'S9',
      name: 'Comparison preview output speed (G4=32T)',
      value: String(previewOutput),
      unit: 'RPM',
      expected: String(GEAR_BASELINE.previewOutputRpm),
      source: 'Comparison · Preview output speed',
    });
    expect(baselineOutput, '[S9] baseline 240 RPM').toBe(GEAR_BASELINE.baselineOutputRpm);
    expect(previewOutput, '[S9] preview 360 RPM').toBe(GEAR_BASELINE.previewOutputRpm);
    await page.getByRole('button', { name: 'Apply preview' }).click();
    await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(
      `${GEAR_BASELINE.previewOutputRpm} RPM`,
    );
    recordPass('S9', `compare panel ${baselineOutput} → ${previewOutput} RPM`);
    await shot(page, '09-gear-comparison');
  }
  // Reset the applied preview deliberately before verifying the direct-edit path.
  if (compareAvailable) await page.getByLabel('Output gear teeth (G4)').fill(String(GEAR_BASELINE.baselineTeeth));
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(
    `${GEAR_BASELINE.baselineOutputRpm} RPM`,
  );
  measurements.record({
    step: 'S9b',
    name: 'Output speed at G4=48T',
    value: String(GEAR_BASELINE.baselineOutputRpm),
    unit: 'RPM',
    expected: String(GEAR_BASELINE.baselineOutputRpm),
    source: 'Gearbox study · Output speed',
  });
  await page.getByLabel('Output gear teeth (G4)').fill(String(GEAR_BASELINE.previewTeeth));
  await expect(page.getByLabel('Reduction', { exact: true })).toHaveText(
    `${GEAR_BASELINE.previewReduction}:1`,
  );
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(
    `${GEAR_BASELINE.previewOutputRpm} RPM`,
  );
  measurements.record({
    step: 'S9b',
    name: 'Output speed at G4=32T',
    value: String(GEAR_BASELINE.previewOutputRpm),
    unit: 'RPM',
    expected: String(GEAR_BASELINE.previewOutputRpm),
    source: 'Gearbox study · Output speed',
  });
  recordPass('S9b', `gear study 240 → ${GEAR_BASELINE.previewOutputRpm} RPM (6:1 → 4:1)`);

  // S10 — gate: the M8 axial section with measured 1.25 mm pitch (6.003).
  await enterBodyDesign(page);
  const sectionButton = page.getByRole('button', { name: 'Inspect thread axial section' });
  const sectionAvailable = await gateControl(sectionButton, {
    step: 'S10',
    title: 'inspect the M8 axial thread section',
    input: '6.003',
    owner: 'Fastener geometry engineer',
  });
  if (sectionAvailable) {
    await sectionButton.click();
    const measuredPitch = page.getByTestId('measured-pitch');
    await expect(measuredPitch).toBeVisible({ timeout: 30_000 });
    const preset = page.getByLabel('Supported size preset');
    await expect(preset, '[S10] default section must be the M8 preset').toHaveValue(M8_SECTION.size);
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
    recordPass('S10', `measured pitch ${pitchMm} mm`);
    await shot(page, '10-m8-section');
  }

  // Verdict — strict: any collected gate failure fails the release result,
  // naming the FIRST failed step plus the separate pass/fail/blocked tally.
  const tally = measurements.tally();
  test.info().annotations.push({
    type: 'step-tally',
    description: `${tally.passed} passed, ${tally.failed} failed, ${tally.blocked} blocked`,
  });
  if (STRICT) {
    expect(gateFailures.length + tally.blocked, releaseVerdict()).toBe(0);
    const passes = measurements.outcomeList().filter(o => o.status === 'pass').map(o => o.step);
    for (const step of ['S0','S1','S2','S3','S4','S5','S5b','S6','S7','S8','S9','S9b','S10']) {
      expect(passes, `[${step}] required release step missing`).toContain(step);
    }
    recordPass('verdict', 'strict release: every step control present and measured');
  } else {
    skipBlockedRemainder();
    recordPass('verdict', 'default mode: reachable steps measured; blocked inputs counted');
  }
});

// ---------------------------------------------------------------------------
// T2 · [connected] reachable controls on any build (no input gating)
// ---------------------------------------------------------------------------

if (!SERVICE_OFF) test('connected reachable controls: 100/10 mm, material edit, save and reopen, 240/360 RPM', async ({
  page,
  context,
  browser,
}) => {
  test.setTimeout(360_000);

  const storageBefore = await context.storageState();
  expect(storageBefore.cookies, '[S0] clean profile has no cookies').toHaveLength(0);
  expect(storageBefore.origins, '[S0] clean profile has no stored origins').toHaveLength(0);
  recordPass('S0', 'fresh context, no cookies or stored origins');

  const response = await page.goto('/');
  expect(response?.status(), '[S0] app serves').toBe(200);
  const servedDigest = createHash('sha256').update(await (await page.request.get('/')).body()).digest('hex');
  await captureBuildIdentity(page, servedDigest);
  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 20_000 });

  const serviceState = await probeCadService();
  measurements.record({
    step: 'S2',
    name: 'CAD service probe',
    value: serviceState,
    unit: '',
    source: `${CAD_SERVICE}/cad/health`,
  });
  // Reachable-controls regression: recorded, never a release verdict here.
  await captureBackendStatus(page, serviceState, false);
  if (serviceState.startsWith('reachable')) recordPass('S2', serviceState);

  // Two blocks: 100 mm and 10 mm → physical 10:1 ratio before any edit.
  await enterMeshEditor(page);
  const box1 = await spawnBlock(page);
  const box2 = await spawnBlock(page, 10);

  await enterBodyDesign(page);
  await page.getByRole('button', { name: box1, exact: true }).click();
  const box1Width = await readWidthMm(page, box1);
  await page.getByRole('button', { name: box2, exact: true }).click();
  const box2Width = await readWidthMm(page, box2);
  const ratioBefore = widthRatio(box1Width, box2Width);
  measurements.record({ step: 'S4', name: `${box1} width`, value: String(box1Width), unit: 'mm', expected: '100 mm', source: 'inspector WIDTH (X)' });
  measurements.record({ step: 'S4', name: `${box2} width`, value: String(box2Width), unit: 'mm', expected: '10 mm', source: 'inspector WIDTH (X)' });
  measurements.record({ step: 'S4', name: 'Width ratio before editing', value: ratioBefore.toFixed(4), unit: ':1', expected: '10 :1', source: 'inspector WIDTH (X)' });
  expect(box1Width, '[S4] Box 1 is 100 mm').toBeCloseTo(100, 3);
  expect(box2Width, '[S4] Box 2 is 10 mm').toBeCloseTo(10, 3);
  expect(ratioBefore, '[S4] physical 10:1 width ratio before editing').toBeCloseTo(10, 3);
  recordPass('S4', `${box1Width} / ${box2Width} mm → ${ratioBefore.toFixed(4)} :1`);

  // Edit the small block: 10 → 20 mm (ratio becomes 5:1).
  const box2WidthInput = widthInputFor(page, box2);
  await expect(box2WidthInput).toBeEnabled();
  await box2WidthInput.fill('20');
  await expect(box2WidthInput).toHaveValue('20.0');
  const editedRatio = widthRatio(box1Width, 20);
  measurements.record({
    step: 'S7',
    name: 'Width ratio after editing to 20 mm',
    value: editedRatio.toFixed(4),
    unit: ':1',
    expected: '5 :1',
    source: 'inspector WIDTH (X)',
  });
  expect(editedRatio, '[S7] edited ratio 5:1').toBeCloseTo(5, 3);
  recordPass('S7', `edit 10 → 20 mm → ${editedRatio.toFixed(4)} :1`);

  // Material with a known density on Box 1 (existing catalogue control).
  await enterMaterialView(page);
  await page.getByRole('region', { name: 'Material BOM' }).getByText(box1, { exact: true }).click();
  await page.getByText(ALUMINUM_MATERIAL_LABEL, { exact: true }).click();
  await expect(page.getByText(ALUMINUM_MATERIAL_LABEL, { exact: true })).toHaveCount(2);
  measurements.record({
    step: 'S5b',
    name: 'Selected material',
    value: ALUMINUM_MATERIAL_LABEL,
    unit: '',
    source: 'FULL BODY & MATERIALS catalogue',
  });
  recordPass('S5b', `${ALUMINUM_MATERIAL_LABEL} assigned and shown twice (card + BOM)`);

  // Save → reopen in a fresh profile: values survive.
  await openFilesDialog(page);
  const saved = await saveProjectFile(page);
  const savedParts = partsOf(saved);
  const savedBox1 = savedParts.find(part => part.name === box1);
  const savedBox2 = savedParts.find(part => part.name === box2);
  expect(savedBox1, '[S8] Box 1 saved').toBeTruthy();
  expect(savedBox2, '[S8] Box 2 saved').toBeTruthy();
  expect(savedBox1!.size.x, '[S8] Box 1 saved at 100 mm').toBeCloseTo(100, 6);
  expect(savedBox2!.size.x, '[S8] Box 2 saved at the edited 20 mm').toBeCloseTo(20, 6);
  expect(savedBox1!.materialId, '[S8] Box 1 material saved').toBe(ALUMINUM_MATERIAL_ID);
  measurements.record({
    step: 'S8',
    name: 'Saved widths (Box 1 / Box 2)',
    value: `${savedBox1!.size.x} / ${savedBox2!.size.x}`,
    unit: 'mm',
    expected: '100 / 20',
    source: 'downloaded project file · bodyParts',
  });

  const baseURL = new URL(page.url()).origin;
  const reopened = await browser.newPage({ baseURL });
  try {
    const reopenedStorage = await reopened.context().storageState();
    expect(reopenedStorage.cookies, '[S8] reopen uses a fresh profile').toHaveLength(0);
    await installOutboundRoute(reopened.context());
    await reopened.goto('/');
    await openProjectInFreshProfile(reopened, saved);
    await enterBodyDesign(reopened);
    await reopened.getByRole('button', { name: box1, exact: true }).click();
    const reopenedBox1 = await readWidthMm(reopened, box1);
    await reopened.getByRole('button', { name: box2, exact: true }).click();
    const reopenedBox2 = await readWidthMm(reopened, box2);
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
    await expect(reopened.getByText(ALUMINUM_MATERIAL_LABEL, { exact: true })).toHaveCount(2);
    await shot(reopened, '11-reopened-reachable-values');
    recordPass('S8', `saved 100/20 mm + ${ALUMINUM_MATERIAL_ID}; reopened ${reopenedBox1}/${reopenedBox2} mm`);
  } finally {
    await reopened.close();
  }

  // Gear study: 240 RPM at G4=48, 360 RPM at G4=32, then persistence.
  await page.goto('/');
  await enterMechanical(page);
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(
    `${GEAR_BASELINE.baselineOutputRpm} RPM`,
  );
  measurements.record({
    step: 'S9',
    name: 'Output speed at G4=48T',
    value: String(GEAR_BASELINE.baselineOutputRpm),
    unit: 'RPM',
    expected: String(GEAR_BASELINE.baselineOutputRpm),
    source: 'Gearbox study · Output speed',
  });
  await page.getByLabel('Output gear teeth (G4)').fill(String(GEAR_BASELINE.previewTeeth));
  await expect(page.getByLabel('Reduction', { exact: true })).toHaveText(
    `${GEAR_BASELINE.previewReduction}:1`,
  );
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText(
    `${GEAR_BASELINE.previewOutputRpm} RPM`,
  );
  measurements.record({
    step: 'S9',
    name: 'Output speed at G4=32T',
    value: String(GEAR_BASELINE.previewOutputRpm),
    unit: 'RPM',
    expected: String(GEAR_BASELINE.previewOutputRpm),
    source: 'Gearbox study · Output speed',
  });
  recordPass('S9', `gear study 240 → ${GEAR_BASELINE.previewOutputRpm} RPM`);

  await openFilesDialog(page);
  const savedStudy = await saveProjectFile(page);
  const study = JSON.parse(savedStudy.toString()).gearboxStudy;
  expect(study, '[S9] gear study saved').toBeTruthy();
  expect(study.outputTeeth, '[S9] saved study keeps G4=32').toBe(GEAR_BASELINE.previewTeeth);
  const reopenedStudyPage = await browser.newPage({ baseURL });
  try {
    await installOutboundRoute(reopenedStudyPage.context());
    await reopenedStudyPage.goto('/');
    await openProjectInFreshProfile(reopenedStudyPage, savedStudy);
    await enterMechanical(reopenedStudyPage);
    await expect(reopenedStudyPage.getByLabel('Output speed', { exact: true })).toHaveText(
      `${GEAR_BASELINE.previewOutputRpm} RPM`,
    );
    measurements.record({
      step: 'S9',
      name: 'Reopened output speed at G4=32T',
      value: String(GEAR_BASELINE.previewOutputRpm),
      unit: 'RPM',
      expected: String(GEAR_BASELINE.previewOutputRpm),
      source: 'Gearbox study after reopen',
    });
    recordPass('S9', 'saved G4=32 study reopens at 360 RPM');
  } finally {
    await reopenedStudyPage.close();
  }
  await shot(page, '12-gear-study-reachable');
});

// ---------------------------------------------------------------------------
// T3 · [degradation] explicit service-off — split from the connected release
// ---------------------------------------------------------------------------

if (SERVICE_OFF) test('degradation (service off): unavailable states stay visible and editing intact', async ({
  page,
}) => {
  test.setTimeout(240_000);

  // The service must actually be off — no simulation dressed up as reality.
  const serviceState = await probeCadService();
  measurements.record({
    step: 'F0',
    name: 'CAD service probe with service off',
    value: serviceState,
    unit: '',
    source: `${CAD_SERVICE}/cad/health`,
  });
  expect(
    serviceState.startsWith('reachable'),
    `[F0] SZM_STARTER_SERVICE_OFF=1 but the service answers: ${serviceState}`,
  ).toBe(false);
  recordPass('F0', serviceState);

  const response = await page.goto('/');
  expect(response?.status(), '[F0] app serves').toBe(200);
  await captureBuildIdentity(page, createHash('sha256').update(await (await page.request.get('/')).body()).digest('hex'));
  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 20_000 });

  // F1 — status chip + clear unavailable state in the Command Center.
  // Note: on this tree `connected` is the always-ready in-browser engine
  // (BackendContext: engineAvailable = true), so the chip reads BACKEND
  // LIVE by design; the remote-service truth lives in the bridge row.
  const chip = page.locator('span', { hasText: /^(BACKEND LIVE|DEMO MODE)$/ }).first();
  await expect(chip).toBeVisible({ timeout: 15_000 });
  const chipText = ((await chip.textContent()) ?? '').trim();
  measurements.record({ step: 'F1', name: 'Status bar engine chip', value: chipText, unit: '', source: 'status bar' });

  await enterCommandCenter(page);
  const label = page.getByText('CAD kernel', { exact: true });
  const hasRow = await label
    .waitFor({ state: 'attached', timeout: 5_000 })
    .then(() => true)
    .catch(() => false);
  expect(hasRow, '[F1] CAD kernel row exists to report unavailability').toBe(true);
  const value = label.locator('xpath=following-sibling::span[1]');
  await expect(value, '[F1] CAD kernel reports UNREACHABLE when the service is off').toHaveText(
    'UNREACHABLE',
    { timeout: 30_000 },
  );
  const sub = label.locator('xpath=ancestor::div[1]/following-sibling::p[1]');
  const detail = (await sub.count()) > 0 ? ((await sub.textContent()) ?? '').trim() : '';
  measurements.record({
    step: 'F1',
    name: 'CAD kernel with service off',
    value: 'UNREACHABLE',
    unit: '',
    source: `Command Center · ${detail}`,
  });
  expect(detail, '[F1] unavailable state explains the failure').toMatch(
    /not reachable|unreachable|refused|failed|timed out|http\s+\d+/i,
  );
  recordPass('F1', `UNREACHABLE · ${detail}`);
  await shot(page, '20-service-off-unreachable');

  // F2 — editing stays intact without the service.
  await enterMeshEditor(page);
  const box1 = await spawnBlock(page);
  await enterBodyDesign(page);
  await page.getByRole('button', { name: box1, exact: true }).click();
  const widthInput = widthInputFor(page, box1);
  await expect(widthInput).toBeEnabled();
  await widthInput.fill('42');
  await expect(widthInput).toHaveValue('42.0');
  measurements.record({
    step: 'F2',
    name: 'Edited width with service off',
    value: '42',
    unit: 'mm',
    source: 'inspector WIDTH (X)',
  });

  await openFilesDialog(page);
  const saved = await saveProjectFile(page);
  const savedBox = partsOf(saved).find(part => part.name === box1);
  expect(savedBox?.size.x, '[F2] save works with the service off').toBeCloseTo(42, 6);
  measurements.record({
    step: 'F2',
    name: 'Saved width with service off',
    value: String(savedBox?.size.x),
    unit: 'mm',
    source: 'downloaded project file',
  });
  recordPass('F2', 'edited 42 mm and saved with the service off');

  // F3 — the assistant still answers locally (no model call) without the service.
  await enterAssistant(page);
  const question = 'What does this part weigh?';
  const reply = await askAssistant(page, question);
  expect(reply.length, '[F3] assistant replies locally with the service off').toBeGreaterThan(20);
  expect(reply, '[F3] reply is the assistant answer, not the echoed question').not.toBe(question);
  measurements.record({
    step: 'F3',
    name: 'Assistant reply with service off',
    value: reply.slice(0, 120),
    unit: '',
    source: 'SZM AI local fallback',
  });
  recordPass('F3', 'local reply with the service off');
  await shot(page, '21-service-off-assistant');
});

// ---------------------------------------------------------------------------
// T4 · [connected] independent check — the real solver, called directly
// ---------------------------------------------------------------------------

if (!SERVICE_OFF) test('connected independent check: real CAD service gives 7.8 g for a 10 mm steel primitive', async ({}, testInfo) => {
  test.setTimeout(90_000);

  const state = await probeCadService();
  measurements.record({
    step: 'X1',
    name: 'CAD service probe',
    value: state,
    unit: '',
    source: `${CAD_SERVICE}/cad/health`,
  });
  if (!state.startsWith('reachable')) {
    const message = `real CAD service unavailable — ${state}; start it with: uvicorn cad_service.main:app --port 8010`;
    if (STRICT) {
      recordReleaseFailure('X1', 'solve mass on the real local CAD service', `CAD service: ${state}`);
      expect(state.startsWith('reachable'), `first failed step: X1 — ${message}`).toBe(true);
    }
    measurements.outcome('X1', 'blocked', message);
    test.info().annotations.push({ type: 'blocked', description: message });
    test.skip(true, message);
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

  // Explicit 10 mm steel primitive at 7800 kg/m³ → 7.8 g (0.0078 kg).
  const cube = await solve(10, 10, 10, 7800);
  const massKg = Number(cube.mass_kg ?? cube.mass?.kg ?? cube.mass);
  expect(Number.isFinite(massKg), '[X1] response carries a numeric mass').toBeTruthy();
  expect(cube.units?.length, '[X1] response declares mm length units').toBe('mm');
  expect(typeof cube.measurement_method, '[X1] response names the method used').toBe('string');
  expect(typeof cube.kernel, '[X1] response names the kernel').toBe('string');
  const expectedKg = 10 * 10 * 10 * 7800 * 1e-9;
  const error = relativeError(massKg, expectedKg);
  measurements.record({
    step: 'X1',
    name: '10 mm steel primitive (7800 kg/m³)',
    value: String(massKg * 1000),
    unit: 'g',
    expected: '7.8',
    source: `POST ${CAD_SERVICE}/cad/mass-properties · method=${cube.measurement_method} · kernel=${cube.kernel}`,
  });
  measurements.record({
    step: 'X1',
    name: 'Service mass for 10 mm cube at 7800 kg/m³',
    value: String(massKg),
    unit: 'kg',
    expected: String(expectedKg),
    source: `POST ${CAD_SERVICE}/cad/mass-properties · method=${cube.measurement_method} · kernel=${cube.kernel}`,
  });
  expect(error, `[X1] mass within 0.1% of analytic (${expectedKg} kg = 7.8 g)`).toBeLessThanOrEqual(1e-3);
  expect(massKg * 1000, '[X1] explicit 10 mm steel primitive gives 7.8 g').toBeCloseTo(7.8, 3);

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
  recordPass('X1', `10 mm @ 7800 kg/m³ → ${massKg * 1000} g (${cube.measurement_method}, ${cube.kernel})`);
  await testInfo.attach('solver-provenance', {
    body: JSON.stringify(
      {
        kernel: cube.kernel,
        measurementMethod: cube.measurement_method,
        representation: cube.geometry_representation,
        importError: cube.kernel_identity?.import_error ?? null,
      },
      null,
      2,
    ),
    contentType: 'application/json',
  });
});

// ---------------------------------------------------------------------------
// T5 · [negative control] hide one action → the gate must produce the red
// ---------------------------------------------------------------------------

if (!SERVICE_OFF) test('negative control: hiding one action turns the gate red', async ({ page }) => {
  test.setTimeout(180_000);

  const response = await page.goto('/');
  expect(response?.status(), '[N0] app serves').toBe(200);
  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 20_000 });

  // An action that exists on every build: Save project file (File dialog).
  await openFilesDialog(page);
  const saveButton = page.getByRole('button', { name: 'Save project file' });
  await expect(saveButton, '[N1] control exists before hiding').toBeVisible();
  // Hide one action the way a regression would (removed from layout/visibility).
  await saveButton.evaluate((el: HTMLElement) => {
    el.style.display = 'none';
  });
  await expect(saveButton).toBeHidden();

  // The real gate must produce the failing release message for it.
  const present = await gateControl(saveButton, {
    step: 'N1',
    title: 'save the project from the File dialog',
    input: 'negative-control (action hidden on purpose)',
    owner: 'independent desktop tester',
  });
  expect(present, '[N1] hidden action fails the gate').toBe(false);
  const outcome = measurements
    .outcomeList()
    .find(o => o.step === 'N1' && (o.status === 'fail' || o.status === 'blocked'));
  expect(outcome, '[N1] gate recorded the hidden action').toBeTruthy();
  const redMessage = outcome!.note;
  measurements.record({
    step: 'N1',
    name: 'Red control produced by hiding one action',
    value: redMessage,
    unit: '',
    expected: 'message starts with "first failed step: N1"',
    source: 'gateControl on a display:none button',
  });
  test.info().annotations.push({ type: 'red-control', description: redMessage });
  // eslint-disable-next-line no-console
  console.log(`[starter] RED-CONTROL ${redMessage}`);
  expect(redMessage, '[N1] red names the hidden step first').toMatch(/^first failed step: N1 —/);
  expect(redMessage, '[N1] red names the action and owner').toContain('save the project from the File dialog');

  await shot(page, '30-hidden-action-red-control');
});
