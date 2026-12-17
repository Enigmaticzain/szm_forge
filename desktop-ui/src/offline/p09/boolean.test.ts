// @vitest-environment jsdom
/**
 * SZM Forge 1.009 — Off-origin boolean placement and persistence.
 *
 * Review evidence only; not a product implementation. Derived from the P09
 * submission at 623bcdab886fb9c4bca51a7e27788ce8b2955ded, with JSX removed so
 * this file runs as boolean.test.ts and with these additions:
 *   - mounts the REAL InteractivePartEditor CSG hook and ComponentDesignView
 *     handler (only WebGL rendering, controls, and the guard are stubbed);
 *   - measures world AABBs and signed-tetrahedron volume centroids in mm;
 *   - checks closed-form and independently transformed controls;
 *   - follows valid cut -> failed cut -> undo -> save/reopen, plus cut -> reopen;
 *   - verifies a known-unit sibling never moves.
 *
 * Copy to desktop-ui/src/offline/p09/boolean.test.ts, then run from desktop-ui:
 *   npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism \
 *     --testTimeout=30000 src/offline/p09/boolean.test.ts
 *
 * Expected disposition: FAIL on unpatched 90cefe8 (placement/centroid), PASS
 * after the submitted proposal.patch. PR #48 is a comparison, not an
 * acceptance target for the mixed-unit feature.
 */
import React, { useState } from 'react';
import { afterAll, afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { Brush, Evaluator, SUBTRACTION } from 'three-bvh-csg';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import type { SceneObject } from '../../components/BodyDesign/InteractivePartEditor';
import {
  decodeProjectFile,
  encodeProjectFile,
  loadPersistedProject,
  persistProject,
  type PersistInput,
} from '../projectPersistence';

// jsdom has no WebGL context. Preserve every real THREE export except the
// renderer; geometry, matrices, raycasting, CSG, and scene synchronization run.
vi.mock('three', async (importOriginal) => {
  const actual = await importOriginal<typeof import('three')>();
  class StubWebGLRenderer {
    domElement = document.createElement('canvas');
    setPixelRatio() {}
    setSize() {}
    render() {}
    dispose() {}
  }
  return { ...actual, WebGLRenderer: StubWebGLRenderer };
});

vi.mock('three/examples/jsm/controls/OrbitControls.js', async () => {
  const three = await import('three');
  return {
    OrbitControls: class {
      target = new three.Vector3();
      enabled = true;
      update() {}
      dispose() {}
    },
  };
});

vi.mock('three/examples/jsm/controls/TransformControls.js', async () => {
  const three = await import('three');
  return {
    TransformControls: class {
      object?: import('three').Mesh;
      dragging = false;
      axis: string | null = null;
      private helper = new three.Group();
      private listeners = new Map<string, Set<(event: unknown) => void>>();
      setMode() {}
      attach(mesh: import('three').Mesh) { this.object = mesh; }
      detach() { this.object = undefined; }
      getHelper() { return this.helper; }
      addEventListener(type: string, listener: (event: unknown) => void) {
        const entries = this.listeners.get(type) ?? new Set();
        entries.add(listener);
        this.listeners.set(type, entries);
      }
      removeEventListener(type: string, listener: (event: unknown) => void) {
        this.listeners.get(type)?.delete(listener);
      }
      dispose() {}
    },
  };
});

vi.mock('../../components/viewport/ViewportGuard', async () => {
  const react = await import('react');
  return {
    ViewportGuard: ({ children }: { children: React.ReactNode }) =>
      react.createElement(react.Fragment, null, children),
  };
});

// Wrap, rather than replace, the real editor. The extra buttons only forward
// IDs to the real ComponentDesignView onPerformCut prop; that handler calls the
// real window._performCSG installed by the mounted InteractivePartEditor.
vi.mock('../../components/BodyDesign/InteractivePartEditor', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../components/BodyDesign/InteractivePartEditor')>();
  const react = await import('react');
  type EditorProps = React.ComponentProps<typeof actual.InteractivePartEditor>;
  return {
    ...actual,
    InteractivePartEditor: (props: EditorProps) => {
      const dispatchButtons = props.objects.flatMap(target =>
        props.objects.filter(tool => tool.id !== target.id).map(tool =>
          react.createElement('button', {
            key: `${target.id}:${tool.id}`,
            onClick: () => props.onPerformCut?.(target.id, tool.id),
          }, `TEST CUT ${target.id} BY ${tool.id}`)));
      return react.createElement(
        'div',
        { 'data-testid': 'real-editor-mount' },
        react.createElement(actual.InteractivePartEditor, props),
        ...dispatchButtons,
      );
    },
  };
});

type Unit = 'mm' | 'm';
type XYZ = { x: number; y: number; z: number };
type CsgHook = (targetId: string, toolId: string) => THREE.BufferGeometry | null | undefined;
type HookWindow = Window & {
  _performCSG?: CsgHook;
  __lastBooleanGate?: { ok: boolean; reason?: string };
};
type DesignViewProps = {
  parts: SceneObject[];
  setParts: React.Dispatch<React.SetStateAction<SceneObject[]>>;
};
type DesignView = React.ComponentType<DesignViewProps>;

interface Measurement {
  empty: boolean;
  triangles: number;
  min: XYZ;
  max: XYZ;
  size: XYZ;
  bboxCenter: XYZ;
  /** Volume centroid (not the bbox midpoint), in world mm. */
  centroid: XYZ;
  volumeMm3: number;
}

