// @vitest-environment jsdom
/**
 * 10.007 · Connect tree selection to live assembly results (F25).
 *
 * Reserved replay: `(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1
 * --no-file-parallelism src/store/ProjectContext.inspection.test.tsx)`
 *
 * The fetch double below speaks the EXACT contract traced on this base —
 * `POST /cad/assembly-report` (cad_service/main.py:702, handler
 * `assembly_report(req: AssemblyReportRequest)`) — including the documented
 * The service transforms each mesh's vertices before computing per-item
 * `bbox_size_mm` and `system` bounds. `center_of_mass_mm` is transformed by
 * `translate ∘ Rz ∘ Ry ∘ Rx` (deg) exactly like `_item_placement`; the fake
 * below independently rotates all eight corners for the world extents.
 *
 * Set `SZM_CAD_SERVICE_URL` to also run the live probe against a real
 * `uvicorn cad_service.main:app`; without it the probe shows up as skipped.
 */
import React, { useState } from 'react';
import { renderHook, act } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ProjectProvider,
  useProject,
  useTreeSelectionLink,
  resolveOccurrences,
  computeOccurrenceReport,
  computeBomRows,
  computeClashPairs,
  computeWorldAabb,
  buildAssemblyReportRequest,
  parseAssemblyReportResponse,
  liveValuesForOccurrence,
} from './ProjectContext';
import type { AssemblyReportRequestWire } from './ProjectContext';
import * as structuralApi from '../services/structuralApi';
import { getMaterialById, type CustomMaterial } from '../offline/materials';
import { encodeProjectFile } from '../offline/projectPersistence';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';

// ─────────────────────────────────────────────────────────────────────────────
// Contract-faithful fake of POST /cad/assembly-report (cad_service/main.py:702)
// ─────────────────────────────────────────────────────────────────────────────

type Vec3mm = [number, number, number];

/** Independent rotation: Rx then Ry then Rz (deg) = Rz·Ry·Rx — mirrors `_item_placement`. */
function rotateXyzDeg(v: Vec3mm, rx: number, ry: number, rz: number): Vec3mm {
  const rad = (d: number) => (d * Math.PI) / 180;
  let [x, y, z] = v;
  let c = Math.cos(rad(rx));
  let s = Math.sin(rad(rx));
  [y, z] = [y * c - z * s, y * s + z * c];
  c = Math.cos(rad(ry));
  s = Math.sin(rad(ry));
  [x, z] = [x * c + z * s, -x * s + z * c];
  c = Math.cos(rad(rz));
  s = Math.sin(rad(rz));
  [x, y] = [x * c - y * s, x * s + y * c];
  return [x, y, z];
}

/** trimesh-equivalent mesh facts for the specs the request builder emits. */
function fakeMesh(spec: { kind: string; [k: string]: unknown }): {
  volumeMm3: number;
  lo: Vec3mm;
  hi: Vec3mm;
} {
  if (spec.kind === 'box') {
    const l = spec.length as number;
    const w = spec.width as number;
    const h = spec.height as number;
    return { volumeMm3: l * w * h, lo: [-l / 2, -w / 2, -h / 2], hi: [l / 2, w / 2, h / 2] };
  }
  if (spec.kind === 'cylinder') {
    const r = spec.radius as number;
    const h = spec.height as number;
    return { volumeMm3: Math.PI * r * r * h, lo: [-r, -r, -h / 2], hi: [r, r, h / 2] };
  }
  throw new Error(`fake service cannot build spec kind ${spec.kind}`);
}

