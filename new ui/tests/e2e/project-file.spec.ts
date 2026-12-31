import { expect, test, type Page } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import { createAssetRefsProject, decodeAssetRecord } from '../../src/offline/assetRefs';

const ALUMINUM_MATERIAL_ID = 'MAT-AL-7075-T6';
const ALUMINUM_MATERIAL_LABEL = '7075-T6 Aluminum';
const LEGACY_MATERIAL_SOURCE = 'Legacy project material; provenance not recorded';

async function enterGeometry(page: Page) {
  await page.goto('/');
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
}

async function openFile(page: Page, name: string, buffer: Buffer) {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.getByLabel('Project file').setInputFiles({ name, buffer, mimeType: 'application/json' });
}

async function saveFile(page: Page) {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await expect(page.getByRole('button', { name: 'Save project file' })).toBeEnabled();
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const download = await downloading;
  return readFile(await download.path());
}

function inspectorInput(page: Page, label: string) {
  return page.getByText(label, { exact: true }).locator('xpath=..').locator('input[type="number"]');
}

test('opens a historical v1 project through the file dialog and preserves the gearbox study', async ({ page }) => {
  const historicalProject = Buffer.from(JSON.stringify({
    version: 1,
    savedAt: 123,
    gearboxStudy: {
      id: 'gearbox-file-migration', revision: 6, inputRpm: 720, inputTorqueNm: 10,
      efficiency: 0.95, outputTeeth: 32,
    },
  }));

  await page.goto('/');
  await openFile(page, 'historical-v1.szm-project.json', historicalProject);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();
  await expect(page.getByText('Study revision 6', { exact: true })).toBeVisible();
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('180 RPM');

  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const reopened = JSON.parse((await readFile(await (await downloading).path())).toString());
  expect(reopened).toMatchObject({
    version: 1,
    bodyParts: [],
    bodyJoints: [],
    gearboxStudy: { id: 'gearbox-file-migration', revision: 6, outputTeeth: 32 },
  });
});

test('rejects dangling joint endpoints without replacing the recovery snapshot', async ({ page }) => {
  const recoveryBytes = JSON.stringify({
    version: 1, savedAt: 123, project: null, members: [], bodyParts: [], bodyJoints: [],
    parts: [], customMaterials: [],
  });
  await page.addInitScript(bytes => {
    localStorage.setItem('szm_forge_project_v1', bytes);
  }, recoveryBytes);
  await page.goto('/');
  const before = await page.evaluate(() => localStorage.getItem('szm_forge_project_v1'));

  const danglingProject = Buffer.from(JSON.stringify({
    version: 1, savedAt: 456, project: null, members: [], bodyParts: [],
    bodyJoints: [{
      id: 'joint-e2e', partAId: 'part-A', partBId: 'part-B', type: 'bolt',
      size: 0.01, position: { x: 0, y: 0, z: 0 },
    }],
    parts: [], customMaterials: [],
  }));
  await openFile(page, 'dangling-joint.szm-project.json', danglingProject);
  await expect(page.getByRole('alert')).toContainText('joint-e2e');
  await expect(page.getByRole('alert')).toContainText('part-A');
  await expect(page.getByRole('alert')).toContainText('partAId');
  await expect.poll(() => page.evaluate(() => localStorage.getItem('szm_forge_project_v1'))).toBe(before);
});