interface DisplayBoundary {
  buildDisplayMeshes(
    objects: readonly SceneObject[],
    buildAuthored: (obj: SceneObject) => THREE.BufferGeometry,
  ): Map<string, THREE.Mesh>;
}

const MM_PER_UNIT: Readonly<Record<Unit, number>> = Object.freeze({ mm: 1, m: 1000 });
const M_PER_UNIT: Readonly<Record<Unit, number>> = Object.freeze({ mm: 0.001, m: 1 });
const REL_TOLERANCE = 1e-7;
const POSITION_ABS_TOLERANCE_MM = 0.002; // 2 micrometres; Float32 CSG vertices.
const VOLUME_ABS_TOLERANCE_MM3 = 0.05;  // Plus relative tolerance below.
const STORAGE_KEY = 'szm_forge_project_v1';

// Exact primary inputs from the submitted P09 fixture.
const manualCube: SceneObject = {
  id: 'manual',
  name: 'Manual 100 mm cube',
  type: 'box',
  lengthUnit: 'mm',
  position: { x: 50, y: 0, z: 0 },
  size: { x: 100, y: 100, z: 100 },
};
const importedTool: SceneObject = {
  id: 'imported-tool',
  name: 'Imported 20 mm tool',
  type: 'box',
  lengthUnit: 'm',
  position: { x: 0.09, y: 0, z: 0 },
  size: { x: 0.02, y: 0.02, z: 0.02 },
};
const legacyCube: SceneObject = {
  id: 'legacy',
  name: 'Legacy cube',
  type: 'box',
  // Deliberately untagged historical row.
  position: { x: 1, y: 0, z: 0 },
  size: { x: 0.5, y: 0.5, z: 0.5 },
};

// All-axis translation and an unrelated metre-authored sibling.
const translatedTarget: SceneObject = {
  ...manualCube,
  position: { x: 50, y: -30, z: 20 },
};
const translatedTool: SceneObject = {
  ...importedTool,
  position: { x: 0.09, y: -0.03, z: 0.02 },
};
const sibling: SceneObject = {
  id: 'sibling',
  name: 'Untouched 30 x 40 x 50 mm sibling',
  type: 'box',
  lengthUnit: 'm',
  position: { x: -0.12, y: 0.075, z: -0.035 },
  size: { x: 0.03, y: 0.04, z: 0.05 },
};

// Same physical cut with the operand unit tags reversed.
const metreTarget: SceneObject = {
  id: 'm-target',
  name: 'Imported 100 mm target',
  type: 'box',
  lengthUnit: 'm',
  position: { x: 0.05, y: -0.03, z: 0.02 },
  size: { x: 0.1, y: 0.1, z: 0.1 },
};
const millimetreTool: SceneObject = {
  id: 'mm-tool',
  name: 'Manual 20 mm tool',
  type: 'box',
  lengthUnit: 'mm',
  position: { x: 90, y: -30, z: 20 },
  size: { x: 20, y: 20, z: 20 },
};

let DesignView: DesignView;
let liveParts: SceneObject[] = [];
let boundaryChecked = false;
let boundary: DisplayBoundary | null = null;
let boundaryUnavailable: string | null = null;

const hookWindow = () => window as HookWindow;
const xyz = (x: number, y: number, z: number): XYZ => ({ x, y, z });
const scale = (a: XYZ, factor: number): XYZ => xyz(a.x * factor, a.y * factor, a.z * factor);
const unitOf = (part: SceneObject): Unit => {
  if (part.lengthUnit !== 'mm' && part.lengthUnit !== 'm') {
    throw new Error(`Cannot transform untagged part ${part.id}`);
  }
  return part.lengthUnit;
};
const centerMm = (part: SceneObject): XYZ => scale(part.position, MM_PER_UNIT[unitOf(part)]);
const sizeMm = (part: SceneObject): XYZ => scale(part.size, MM_PER_UNIT[unitOf(part)]);

function projectInput(bodyParts: SceneObject[]): PersistInput {
  return {
    project: null,
    members: [],
    bodyParts,
    bodyJoints: [],
    parts: [],
    customMaterials: [],
  };
}

function partTableBytes(parts: SceneObject[]): string {
  const payload = JSON.parse(encodeProjectFile(projectInput(parts))) as {
    bodyParts: Array<Record<string, unknown> & { customGeometryJson?: Record<string, unknown> }>;
  };
  // toAttributeGeometryJson() constructs a new BufferGeometry on every encode,
  // so THREE assigns a fresh random geometry UUID even for identical vertices.
  // Omit only that ephemeral metadata here. Exact rendered-project bytes and
  // exact localStorage bytes are asserted separately around the operation.
  const canonicalRows = payload.bodyParts.map(row => {
    if (!row.customGeometryJson) return row;
    const geometry = { ...row.customGeometryJson };
    delete geometry.uuid;
    return { ...row, customGeometryJson: geometry };
  });
  return JSON.stringify(canonicalRows);
}

function localSummary(part: SceneObject) {
  return {
    id: part.id,
    lengthUnit: part.lengthUnit,
    position: part.position,
    size: part.size,
    customGeometry: part.customGeometry
      ? measureGeometry(part.customGeometry, new THREE.Matrix4())
      : null,
  };
}

function Harness({ initial }: { initial: SceneObject[] }) {
  const [parts, setParts] = useState<SceneObject[]>(initial);
  liveParts = parts;
  let project: string;
  try {
    project = encodeProjectFile(projectInput(parts));
  } catch (error) {
    project = `ENCODE_ERROR: ${error instanceof Error ? error.message : String(error)}`;
  }
  return React.createElement(
    React.Fragment,
    null,
    React.createElement(DesignView, { key: 'design', parts, setParts }),
    React.createElement('output', { key: 'stored', 'data-testid': 'stored' },
      JSON.stringify(parts.map(localSummary))),
    React.createElement('output', { key: 'project', 'data-testid': 'project' }, project),
  );
}

