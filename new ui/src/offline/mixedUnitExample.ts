/**
 * Mixed-unit example project (SZM Forge 3.002).
 *
 * Builds ONE complete project payload — a real imported STEP cube next to a
 * manually authored block — entirely in memory before the caller replaces
 * anything. The packaged sample at `public/examples/szm-cube.step` is a
 * byte-identical copy of the owned fixture `tests/fixtures/metrology/
 * cube_10mm.step` (SHA-256 recorded in EXAMPLE_STEP_SHA256 and checked by
 * mixedUnitExample.test.ts). The sample file is never modified; every open
 * mints fresh occurrence IDs.
 *
 * Why the pair is "mixed unit" on current main (see DEFECTS F02/F16):
 *  - The manual block follows the normal primitive recipe
 *    (ComponentDesignView: size {100,100,100}), whose numbers the inspector
 *    labels `DIMENSIONS (mm)` — so the block is 100 mm authored in millimetres.
 *  - The STEP reader (stepImport.parseStepBytes) scales OCCT's millimetre
 *    output to the app's scene units with MM_TO_SCENE (0.001), so the cube's
 *    stored size/geometry frame is metres — 0.01 scene units = 10 mm physical.
 *    The cube is therefore the metre-frame ("metre-tagged") object: moving it
 *    50 mm changes its stored coordinate by 0.05.
 * Source units stay intact: the STEP bytes keep their SI_UNIT(.MILLI.,.METRE.)
 * declaration, the block keeps its authored 100 mm numbers, and neither is
 * rewritten on save/reopen (the v1 project codec round-trips both verbatim).
 *
 * Placement is checked in the viewport's common metre frame: the block is
 * centred at -100 mm and the cube at +0.100 m, 200 mm apart.
 */

import { toDisplayPart } from './viewportUnits';
import { looksLikeStep, parseStepBytes, MM_TO_SCENE } from './stepImport';
import { encodeProjectFile, type PersistInput } from './projectPersistence';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { ProjectState } from '../workshop/furnitureEngine';

/** URL the app serves the packaged sample from (Vite `public/` root). */
export const EXAMPLE_STEP_URL = '/examples/szm-cube.step';

/** SHA-256 of the packaged copy and of the owned fixture (byte-identical). */
export const EXAMPLE_STEP_SHA256 =
  '469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a';

export const EXAMPLE_PROJECT_NAME = 'Mixed-Unit Example';
export const MANUAL_BLOCK_NAME = 'Manual Block 100 mm';
export const IMPORTED_CUBE_NAME = 'Imported Cube 10 mm';

/** Physical edge of the manual block in millimetres (normal primitive recipe). */
export const MANUAL_BLOCK_MM = 100;
/** Physical edge of the imported cube in millimetres (STEP source bounds). */
export const IMPORTED_CUBE_MM = 10;

/** Stored frame positions: X-separated, Y and Z identical (equal depth). */
export const MANUAL_BLOCK_POSITION = { x: -100, y: 0, z: 0 } as const;
export const IMPORTED_CUBE_POSITION = { x: 0.100, y: 0, z: 0 } as const;

/** Cube extent in the scene frame after the reader's mm → m scaling. */
export const CUBE_EXTENT_SCENE = IMPORTED_CUBE_MM * MM_TO_SCENE; // 0.01

/** Tolerance for the tessellated cube's axis extents, in scene units (m). */
const EXTENT_TOLERANCE_SCENE = 1e-6;

export interface ExampleFetchResponse {
  ok: boolean;
  status: number;
  arrayBuffer(): Promise<ArrayBuffer>;
}

export type ExampleFetch = (url: string) => Promise<ExampleFetchResponse>;

export interface BuiltExample {
  /** Complete v1 project file content — pass straight to openProjectFile. */
  raw: string;
  manual: SceneObject;
  imported: SceneObject;
}

/** Mint a fresh occurrence ID; the sample itself never changes. */
export function freshOccurrenceId(): string {
  return `occ_${crypto.randomUUID()}`;
}

/**
 * Fetch the packaged sample and refuse anything that is not the exact file.
 * Throws with a human-readable reason; never returns partial bytes.
 */
export async function fetchExampleStepBytes(
  fetchImpl: ExampleFetch = fetch,
): Promise<Uint8Array> {
  let response: ExampleFetchResponse;
  try {
    response = await fetchImpl(EXAMPLE_STEP_URL);
  } catch (cause) {
    throw new Error(
      `Example STEP unavailable: ${cause instanceof Error ? cause.message : String(cause)}`,
    );
  }
  if (!response.ok) {
    throw new Error(`Example STEP unavailable (HTTP ${response.status}).`);
  }
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (!looksLikeStep(bytes)) {
    throw new Error(
      'The packaged example STEP is not a valid ISO-10303-21 file.',
    );
  }
  return bytes;
}

/**
 * The normal primitive recipe from ComponentDesignView.handleConfirmAddObject:
 * same fields, same defaults, numbers authored in millimetres.
 */
export function buildManualBlock(occurrenceId: string): SceneObject {
  return {
    id: occurrenceId,
    name: MANUAL_BLOCK_NAME,
    type: 'box',
    lengthUnit: 'mm',
    position: { ...MANUAL_BLOCK_POSITION },
    size: { x: MANUAL_BLOCK_MM, y: MANUAL_BLOCK_MM, z: MANUAL_BLOCK_MM },
    bendAngle: 0,
  };
}

