// 11.020 · browser replay evidence — appearance / engineering separation.
// Committed as docs/reports/11.020/browser-evidence.mjs; run it OUTSIDE the
// repository (it is evidence of method, not a product test) from "new ui" so
// `playwright` resolves from node_modules:
//   LD_LIBRARY_PATH=/tmp/al2023/lib SZM_CHROMIUM_PATH=/tmp/chromium \
//   SZM_EVIDENCE_DIR=/tmp/evidence11020 node <this-file>
// Env: SZM_BASE_URL (default http://127.0.0.1:3000), SZM_CHROMIUM_PATH,
// SZM_EVIDENCE_DIR. Chromium comes from npm @sparticuz/chromium@138.0.2
// (MIT) extracted to /tmp/chromium with its AL2023 libs at /tmp/al2023/lib —
// the Playwright CDN is unreachable from this sandbox.
// Reuse pins (MIT): playwright page.ts·locator @ bc164873 L770,
// tracing.ts·start @ bc164873 L48.
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

// Resolve playwright from the current working directory ("new ui"), since this
// script itself lives outside the repository.
const require = createRequire(path.join(process.cwd(), 'noop.cjs'));
const { chromium } = require('playwright');

const BASE = process.env.SZM_BASE_URL ?? 'http://127.0.0.1:3000';
const EXEC = process.env.SZM_CHROMIUM_PATH ?? '/tmp/chromium';
const OUT = process.env.SZM_EVIDENCE_DIR ?? '/tmp/evidence11020';
fs.mkdirSync(OUT, { recursive: true });

const TEXT_IDS = [
  'appearance-id', 'appearance-provider', 'appearance-package', 'appearance-revision',
  'appearance-base-color', 'appearance-roughness', 'appearance-metalness',
  'appearance-normal-convention', 'appearance-rights', 'appearance-preview-eligible',
  'appearance-source', 'material-id', 'material-revision', 'density',
  'cube-edge', 'cube-mass', 'mass-status', 'mass-reason', 'mass-source', 'binding',
];
const SLOTS = ['baseColor', 'roughness', 'metalness', 'normal'];

const results = {
  task: '11.020',
  baseUrl: BASE,
  startedAt: new Date().toISOString(),
  chromiumVersion: null,
  states: {},
  assertions: [],
  consoleErrors: [],
};

