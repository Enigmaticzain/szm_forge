import { expect, test, type Page } from '@playwright/test';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

/**
 * 3.002 · Open an editable mixed-unit example from File.
 *
 * Success: a fresh profile opens the example from the File dialog, the pair
 * measures 100 mm (manual block, mm-authored recipe) and 10 mm (imported STEP
 * cube, metre storage frame), the cube moves by 50 mm (+0.05 stored), and a
 * save → reopen in a fresh profile preserves dimensions, source units and IDs.
 *
 * Failure: cancelling the unsaved-changes prompt and a corrupted sample both
 * leave the current document byte-identical (modulo the save timestamp), and
 * opening the sample again restarts from the original with fresh occurrence
 * IDs.
 */

const SAMPLE_SHA256 =
  '469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a';
// The spec runs as an ES module (package.json "type": "module").
const OWNED_FIXTURE = fileURLToPath(
  new URL('../../../tests/fixtures/metrology/cube_10mm.step', import.meta.url),
);

interface SavedPart {
  id: string;
  name: string;
  type: string;
  lengthUnit: 'mm' | 'm';
  position: { x: number; y: number; z: number };
  size: { x: number; y: number; z: number };
  customGeometryJson?: {
    data?: { attributes?: { position?: { array?: number[] } } };
  };
}

const partsOf = (raw: Buffer): SavedPart[] => JSON.parse(raw.toString('utf8')).bodyParts;

/** Physical X edge in millimetres for each part's own stored frame. */
function measureMm(part: SavedPart): number {
  // The STEP reader stores the imported cube in scene metres (0.01 = 10 mm);
  // the manual block follows the mm primitive recipe (100 = 100 mm).
  return part.size.x * (part.lengthUnit === 'm' ? 1000 : 1);
}

/** Axis extents of the stored mesh, in millimetres, computed from vertices. */
function meshExtentsMm(part: SavedPart) {
  const array = part.customGeometryJson?.data?.attributes?.position?.array;
  if (!Array.isArray(array) || array.length < 3) return null;
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < array.length; i += 3) {
    for (let axis = 0; axis < 3; axis++) {
      min[axis] = Math.min(min[axis], array[i + axis]);
      max[axis] = Math.max(max[axis], array[i + axis]);
    }
  }
  // Mesh vertices live in scene metres → report millimetres.
  return {
    x: (max[0] - min[0]) * 1000,
    y: (max[1] - min[1]) * 1000,
    z: (max[2] - min[2]) * 1000,
  };
}

/**
 * Parsed project content excluding per-save nonces only: `savedAt` is the
 * timestamp, and `customGeometryJson.uuid` is a fresh THREE geometry UUID the
 * existing codec mints on every serialization (vertices, IDs, names, positions
 * and sizes are byte-stable and all compared).
 */
function documentContent(raw: Buffer) {
  const doc = JSON.parse(raw.toString('utf8'));
  delete doc.savedAt;
  for (const part of doc.bodyParts ?? []) {
    if (part.customGeometryJson) delete part.customGeometryJson.uuid;
  }
  return doc;
}

/** Content hash of a saved project, ignoring the save timestamp. */
function documentHash(raw: Buffer): string {
  return createHash('sha256').update(JSON.stringify(documentContent(raw))).digest('hex');
}

async function openFilesDialog(page: Page) {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
}

/** Save the project while the File dialog is already open (dialog closes after). */
async function saveFileInOpenDialog(page: Page) {
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const download = await downloading;
  return readFile(await download.path());
}

/** Open the File dialog from the workspace and save the project. */
async function saveFileFromWorkspace(page: Page) {
  await openFilesDialog(page);
  return saveFileInOpenDialog(page);
}

async function enterMeshEditor(page: Page) {
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'GEOMETRY', exact: true }).click();
  await page.getByRole('button', { name: 'MESH', exact: true }).click();
}

/** Floating-panel inputs: label span followed by its sibling input. */
const widthXInput = (page: Page) =>
  page.locator('xpath=//span[normalize-space()="WIDTH (X)"]/following-sibling::input');
const posXInput = (page: Page) =>
  page.locator('xpath=//span[normalize-space()="POS X"]/following-sibling::input');