/**
 * Run the owned sample through the product's existing STEP reader
 * (stepImport.parseStepBytes → occt-import-js) and require it to measure
 * exactly the 10 mm cube the fixture promises before anything is built.
 */
export async function stepBytesToCubePart(
  bytes: Uint8Array,
  occurrenceId: string,
): Promise<SceneObject> {
  const summary = await parseStepBytes(bytes, 'szm-cube');
  if (summary.parts.length === 0) {
    throw new Error(summary.warnings[0] ?? 'No readable solids in the example STEP file.');
  }
  if (summary.parts.length > 1) {
    throw new Error(
      `Example STEP produced ${summary.parts.length} solids — expected the single 10 mm cube.`,
    );
  }
  const geometry = summary.parts[0].geometry;
  geometry.computeBoundingBox();
  const bbox = geometry.boundingBox;
  if (!bbox) {
    throw new Error('Example STEP cube has no measurable bounds.');
  }
  const extent = {
    x: bbox.max.x - bbox.min.x,
    y: bbox.max.y - bbox.min.y,
    z: bbox.max.z - bbox.min.z,
  };
  for (const axis of ['x', 'y', 'z'] as const) {
    if (Math.abs(extent[axis] - CUBE_EXTENT_SCENE) > EXTENT_TOLERANCE_SCENE) {
      throw new Error(
        `Example STEP measured ${(extent[axis] * 1000).toFixed(4)} mm on ${axis.toUpperCase()} — expected ${IMPORTED_CUBE_MM} mm.`,
      );
    }
  }
  // STEP geometry is authored from 0 to 10 mm; centre its local vertices so
  // position denotes the physical centre, as it does for the primitive.
  geometry.center();
  return {
    id: occurrenceId,
    name: IMPORTED_CUBE_NAME,
    type: 'custom',
    lengthUnit: 'm',
    position: { ...IMPORTED_CUBE_POSITION },
    size: extent,
    customGeometry: geometry,
    bendAngle: 0,
  };
}

/**
 * Refuse to hand the caller a project whose two objects would sit on top of
 * each other or at different depths. Convert both authored frames to the
 * same metre frame used by the viewport before comparing bounds.
 */
function assertPlacement(pair: readonly SceneObject[]): void {
  const [a, b] = pair.map(toDisplayPart);
  const bounds = (obj: typeof a) => {
    const half = { x: obj.size.x / 2, y: obj.size.y / 2, z: obj.size.z / 2 };
    if (obj.authored.customGeometry) {
      obj.authored.customGeometry.computeBoundingBox();
      const bbox = obj.authored.customGeometry.boundingBox;
      if (bbox) {
        half.x = Math.max(half.x, (bbox.max.x - bbox.min.x) * obj.scale / 2);
        half.y = Math.max(half.y, (bbox.max.y - bbox.min.y) * obj.scale / 2);
        half.z = Math.max(half.z, (bbox.max.z - bbox.min.z) * obj.scale / 2);
      }
    }
    return {
      min: { x: obj.position.x - half.x, y: obj.position.y - half.y, z: obj.position.z - half.z },
      max: { x: obj.position.x + half.x, y: obj.position.y + half.y, z: obj.position.z + half.z },
    };
  };
  const boxA = bounds(a);
  const boxB = bounds(b);
  const overlapOn = (axis: 'x' | 'y' | 'z') =>
    boxA.min[axis] < boxB.max[axis] && boxB.min[axis] < boxA.max[axis];
  if (overlapOn('x') && overlapOn('y') && overlapOn('z')) {
    throw new Error('Example objects overlap — refusing to build the sample project.');
  }
  if (a.position.y !== b.position.y || a.position.z !== b.position.z) {
    throw new Error('Example objects are not at equal depth — refusing to build.');
  }
}

/**
 * Construct the entire example project before the caller replaces anything.
 * Any failure throws; the active document is untouched because no state has
 * been written at that point. Uses only the existing v1 project schema and
 * the existing project store — no second file format.
 */
export async function buildMixedUnitExample(
  options: { fetchImpl?: ExampleFetch } = {},
): Promise<BuiltExample> {
  const bytes = await fetchExampleStepBytes(options.fetchImpl);
  const manual = buildManualBlock(freshOccurrenceId());
  const imported = await stepBytesToCubePart(bytes, freshOccurrenceId());
  const pair = [manual, imported] as const;
  assertPlacement(pair);

  const project: ProjectState = {
    projectName: EXAMPLE_PROJECT_NAME,
    hasFurniture: false,
    furnitureType: 'ladder',
    materialId: 'MAT-STEEL-STRUCT',
    material: 'Structural Steel',
    loadKg: 200,
    aiImproved: false,
  };
  const input: PersistInput = {
    project,
    members: [],
    bodyParts: [...pair],
    bodyJoints: [],
    parts: [],
    customMaterials: [],
  };
  // encodeProjectFile validates and serialises the whole payload; a throw
  // here means the caller still holds its previous document.
  const raw = encodeProjectFile(input);
  return { raw, manual, imported };
}