function assert(name, ok, observed) {
  results.assertions.push({ name, ok: !!ok, observed: observed ?? null });
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${observed ? ` :: ${observed}` : ''}`);
}

async function readState(page) {
  const state = { text: {}, maps: {} };
  for (const id of TEXT_IDS) {
    const loc = page.locator(`[data-testid="${id}"]`);
    state.text[id] = (await loc.count()) ? await loc.first().innerText() : null;
  }
  for (const slot of SLOTS) {
    state.maps[slot] = {
      fallback: await page.locator(`[data-testid="map-fallback-${slot}"]`).count(),
      image: await page.locator(`[data-testid="map-image-${slot}"]`).count(),
      status: await page.locator(`[data-testid="map-status-${slot}"]`).first().innerText().catch(() => null),
    };
  }
  state.appearancePanelText = await page.locator('[data-testid="appearance-panel"]').innerText();
  state.engineeringPanelText = await page.locator('[data-testid="engineering-panel"]').innerText();
  state.appearanceSelected = await page
    .locator('[data-testid="appearance-option-surface-owned-steel-brushed"]')
    .getAttribute('aria-selected');
  state.providerSelected = await page
    .locator('[data-testid="appearance-option-surface-provider-nvidia-physicalai-metal"]')
    .getAttribute('aria-selected');
  return state;
}

const browser = await chromium.launch({ executablePath: EXEC, headless: true });
results.chromiumVersion = browser.version();
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
// Pin: tracing.ts·start @ bc164873 L48 (MIT).
await context.tracing.start({ screenshots: true, snapshots: true });
const page = await context.newPage();
page.on('pageerror', (e) => results.consoleErrors.push(`pageerror: ${e}`));
page.on('console', (m) => { if (m.type() === 'error') results.consoleErrors.push(`console: ${m.text()}`); });

// Navigate: top bar → TOOLS & AI → KNOWLEDGE → Knowledge workspace (MATERIALS tab) →
// Material Library detail pane → registered <SurfaceSample />.
await page.goto(BASE, { waitUntil: 'domcontentloaded' });
await page.getByRole('button', { name: 'TOOLS & AI' }).click();
await page.getByRole('button', { name: 'KNOWLEDGE', exact: true }).click();
await page.waitForSelector('[data-testid="surface-sample-root"]', { timeout: 45000 });
await page.waitForSelector('[data-testid="cube-mass"]', { timeout: 15000 });
await page.waitForTimeout(300);

// --- State A: steel-looking owned shader on the aluminium 10 mm cube (default) ---
const A = await readState(page);
results.states.A_steel_on_aluminium_default = A;
await page.screenshot({ path: path.join(OUT, '01a-material-library-steel-on-aluminium-full.png') });
await page.locator('[data-testid="surface-sample-root"]').screenshot({
  path: path.join(OUT, '01b-surface-sample-steel-on-aluminium-2p7g.png'),
});
assert('A: appearance is owned steel shader', A.text['appearance-id'] === 'surface-owned-steel-brushed', A.text['appearance-id']);
assert('A: metalness 1.0 (steel-looking)', String(A.text['appearance-metalness']) === '1', String(A.text['appearance-metalness']));
assert('A: engineering material is aluminium MAT-AL-6061-T6', A.text['material-id'] === 'MAT-AL-6061-T6', A.text['material-id']);
assert('A: density 2700 kg/m³', A.text['density'] === '2700 kg/m³', A.text['density']);
assert('A: cube edge 10 mm', A.text['cube-edge'] === '10 mm', A.text['cube-edge']);
assert('A: cube mass 2.7 g', A.text['cube-mass'] === '2.7 g', A.text['cube-mass']);
assert('A: mass status known', A.text['mass-status'] === 'known', A.text['mass-status']);
assert('A: steel baseColor texture rendered (owned fixture)', A.maps.baseColor.image === 1 && A.maps.baseColor.fallback === 0, JSON.stringify(A.maps.baseColor));
assert('A: absent normal map shows visible fallback', A.maps.normal.fallback === 1 && A.maps.normal.image === 0, JSON.stringify(A.maps.normal));
assert('A: binding line keeps ids + revisions together', /bound: appearance surface-owned-steel-brushed \+ material MAT-AL-6061-T6@r1/.test(A.text.binding ?? ''), A.text.binding);

// --- State B: appearance-only — remove the engineering material ---
await page.locator('[data-testid="remove-material"]').click();
await page.waitForTimeout(150);
const B = await readState(page);
results.states.B_appearance_only_material_removed = B;
await page.locator('[data-testid="surface-sample-root"]').screenshot({
  path: path.join(OUT, '02-surface-sample-appearance-only-mass-unknown.png'),
});
assert('B: mass status unknown after removing engineering material', B.text['mass-status'] === 'unknown', B.text['mass-status']);
assert('B: mass text unknown with explicit reason', B.text['cube-mass'] === 'unknown' && /engineering material removed/.test(B.text['mass-reason'] ?? ''), `${B.text['cube-mass']} / ${B.text['mass-reason']}`);
assert('B: appearance stays selected (steel shader unchanged)', B.providerSelected === 'false' && B.text['appearance-id'] === 'surface-owned-steel-brushed', B.text['appearance-id']);
assert('B: steel texture still rendered while mass unknown', B.maps.baseColor.image === 1, JSON.stringify(B.maps.baseColor));
assert('B: density row shows unknown', B.text['density'] === 'unknown', B.text['density']);

// --- State C: engineering-only visuals — provider appearance (no payload) + aluminium restored ---
await page.locator('[data-testid="material-option-MAT-AL-6061-T6"]').click();
await page.locator('[data-testid="appearance-option-surface-provider-nvidia-physicalai-metal"]').click();
await page.waitForTimeout(150);
const C = await readState(page);
results.states.C_engineering_only_provider_appearance = C;
await page.locator('[data-testid="surface-sample-root"]').screenshot({
  path: path.join(OUT, '03-surface-sample-engineering-only-provider-fallbacks.png'),
});
assert('C: provider appearance selected, all shading values unknown', C.providerSelected === 'true' && C.text['appearance-base-color'] === 'unknown' && C.text['appearance-roughness'] === 'unknown' && C.text['appearance-metalness'] === 'unknown', `base=${C.text['appearance-base-color']} rough=${C.text['appearance-roughness']} metal=${C.text['appearance-metalness']}`);
const cFallbacks = SLOTS.filter((s) => C.maps[s].fallback === 1 && C.maps[s].image === 0);
assert('C: every removed map renders a visible fallback badge', cFallbacks.length === 4, `fallbacks=${cFallbacks.join(',')}`);
assert('C: engineering values unchanged by appearance switch', C.text['density'] === '2700 kg/m³' && C.text['cube-mass'] === '2.7 g' && C.text['material-id'] === 'MAT-AL-6061-T6', `${C.text['density']} / ${C.text['cube-mass']}`);
assert('C: appearance switch did not change density or mass vs state A', C.text['density'] === A.text['density'] && C.text['cube-mass'] === A.text['cube-mass'], `A=${A.text['density']}/${A.text['cube-mass']} C=${C.text['density']}/${C.text['cube-mass']}`);

// --- Acceptance: no inferred engineering property shown from visuals ---
const appNeg = /kg\/m³|kg\/m3|\bdensity\b|\bmass\b|2700|7850|4140/i;
const engNeg = /metalness|roughness|base color|normal convention|MIT-0|shader/i;
assert('acceptance: appearance panel shows no engineering property', !appNeg.test(C.appearancePanelText) && !appNeg.test(A.appearancePanelText), appNeg.test(A.appearancePanelText) ? `stateA hit: ${A.appearancePanelText.match(appNeg)[0]}` : 'clean in A and C');
assert('acceptance: engineering panel shows no shading property', !engNeg.test(C.engineeringPanelText) && !engNeg.test(A.engineeringPanelText), engNeg.test(A.engineeringPanelText) ? `stateA hit: ${A.engineeringPanelText.match(engNeg)[0]}` : 'clean in A and C');

// --- State D: return to the owned steel appearance (round trip) ---
await page.locator('[data-testid="appearance-option-surface-owned-steel-brushed"]').click();
await page.waitForTimeout(150);
const D = await readState(page);
results.states.D_round_trip_back_to_owned_steel = D;
assert('D: round trip restores steel appearance and 2.7 g', D.text['appearance-id'] === 'surface-owned-steel-brushed' && D.text['cube-mass'] === '2.7 g', `${D.text['appearance-id']} / ${D.text['cube-mass']}`);

// Pin: tracing.ts·start @ bc164873 L48 — stop and save the trace.
await context.tracing.stop({ path: path.join(OUT, 'trace.zip') });
results.finishedAt = new Date().toISOString();
fs.writeFileSync(path.join(OUT, 'browser-evidence.json'), JSON.stringify(results, null, 2));

const failed = results.assertions.filter((a) => !a.ok);
console.log(`\n${results.assertions.length} assertions, ${failed.length} failed`);
if (results.consoleErrors.length) console.log(`console errors: ${results.consoleErrors.length}`);
await browser.close();
process.exit(failed.length ? 1 : 0);