function renderHarness(initial: SceneObject[]) {
  liveParts = [];
  const view = render(React.createElement(Harness, { initial }));
  expect(screen.getByTestId('real-editor-mount')).toBeTruthy();
  expect(typeof hookWindow()._performCSG).toBe('function');
  return view;
}

function part(id: string, parts: SceneObject[] = liveParts): SceneObject {
  const found = parts.find(candidate => candidate.id === id);
  if (!found) throw new Error(`Missing part ${id}; have ${parts.map(p => p.id).join(', ')}`);
  return found;
}

function emptyMeasurement(triangles = 0): Measurement {
  const nan = xyz(Number.NaN, Number.NaN, Number.NaN);
  return {
    empty: true,
    triangles,
    min: nan,
    max: nan,
    size: nan,
    bboxCenter: nan,
    centroid: nan,
    volumeMm3: 0,
  };
}

/**
 * Independent metrology: transform every vertex to world mm, take the exact
 * vertex AABB, and integrate signed tetrahedra (origin, a, b, c). For each
 * tetrahedron V = det(a,b,c)/6 and C = (a+b+c)/4. Inner-cavity faces have
 * opposite orientation, so signed integration handles solid and cavity alike.
 */
function measureGeometry(geometry: THREE.BufferGeometry, toWorldMm: THREE.Matrix4): Measurement {
  const position = geometry.getAttribute('position');
  if (!position || position.count === 0) return emptyMeasurement();
  const vertices = new Float64Array(position.count * 3);
  const point = new THREE.Vector3();
  const min = xyz(Infinity, Infinity, Infinity);
  const max = xyz(-Infinity, -Infinity, -Infinity);
  for (let i = 0; i < position.count; i += 1) {
    point.fromBufferAttribute(position, i).applyMatrix4(toWorldMm);
    const offset = i * 3;
    vertices[offset] = point.x;
    vertices[offset + 1] = point.y;
    vertices[offset + 2] = point.z;
    min.x = Math.min(min.x, point.x);
    min.y = Math.min(min.y, point.y);
    min.z = Math.min(min.z, point.z);
    max.x = Math.max(max.x, point.x);
    max.y = Math.max(max.y, point.y);
    max.z = Math.max(max.z, point.z);
  }

  const index = geometry.index;
  const indexCount = index ? index.count : position.count;
  if (indexCount % 3 !== 0) throw new Error(`Non-triangular index count ${indexCount}`);
  let signedVolume = 0;
  let momentX = 0;
  let momentY = 0;
  let momentZ = 0;
  for (let i = 0; i < indexCount; i += 3) {
    const ia = (index ? index.getX(i) : i) * 3;
    const ib = (index ? index.getX(i + 1) : i + 1) * 3;
    const ic = (index ? index.getX(i + 2) : i + 2) * 3;
    const ax = vertices[ia], ay = vertices[ia + 1], az = vertices[ia + 2];
    const bx = vertices[ib], by = vertices[ib + 1], bz = vertices[ib + 2];
    const cx = vertices[ic], cy = vertices[ic + 1], cz = vertices[ic + 2];
    const tetraVolume = (
      ax * (by * cz - bz * cy)
      - ay * (bx * cz - bz * cx)
      + az * (bx * cy - by * cx)
    ) / 6;
    signedVolume += tetraVolume;
    momentX += tetraVolume * (ax + bx + cx) / 4;
    momentY += tetraVolume * (ay + by + cy) / 4;
    momentZ += tetraVolume * (az + bz + cz) / 4;
  }
  if (!Number.isFinite(signedVolume) || Math.abs(signedVolume) < 1e-12) {
    return emptyMeasurement(indexCount / 3);
  }
  return {
    empty: false,
    triangles: indexCount / 3,
    min,
    max,
    size: xyz(max.x - min.x, max.y - min.y, max.z - min.z),
    bboxCenter: xyz((min.x + max.x) / 2, (min.y + max.y) / 2, (min.z + max.z) / 2),
    centroid: xyz(momentX / signedVolume, momentY / signedVolume, momentZ / signedVolume),
    volumeMm3: Math.abs(signedVolume),
  };
}

function storedWorldMatrixMm(part: SceneObject): THREE.Matrix4 {
  const factor = MM_PER_UNIT[unitOf(part)];
  const translation = new THREE.Matrix4().makeTranslation(
    part.position.x * factor,
    part.position.y * factor,
    part.position.z * factor,
  );
  return translation.multiply(new THREE.Matrix4().makeScale(factor, factor, factor));
}

function measureStoredPart(part: SceneObject): Measurement {
  const geometry = part.customGeometry ?? new THREE.BoxGeometry(part.size.x, part.size.y, part.size.z);
  return measureGeometry(geometry, storedWorldMatrixMm(part));
}

async function loadBoundary(): Promise<DisplayBoundary | null> {
  if (boundaryChecked) return boundary;
  boundaryChecked = true;
  try {
    const modulePath = '../viewportUnits';
    boundary = await import(/* @vite-ignore */ modulePath) as DisplayBoundary;
  } catch (error) {
    boundary = null;
    boundaryUnavailable = error instanceof Error ? error.message : String(error);
  }
  return boundary;
}