/** Mirror of `assembly_report` aggregation on this base (F05-faithful). */
function fakeAssemblyReport(req: AssemblyReportRequestWire): Record<string, unknown> {
  const density = req.density_kg_m3 ?? null;
  const byIndex = new Map<number, number | null>();
  for (const d of req.item_densities) if (d.index !== undefined) byIndex.set(d.index, d.density_kg_m3);
  const items: Record<string, unknown>[] = [];
  let totalVolume = 0.0;
  let totalMass: number | null = 0.0;
  let knownMass = 0.0;
  const unknownIndices: number[] = [];
  const comAcc: Vec3mm = [0, 0, 0];
  const bboxLo: Vec3mm = [Infinity, Infinity, Infinity];
  const bboxHi: Vec3mm = [-Infinity, -Infinity, -Infinity];
  const bom = new Map<string, Record<string, unknown>>();
  req.spec.items.forEach((it, idx) => {
    const mesh = fakeMesh(it.spec);
    const vol = mesh.volumeMm3;
    // Transform each center and all eight corners in the fixture's own frame.
    const com = rotateXyzDeg([0, 0, 0], it.rx, it.ry, it.rz);
    const worldCom: Vec3mm = [com[0] + it.x, com[1] + it.y, com[2] + it.z];
    const itemDensity = byIndex.has(idx) ? byIndex.get(idx)! : density;
    const mass = itemDensity === null ? null : vol * 1e-9 * itemDensity;
    const densityStatus = itemDensity === null ? 'unknown' : it.material_id ? 'unverified_material' : 'assumption';
    totalVolume += vol;
    if (mass === null) {
      totalMass = null;
      unknownIndices.push(idx);
    } else {
      knownMass += mass;
      if (totalMass !== null) totalMass += mass;
    }
    if (mass !== null) {
      comAcc[0] += mass * worldCom[0];
      comAcc[1] += mass * worldCom[1];
      comAcc[2] += mass * worldCom[2];
    }
    const corners = [mesh.lo[0], mesh.hi[0]].flatMap(x =>
      [mesh.lo[1], mesh.hi[1]].flatMap(y =>
        [mesh.lo[2], mesh.hi[2]].map(z => rotateXyzDeg([x, y, z], it.rx, it.ry, it.rz))));
    const size = [0, 1, 2].map(k => {
      const values = corners.map(v => v[k] + worldCom[k]);
      const lo = Math.min(...values);
      const hi = Math.max(...values);
      bboxLo[k] = Math.min(bboxLo[k], lo);
      bboxHi[k] = Math.max(bboxHi[k], hi);
      return hi - lo;
    });
    const key = JSON.stringify([it.spec, it.material_id, itemDensity]);
    items.push({
      index: idx,
      occurrence_id: it.id,
      material_id: it.material_id,
      bom_row_id: key,
      label: it.label || `item-${idx}`,
      volume_mm3: Math.round(vol * 100) / 100,
      density_kg_m3: itemDensity,
      density_status: densityStatus,
      mass_kg: mass === null ? null : Math.round(mass * 10000) / 10000,
      center_of_mass_mm: worldCom.map(v => Math.round(v * 100) / 100),
      bbox_size_mm: size,
      triangles: 12,
    });
    const row = bom.get(key);
    if (row === undefined) {
      bom.set(key, {
        row_id: key,
        label: (it.label || `item-${idx}`).split(' #')[0],
        spec_kind: it.spec.kind,
        material_id: it.material_id,
        density_kg_m3: itemDensity,
        density_status: densityStatus,
        quantity: 1,
        unit_volume_mm3: Math.round(vol * 100) / 100,
        unit_mass_kg: mass === null ? null : Math.round(mass * 10000) / 10000,
        total_mass_kg: mass === null ? null : Math.round(mass * 10000) / 10000,
        known_total_mass_kg: mass === null ? 0 : Math.round(mass * 10000) / 10000,
      });
    } else {
      row.quantity = (row.quantity as number) + 1;
      if (row.unit_mass_kg !== null && row.unit_mass_kg !== undefined) {
        row.total_mass_kg = Math.round((row.unit_mass_kg as number) * (row.quantity as number) * 10000) / 10000;
        row.known_total_mass_kg = row.total_mass_kg;
      }
    }
  });
  return {
    status: 'success',
    density_kg_m3: req.density_kg_m3 ?? null,
    items,
    bom: [...bom.values()].sort(
      (a, b) => ((b.total_mass_kg as number) ?? 0) - ((a.total_mass_kg as number) ?? 0),
    ),
    system: {
      center_of_mass_mm: totalMass !== null && totalMass > 0
        ? [0, 1, 2].map(k => Math.round((comAcc[k] / totalMass!) * 100) / 100)
        : null,
      bbox_min_mm: totalVolume ? bboxLo.map(v => Math.round(v * 100) / 100) : null,
      bbox_max_mm: totalVolume ? bboxHi.map(v => Math.round(v * 100) / 100) : null,
      bbox_size_mm: totalVolume
        ? [0, 1, 2].map(k => Math.round((bboxHi[k] - bboxLo[k]) * 100) / 100)
        : null,
    },
    total: {
      count: items.length,
      volume_mm3: Math.round(totalVolume * 100) / 100,
      mass_kg: totalMass === null ? null : Math.round(totalMass * 10000) / 10000,
      known_mass_kg: Math.round(knownMass * 10000) / 10000,
      mass_complete: unknownIndices.length === 0,
      unknown_density_item_indices: unknownIndices,
      note: 'volumes summed without overlap correction — run /cad/assembly-clash for the full pairwise matrix',
    },
  };
}

function jsonResponse(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  } as unknown as Response;
}

interface FakeCadService {
  requests: AssemblyReportRequestWire[];
  /** Defer the next response until deliverHeld()/failHeld() (a slow service). */
  holdNext(): void;
  /** Deliver the held response computed from the pre-hold request body. */
  deliverHeld(): void;
  /** Kill the service: every fetch rejects at the network level. */
  kill(): void;
  restart(): void;
  /** Make the next response come back as an HTTP error. */
  failNextWith(status: number): void;
  /** Make the next response an unparseable/malformed payload. */
  corruptNext(): void;
  uninstall(): void;
}

