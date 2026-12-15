import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';

// Run on an isolated checkout of PR #49. See report.md for exact setup.
// Instruments the Vite response only, not product files; real pointer events still
// travel through the editor's onPointerDown / Raycaster / onSelect handler.
const probe = `
    window.__pickingProbe = {
      setDistance(distance) {
        const c = cameraRef.current, controls = controlsRef.current;
        controls.target.set(0, 0, 0);
        c.position.set(0.35, 0.25, 0.35).normalize().multiplyScalar(distance);
        c.lookAt(controls.target); controls.update(); c.updateMatrixWorld(true);
      },
      selected() { return selectedIdRef.current; },
      snapshot() {
        const c = cameraRef.current, el = containerRef.current;
        c.updateMatrixWorld(true);
        const rect = el.getBoundingClientRect();
        const pixel = p => ({x: rect.left + (p.x + 1) * rect.width / 2,
                             y: rect.top + (1 - p.y) * rect.height / 2});
        const toCamera = v => v.clone().applyMatrix4(c.matrixWorldInverse);
        const right = new THREE.Vector3(1, 0, 0).transformDirection(c.matrixWorld);
        const origin = new THREE.Vector3(0, 0, 0);
        const calA = pixel(origin.clone().project(c));
        const calB = pixel(origin.clone().addScaledVector(right, 0.1).project(c));
        const parts = [];
        meshMapRef.current.forEach((mesh, id) => {
          mesh.updateMatrixWorld(true);
          if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
          const b = mesh.geometry.boundingBox, corners = [];
          for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y])
            for (const z of [b.min.z, b.max.z]) {
              const world = new THREE.Vector3(x,y,z).applyMatrix4(mesh.matrixWorld);
              const ndc = world.clone().project(c);
              corners.push({x:ndc.x, y:ndc.y, z:ndc.z, depth:-toCamera(world).z});
            }
          const center = b.getCenter(new THREE.Vector3()).applyMatrix4(mesh.matrixWorld);
          const projected = pixel(center.clone().project(c));
          const xs = corners.map(p => p.x), ys = corners.map(p => p.y);
          const worldBox = new THREE.Box3().setFromObject(mesh);
          parts.push({id, center:projected, depth:-toCamera(center).z, worldWidthM:worldBox.max.x-worldBox.min.x,
            widthPx:(Math.max(...xs)-Math.min(...xs))*rect.width/2,
            bounds:{minX:Math.min(...xs),maxX:Math.max(...xs),minY:Math.min(...ys),maxY:Math.max(...ys)},
            unclipped:corners.every(p => Math.abs(p.x)<1 && Math.abs(p.y)<1 && Math.abs(p.z)<1 && p.depth>c.near && p.depth<c.far)});
        });
        return {type:c.type, fov:c.fov, near:c.near, far:c.far, distance:c.position.length(),
          viewport:{x:rect.left,y:rect.top,width:rect.width,height:rect.height}, calibrationPxPerMm:Math.abs(calB.x-calA.x)/100, parts};
      }
    };
`;