/** Measure the same production display meshes used by PR #49 when available. */
async function measureDisplayParts(parts: SceneObject[]): Promise<Map<string, Measurement> | null> {
  const units = await loadBoundary();
  if (!units) return null;
  const { createBendedGeometry } = await import('../../components/BodyDesign/InteractivePartEditor');
  const meshes = units.buildDisplayMeshes(parts, createBendedGeometry);
  const result = new Map<string, Measurement>();
  const metresToMm = new THREE.Matrix4().makeScale(1000, 1000, 1000);
  for (const current of parts) {
    const mesh = meshes.get(current.id);
    if (!mesh) throw new Error(`Display mesh missing for ${current.id}`);
    mesh.updateMatrixWorld(true);
    result.set(current.id, measureGeometry(
      mesh.geometry,
      metresToMm.clone().multiply(mesh.matrixWorld),
    ));
  }
  return result;
}

async function measureLiveWorld(parts: SceneObject[] = liveParts): Promise<Map<string, Measurement>> {
  const display = await measureDisplayParts(parts);
  if (display) return display;
  // On #48 there is no display-unit module. Measure only operands whose frame
  // is knowable; an untagged legacy row intentionally has no world transform.
  return new Map(parts
    .filter(current => current.lengthUnit === 'mm' || current.lengthUnit === 'm')
    .map(current => [current.id, measureStoredPart(current)]));
}

function analyticBox(part: SceneObject): Measurement {
  const center = centerMm(part);
  const extent = sizeMm(part);
  const half = scale(extent, 0.5);
  const min = xyz(center.x - half.x, center.y - half.y, center.z - half.z);
  const max = xyz(center.x + half.x, center.y + half.y, center.z + half.z);
  return {
    empty: false,
    triangles: 12,
    min,
    max,
    size: extent,
    bboxCenter: center,
    centroid: center,
    volumeMm3: extent.x * extent.y * extent.z,
  };
}

/** Closed-form cube minus a +X-face rectangular tool wholly inside Y/Z. */
function analyticFaceCut(target: SceneObject, tool: SceneObject): Measurement {
  const targetBox = analyticBox(target);
  const toolBox = analyticBox(tool);
  // Guard the analytic control's assumptions before using its formula.
  expect(toolBox.max.x).toBeCloseTo(targetBox.max.x, 9);
  expect(toolBox.min.x).toBeGreaterThan(targetBox.min.x);
  expect(toolBox.min.y).toBeGreaterThan(targetBox.min.y);
  expect(toolBox.max.y).toBeLessThan(targetBox.max.y);
  expect(toolBox.min.z).toBeGreaterThan(targetBox.min.z);
  expect(toolBox.max.z).toBeLessThan(targetBox.max.z);
  const remaining = targetBox.volumeMm3 - toolBox.volumeMm3;
  const targetCenter = targetBox.centroid;
  const toolCenter = toolBox.centroid;
  return {
    ...targetBox,
    volumeMm3: remaining,
    centroid: xyz(
      (targetCenter.x * targetBox.volumeMm3 - toolCenter.x * toolBox.volumeMm3) / remaining,
      (targetCenter.y * targetBox.volumeMm3 - toolCenter.y * toolBox.volumeMm3) / remaining,
      (targetCenter.z * targetBox.volumeMm3 - toolCenter.z * toolBox.volumeMm3) / remaining,
    ),
  };
}

/** Independent display-frame operand builder, not imported from the product. */
function referenceDisplayMesh(part: SceneObject): THREE.Mesh {
  const factor = M_PER_UNIT[unitOf(part)];
  const mesh = new THREE.Mesh(
    new THREE.BoxGeometry(part.size.x * factor, part.size.y * factor, part.size.z * factor),
    new THREE.MeshStandardMaterial(),
  );
  mesh.position.set(part.position.x * factor, part.position.y * factor, part.position.z * factor);
  mesh.updateMatrixWorld(true);
  return mesh;
}

function referenceGate(target: SceneObject, tool: SceneObject) {
  const unknown = [target, tool].filter(candidate => !candidate.lengthUnit);
  if (unknown.length) {
    return {
      ok: false as const,
      reason: `Boolean cancelled: ${unknown.map(candidate => candidate.name).join(', ')}; sources left unchanged.`,
    };
  }
  return { ok: true as const };
}

/** Independent target-local boolean model; result is in target authored units. */
function evaluateBooleanReference(target: SceneObject, tool: SceneObject): THREE.BufferGeometry {
  const gate = referenceGate(target, tool);
  if (!gate.ok) throw new Error(gate.reason);
  const targetMesh = referenceDisplayMesh(target);
  const toolMesh = referenceDisplayMesh(tool);
  const brushA = new Brush(targetMesh.geometry, targetMesh.material as THREE.Material);
  const brushB = new Brush(toolMesh.geometry, toolMesh.material as THREE.Material);
  for (const [brush, mesh] of [[brushA, targetMesh], [brushB, toolMesh]] as const) {
    brush.matrixAutoUpdate = false;
    brush.matrix.copy(mesh.matrixWorld);
    brush.matrixWorld.copy(mesh.matrixWorld);
    brush.matrixWorldNeedsUpdate = false;
  }
  const result = new Evaluator().evaluate(brushA, brushB, SUBTRACTION);
  const output = result.geometry.clone();
  const inverseUnit = 1 / M_PER_UNIT[unitOf(target)];
  output.applyMatrix4(new THREE.Matrix4().makeScale(inverseUnit, inverseUnit, inverseUnit));
  return output;
}

/**
 * Independently transformed control: use direct scalar arithmetic, not the
 * product matrix helper, to map target-local authored vertices into world mm.
 */