function installFakeCadService(): FakeCadService {
  const originalFetch = globalThis.fetch;
  const requests: AssemblyReportRequestWire[] = [];
  let holdNextFlag = false;
  let killed = false;
  let failStatus: number | null = null;
  let corruptNextFlag = false;
  let held: { resolve: (r: Response) => void; payload: unknown } | null = null;

  const fake = async (url: unknown, init?: { body?: unknown; signal?: AbortSignal }) => {
    const urlStr = String(url);
    // 11.008 C3: the app polls GET /cad/health while live values are shown;
    // a live fake service answers it, a killed one refuses it.
    if (urlStr.endsWith('/cad/health')) {
      if (killed) throw new TypeError('Failed to fetch');
      return jsonResponse({ status: 'ok' }, 200);
    }
    if (!urlStr.endsWith('/cad/assembly-report')) {
      throw new TypeError(`unexpected fetch in test double: ${urlStr}`);
    }
    if (killed) throw new TypeError('Failed to fetch'); // service killed
    const body = JSON.parse(String(init?.body)) as AssemblyReportRequestWire;
    requests.push(body);
    if (holdNextFlag) {
      holdNextFlag = false;
      const payload = fakeAssemblyReport(body); // computed NOW → stale if edited before delivery
      return new Promise<Response>((resolve, reject) => {
        held = { resolve, payload };
        init?.signal?.addEventListener('abort', () =>
          reject(new DOMException('The operation was aborted.', 'AbortError')),
        );
      });
    }
    if (failStatus !== null) {
      const status = failStatus;
      failStatus = null;
      return jsonResponse({ detail: `injected failure ${status}` }, status);
    }
    if (corruptNextFlag) {
      corruptNextFlag = false;
      return jsonResponse({ status: 'success', items: 'not-an-array', bom: null });
    }
    return jsonResponse(fakeAssemblyReport(body));
  };
  vi.stubGlobal('fetch', fake as unknown as typeof fetch);
  return {
    requests,
    holdNext() {
      holdNextFlag = true;
    },
    deliverHeld() {
      const h = held;
      held = null;
      if (!h) throw new Error('deliverHeld: no held response');
      h.resolve(jsonResponse(h.payload));
    },
    kill() {
      killed = true;
    },
    restart() {
      killed = false;
    },
    failNextWith(status: number) {
      failStatus = status;
    },
    corruptNext() {
      corruptNextFlag = true;
    },
    uninstall() {
      vi.stubGlobal('fetch', originalFetch);
    },
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// Fixtures
// ─────────────────────────────────────────────────────────────────────────────

const STEEL = getMaterialById('MAT-STEEL-STRUCT')!;
if (STEEL.density_kg_m3 == null) throw new Error('Fixture steel needs an explicit density');
const STEEL_DENSITY = STEEL.density_kg_m3;

// The inspector scenarios need a known engineering input, not an implicit
// bundled estimate. A same-ID project row deliberately overrides the bundled
// reference and carries explicit authored provenance.
const fixtureMaterial: CustomMaterial = {
  id: 'MAT-STEEL-STRUCT', name: 'Fixture structural steel', density: STEEL_DENSITY,
  yieldStrength: 250, restitution: 0.1, color: '#4444ff', category: 'steel',
  provenance: 'authored', source: 'Independent inspector fixture',
};

const makeCube = (id: string, name: string, x: number, size: number, materialId = 'MAT-STEEL-STRUCT'): SceneObject => ({
  id,
  name,
  type: 'box',
  position: { x, y: 0, z: 0 },
  size: { x: size, y: size, z: size },
  materialId,
});

const wrapper = ({ children }: { children: React.ReactNode }) => (
  <ProjectProvider>{children}</ProjectProvider>
);

const materialLookup = (id: string | null) => {
  if (!id) return undefined;
  if (id === fixtureMaterial.id) {
    return { name: fixtureMaterial.name, density: fixtureMaterial.density, cadDensityAuthorized: true };
  }
  const m = getMaterialById(id);
  return m && m.density_kg_m3 != null && Number.isFinite(m.density_kg_m3) && m.density_kg_m3 > 0
      ? { name: m.name, density: m.density_kg_m3, cadDensityAuthorized: false } : undefined;
};

function solvedPart(): structuralApi.StructuralSolveResult {
  return {
    ok: true,
    parts: [{ name: 'beam-1', status: 'SAFE', stress_MPa: 1, yield_MPa: 250, stressRatio: 0.004 }],
  };
}

/**
 * Two rotated members through the normal user actions (add member → edit
 * placement). `member:1` ("beam-2") is the second rotated occurrence:
 * 300 × 20 × 50 mm local, rotated 60° about Y, centred at x = +0.35 m.
 */
async function seedRotatedMembers(result: {
  current: ReturnType<typeof useProject>;
}): Promise<void> {
  await act(async () => {
    result.current.addMember('beam', { length: 0.4, width: 0.05, height: 0.02 }, 'MAT-STEEL-STRUCT', null, 'end');
  });
  await act(async () => {
    result.current.updateSelectedMember({ rotY: 30, cx: -0.25 });
  });
  await act(async () => {
    result.current.addMember('beam', { length: 0.3, width: 0.05, height: 0.02 }, 'MAT-STEEL-STRUCT', null, 'end');
  });
  await act(async () => {
    result.current.updateSelectedMember({ rotY: 60, cx: 0.35 });
  });
}

/** Independent world-AABB expectation for the second rotated occurrence. */
function expectedSecondWorldAabb(): { min: [number, number, number]; max: [number, number, number] } {
  const ax = 0.3; // local x size (m)
  const ay = 0.02;
  const az = 0.05;
  const theta = (60 * Math.PI) / 180;
  const hx = (Math.abs(Math.cos(theta)) * ax + Math.abs(Math.sin(theta)) * az) / 2;
  const hz = (Math.abs(Math.sin(theta)) * ax + Math.abs(Math.cos(theta)) * az) / 2;
  const cx = 0.35;
  return {
    min: [cx - hx, -ay / 2, -hz],
    max: [cx + hx, ay / 2, hz],
  };
}

let fake: FakeCadService | null = null;
let solver: ReturnType<typeof vi.spyOn> | null = null;

beforeEach(() => {
  localStorage.clear();
  localStorage.setItem('szm_forge_project_v1', encodeProjectFile({
    project: null, bodyParts: [], members: [], bodyJoints: [], parts: [],
    customMaterials: [fixtureMaterial],
  }));
  fake = installFakeCadService();
  solver = vi.spyOn(structuralApi, 'solveStructuralBackend').mockResolvedValue(solvedPart());
});

afterEach(() => {
  solver?.mockRestore();
  solver = null;
  fake?.uninstall();
  fake = null;
  localStorage.clear();
});

// ─────────────────────────────────────────────────────────────────────────────
// Previous contract replay (ported from 6.002 / #79) — regression only
// ─────────────────────────────────────────────────────────────────────────────

describe('10.007 · ported inspector contract (previous-contract replay)', () => {
  it('keeps local and world frames distinct and converts authored units (F22 / 4.002 regression)', () => {
    const mm = resolveOccurrences([makeCube('a', 'Cube', 0, 10)], [], { bodyUnit: 'mm' });
    const rMm = computeOccurrenceReport(mm[0], mm, () => ({ name: 'T', density: 7800 }), null);
    const m = resolveOccurrences([makeCube('a', 'Cube', 0, 0.01)], [], { bodyUnit: 'm' });
    const rM = computeOccurrenceReport(m[0], m, () => ({ name: 'T', density: 7800 }), null);

    expect(rMm.local.size.x).toBeCloseTo(0.01, 9);
    expect(rM.local.size.x).toBeCloseTo(0.01, 9);
    expect(rMm.local.volumeM3).toBeCloseTo(1e-6, 12);
    expect(rM.local.volumeM3).toBeCloseTo(1e-6, 12);
    expect(rMm.local.massKg).toBeCloseTo(0.0078, 12); // 7.8 g at 7800 kg/m³
    if (rMm.local.massKg === null) throw Error('Known-density cube is missing mass');
    expect(rM.local.massKg).toBeCloseTo(rMm.local.massKg, 12);
    // Estimates are distinctly labeled (F25) even without live data.
    expect(rMm.valueSources).toEqual({ local: 'estimate', world: 'estimate', mass: 'estimate', bom: 'estimate' });
    expect(rMm.live).toBeNull();
  });

  it('keeps IDs stable across reordering and honors per-part units for placement', () => {
    const metric = { ...makeCube('metric', 'Cube', 100, 10), lengthUnit: 'mm' as const };
    const other = makeCube('other', 'Cube', 0, 0.02);
    const original = resolveOccurrences([metric, other], []);
    const reordered = resolveOccurrences([other, metric], []);
    expect(reordered.map(o => o.occurrenceId)).toEqual(original.map(o => o.occurrenceId).reverse());
    expect(reordered[1].unit).toBe('mm');
    expect(reordered[1].placement.x).toBeCloseTo(0.1, 9);
  });

  it('groups two cubes of one definition into one estimated BOM row with quantity 2', () => {
    const occs = resolveOccurrences(
      [makeCube('a', 'Cube', 0, 0.01), makeCube('b', 'Cube', 0.05, 0.01)],
      [],
      { bodyUnit: 'm' },
    );
    const rows = computeBomRows(occs, materialLookup);
    expect(rows).toHaveLength(1);
    expect(rows[0].quantity).toBe(2);
    const density = getMaterialById('MAT-STEEL-STRUCT')?.density_kg_m3 ?? 7850;
    expect(rows[0].unitMassKg!).toBeCloseTo(1e-6 * density, 12);
  });

  it('keeps unknown and unassigned material mass unavailable end to end', () => {
    const unknown = { ...makeCube('unknown', 'Unknown material', 0, 0.01), materialId: 'not-in-catalogue' };
    const unassigned = { ...makeCube('unassigned', 'Unassigned', 0.05, 0.01), materialId: undefined };
    const occurrences = resolveOccurrences([unknown, unassigned], [], { bodyUnit: 'm' });
    const report = computeOccurrenceReport(occurrences[0], occurrences, () => undefined);
    expect(report.densityKgM3).toBeNull();
    expect(report.local.massKg).toBeNull();
    expect(report.valueSources.mass).toBe('unavailable');

    const rows = computeBomRows(occurrences, () => undefined);
    expect(rows).toHaveLength(2);
    expect(rows.every(row => row.unitMassKg === null && row.totalMassKg === null)).toBe(true);

    const { request } = buildAssemblyReportRequest(occurrences, () => undefined);
    expect(request.item_densities).toEqual([
      { index: 0, material_id: 'not-in-catalogue', density_kg_m3: null },
      { index: 1, material_id: null, density_kg_m3: null },
    ]);
    expect(request.spec.items[1].material_id).toBeNull();
    const parsed = parseAssemblyReportResponse(fakeAssemblyReport(request));
    expect(parsed).not.toBeNull();
    expect(parsed!.items.every(item => item.densityKgM3 === null && item.massKg === null)).toBe(true);
    expect(parsed!.total.massKg).toBeNull();
  });

  it('preserves known and unknown items in a mixed CAD report and rejects inconsistent totals', () => {
    const occurrences = resolveOccurrences([
      makeCube('known', 'Known', 0, 0.01),
      { ...makeCube('unknown', 'Unknown', 0.05, 0.01), materialId: 'not-in-catalogue' },
    ], [], { bodyUnit: 'm' });
    const { request } = buildAssemblyReportRequest(occurrences, materialLookup);
    const response = fakeAssemblyReport(request);
    const parsed = parseAssemblyReportResponse(response);
    expect(parsed).not.toBeNull();
    expect(parsed!.items[0].massKg).not.toBeNull();
    expect(parsed!.items[1].massKg).toBeNull();
    expect(parsed!.total.massKg).toBeNull();
    expect(parsed!.total.knownMassKg).toBeGreaterThan(0);
    expect(parsed!.total.massComplete).toBe(false);
    expect(parsed!.total.unknownDensityItemIndices).toEqual([1]);
    expect(parsed!.system.centerOfMassMm).toBeNull();
    expect(liveValuesForOccurrence(occurrences[0], occurrences, parsed!, 3, materialLookup)!.massKg).not.toBeNull();
    expect(liveValuesForOccurrence(occurrences[1], occurrences, parsed!, 3, materialLookup)!.massKg).toBeNull();

    const mutate = (change: (value: any) => void) => {
      const copy = structuredClone(response) as any;
      change(copy);
      return parseAssemblyReportResponse(copy);
    };
    expect(mutate(value => { value.total.mass_complete = true; })).toBeNull();
    expect(mutate(value => { value.total.mass_kg = 1; })).toBeNull();
    expect(mutate(value => { value.total.unknown_density_item_indices = [0]; })).toBeNull();
    expect(mutate(value => { value.system.center_of_mass_mm = [1, 2, 3]; })).toBeNull();

    const complete = fakeAssemblyReport(buildAssemblyReportRequest(
      [occurrences[0]], materialLookup,
    ).request) as any;
    expect(parseAssemblyReportResponse({
      ...complete,
      system: { ...complete.system, center_of_mass_mm: null },
    })).toBeNull();
  });

  it('clears a stale occurrence override only when its raw material assignment changes', () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    const selection = {
      materialId: 'MAT-STEEL-STRUCT', temperatureC: 20,
      densityOverride: {
        value: 7999, unit: 'kg/m³' as const, source: 'Independent fixture', sourceRevision: 'r1',
        registerRevision: null, temperatureRangeC: [15, 25] as [number, number], evidence: 'synthetic-estimate' as const,
      },
    };
    act(() => result.current.setBodyParts([
      makeCube('a', 'Cube A', 0, 0.01),
      makeCube('b', 'Cube B', 0.05, 0.01),
    ]));
    act(() => {
      result.current.setOccurrenceMaterialOverride('occ-a', selection);
      result.current.setOccurrenceMaterialOverride('occ-b', selection);
    });
    expect(result.current.partContract?.occurrences.find(row => row.instanceId === 'occ-a')?.materialOverride).toEqual(selection);

    act(() => result.current.setBodyParts(previous => previous.map(row =>
      row.id === 'a' ? { ...row, materialId: 'not-in-catalogue' } : row,
    )));

    const contract = result.current.partContract!;
    expect(contract.occurrences.find(row => row.instanceId === 'occ-a')?.materialOverride).toBeUndefined();
    expect(contract.occurrences.find(row => row.instanceId === 'occ-b')?.materialOverride).toEqual(selection);
    const edited = result.current.occurrences.find(row => row.occurrenceId === 'body:a')!;
    const sibling = result.current.occurrences.find(row => row.occurrenceId === 'body:b')!;
    expect(edited.materialId).toBe('not-in-catalogue');
    expect(edited.boundDensity).toBeUndefined();
    expect(result.current.inspect({ occurrenceId: 'body:a' })!.local.massKg).toBeNull();
    expect(sibling.materialId).toBe('MAT-STEEL-STRUCT');
    expect(sibling.boundDensity).toBe(7999);
  });

  it('keeps occurrence ids stable across an edit (port)', () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    act(() => result.current.setBodyParts([makeCube('a', 'Cube 1', 0, 0.01), makeCube('b', 'Cube 2', 0.05, 0.01)]));
    expect(result.current.occurrences.map(o => o.occurrenceId)).toEqual(['body:a', 'body:b']);
    act(() =>
      result.current.setBodyParts(prev =>
        prev.map(p => (p.id === 'b' ? { ...p, size: { x: 0.05, y: 0.05, z: 0.05 } } : p)),
      ),
    );
    expect(result.current.occurrences[1].occurrenceId).toBe('body:b');
    expect(result.current.inspect({ occurrenceId: 'body:b' })!.local.size.x).toBeCloseTo(0.05, 9);
    expect(result.current.inspect({ occurrenceId: 'body:a' })!.local.size.x).toBeCloseTo(0.01, 9);
  });

  it('round-trips the traced wire contract: request builder → endpoint-shape response → matched live values', () => {
    const occs = resolveOccurrences(
      [makeCube('a', 'Cube 1', 0, 0.01), makeCube('b', 'Cube 2', 0.05, 0.02)],
      [],
      { bodyUnit: 'm' },
    );
    const { request, sentOccurrenceIds } = buildAssemblyReportRequest(occs, materialLookup);
    expect(sentOccurrenceIds).toEqual(['body:a', 'body:b']);
    expect(request.spec.kind).toBe('assembly');
    expect(request.spec.items[0]).toEqual({
      id: 'body:a', material_id: 'MAT-STEEL-STRUCT',
      label: 'Cube 1',
      spec: { kind: 'box', length: 10, width: 10, height: 10 },
      x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0,
    });
    expect(request.item_densities[1]).toEqual({
      index: 1,
      material_id: 'MAT-STEEL-STRUCT',
      density_kg_m3: getMaterialById('MAT-STEEL-STRUCT')?.density_kg_m3 ?? 7850,
    });

    // Response parsed from the exact endpoint shape (the fake mirrors `assembly_report`).
    const parsed = parseAssemblyReportResponse(fakeAssemblyReport(request));
    expect(parsed).not.toBeNull();
    expect(parsed!.items).toHaveLength(2);

    // Matched live values for the second occurrence (index + BOM roll-up).
    const live = liveValuesForOccurrence(occs[1], occs, parsed!, 7, materialLookup);
    expect(live).not.toBeNull();
    expect(live!.index).toBe(1);
    expect(live!.revision).toBe(7);
    expect(live!.bomRow!.label).toBe('Cube 2');
    const density = getMaterialById('MAT-STEEL-STRUCT')?.density_kg_m3 ?? 7850;
    expect(live!.massKg).toBeCloseTo(8e-6 * density, 9);

    // World AABB helper agrees with the report's world block (pinned updateWorldMatrix path).
    const aabb = computeWorldAabb(occs[1]);
    expect(aabb.min.x).toBeCloseTo(0.04, 9);
    expect(aabb.max.x).toBeCloseTo(0.06, 9);
    // No overlaps between the two cubes → no clash pairs flagged in the tree.
    expect(computeClashPairs(occs)).toHaveLength(0);

    // Rejected input: malformed payloads never parse.
    expect(parseAssemblyReportResponse(null)).toBeNull();
    expect(parseAssemblyReportResponse({ status: 'success', items: 3, bom: [] })).toBeNull();
    expect(parseAssemblyReportResponse({ status: 'success', items: [{}], bom: [] })).toBeNull();
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// Real requests: traced contract + service-state transitions
// ─────────────────────────────────────────────────────────────────────────────

describe('10.007 · real requests against the traced /cad/assembly-report contract', () => {
  it('issues the traced request and feeds revision-matched bounds and BOM data to the inspector', async () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    await seedRotatedMembers(result);
    const secondMember = `member:${result.current.members[1].id}`;

    await act(async () => {
      await result.current.refreshAssemblyReport();
    });

    // The request matches the traced endpoint contract exactly.
    expect(fake!.requests).toHaveLength(1);
    const req = fake!.requests[0];
    expect(req.spec.kind).toBe('assembly');
    expect(req.spec.items).toHaveLength(2);
    // mm dimensions and degree rotations (AssemblyItem wire units).
    expect(req.spec.items[1].spec).toEqual({ kind: 'box', length: 300, width: 20, height: 50 });
    expect(req.spec.items[1].x).toBeCloseTo(350, 9);
    expect(req.spec.items[1].ry).toBe(60);
    expect(req.spec.items[0].ry).toBe(30);
    // per-item densities by index, resolved through the material table.
    expect(req.item_densities).toEqual([
      { index: 0, material_id: 'MAT-STEEL-STRUCT', density_kg_m3: STEEL_DENSITY },
      { index: 1, material_id: 'MAT-STEEL-STRUCT', density_kg_m3: STEEL_DENSITY },
    ]);

    // Service-state transitions come from the real request outcome.
    expect(result.current.assemblyLive.status).toBe('available');

    const rep = result.current.inspect({ occurrenceId: secondMember })!;
    expect(rep.revision).toBe(result.current.assemblyRevision);
    expect(rep.live).not.toBeNull();
    expect(rep.live!.revision).toBe(result.current.assemblyRevision);
    expect(rep.valueSources.bom).toBe('service');
    expect(rep.valueSources.world).toBe('estimate'); // F05 keeps world bounds estimates
  });

  it('derives service state from real outcomes only: unreachable → unavailable, rejected → failed, then available', async () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    await seedRotatedMembers(result);

    fake!.kill();
    await act(async () => {
      await result.current.refreshAssemblyReport();
    });
    expect(result.current.assemblyLive.status).toBe('unavailable');
    expect(result.current.assemblyLive.error).toMatch(/unreachable/i);

    fake!.restart();
    fake!.failNextWith(422);
    await act(async () => {
      await result.current.refreshAssemblyReport();
    });
    expect(result.current.assemblyLive.status).toBe('failed');
    expect(result.current.assemblyLive.error).toMatch(/HTTP 422/);

    fake!.corruptNext();
    await act(async () => {
      await result.current.refreshAssemblyReport();
    });
    expect(result.current.assemblyLive.status).toBe('failed');
    expect(result.current.assemblyLive.error).toMatch(/Malformed/i);

    await act(async () => {
      await result.current.refreshAssemblyReport();
    });
    expect(result.current.assemblyLive.status).toBe('available');
    expect(result.current.assemblyLive.error).toBeNull();
  });

  it('discards a pending response delivered after an edit and keeps estimates labeled', async () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    await seedRotatedMembers(result);
    const secondMember = `member:${result.current.members[1].id}`;
    await act(async () => {
      await result.current.refreshAssemblyReport();
    });

    // A slow request is in flight…
    fake!.holdNext();
    await act(async () => {
      void result.current.refreshAssemblyReport();
    });
    // …the part is moved (an edit)…
    await act(async () => {
      result.current.updateSelectedMember({ cx: 0.9 });
    });
    expect(result.current.assemblyRevision).toBeGreaterThan(0);

    // …and the pre-edit response arrives late: it must be discarded.
    await act(async () => {
      fake!.deliverHeld();
    });
    expect(result.current.assemblyLive.response).toBeNull();
    const rep = result.current.inspect({ occurrenceId: secondMember })!;
    expect(rep.live).toBeNull();
    // Estimates stay available and distinctly labeled.
    expect(rep.valueSources.local).toBe('estimate');
    expect(rep.valueSources.bom).toBe('estimate');
    expect(rep.local.massKg).toBeCloseTo(3e-4 * STEEL_DENSITY, 12);

    // Only recomputed values become current.
    await act(async () => {
      await result.current.refreshAssemblyReport();
    });
    const fresh = result.current.inspect({ occurrenceId: secondMember })!;
    expect(fresh.live).not.toBeNull();
    expect(fresh.live!.centerOfMassMm[0]).toBeCloseTo(900, 6); // post-move x = 0.9 m
    expect(fresh.live!.revision).toBe(result.current.assemblyRevision);
  });

  // 11.008 C3 regression: the service is killed AFTER values were accepted,
  // with no user request in between. The health poll must discard the live
  // values so nothing stale is presented as current (the browser-replay
  // service-off-no-request.json failure mode).
  it('killing the service after acceptance discards live values without a new request (11.008 C3)', async () => {
    vi.useFakeTimers();
    try {
      const { result } = renderHook(() => useProject(), { wrapper });
      await seedRotatedMembers(result);
      await act(async () => {
        await result.current.refreshAssemblyReport();
      });
      expect(result.current.assemblyLive.status).toBe('available');
      expect(result.current.assemblyLive.response).not.toBeNull();

      fake!.kill(); // service dies silently — no refresh is requested
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1500);
      });
      expect(result.current.assemblyLive.status).toBe('unavailable');
      expect(result.current.assemblyLive.response).toBeNull();
      const member = `member:${result.current.members[1].id}`;
      expect(result.current.inspect({ occurrenceId: member })!.live).toBeNull();

      // Service returns: values stay discarded until an explicit refresh
      // (the poll never resurrects values on its own).
      fake!.restart();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1500);
      });
      expect(result.current.assemblyLive.status).toBe('unavailable');
      expect(result.current.assemblyLive.response).toBeNull();
      await act(async () => {
        await result.current.refreshAssemblyReport();
      });
      expect(result.current.assemblyLive.status).toBe('available');
      expect(result.current.assemblyLive.response).not.toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// Prove (the exact scenario in the brief)