async function openExampleFreshProfile(page: Page) {
  await openFilesDialog(page);
  await page.getByRole('button', { name: 'Open example project' }).click();
  // Building the example loads the OCCT WASM reader — allow a slow first load.
  await expect(page.getByRole('dialog')).toHaveCount(0, { timeout: 30_000 });
  await expect(page.getByText('Mixed-unit example opened: 100 mm')).toBeVisible();
}

test('opens the mixed-unit example from File, measures 100 mm and 10 mm, edits the cube and reopens', async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  await page.goto('/');

  // Independent byte check of the served sample against the owned fixture.
  const served = await page.request.get('/examples/szm-cube.step');
  expect(served.ok()).toBe(true);
  const servedBytes = await served.body();
  expect(createHash('sha256').update(servedBytes).digest('hex')).toBe(SAMPLE_SHA256);
  expect(servedBytes.equals(await readFile(OWNED_FIXTURE))).toBe(true);

  // Fresh profile: no unsaved document → the example opens directly.
  await openExampleFreshProfile(page);

  await enterMeshEditor(page);
  const manual = page.getByRole('button', { name: 'Manual Block 100 mm', exact: true });
  const cube = page.getByRole('button', { name: 'Imported Cube 10 mm', exact: true });
  await expect(manual).toBeVisible();
  await expect(cube).toBeVisible();

  // Measure the block in the inspector: the panel labels size as millimetres.
  await manual.click();
  await expect(page.getByText('DIMENSIONS (mm)')).toBeVisible();
  await expect(widthXInput(page)).toHaveValue('100.0');

  // Measure both parts from the saved document, each in its own source frame.
  const saved = await saveFileFromWorkspace(page);
  const parts = partsOf(saved);
  expect(parts).toHaveLength(2);
  const block = parts.find(part => part.name === 'Manual Block 100 mm')!;
  const imported = parts.find(part => part.name === 'Imported Cube 10 mm')!;
  expect(measureMm(block)).toBeCloseTo(100, 6); // 100 mm
  expect(measureMm(imported)).toBeCloseTo(10, 4); // 10 mm
  const extents = meshExtentsMm(imported)!; // independent of the size field
  expect(extents.x).toBeCloseTo(10, 4);
  expect(extents.y).toBeCloseTo(10, 4);
  expect(extents.z).toBeCloseTo(10, 4);
  expect(block.lengthUnit).toBe('mm');
  expect(imported.lengthUnit).toBe('m');
  expect(block.position.x).toBe(-100);
  expect(imported.position.x).toBeCloseTo(0.1, 12);
  // Compare centres in one physical frame, not raw authored coordinates.
  expect(imported.position.y).toBe(block.position.y);
  expect(imported.position.z).toBe(block.position.z);
  expect(imported.position.x * 1000 - block.position.x).toBeCloseTo(200, 8);

  // Move the metre-tagged object (the cube stores metres) by 50 mm → +0.05.
  await cube.click();
  await expect(page.getByText('DIMENSIONS (mm)', { exact: true })).toBeVisible();
  await expect(widthXInput(page)).toHaveValue('10.0');
  await expect(posXInput(page)).toHaveValue('100.0');
  await posXInput(page).fill('150');
  const moved = await saveFileFromWorkspace(page);
  const movedCube = partsOf(moved).find(part => part.name === 'Imported Cube 10 mm')!;
  expect(movedCube.position.x).toBeCloseTo(0.15, 10);

  // Reopen in a fresh browser profile; compare dimensions, units and IDs.
  const baseURL = new URL(page.url()).origin;
  await page.close();
  const reopened = await browser.newPage({ baseURL });
  try {
    await reopened.goto('/');
    await openFilesDialog(reopened);
    await reopened
      .getByLabel('Project file')
      .setInputFiles({ name: 'mixed-unit-example.szm-project.json', buffer: moved, mimeType: 'application/json' });
    await expect(reopened.getByRole('dialog')).toHaveCount(0);

    await enterMeshEditor(reopened);
    await reopened.getByRole('button', { name: 'Imported Cube 10 mm', exact: true }).click();
    await expect(posXInput(reopened)).toHaveValue('150.0');
    const again = await saveFileFromWorkspace(reopened);
    const againParts = partsOf(again);
    const againBlock = againParts.find(part => part.name === 'Manual Block 100 mm')!;
    const againCube = againParts.find(part => part.name === 'Imported Cube 10 mm')!;
    expect(againBlock.lengthUnit).toBe('mm');
    expect(againCube.lengthUnit).toBe('m');
    // IDs survive the round trip.
    expect(againBlock.id).toBe(block.id);
    expect(againCube.id).toBe(imported.id);
    // Physical dimensions survive in both frames.
    expect(measureMm(againBlock)).toBeCloseTo(100, 6);
    expect(measureMm(againCube)).toBeCloseTo(10, 4);
    const againExtents = meshExtentsMm(againCube)!;
    expect(againExtents.x).toBeCloseTo(10, 4);
    expect(againExtents.y).toBeCloseTo(10, 4);
    expect(againExtents.z).toBeCloseTo(10, 4);
    // The edit survived; the sibling is untouched.
    expect(againCube.position.x).toBeCloseTo(0.15, 10);
    expect(againBlock.position).toEqual(block.position);
    // Source units: the sample on disk is still byte-identical to the fixture.
    const sample = await reopened.request.get('/examples/szm-cube.step');
    expect(createHash('sha256').update(await sample.body()).digest('hex')).toBe(SAMPLE_SHA256);
    expect((await sample.body()).equals(await readFile(OWNED_FIXTURE))).toBe(true);
  } finally {
    await reopened.close();
  }
});