function independentlyTransformedControl(target: SceneObject, tool: SceneObject): Measurement {
  const local = evaluateBooleanReference(target, tool);
  const source = local.getAttribute('position');
  const positions = new Float64Array(source.count * 3);
  const factor = MM_PER_UNIT[unitOf(target)];
  const placement = centerMm(target);
  for (let i = 0; i < source.count; i += 1) {
    positions[i * 3] = source.getX(i) * factor + placement.x;
    positions[i * 3 + 1] = source.getY(i) * factor + placement.y;
    positions[i * 3 + 2] = source.getZ(i) * factor + placement.z;
  }
  const world = new THREE.BufferGeometry();
  world.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  if (local.index) world.setIndex(local.index.clone());
  return measureGeometry(world, new THREE.Matrix4());
}

function expectNear(actual: number, expected: number, absoluteTolerance: number, label: string) {
  const tolerance = Math.max(absoluteTolerance, REL_TOLERANCE * Math.abs(expected));
  expect(Number.isFinite(actual), `${label}: expected a finite number, got ${actual}`).toBe(true);
  expect(
    Math.abs(actual - expected),
    `${label}: measured=${actual}, expected=${expected}, tolerance=${tolerance}`,
  ).toBeLessThanOrEqual(tolerance);
}

function expectMeasurementClose(actual: Measurement, expected: Measurement, label: string) {
  expect(actual.empty, `${label}: non-empty solid`).toBe(false);
  expect(actual.triangles, `${label}: triangle count`).toBeGreaterThan(0);
  for (const axis of ['x', 'y', 'z'] as const) {
    expectNear(actual.min[axis], expected.min[axis], POSITION_ABS_TOLERANCE_MM, `${label} min.${axis} [mm]`);
    expectNear(actual.max[axis], expected.max[axis], POSITION_ABS_TOLERANCE_MM, `${label} max.${axis} [mm]`);
    expectNear(actual.size[axis], expected.size[axis], POSITION_ABS_TOLERANCE_MM, `${label} size.${axis} [mm]`);
    expectNear(actual.bboxCenter[axis], expected.bboxCenter[axis], POSITION_ABS_TOLERANCE_MM,
      `${label} bboxCenter.${axis} [mm]`);
    expectNear(actual.centroid[axis], expected.centroid[axis], POSITION_ABS_TOLERANCE_MM,
      `${label} centroid.${axis} [mm]`);
  }
  expectNear(actual.volumeMm3, expected.volumeMm3, VOLUME_ABS_TOLERANCE_MM3, `${label} volume [mm^3]`);
}

function printable(measurement: Measurement | undefined) {
  if (!measurement) return null;
  const number = (value: number) => Number.isFinite(value) ? value : null;
  const vector = (value: XYZ) => ({ x: number(value.x), y: number(value.y), z: number(value.z) });
  return {
    empty: measurement.empty,
    triangles: measurement.triangles,
    minMm: vector(measurement.min),
    maxMm: vector(measurement.max),
    bboxCenterMm: vector(measurement.bboxCenter),
    centroidMm: vector(measurement.centroid),
    volumeMm3: number(measurement.volumeMm3),
  };
}

function logMeasurement(label: string, details: Record<string, unknown>) {
  // JSON retains full double precision for every finite measurement.
  console.log(`[1.009] ${label} ${JSON.stringify(details)}`);
}

async function expectSceneAndStorageAgreement(parts: SceneObject[], id: string, expected: Measurement, label: string) {
  const stored = measureStoredPart(part(id, parts));
  const display = await measureDisplayParts(parts);
  logMeasurement(label, {
    id,
    expected: printable(expected),
    storedWorld: printable(stored),
    displayWorld: printable(display?.get(id)),
  });
  expectMeasurementClose(stored, expected, `${label} stored->world`);
  if (display) expectMeasurementClose(display.get(id)!, expected, `${label} display-world`);
}