// ─────────────────────────────────────────────────────────────────────────────

describe('10.007 · prove: second rotated occurrence vs the live response', () => {
  it('reconciles ID, material, mass and world extents with the live response, then survives kill → move → restart → stale delivery', async () => {
    // The tree-selection link is the exact hook ModernApp passes to ProjectHierarchy.
    const harness = renderHook(() => {
      const [treeNode, setTreeNode] = useState<string | null>(null);
      const project = useProject();
      const handleSelectNode = useTreeSelectionLink(treeNode, setTreeNode);
      return { ...project, treeNode, handleSelectNode };
    }, { wrapper });

    await seedRotatedMembers(harness.result);
    const [firstMember, secondMember] = harness.result.current.members.map(m => `member:${m.id}`);
    expect(harness.result.current.occurrences.map(o => o.occurrenceId)).toEqual([firstMember, secondMember]);

    // Choose ONLY the second rotated occurrence (tree selection id = occurrence id).
    await act(async () => {
      harness.result.current.handleSelectNode(secondMember);
    });
    expect(harness.result.current.selectedOccurrenceId).toBe(secondMember);
    expect(harness.result.current.treeNode).toBe(secondMember);
    // The first rotated occurrence is not selected.
    expect(harness.result.current.selectedOccurrenceId).not.toBe(firstMember);

    // Selection connects to live results (first real request).
    await act(async () => {});
    expect(harness.result.current.assemblyLive.status).toBe('available');
    expect(fake!.requests.length).toBeGreaterThanOrEqual(1);

    const rep = harness.result.current.inspect({ occurrenceId: secondMember })!;
    const live = rep.live!;

    // ID ↔ response row.
    expect(rep.occurrenceId).toBe(secondMember);
    expect(live.index).toBe(1);
    expect(live.label).toBe('beam-2');

    // Material ↔ response density.
    expect(live.densityKgM3).toBeCloseTo(STEEL_DENSITY, 9);
    expect(rep.densityKgM3).toBeCloseTo(STEEL_DENSITY, 9);

    // Mass ↔ response mass (300 × 20 × 50 mm × 7850 kg/m³ = 2.355 kg).
    const expectedMass = 3e-4 * STEEL_DENSITY;
    expect(live.massKg).toBeCloseTo(expectedMass, 6);
    expect(rep.local.massKg).toBeCloseTo(expectedMass, 9);

    // World extents ↔ live response: the service-transformed world COM must land
    // at the estimate's world AABB centre, and the reported bounds size is the
    // transformed world size (F05).
    expect(live.centerOfMassMm[0] / 1000).toBeCloseTo(rep.world.center.x, 6);
    expect(live.centerOfMassMm[1] / 1000).toBeCloseTo(rep.world.center.y, 6);
    expect(live.centerOfMassMm[2] / 1000).toBeCloseTo(rep.world.center.z, 6);
    expect(live.bboxSizeMm[0]).toBeCloseTo(rep.world.size.x * 1000, 6);
    expect(live.bboxSizeMm[1]).toBeCloseTo(20, 6);
    expect(live.bboxSizeMm[2]).toBeCloseTo(rep.world.size.z * 1000, 6);

    // World AABB extents agree with an independent rotation computation (60° about Y).
    const exp = expectedSecondWorldAabb();
    expect(rep.world.min.x).toBeCloseTo(exp.min[0], 9);
    expect(rep.world.min.y).toBeCloseTo(exp.min[1], 9);
    expect(rep.world.min.z).toBeCloseTo(exp.min[2], 9);
    expect(rep.world.max.x).toBeCloseTo(exp.max[0], 9);
    expect(rep.world.max.y).toBeCloseTo(exp.max[1], 9);
    expect(rep.world.max.z).toBeCloseTo(exp.max[2], 9);

    // …and its BOM row reconciles.
    expect(live.bomRow).not.toBeNull();
    expect(live.bomRow!.label).toBe('beam-2');
    expect(live.bomRow!.quantity).toBe(1);
    expect(live.bomRow!.unitMassKg).toBeCloseTo(expectedMass, 6);
    expect(live.bomRow!.totalMassKg).toBeCloseTo(expectedMass, 6);
    expect(rep.valueSources.bom).toBe('service');

    // Kill the service, move it, restart and deliver a stale response.
    fake!.holdNext();
    await act(async () => {
      void harness.result.current.refreshAssemblyReport();
    });
    fake!.kill();
    await act(async () => {
      harness.result.current.disconnectAssemblyService();
    });
    expect(harness.result.current.assemblyLive.status).toBe('unavailable');

    // Move the occurrence (the second rotated one).
    await act(async () => {
      harness.result.current.updateSelectedMember({ cx: 0.55 });
    });
    fake!.restart();
    await act(async () => {
      fake!.deliverHeld(); // the pre-move response arrives after restart — stale
    });

    // The stale response is discarded; navigation survives.
    const afterStale = harness.result.current.inspect({ occurrenceId: secondMember })!;
    expect(afterStale.live).toBeNull();
    expect(harness.result.current.assemblyLive.response).toBeNull();
    expect(harness.result.current.selectedOccurrenceId).toBe(secondMember);
    expect(harness.result.current.treeNode).toBe(secondMember);
    expect(harness.result.current.occurrences).toHaveLength(2);
    // Killing the service sticks until a recomputed request succeeds.
    expect(harness.result.current.assemblyLive.status).toBe('unavailable');

    // Only recomputed values become current.
    await act(async () => {
      await harness.result.current.refreshAssemblyReport();
    });
    expect(harness.result.current.assemblyLive.status).toBe('available');
    const current = harness.result.current.inspect({ occurrenceId: secondMember })!;
    expect(current.live).not.toBeNull();
    expect(current.live!.centerOfMassMm[0]).toBeCloseTo(550, 6); // post-move x = 0.55 m
    expect(current.live!.massKg).toBeCloseTo(expectedMass, 6);
    expect(current.live!.revision).toBe(harness.result.current.assemblyRevision);
  });

  it('resolves selection by occurrence ID in both directions without hijacking navigation', async () => {
    const harness = renderHook(() => {
      const [treeNode, setTreeNode] = useState<string | null>(null);
      const project = useProject();
      const handleSelectNode = useTreeSelectionLink(treeNode, setTreeNode);
      return { ...project, treeNode, handleSelectNode };
    }, { wrapper });

    act(() => harness.result.current.setBodyParts([makeCube('a', 'Cube 1', 0, 0.01), makeCube('b', 'Cube 2', 0.05, 0.02)]));
    await act(async () => {});

    // tree → inspector
    await act(async () => {
      harness.result.current.handleSelectNode('body:b');
    });
    expect(harness.result.current.selectedOccurrenceId).toBe('body:b');

    // inspector → tree
    await act(async () => {
      harness.result.current.selectOccurrence('body:a');
    });
    expect(harness.result.current.treeNode).toBe('body:a');

    // A non-occurrence tree node clears the inspector and the tree keeps it
    // (navigation is preserved — the #79 forcing revert is rejected).
    await act(async () => {
      harness.result.current.handleSelectNode('furniture-node-3');
    });
    expect(harness.result.current.treeNode).toBe('furniture-node-3');
    expect(harness.result.current.selectedOccurrenceId).toBeNull();
    expect(harness.result.current.inspect({ occurrenceId: 'body:a' })).not.toBeNull(); // data intact
  });

  it('rejects mismatched revisions and malformed responses without corrupting prior work', async () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    await seedRotatedMembers(result);
    const secondMember = `member:${result.current.members[1].id}`;
    await act(async () => {
      await result.current.refreshAssemblyReport();
    });
    expect(result.current.inspect({ occurrenceId: secondMember })!.live).not.toBeNull();
    const before = result.current.inspect({ occurrenceId: secondMember })!;

    // Failing control 1: a malformed response is rejected and never fed.
    fake!.corruptNext();
    await act(async () => {
      await result.current.refreshAssemblyReport();
    });
    expect(result.current.assemblyLive.status).toBe('failed');
    const afterFailure = result.current.inspect({ occurrenceId: secondMember })!;
    // Estimates and selection survive the failure intact.
    expect(afterFailure.occurrenceId).toBe(before.occurrenceId);
    if (before.local.massKg === null || afterFailure.local.massKg === null) throw Error('Known-density member is missing mass');
    expect(afterFailure.local.massKg).toBeCloseTo(before.local.massKg, 12);

    // Failing control 2: rejected input — wrong revision and unknown occurrence.
    expect(result.current.inspect({ occurrenceId: secondMember, revision: 9999 })).toBeNull();
    expect(result.current.inspect({ occurrenceId: 'no-such-occurrence' })).toBeNull();
  });

  it('survives save + reopen: selection and estimates persist, live values are discarded on reopen', async () => {
    const { result } = renderHook(() => useProject(), { wrapper });
    await seedRotatedMembers(result);
    const secondMember = `member:${result.current.members[1].id}`;
    await act(async () => {
      result.current.selectOccurrence(secondMember);
    });
    await act(async () => {
      await result.current.refreshAssemblyReport();
    });
    const before = result.current.inspect({ occurrenceId: secondMember })!;
    expect(before.live).not.toBeNull();
    const raw = result.current.exportProjectFile();

    await act(async () => {
      result.current.openProjectFile(raw);
    });

    expect(result.current.occurrences).toHaveLength(2);
    expect(result.current.selectedOccurrenceId).toBe(secondMember); // navigation survives
    const after = result.current.inspect({ occurrenceId: secondMember })!;
    if (before.local.massKg === null) throw Error('Expected a known member mass');
    expect(after.local.massKg).toBeCloseTo(before.local.massKg, 12);
    expect(after.world.min.x).toBeCloseTo(before.world.min.x, 9);
    // Reopening is an edit: the old live response can no longer be revision-matched.
    expect(after.live).toBeNull();
    expect(result.current.assemblyLive.response).toBeNull();
    expect(after.valueSources.bom).toBe('estimate');
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// Live probe — visible skip when no real CAD service is available
// ─────────────────────────────────────────────────────────────────────────────

const liveServiceUrl =
  (typeof process !== 'undefined' && process.env ? process.env.SZM_CAD_SERVICE_URL : undefined) || null;

(liveServiceUrl ? describe : describe.skip)(
  '10.007 · live CAD service probe (SZM_CAD_SERVICE_URL)',
  () => {
    it('agrees with the real /cad/assembly-report on ID, material, mass and world extents', async () => {
      // Real network — no fetch double inside this test.
      fake!.uninstall();
      fake = null;
      vi.stubEnv('VITE_CAD_SERVICE_URL', liveServiceUrl!);
      try {
        const harness = renderHook(() => {
          const [treeNode, setTreeNode] = useState<string | null>(null);
          const project = useProject();
          const handleSelectNode = useTreeSelectionLink(treeNode, setTreeNode);
          return { ...project, treeNode, handleSelectNode };
        }, { wrapper });

        await seedRotatedMembers(harness.result);
        const secondMember = `member:${harness.result.current.members[1].id}`;
        await act(async () => {
          harness.result.current.handleSelectNode(secondMember);
        });
        await act(async () => {
          await harness.result.current.refreshAssemblyReport();
        });

        expect(harness.result.current.assemblyLive.status).toBe('available');
        const rep = harness.result.current.inspect({ occurrenceId: secondMember })!;
        const live = rep.live!;
        expect(live.label).toBe('beam-2');
        expect(live.index).toBe(1);
        expect(live.densityKgM3).toBeCloseTo(STEEL_DENSITY, 6);
        const expectedMass = 3e-4 * STEEL_DENSITY;
        expect(live.massKg!).toBeCloseTo(expectedMass, 4);
        expect(rep.local.massKg).toBeCloseTo(expectedMass, 9);
        expect(live.centerOfMassMm[0] / 1000).toBeCloseTo(rep.world.center.x, 4);
        expect(live.bboxSizeMm[0]).toBeCloseTo(rep.world.size.x * 1000, 2);
        expect(live.bomRow!.unitMassKg!).toBeCloseTo(expectedMass, 4);
      } finally {
        vi.unstubAllEnvs();
      }
    });
  },
);