test('creates a part, shares it with assembly, and reopens its project in a fresh browser', async ({ page, browser }) => {
  // Tracing the fresh-browser round trip on the integrated-GPU host exceeded
  // 120s at the final project-file read-back (1–4 FPS across two editor views).
  // Keep a finite 180s bound for this semantic workflow; no sleeps or retries.
  test.setTimeout(180_000);
  await enterGeometry(page);
  await page.getByRole('button', { name: 'MESH', exact: true }).click();
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await page.getByRole('button', { name: 'SPAWN' }).click();
  const createdPart = page.getByRole('button', { name: 'Box 1', exact: true });
  await expect(createdPart).toBeVisible();
  await page.getByRole('button', { name: 'Undo', exact: true }).click();
  await expect(createdPart).toHaveCount(0);
  await page.getByRole('button', { name: 'Redo', exact: true }).click();
  await expect(createdPart).toBeVisible();

  const width = inspectorInput(page, 'WIDTH (X)');
  const positionX = inspectorInput(page, 'POS X');
  await width.fill('120');
  await expect(width).toHaveValue('120.0');
  await positionX.fill('50');
  await expect(positionX).toHaveValue('50.0');
  await page.getByRole('button', { name: 'Undo', exact: true }).click();
  await expect(positionX).toHaveValue('0.0');
  await page.getByRole('button', { name: 'Undo', exact: true }).click();
  await expect(width).toHaveValue('100.0');
  await page.getByRole('button', { name: 'Redo', exact: true }).click();
  await expect(width).toHaveValue('120.0');
  await page.getByRole('button', { name: 'Redo', exact: true }).click();
  await expect(positionX).toHaveValue('50.0');

  await page.getByRole('button', { name: 'FULL BODY & MATERIALS' }).click();
  await expect(page.getByTestId('scene-measurements').getByText('Box 1', { exact: true })).toBeVisible();
  await page.getByRole('region', { name: 'Material BOM' }).getByText('Box 1', { exact: true }).click();
  await page.getByText(ALUMINUM_MATERIAL_LABEL, { exact: true }).click();
  await expect(page.getByText(ALUMINUM_MATERIAL_LABEL, { exact: true })).toHaveCount(2);

  await page.getByRole('button', { name: 'ASSEMBLY', exact: true }).click();
  await expect(page.getByText('Box 1', { exact: true })).toBeVisible();
  const original = await saveFile(page);
  const project = JSON.parse(original.toString());
  expect(project.bodyParts).toHaveLength(1);
  expect(project.bodyParts[0]).toMatchObject({
    id: expect.any(String), name: 'Box 1', size: { x: 120, y: 100, z: 100 },
    position: { x: 50, y: 0, z: 0 }, materialId: ALUMINUM_MATERIAL_ID,
  });

  const baseURL = new URL(page.url()).origin;
  await page.close();
  const reopened = await browser.newPage({ baseURL });
  try {
    await enterGeometry(reopened);
    await openFile(reopened, 'benchmark.szm-project.json', original);
    await expect(reopened.getByRole('dialog')).toHaveCount(0);
    await expect(reopened.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
    await reopened.getByRole('button', { name: 'FULL BODY & MATERIALS' }).click();
    await expect(reopened.getByText(ALUMINUM_MATERIAL_LABEL, { exact: true })).toHaveCount(2);
    const catalog = process.env.SZM_STARTER_STRICT === '1'
      ? reopened.waitForResponse(res => new URL(res.url()).pathname === '/api/cad/documents')
      : undefined;
    await reopened.getByRole('button', { name: 'ASSEMBLY', exact: true }).click();
    if (catalog) {
      const response = await catalog;
      expect(response.status()).toBe(200);
      expect(Array.isArray((await response.json()).documents)).toBe(true);
      await expect(reopened.getByRole('button', { name: 'Refresh CAD bores' })).toBeEnabled();
      await expect(reopened.getByText('CAD service unavailable. Saved poses remain visible.')).toHaveCount(0);
      if (process.env.SZM_PLAYWRIGHT_REQUIRE_NATIVE_IDENTITY === '1') {
        const foreign = await reopened.request.get('/api/cad/documents', {
          headers: { Origin: 'https://example.org', 'Sec-Fetch-Site': 'cross-site' },
        });
        expect(foreign.status()).toBe(403);
      }
    }
    await expect(reopened.getByText('Box 1', { exact: true })).toBeVisible();

    await openFile(reopened, 'invalid.szm-project.json', Buffer.from('null'));
    await expect(reopened.getByRole('dialog').getByRole('alert')).toContainText('corrupted');
    await reopened.keyboard.press('Escape');
    await expect(reopened.getByRole('dialog')).toHaveCount(0);
    await expect(reopened.getByRole('button', { name: 'IMPORT / ADD' })).toBeFocused();
    const roundTrip = JSON.parse((await saveFile(reopened)).toString());
    expect(roundTrip.bodyParts).toEqual(project.bodyParts);
  } finally {
    await reopened.close();
  }
});

test('opens a historical v1 project with omitted collections and normalizes its recovery snapshot', async ({ page }) => {
  const historical = Buffer.from(JSON.stringify({
    version: 1,
    savedAt: 123,
    bodyParts: [{
      id: 'legacy-part', name: 'Box 1', type: 'box',
      position: { x: 0, y: 0, z: 0 }, size: { x: 25.4, y: 12.7, z: 6 }, materialId: 'm1',
    }],
  }));
  await enterGeometry(page);
  await openFile(page, 'historical-v1.szm-project.json', historical);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();

  const recovered = JSON.parse((await saveFile(page)).toString());
  expect(recovered.bodyParts.map((part: { id: string }) => part.id)).toEqual(['legacy-part']);
  expect(recovered.bodyJoints).toEqual([]);
  expect(recovered.members).toEqual([]);
  expect(recovered.parts).toEqual([]);
  // An old ID-only material reference does not authorize inventing a catalogue row.
  expect(recovered.customMaterials).toEqual([]);
});

test('cancels and rejects orphan-joint imports without losing the last good assembly', async ({ page, browser }) => {
  const partA = {
    id: 'plate-left', name: 'Box 1', type: 'box',
    position: { x: 0, y: 0, z: 0 }, size: { x: 100, y: 20, z: 100 }, materialId: 'm1',
  };
  const partB = {
    id: 'plate-right', name: 'Box 2', type: 'box',
    position: { x: 200, y: 0, z: 0 }, size: { x: 100, y: 20, z: 100 }, materialId: 'm2',
  };
  const validJoint = {
    id: 'joint-good', partAId: partA.id, partBId: partB.id, type: 'bolt',
    size: 10, position: { x: 100, y: 0, z: 0 },
  };
  const savedProject = {
    version: 1, savedAt: 123, project: null, members: [], bodyParts: [partA, partB],
    bodyJoints: [validJoint], parts: [], customMaterials: [],
  };
  const savedBytes = Buffer.from(JSON.stringify(savedProject));
  await page.addInitScript(raw => localStorage.setItem('szm_forge_project_v1', raw), savedBytes.toString());
  await enterGeometry(page);
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
  await page.waitForFunction(() => {
    const raw = localStorage.getItem('szm_forge_project_v1');
    return !!raw && JSON.parse(raw).savedAt > 123;
  });
  const lastGoodBytes = await page.evaluate(() => localStorage.getItem('szm_forge_project_v1'));

  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.getByRole('button', { name: 'CANCEL', exact: true }).click();
  expect(await page.evaluate(() => localStorage.getItem('szm_forge_project_v1'))).toBe(lastGoodBytes);

  const orphan = Buffer.from(JSON.stringify({
    ...savedProject,
    savedAt: 456,
    bodyParts: [partA],
    bodyJoints: [{ ...validJoint, partBId: 'missing-part-B' }],
  }));
  await openFile(page, 'orphan-joint.szm-project.json', orphan);
  await expect(page.getByRole('alert')).toContainText('joint-good');
  await expect(page.getByRole('alert')).toContainText('missing-part-B');
  await expect(page.getByRole('alert')).toContainText('recovery snapshot was not changed');
  await expect.poll(() => page.evaluate(() => localStorage.getItem('szm_forge_project_v1'))).toBe(lastGoodBytes);
  await page.getByRole('button', { name: 'CANCEL', exact: true }).click();

  const original = await saveFile(page);
  const originalProject = JSON.parse(original.toString());
  expect(originalProject.bodyParts.map((part: { id: string }) => part.id)).toEqual(['plate-left', 'plate-right']);
  expect(originalProject.bodyJoints).toEqual([validJoint]);

  const baseURL = new URL(page.url()).origin;
  await page.close();
  const reopened = await browser.newPage({ baseURL });
  try {
    await enterGeometry(reopened);
    await openFile(reopened, 'valid-joint.szm-project.json', original);
    await expect(reopened.getByRole('dialog')).toHaveCount(0);
    const roundTrip = JSON.parse((await saveFile(reopened)).toString());
    expect(roundTrip.bodyParts.map((part: { id: string }) => part.id)).toEqual(['plate-left', 'plate-right']);
    expect(roundTrip.bodyJoints).toEqual([validJoint]);
  } finally {
    await reopened.close();
  }
});

test('an interrupted autosave keeps the previous complete project in a fresh context', async ({ page, browser }) => {
  test.setTimeout(180_000);
  const recoveryPart = {
    id: 'last-good-part', name: 'Box 1', type: 'box',
    position: { x: 0, y: 0, z: 0 }, size: { x: 100, y: 100, z: 100 }, materialId: 'm1',
  };
  const recovery = {
    version: 1, savedAt: 123, project: null, members: [], bodyParts: [recoveryPart],
    bodyJoints: [], parts: [], customMaterials: [],
  };
  await page.addInitScript(raw => localStorage.setItem('szm_forge_project_v1', raw), JSON.stringify(recovery));
  await enterGeometry(page);
  await expect(page.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
  await page.waitForFunction(() => {
    const raw = localStorage.getItem('szm_forge_project_v1');
    return !!raw && JSON.parse(raw).savedAt > 123;
  });
  const lastGoodBytes = await page.evaluate(() => localStorage.getItem('szm_forge_project_v1'));

  await page.evaluate((partCount) => {
    const state = { attempts: 0 };
    (window as unknown as { __szmInterruptedSave: typeof state }).__szmInterruptedSave = state;
    const originalSetItem = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, value) {
      if (key === 'szm_forge_project_v1' && (JSON.parse(value).bodyParts?.length ?? 0) > partCount) {
        state.attempts += 1;
        if (state.attempts === 1) throw new Error('simulated interrupted save');
      }
      return originalSetItem.call(this, key, value);
    };
  }, 1);

  await page.getByRole('button', { name: 'MESH', exact: true }).click();
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await page.getByRole('button', { name: 'SPAWN' }).click();
  await expect(page.getByRole('button', { name: 'Box 2', exact: true })).toBeVisible();
  await expect.poll(() => page.evaluate(() =>
    (window as unknown as { __szmInterruptedSave: { attempts: number } }).__szmInterruptedSave.attempts,
  )).toBe(1);
  expect(await page.evaluate(() => localStorage.getItem('szm_forge_project_v1'))).toBe(lastGoodBytes);

  const storageState = await page.context().storageState();
  const baseURL = new URL(page.url()).origin;
  await page.close();
  const recovered = await browser.newPage({ baseURL, storageState });
  try {
    await enterGeometry(recovered);
    await expect(recovered.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
    await expect(recovered.getByRole('button', { name: 'Box 2', exact: true })).toHaveCount(0);
    const reopenedSnapshot = await recovered.evaluate(() => localStorage.getItem('szm_forge_project_v1'));
    expect(reopenedSnapshot).not.toBeNull();
    const reopenedProject = JSON.parse(reopenedSnapshot!);
    const lastGoodProject = JSON.parse(lastGoodBytes!);
    expect(reopenedProject).toMatchObject({
      ...lastGoodProject,
      savedAt: expect.any(Number),
    });
    expect(reopenedProject.bodyParts.map((part: { id: string }) => part.id)).toEqual(['last-good-part']);
  } finally {
    await recovered.close();
  }
});

for (const section of ['assetRefs', 'families', 'partContract'] as const) {
  test(`${section} alone supports file export and protects recovery from example replacement`, async ({ page }) => {
    const fixture = async (path: string) => JSON.parse(await readFile(path, 'utf8'));
    let content;
    if (section === 'assetRefs') {
      const record = decodeAssetRecord(await fixture('../docs/reports/13.003/owned_fixture.json'));
      content = createAssetRefsProject([{ id: record.package_id, record }],
        [{ solveId: 'process-solve', assetId: record.package_id }]);
    } else {
      content = await fixture(section === 'families'
        ? '../tests/fixtures/013-family-occurrence.v1.json' : '../tests/fixtures/005-part-contract.v1.json');
    }
    const raw = Buffer.from(JSON.stringify({
      version: 1, savedAt: 123, project: null, parts: [], members: [], bodyParts: [],
      bodyJoints: [], customMaterials: [], [section]: content,
    }));
    await page.goto('/');
    await openFile(page, 'one-section.szm-project.json', raw);
    await expect(page.getByRole('dialog')).toHaveCount(0);
    const recovery = () => page.evaluate(() => localStorage.getItem('szm_forge_project_v1'));
    // Opening a file writes one recovery snapshot immediately. Wait for the
    // later debounced write, not that restore write, before comparing Cancel.
    const openedSavedAt = JSON.parse((await recovery()) ?? '{}').savedAt;
    await expect.poll(async () => {
      const saved = JSON.parse((await recovery()) ?? '{}');
      return saved.savedAt > openedSavedAt && Boolean(saved[section])
        && Array.isArray(saved.customMaterials) && saved.customMaterials.length === 0;
    }).toBe(true);
    const before = await recovery();
    const saved = JSON.parse((await saveFile(page)).toString());
    expect(saved[section]).toEqual(JSON.parse(before!)[section]);
    expect(saved.bodyParts).toEqual([]);
    await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
    await page.getByRole('button', { name: 'Open example project' }).click();
    const confirm = page.getByLabel('Open example confirmation');
    await expect(confirm).toBeVisible();
    await confirm.getByRole('button', { name: 'Cancel' }).click();
    await expect(confirm).toHaveCount(0);
    expect(await recovery()).toBe(before);
  });
}

test('an empty Workshop has nothing to export or overwrite', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await expect(page.getByRole('button', { name: 'Save project file' })).toBeDisabled();
  await page.getByRole('button', { name: 'Open example project' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByLabel('Open example confirmation')).toHaveCount(0);
});

test('a material catalogue alone survives reload, export and cancelling the example', async ({ page }) => {
  const customMaterials = [{
    id: 'special-alloy', name: 'Test alloy', density: 5900, yieldStrength: 32,
    category: 'alloy', color: '#444444', restitution: 0.5,
  }];
  const normalizedCustomMaterials = [{
    ...customMaterials[0], provenance: 'unverified', source: LEGACY_MATERIAL_SOURCE,
  }];
  const raw = Buffer.from(JSON.stringify({ version: 1, savedAt: 123, customMaterials }));
  const stored = () => page.evaluate(() => JSON.parse(localStorage.getItem('szm_forge_project_v1') ?? '{}'));
  await page.goto('/');
  await openFile(page, 'catalogue.szm-project.json', raw);
  await expect.poll(stored).toMatchObject({ customMaterials: normalizedCustomMaterials });
  await page.reload();
  expect(JSON.parse((await saveFile(page)).toString()).customMaterials).toEqual(normalizedCustomMaterials);
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.getByRole('button', { name: 'Open example project' }).click();
  const confirm = page.getByLabel('Open example confirmation');
  await expect(confirm).toBeVisible();
  await confirm.getByRole('button', { name: 'Cancel' }).click();
  await expect(confirm).toHaveCount(0);
  await page.reload();
  expect(await stored()).toMatchObject({ customMaterials: normalizedCustomMaterials, bodyParts: [], project: null });
});