beforeEach(async () => {
  localStorage.clear();
  liveParts = [];
  delete hookWindow().__lastBooleanGate;
  vi.stubGlobal('ResizeObserver', class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
  vi.stubGlobal('requestAnimationFrame', () => 1);
  vi.stubGlobal('cancelAnimationFrame', () => {});
  DesignView = (await import('../../components/BodyDesign/ComponentDesignView')).ComponentDesignView;
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  delete hookWindow()._performCSG;
  delete hookWindow().__lastBooleanGate;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

afterAll(() => {
  if (boundaryUnavailable) {
    console.warn(`[1.009] unavailable check: viewportUnits display-mesh cross-check (${boundaryUnavailable})`);
  }
});

describe('1.009 independent controls and detector sensitivity', () => {
  it('passing control: closed form agrees with independently transformed mm/m and m/mm cuts', () => {
    for (const [target, tool] of [
      [manualCube, importedTool],
      [translatedTarget, translatedTool],
      [metreTarget, millimetreTool],
    ] as const) {
      const analytic = analyticFaceCut(target, tool);
      const control = independentlyTransformedControl(target, tool);
      logMeasurement(`control ${target.id}`, {
        expectedAnalytic: printable(analytic),
        independentlyTransformed: printable(control),
      });
      expectMeasurementClose(control, analytic, `independent control ${target.id}`);
      // Exact analytic values for the 100 mm / 20 mm fixture.
      expectNear(control.volumeMm3, 992_000, VOLUME_ABS_TOLERANCE_MM3, 'control volume [mm^3]');
      expectNear(control.centroid.x - centerMm(target).x, -10 / 31, POSITION_ABS_TOLERANCE_MM,
        'cut centroid shift [mm] (=-8000*40/992000)');
    }
  });

  it('detector rejects both a no-op and a centred cavity with the same volume and bounds', () => {
    const expected = analyticFaceCut(manualCube, importedTool);
    const noOp = analyticBox(manualCube);
    const centredTool: SceneObject = {
      ...importedTool,
      position: { x: 0.05, y: 0, z: 0 },
    };
    const centredCavity = independentlyTransformedControl(manualCube, centredTool);
    expectNear(centredCavity.volumeMm3, expected.volumeMm3, VOLUME_ABS_TOLERANCE_MM3,
      'centred cavity volume [mm^3]');
    expectMeasurementClose(
      { ...centredCavity, centroid: expected.centroid },
      expected,
      'bbox-and-volume-equivalence setup',
    );
    expect(centredCavity.centroid.x).toBeCloseTo(50, 6);
    expect(expected.centroid.x).not.toBeCloseTo(centredCavity.centroid.x, 6);
    expect(() => expectNear(noOp.volumeMm3, expected.volumeMm3, VOLUME_ABS_TOLERANCE_MM3,
      'deliberate no-op volume [mm^3]')).toThrow(/volume/);
    expect(() => expectMeasurementClose(noOp, expected, 'deliberate no-op')).toThrow();
    expect(() => expectMeasurementClose(centredCavity, expected, 'deliberate centred cavity'))
      .toThrow(/centroid\.x/);
  });

  it('reference gate refuses either untagged operand without mutating input bytes', () => {
    for (const [target, tool] of [[manualCube, legacyCube], [legacyCube, manualCube]] as const) {
      const before = JSON.stringify([target, tool]);
      expect(referenceGate(target, tool).ok).toBe(false);
      expect(() => evaluateBooleanReference(target, tool)).toThrow(/left unchanged/);
      expect(JSON.stringify([target, tool])).toBe(before);
    }
  });
});

describe('1.009 real InteractivePartEditor hook and ComponentDesignView handler', () => {
  it('Off-origin cut: submitted mm/m input keeps world bounds and centroid without moving a sibling', async () => {
    renderHarness([manualCube, importedTool, sibling]);
    const before = await measureLiveWorld();
    expectMeasurementClose(before.get('manual')!, analyticBox(manualCube), 'before target');
    expectMeasurementClose(before.get('sibling')!, analyticBox(sibling), 'before sibling');

    fireEvent.click(screen.getByRole('button', { name: 'TEST CUT manual BY imported-tool' }));
    expect(liveParts.map(current => current.id)).toEqual(['manual', 'sibling']);
    const expected = analyticFaceCut(manualCube, importedTool);
    await expectSceneAndStorageAgreement(liveParts, 'manual', expected, 'submitted off-origin cut');
    await expectSceneAndStorageAgreement(liveParts, 'sibling', analyticBox(sibling), 'sibling after cut');
    expect(part('sibling')).toBe(sibling);
  });

  it('positive symmetric case: metre target and millimetre tool produce the same world solid', async () => {
    renderHarness([metreTarget, millimetreTool, sibling]);
    fireEvent.click(screen.getByRole('button', { name: 'TEST CUT m-target BY mm-tool' }));
    const stored = part('m-target');
    expect(stored.lengthUnit).toBe('m');
    expect(stored.position).toEqual({ x: 0.05, y: -0.03, z: 0.02 });
    const local = measureGeometry(stored.customGeometry!, new THREE.Matrix4());
    logMeasurement('symmetric m/mm authored result', {
      positionM: stored.position,
      localVolumeM3: local.volumeMm3, // Identity matrix: raw coordinates are metres.
      localSizeM: local.size,
      localCentroidM: local.centroid,
    });
    expectNear(local.volumeMm3, 9.92e-4, 1e-10, 'authored volume [m^3]');
    expectNear(local.size.x, 0.1, 2e-6, 'authored x extent [m]');
    await expectSceneAndStorageAgreement(
      liveParts,
      'm-target',
      analyticFaceCut(metreTarget, millimetreTool),
      'symmetric m/mm world cut',
    );
    await expectSceneAndStorageAgreement(liveParts, 'sibling', analyticBox(sibling), 'sibling after m/mm cut');
  });

  it('origin placement control keeps the part at origin but still places the notch at +X', async () => {
    const originTarget: SceneObject = { ...manualCube, position: { x: 0, y: 0, z: 0 } };
    const originTool: SceneObject = { ...importedTool, position: { x: 0.04, y: 0, z: 0 } };
    renderHarness([originTarget, originTool]);
    fireEvent.click(screen.getByRole('button', { name: 'TEST CUT manual BY imported-tool' }));
    await expectSceneAndStorageAgreement(
      liveParts,
      'manual',
      analyticFaceCut(originTarget, originTool),
      'origin target cut',
    );
  });

  it('valid cut -> failed untagged cut -> undo -> save/reopen preserves each transform', async () => {
    renderHarness([translatedTarget, translatedTool, legacyCube, sibling]);
    const initial = await measureLiveWorld();
    const initialBytes = partTableBytes(liveParts);
    expectMeasurementClose(initial.get('manual')!, analyticBox(translatedTarget), 'lifecycle before target');
    expectMeasurementClose(initial.get('sibling')!, analyticBox(sibling), 'lifecycle before sibling');

    // 1. Valid cut through the actual handler and hook.
    fireEvent.click(screen.getByRole('button', { name: 'TEST CUT manual BY imported-tool' }));
    const cutParts = liveParts;
    const afterCut = await measureLiveWorld(cutParts);
    const savedCut = persistProject(projectInput(cutParts));
    expect(savedCut).toMatchObject({ ok: true, droppedGeometry: [] });
    const savedCutBytes = localStorage.getItem(STORAGE_KEY);

    // 2. Snapshot immediately around the refused click, before any further
    // test-only display rebuild, so only the operation can change these bytes.
    const realHook = hookWindow()._performCSG!;
    const hookSpy = vi.fn(realHook);
    hookWindow()._performCSG = hookSpy;
    const cutBytes = partTableBytes(cutParts);
    const projectDomBeforeFailure = screen.getByTestId('project').textContent;
    let failureException: string | null = null;
    try {
      fireEvent.click(screen.getByRole('button', { name: 'TEST CUT manual BY legacy' }));
    } catch (error) {
      // Diagnostic capture only; the assertions below still require no throw.
      failureException = error instanceof Error ? error.message : String(error);
    }
    const bytesAfterFailure = partTableBytes(liveParts);
    const projectDomAfterFailure = screen.getByTestId('project').textContent;
    const storageAfterFailure = localStorage.getItem(STORAGE_KEY);
    const failureAlert = screen.queryByRole('alert')?.textContent ?? null;
    const afterFailure = await measureLiveWorld();
    const failureObservation = {
      alert: failureAlert,
      exception: failureException,
      hookCalls: hookSpy.mock.calls.length,
      partTableUnchanged: bytesAfterFailure === cutBytes,
      projectDomUnchanged: projectDomAfterFailure === projectDomBeforeFailure,
      localStorageUnchanged: storageAfterFailure === savedCutBytes,
    };
    logMeasurement('lifecycle measurements', {
      before: printable(initial.get('manual')),
      afterValidCut: printable(afterCut.get('manual')),
      expectedAfterValidCut: printable(analyticFaceCut(translatedTarget, translatedTool)),
      afterFailedCut: printable(afterFailure.get('manual')),
      failureObservation,
    });

    // 3. One Undo must revert the valid cut because a refusal adds no history.
    // On a defective tree that wrongly commits the legacy operation, take up
    // to two more steps solely to measure whether the original pose is still
    // recoverable and reopenable; undoClicks is asserted to be exactly 1 below.
    hookWindow()._performCSG = realHook;
    let undoClicks = 0;
    while (undoClicks < 3) {
      fireEvent.click(screen.getByRole('button', { name: 'Undo' }));
      undoClicks += 1;
      if (liveParts.length === 4 && liveParts.every(current => !current.customGeometry)) break;
      if ((screen.getByRole('button', { name: 'Undo' }) as HTMLButtonElement).disabled) break;
    }
    const afterUndo = await measureLiveWorld();
    expect(liveParts.map(current => current.id)).toEqual(['manual', 'imported-tool', 'legacy', 'sibling']);
    expect(liveParts.every(current => !current.customGeometry)).toBe(true);
    expect(partTableBytes(liveParts)).toBe(initialBytes);
    expectMeasurementClose(afterUndo.get('manual')!, initial.get('manual')!, 'undo target');
    expectMeasurementClose(afterUndo.get('imported-tool')!, initial.get('imported-tool')!, 'undo tool');
    expectMeasurementClose(afterUndo.get('sibling')!, analyticBox(sibling), 'undo sibling');

    // 4. Save/reopen the recovered initial state through the real codec.
    const savedUndo = persistProject(projectInput(liveParts));
    expect(savedUndo).toMatchObject({ ok: true, droppedGeometry: [] });
    const reopenedResult = loadPersistedProject();
    const reopened = reopenedResult.data!.bodyParts;
    const afterReopen = await measureLiveWorld(reopened);
    logMeasurement('lifecycle undo and reopen', {
      undoClicks,
      afterUndo: printable(afterUndo.get('manual')),
      afterUndoReopen: printable(afterReopen.get('manual')),
      siblingAfterReopen: printable(afterReopen.get('sibling')),
      reopenedIds: reopened.map(current => current.id),
      reopenWarnings: reopenedResult.warnings,
      legacyUnit: part('legacy', reopened).lengthUnit ?? null,
    });
    expect(reopenedResult.warnings).toEqual([]);
    expect(reopened.map(current => current.id)).toEqual(['manual', 'imported-tool', 'legacy', 'sibling']);
    expect(part('legacy', reopened).lengthUnit).toBeUndefined();
    expectMeasurementClose(afterReopen.get('manual')!, analyticBox(translatedTarget), 'reopened undo target');
    expectMeasurementClose(afterReopen.get('sibling')!, analyticBox(sibling), 'reopened sibling');

    // Keep product-defect assertions last so a failing tree still emits all
    // lifecycle measurements above and exposes whether recovery preserved pose.
    expect(undoClicks).toBe(1);
    expect(failureException).toBeNull();
    expect(failureAlert).toMatch(/Boolean cancelled/i);
    expect(failureAlert).toContain('Legacy cube');
    expect(hookSpy).not.toHaveBeenCalled();
    expect(failureObservation).toMatchObject({
      partTableUnchanged: true,
      projectDomUnchanged: true,
      localStorageUnchanged: true,
    });
    expect(printable(afterFailure.get('manual'))).toEqual(printable(afterCut.get('manual')));
    await expectSceneAndStorageAgreement(
      cutParts,
      'manual',
      analyticFaceCut(translatedTarget, translatedTool),
      'lifecycle valid cut',
    );
  });

  it('successful off-origin cut and sibling survive localStorage and portable-file reopen', async () => {
    renderHarness([manualCube, importedTool, sibling]);
    fireEvent.click(screen.getByRole('button', { name: 'TEST CUT manual BY imported-tool' }));
    const beforeSave = new Map(liveParts.map(current => [
      current.id,
      measureStoredPart(current),
    ]));
    const saved = persistProject(projectInput(liveParts));
    expect(saved).toMatchObject({ ok: true, droppedGeometry: [] });
    const localResult = loadPersistedProject();
    let portable: ReturnType<typeof decodeProjectFile> | null = null;
    let portableError: string | null = null;
    try {
      portable = decodeProjectFile(encodeProjectFile(projectInput(liveParts)));
    } catch (error) {
      portableError = error instanceof Error ? error.message : String(error);
    }
    const expected = analyticFaceCut(manualCube, importedTool);
    logMeasurement('cut save/reopen', {
      expected: printable(expected),
      beforeSave: printable(beforeSave.get('manual')),
      localWarnings: localResult.warnings,
      localReopen: printable(localResult.data ? measureStoredPart(part('manual', localResult.data.bodyParts)) : undefined),
      portableError,
      portableReopen: printable(portable ? measureStoredPart(part('manual', portable.bodyParts)) : undefined),
      siblingBefore: printable(beforeSave.get('sibling')),
      siblingLocalReopen: printable(localResult.data
        ? measureStoredPart(part('sibling', localResult.data.bodyParts))
        : undefined),
      siblingPortableReopen: printable(portable
        ? measureStoredPart(part('sibling', portable.bodyParts))
        : undefined),
    });
    expect(localResult.warnings).toEqual([]);
    expect(portableError).toBeNull();
    if (!portable) throw new Error(portableError ?? 'Portable reopen returned no project');
    expectMeasurementClose(beforeSave.get('manual')!, expected, 'cut before save');
    for (const reopened of [localResult.data!.bodyParts, portable.bodyParts]) {
      expect(reopened.map(current => current.id)).toEqual(['manual', 'sibling']);
      expect(part('manual', reopened).position).toEqual(manualCube.position);
      expect(part('manual', reopened).lengthUnit).toBe('mm');
      await expectSceneAndStorageAgreement(reopened, 'manual', expected, 'cut after reopen');
      await expectSceneAndStorageAgreement(reopened, 'sibling', analyticBox(sibling), 'sibling after reopen');
    }
  });

  it('negative untagged tool: named refusal occurs before CSG and preserves all bytes', async () => {
    renderHarness([manualCube, legacyCube, sibling]);
    const beforeRows = partTableBytes(liveParts);
    const beforeProject = screen.getByTestId('project').textContent;
    expect(persistProject(projectInput(liveParts)).ok).toBe(true);
    const beforeStorage = localStorage.getItem(STORAGE_KEY);
    const spy = vi.fn(hookWindow()._performCSG!);
    hookWindow()._performCSG = spy;

    fireEvent.click(screen.getByRole('button', { name: 'TEST CUT manual BY legacy' }));
    expect(screen.getByRole('alert').textContent).toMatch(/Boolean cancelled/i);
    expect(screen.getByRole('alert').textContent).toContain('Legacy cube');
    expect(spy).not.toHaveBeenCalled();
    expect(partTableBytes(liveParts)).toBe(beforeRows);
    expect(screen.getByTestId('project').textContent).toBe(beforeProject);
    expect(localStorage.getItem(STORAGE_KEY)).toBe(beforeStorage);
    expect(part('legacy').lengthUnit).toBeUndefined();
    await expectSceneAndStorageAgreement(liveParts, 'sibling', analyticBox(sibling), 'sibling after refusal');
  });

  it('negative untagged target: swapped operand order refuses without creating undo history', async () => {
    renderHarness([manualCube, legacyCube]);
    const before = partTableBytes(liveParts);
    const spy = vi.fn(hookWindow()._performCSG!);
    hookWindow()._performCSG = spy;
    fireEvent.click(screen.getByRole('button', { name: 'TEST CUT legacy BY manual' }));
    expect(screen.getByRole('alert').textContent).toMatch(/Boolean cancelled/i);
    expect(spy).not.toHaveBeenCalled();
    expect(partTableBytes(liveParts)).toBe(before);
    expect((screen.getByRole('button', { name: 'Undo' }) as HTMLButtonElement).disabled).toBe(true);
  });

  it('negative defense in depth: the real viewport hook itself refuses untagged operands', () => {
    renderHarness([manualCube, legacyCube]);
    const before = partTableBytes(liveParts);
    for (const [targetId, toolId] of [['manual', 'legacy'], ['legacy', 'manual']] as const) {
      const result = hookWindow()._performCSG!(targetId, toolId);
      expect(result).toBeNull();
      expect(hookWindow().__lastBooleanGate?.ok).toBe(false);
      expect(hookWindow().__lastBooleanGate?.reason).toMatch(/left unchanged/i);
    }
    expect(partTableBytes(liveParts)).toBe(before);
  });

  it('meaningful failure: unavailable viewport hook fails closed without changing sources', () => {
    renderHarness([manualCube, importedTool, sibling]);
    const before = partTableBytes(liveParts);
    expect(persistProject(projectInput(liveParts)).ok).toBe(true);
    const saved = localStorage.getItem(STORAGE_KEY);
    delete hookWindow()._performCSG;
    fireEvent.click(screen.getByRole('button', { name: 'TEST CUT manual BY imported-tool' }));
    expect(screen.getByRole('alert').textContent).toMatch(/viewport is not ready/i);
    expect(partTableBytes(liveParts)).toBe(before);
    expect(localStorage.getItem(STORAGE_KEY)).toBe(saved);
  });
});