test('cancel and a corrupt sample leave the edited document unchanged; reopening restarts from the original', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await page.goto('/');

  // Open the example, then enter 150 mm (stored as 0.150 m).
  await openExampleFreshProfile(page);
  await enterMeshEditor(page);
  await page.getByRole('button', { name: 'Imported Cube 10 mm', exact: true }).click();
  await posXInput(page).fill('150');
  const edited = await saveFileFromWorkspace(page);
  const editedHash = documentHash(edited);
  const editedCube = partsOf(edited).find(part => part.name === 'Imported Cube 10 mm')!;
  const editedBlock = partsOf(edited).find(part => part.name === 'Manual Block 100 mm')!;
  expect(editedCube.position.x).toBeCloseTo(0.15, 10);

  // 1) Cancel the replacement: the document stays byte-identical.
  await openFilesDialog(page);
  await page.getByRole('button', { name: 'Open example project' }).click();
  const prompt = page.getByRole('group', { name: 'Open example confirmation' });
  await expect(prompt).toBeVisible();
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await expect(prompt).toHaveCount(0);
  const afterCancel = await saveFileInOpenDialog(page);
  // Deep-equal (not just a hash) so a failure names the changed field.
  expect(documentContent(afterCancel)).toEqual(documentContent(edited));
  expect(documentHash(afterCancel)).toBe(editedHash);

  // 2) Corrupt the sample on the wire: the build fails before anything is
  //    replaced, the error surfaces, and the document stays unchanged.
  const sampleRoute = '**/examples/szm-cube.step';
  await page.route(sampleRoute, route =>
    route.fulfill({ body: 'corrupted sample payload', contentType: 'application/octet-stream' }),
  );
  await openFilesDialog(page);
  await page.getByRole('button', { name: 'Open example project' }).click();
  await expect(prompt).toBeVisible();
  await page.getByRole('button', { name: 'Open example', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('ISO-10303-21');
  const afterCorrupt = await saveFileInOpenDialog(page);
  expect(documentContent(afterCorrupt)).toEqual(documentContent(edited));
  expect(documentHash(afterCorrupt)).toBe(editedHash);
  await page.unroute(sampleRoute);

  // 3) Open the sample again: back to the original positions with fresh IDs.
  await openFilesDialog(page);
  await page.getByRole('button', { name: 'Open example project' }).click();
  await expect(prompt).toBeVisible();
  await page.getByRole('button', { name: 'Open example', exact: true }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0, { timeout: 30_000 });

  const restarted = await saveFileFromWorkspace(page);
  const restartedParts = partsOf(restarted);
  const restartedCube = restartedParts.find(part => part.name === 'Imported Cube 10 mm')!;
  const restartedBlock = restartedParts.find(part => part.name === 'Manual Block 100 mm')!;
  expect(restartedCube.position.x).toBe(0.1); // original, not the +0.05 m edit
  expect(restartedCube.id).not.toBe(editedCube.id); // fresh occurrence IDs
  expect(restartedBlock.id).not.toBe(editedBlock.id);
  expect(measureMm(restartedBlock)).toBeCloseTo(100, 6);
  expect(measureMm(restartedCube)).toBeCloseTo(10, 4);
});