async function prepare(page: Page, historical = false) {
  await page.route('**/src/components/BodyDesign/InteractivePartEditor.tsx*', async route => {
    const response = await route.fetch();
    const body = await response.text();
    const marker = 'window._measureViewportWidths = () => {';
    if (!body.includes(marker)) throw new Error('Probe insertion marker missing: incompatible review head');
    await route.fulfill({ response, body: body.replace(marker, probe + '\n' + marker) });
  });
  await page.goto('/');
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
  await page.getByRole('button', { name: 'MESH', exact: true }).click();
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await page.getByRole('button', { name: 'SPAWN', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
  // Camera right=(sqrt(.5),0,-sqrt(.5)); mirrored 120 mm offsets keep
  // centers at the same camera depth while separating their screen silhouettes.
  const offsetMm = historical ? 442 : 120 / Math.sqrt(2);
  async function set(label: string, value: number) {
    const field = page.locator('span', { hasText: new RegExp('^' + label + '$') }).locator('..').locator('input[type=number]');
    await expect(field).toHaveCount(1);
    await field.fill(String(value));
    await field.dispatchEvent('change');
  }
  await set('POS X', offsetMm); await set('POS Z', -offsetMm);
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.locator('input[type=file][accept*=".step"]').setInputFiles(
    path.resolve('node_modules/occt-import-js/test/testfiles/cube-10x10mm/Cube 10x10.stp'));
  await page.getByRole('button', { name: 'ADD TO SCENE', exact: true }).click();
  await expect(page.getByRole('button', { name: /Cube 10x10/ })).toBeVisible({ timeout: 120_000 });
  await page.getByRole('button', { name: /Cube 10x10/ }).click();
  await set('POS X', -offsetMm); await set('POS Y', historical ? 0 : -5); await set('POS Z', offsetMm);
  await expect(page.locator('[data-width-mm="100.000"]')).toHaveCount(1);
  await expect(page.locator('[data-width-mm="10.000"]')).toHaveCount(1);
  await expect.poll(() => page.evaluate(() => typeof (window as any).__pickingProbe)).toBe('object');
  await expect.poll(() => page.evaluate(() => (window as any).__pickingProbe.snapshot().parts.length)).toBe(2);
}

test.use({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1,
  launchOptions: { executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] } });

test('equal-depth mixed-unit boxes: calibration, unclipped bounds, and real pointer selection at two zooms', async ({ page }) => {
  test.setTimeout(120_000);
  await prepare(page);
  const measurements = [];
  for (const distance of [1.5, 0.75]) {
    await page.evaluate(d => (window as any).__pickingProbe.setDistance(d), distance);
    await page.waitForTimeout(300);
    const snap = await page.evaluate(() => (window as any).__pickingProbe.snapshot());
    snap.parts.sort((a: any, b: any) => b.widthPx - a.widthPx);
    expect(snap.type).toBe('PerspectiveCamera');
    expect(snap.parts[0].worldWidthM).toBeCloseTo(0.1, 6);
    expect(snap.parts[1].worldWidthM).toBeCloseTo(0.01, 6);
    expect(snap.parts.every((p: any) => p.unclipped)).toBe(true);
    expect(Math.abs(snap.parts[0].depth - snap.parts[1].depth)).toBeLessThan(1e-5);
    expect(snap.parts[0].widthPx / snap.parts[1].widthPx).toBeGreaterThan(9);
    expect(snap.parts[0].widthPx / snap.parts[1].widthPx).toBeLessThan(11);
    for (const part of snap.parts) {
      // Clear selection away from the geometry before each actual pointerdown.
      await page.mouse.click(snap.viewport.x + 50, snap.viewport.y + snap.viewport.height - 60);
      await expect.poll(() => page.evaluate(() => (window as any).__pickingProbe.selected())).toBeNull();
      const hit = await page.evaluate(({x,y}) => document.elementFromPoint(x,y)?.tagName, part.center);
      expect(hit).toBe('CANVAS');
      await page.mouse.click(part.center.x, part.center.y);
      await expect.poll(() => page.evaluate(() => (window as any).__pickingProbe.selected())).toBe(part.id);
      part.selectedId = await page.evaluate(() => (window as any).__pickingProbe.selected());
    }
    console.log('PICKING_MEASUREMENT ' + JSON.stringify(snap));
    measurements.push(snap);
  }
  expect(measurements[1].calibrationPxPerMm / measurements[0].calibrationPxPerMm).toBeCloseTo(2, 3);
  // Optional intentionally false hypothesis: perspective box bounds must be
  // exactly 10:1. Run STRICT_RATIO=1 for a useful reproducible failure.
  if (process.env.STRICT_RATIO === '1') {
    for (const snap of measurements)
      expect(snap.parts[0].widthPx / snap.parts[1].widthPx).toBeCloseTo(10, 3);
  }
});

// Replays the report's rounded +/-442 mm layout and wheel gestures, including
// its uncorrected STEP center. This is deliberately separate from the control.
test('historical zoom replay records clipping', async ({ page }) => {
  test.setTimeout(120_000);
  await prepare(page, true);
  const rect = await page.evaluate(() => (window as any).__pickingProbe.snapshot().viewport);
  await page.mouse.click(rect.x + 50, rect.y + rect.height - 60);
  await page.mouse.move(rect.x + rect.width / 2, rect.y + rect.height / 2);
  for (let i=0; i<6; i++) { await page.mouse.wheel(0, 260); await page.waitForTimeout(110); }
  await page.waitForTimeout(900);
  const far = await page.evaluate(() => (window as any).__pickingProbe.snapshot());
  for (let i=0; i<12; i++) { await page.mouse.wheel(0, -220); await page.waitForTimeout(110); }
  await page.waitForTimeout(900);
  const near = await page.evaluate(() => (window as any).__pickingProbe.snapshot());
  console.log('HISTORICAL_FAR ' + JSON.stringify(far));
  console.log('HISTORICAL_NEAR ' + JSON.stringify(near));
  expect(far.parts.every((p: any) => p.unclipped)).toBe(true);
  expect(near.parts.some((p: any) => !p.unclipped)).toBe(true);
  // Reproduce the violated prerequisite rather than treating clipping as a pass.
  if (process.env.STRICT_UNCLIPPED === '1')
    expect(near.parts.every((p: any) => p.unclipped)).toBe(true);
});
