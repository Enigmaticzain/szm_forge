import { sceneOrientation, synchronizeAssetPoses } from '../offline/viewportUnits';
import { isGearboxStudy, type GearboxStudy, type GearboxStudyInput } from '../components/mechanical/gearboxOperatingPoint';
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  clearPersistedProject,
  encodeProjectFile,
  restoreProjectFile,
  loadPersistedProject,
  persistProject,
  type PersistResult,
  type PersistedSketchModel,
} from '../offline/projectPersistence';
import {
  contractFromSceneShapes,
  lengthUnitToMetres,
  materialSelectionForOccurrence,
  isResultCurrent,
  reconcileContractWithBodyShapes,
  updateOccurrencePlacement,
  updateOccurrenceMaterial,
  type PartContract,
  type PartResult,
  type Placement,
} from '../offline/partContract';
import type { FamilyDocument } from '../offline/familyOccurrence';
import {
  addAssetOccurrence as addAssetOccurrenceToProject,
  decodeAssetRefsProject,
  removeAssetOccurrence as removeAssetOccurrenceFromProject,
  type AssetOccurrence,
  type AssetRecord,
  type AssetRefsProject,
} from '../offline/assetRefs';
import {
  createFurniture,
  runAIImprove as apiAI,
  runLimitSweep as apiLimits,
  setLoad as apiSetLoad,
  getPresetMembers,
} from '../services/furnitureWorkshop';
import {
  type AIInsightDto,
  type FurniturePart,
  type FurnitureType,
  type LimitSweepRow,
  type ProjectState,
} from '../workshop/furnitureEngine';
import {
  attachPosition,
  createMember,
  type AttachEnd,
  type MemberKind,
  type StructuralMember,
} from '../workshop/structuralAssembly';
import { solveStructuralBackend } from '../services/structuralApi';
import { getMaterialById, inspectPartMass, type PartMaterialSelection } from '../offline/materials';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { Joint } from '../components/BodyDesign/BodyDesignLayout';

// ── Assembly inspector: shared request/response boundary (10.007 · F25) ───────
// Ported by function from 6.002 (#79 @ 20f9a07a9) and upgraded: the inspector is
// fed with revision-matched bounds and BOM data from the REAL assembly report
// endpoint traced on this base — `POST /cad/assembly-report`
// (cad_service/main.py:702, handler `assembly_report(req: AssemblyReportRequest)`).
// The node backend proxies `/api/cad/assembly-report` → `${CAD_SERVICE_URL}/cad/…`
// (webui/backend/server.js:2637 strips the `/api` prefix), which is the same
// request/response boundary the webui CadWorkbench already uses.
//
// Service-state transitions come from real requests (idle → pending →
// available | unavailable | failed). Offline values are always labeled
// estimates; pending responses are discarded after edits or disconnects and
// only recomputed values become current (7.001 invalidation semantics).
// World bounds reuse Three.js `Object3D.updateWorldMatrix(updateParents, …)`
// (pinned reference, MIT — codes/three.js-dev/src/core/Object3D.js) with Euler
// order 'ZYX', which composes Rz·Ry·Rx exactly like the service placement
// `translate ∘ Rz ∘ Ry ∘ Rx` (cad_service/main.py `_item_placement`).

export type InspectionUnit = 'm' | 'mm';
export type InspectorServiceStatus = 'idle' | 'pending' | 'available' | 'unavailable' | 'failed';
/** How one value block was produced. Estimates are always distinctly labeled. */
export type ReportValueSource = 'estimate' | 'service';

export interface Vec3 {
  x: number;
  y: number;
  z: number;
}

/**
 * One placed instance of a shared part definition. The `occurrenceId` is also
 * the project-tree leaf id, so tree selection resolves to the inspected
 * occurrence in both directions. `instanceIndex` counts occurrences sharing
 * `definitionId` and is stable across save/reload (derived from authored order).
 *
 * Placement rotation is stored in DEGREES to match the traced service contract
 * (`AssemblyItem.rx/ry/rz` are degrees; cad_service `_item_placement` applies
 * `math.radians`). The authored `StructuralMember.rotY` has no pinned unit in
 * this tree (no production writer sets it non-zero), so it is mapped to `ry`
 * degrees; the radians reading used implicitly by #79 is rejected here because
 * the live request/response boundary is authoritative for this integration.
 */
export interface AssemblyOccurrence {
  occurrenceId: string;
  definitionId: string;
  instanceIndex: number;
  label: string;
  kind: 'body' | 'member';
  /** Undefined uses the legacy catalogue estimate. Null explicitly withholds mass. */
  boundDensity?: number | null;
  materialId: string;
  /** Unit of the authored `localSize`. */
  unit: InspectionUnit;
  localSize: Vec3;
  /** Canonical metres plus degrees — one conversion point for THREE and the service. */
  placement: {
    x: number;
    y: number;
    z: number;
    rotationDeg: { x: number; y: number; z: number };
  };
}

/** The shared request the inspector issues against the report boundary. */
export interface InspectionRequest {
  occurrenceId: string;
  /** Optional revision guard; the report is only served when it matches. */
  revision?: number;
}

/** BOM row as returned by the live service (`bom` entries of the response). */
export interface LiveBomRow {
  rowId: string;
  label: string;
  specKind: string;
  quantity: number;
  unitVolumeMm3: number;
  unitMassKg: number | null;
  totalMassKg: number | null;
}

/** System bounds block of the live response (`system`). */
export interface LiveSystemBounds {
  centerOfMassMm: number[] | null;
  bboxMinMm: number[] | null;
  bboxMaxMm: number[] | null;
  bboxSizeMm: number[] | null;
}

/** One per-item row of the live response (`items`), normalized from the wire. */
export interface LiveAssemblyItem {
  occurrenceId: string;
  materialId: string;
  bomRowId: string;
  index: number;
  label: string;
  volumeMm3: number;
  densityKgM3: number | null;
  massKg: number | null;
  centerOfMassMm: [number, number, number];
  bboxSizeMm: [number, number, number];
  triangles: number;
}

/** Normalized `POST /cad/assembly-report` response (see cad_service/main.py:702). */
export interface AssemblyReportData {
  status: string;
  densityKgM3: number | null;
  items: LiveAssemblyItem[];
  bom: LiveBomRow[];
  system: LiveSystemBounds;
  total: { count: number; volumeMm3: number; massKg: number | null };
}

/**
 * Revision-matched live values for one occurrence. Present only when an accepted
 * service response matches the current assembly revision; estimates stay visible
 * and labeled either way.
 */
export interface LiveOccurrenceValues {
  /** Assembly revision the accepted response was computed for. */
  revision: number;
  /** Response item index (matches the request order). */
  index: number;
  label: string;
  volumeMm3: number;
  densityKgM3: number | null;
  massKg: number | null;
  /** World center of mass (mm) — the response transforms this by the item placement. */
  centerOfMassMm: [number, number, number];
  /** Local bounds size (mm) as reported by the service (F05: untransformed). */
  bboxSizeMm: [number, number, number];
  bomRow: LiveBomRow | null;
  system: LiveSystemBounds;
}

/** Response served to the desktop inspector (and any dashboard report alike). */
export interface OccurrenceReport {
  occurrenceId: string;
  definitionId: string;
  instanceIndex: number;
  label: string;
  materialId: string;
  materialName: string;
  densityKgM3: number | null;
  unit: InspectionUnit;
  /** Authored geometry, canonical metres — estimate. */
  local: {
    size: Vec3;
    volumeM3: number;
    massKg: number | null;
    center: Vec3;
  };
  /** Geometry transformed to world via Three.js updateWorldMatrix — estimate. */
  world: {
    position: Vec3;
    size: Vec3;
    min: Vec3;
    max: Vec3;
    center: Vec3;
  };
  /** BOM row this occurrence rolls up into (estimate grouping). */
  bomRowId: string;
  /** Overlapping occurrence ids (offline AABB estimate). */
  clashes: string[];
  /** Distinct labeling of every value block (F25). */
  valueSources: {
    local: ReportValueSource;
    world: ReportValueSource;
    mass: ReportValueSource;
    bom: ReportValueSource;
  };
  /** Revision-matched live values from the service, or null (estimates only). */
  live: LiveOccurrenceValues | null;
  serviceStatus: InspectorServiceStatus;
  reportError: string | null;
  /** Assembly revision this report was computed at. */
  revision: number;
}

export interface BomRow {
  bomRowId: string;
  definitionId: string;
  label: string;
  materialId: string;
  materialName: string;
  quantity: number;
  unit: InspectionUnit;
  unitVolumeM3: number;
  unitMassKg: number | null;
  totalMassKg: number | null;
}

function toMetres(value: number, unit: InspectionUnit): number {
  return unit === 'mm' ? value * 0.001 : value;
}

const DEFAULT_DENSITY_KG_M3 = 7850;

/** mm per canonical metre for the mm-based service contract. */
const M_TO_MM = 1000;

const SELECTED_OCCURRENCE_KEY = 'szm_forge_selected_occurrence_v1';

function loadSelectedOccurrence(): string | null {
  try {
    if (typeof localStorage === 'undefined') return null;
    return localStorage.getItem(SELECTED_OCCURRENCE_KEY);
  } catch {
    return null;
  }
}

function persistSelectedOccurrence(id: string | null): void {
  try {
    if (typeof localStorage === 'undefined') return;
    if (id === null) localStorage.removeItem(SELECTED_OCCURRENCE_KEY);
    else localStorage.setItem(SELECTED_OCCURRENCE_KEY, id);
  } catch {
    /* ignore quota / privacy-mode errors — selection is a convenience, not data */
  }
}

/**
 * Build the flat occurrence list the inspector reasons over, from the project's
 * authored `bodyParts` and `members`. Two boxes therefore become two instances
 * of the `box` definition (instanceIndex 0 and 1). Ported from 6.002.
 */
export function resolveOccurrences(
  bodyParts: SceneObject[],
  members: StructuralMember[],
  options: { bodyUnit?: InspectionUnit; memberUnit?: InspectionUnit } = {},
): AssemblyOccurrence[] {
  const bodyUnit = options.bodyUnit ?? 'm';
  const memberUnit = options.memberUnit ?? 'm';
  const occurrences: AssemblyOccurrence[] = [];
  const defCounts: Record<string, number> = {};

  bodyParts.forEach((bp, index) => {
    const definitionId = bp.type;
    const angles = new THREE.Euler().setFromQuaternion(sceneOrientation(bp.rotation), 'ZYX');
    const instanceIndex = defCounts[definitionId] ?? 0;
    defCounts[definitionId] = instanceIndex + 1;
    occurrences.push({
      occurrenceId: `body:${bp.id}`,
      definitionId,
      instanceIndex,
      label: bp.name || `${bp.type} ${index + 1}`,
      kind: 'body',
      materialId: bp.materialId ?? 'MAT-STEEL-STRUCT',
      unit: bp.lengthUnit ?? bodyUnit,
      localSize: { ...bp.size },
      placement: {
        x: toMetres(bp.position.x, bp.lengthUnit ?? bodyUnit),
        y: toMetres(bp.position.y, bp.lengthUnit ?? bodyUnit),
        z: toMetres(bp.position.z, bp.lengthUnit ?? bodyUnit),
        rotationDeg: {
          x: THREE.MathUtils.radToDeg(angles.x) || 0,
          y: THREE.MathUtils.radToDeg(angles.y) || 0,
          z: THREE.MathUtils.radToDeg(angles.z) || 0,
        },
      },
    });
  });

  const memberDefCounts: Record<string, number> = {};
  members.forEach((m, index) => {
    const definitionId = `member:${m.kind}`;
    const instanceIndex = memberDefCounts[definitionId] ?? 0;
    memberDefCounts[definitionId] = instanceIndex + 1;
    occurrences.push({
      occurrenceId: `member:${m.id}`,
      definitionId,
      instanceIndex,
      label: m.name || `${m.kind} ${index + 1}`,
      kind: 'member',
      materialId: m.materialId,
      unit: memberUnit,
      localSize: { x: m.length, y: m.height, z: m.width },
      placement: {
        x: m.cx,
        y: m.cy,
        z: m.cz,
        // Authored rotY maps to the service `ry` axis (degrees) — see note above.
        rotationDeg: { x: 0, y: m.rotY, z: 0 },
      },
    });
  });

  return occurrences;
}

/**
 * World-space axis-aligned bounds through the pinned Three.js world-matrix
 * path. Euler order 'ZYX' reproduces the service placement composition
 * (translate ∘ Rz ∘ Ry ∘ Rx), so a rotated occurrence resolves to the same
 * pose the report endpoint applies before transforming centres of mass.
 */
export function computeWorldAabb(occ: AssemblyOccurrence): { min: Vec3; max: Vec3 } {
  const sx = toMetres(occ.localSize.x, occ.unit) / 2;
  const sy = toMetres(occ.localSize.y, occ.unit) / 2;
  const sz = toMetres(occ.localSize.z, occ.unit) / 2;
  const obj = new THREE.Object3D();
  obj.position.set(occ.placement.x, occ.placement.y, occ.placement.z);
  obj.rotation.order = 'ZYX'; // Rz·Ry·Rx — same composition as _item_placement
  obj.rotation.set(
    (occ.placement.rotationDeg.x * Math.PI) / 180,
    (occ.placement.rotationDeg.y * Math.PI) / 180,
    (occ.placement.rotationDeg.z * Math.PI) / 180,
    'ZYX',
  );
  obj.updateWorldMatrix(true, false);
  const m = obj.matrixWorld;
  const min: Vec3 = { x: Infinity, y: Infinity, z: Infinity };
  const max: Vec3 = { x: -Infinity, y: -Infinity, z: -Infinity };
  for (const cx of [-1, 1]) {
    for (const cy of [-1, 1]) {
      for (const cz of [-1, 1]) {
        const corner = new THREE.Vector3(cx * sx, cy * sy, cz * sz).applyMatrix4(m);
        min.x = Math.min(min.x, corner.x);
        min.y = Math.min(min.y, corner.y);
        min.z = Math.min(min.z, corner.z);
        max.x = Math.max(max.x, corner.x);
        max.y = Math.max(max.y, corner.y);
        max.z = Math.max(max.z, corner.z);
      }
    }
  }
  return { min, max };
}

function aabbOverlaps(aMin: Vec3, aMax: Vec3, bMin: Vec3, bMax: Vec3, eps = 1e-9): boolean {
  return (
    aMin.x <= bMax.x + eps && aMax.x >= bMin.x - eps &&
    aMin.y <= bMax.y + eps && aMax.y >= bMin.y - eps &&
    aMin.z <= bMax.z + eps && aMax.z >= bMin.z - eps
  );
}

/**
 * The single occurrence-aware, unit-aware estimator shared by the inspector and
 * the report (unit fix from 6.002: dimensions convert through the authored
 * `unit` before any volume or mass arithmetic). Every value it computes is an
 * ESTIMATE — `valueSources` labels it as such; `live` carries the revision-
 * matched service values separately.
 */
export function computeOccurrenceReport(
  occ: AssemblyOccurrence,
  all: AssemblyOccurrence[],
  getMaterial: (id: string) => { name: string; density: number } | undefined,
  live: LiveOccurrenceValues | null = null,
  serviceStatus: InspectorServiceStatus = 'idle',
  reportError: string | null = null,
  revision = 0,
): OccurrenceReport {
  const sizeM: Vec3 = {
    x: toMetres(occ.localSize.x, occ.unit),
    y: toMetres(occ.localSize.y, occ.unit),
    z: toMetres(occ.localSize.z, occ.unit),
  };
  const volumeM3 = sizeM.x * sizeM.y * sizeM.z;
  const mat = getMaterial(occ.materialId);
  const density = occ.boundDensity === undefined ? mat?.density ?? DEFAULT_DENSITY_KG_M3 : occ.boundDensity;
  const massKg = density === null ? null : volumeM3 * density;

  const aabb = computeWorldAabb(occ);
  const worldSize: Vec3 = {
    x: aabb.max.x - aabb.min.x,
    y: aabb.max.y - aabb.min.y,
    z: aabb.max.z - aabb.min.z,
  };
  const worldCenter: Vec3 = {
    x: (aabb.min.x + aabb.max.x) / 2,
    y: (aabb.min.y + aabb.max.y) / 2,
    z: (aabb.min.z + aabb.max.z) / 2,
  };

  const aabbs = new Map<string, { min: Vec3; max: Vec3 }>();
  for (const o of all) aabbs.set(o.occurrenceId, computeWorldAabb(o));

  const clashes = all
    .filter(o => o.occurrenceId !== occ.occurrenceId)
    .filter(o => {
      const b = aabbs.get(o.occurrenceId);
      return b ? aabbOverlaps(aabb.min, aabb.max, b.min, b.max) : false;
    })
    .map(o => o.occurrenceId);

  return {
    occurrenceId: occ.occurrenceId,
    definitionId: occ.definitionId,
    instanceIndex: occ.instanceIndex,
    label: occ.label,
    materialId: occ.materialId,
    materialName: mat?.name ?? occ.materialId,
    densityKgM3: density,
    unit: occ.unit,
    local: { size: sizeM, volumeM3, massKg, center: { x: 0, y: 0, z: 0 } },
    world: {
      position: { x: occ.placement.x, y: occ.placement.y, z: occ.placement.z },
      size: worldSize,
      min: aabb.min,
      max: aabb.max,
      center: worldCenter,
    },
    bomRowId: estimateRowId(occ),
    clashes,
    valueSources: {
      local: 'estimate',
      world: 'estimate',
      mass: 'estimate',
      bom: live?.bomRow ? 'service' : 'estimate',
    },
    live,
    serviceStatus,
    reportError,
    revision,
  };
}

function estimateRowId(occ: AssemblyOccurrence) {
  const base = `bom:${occ.definitionId}:${occ.materialId}`;
  return occ.boundDensity === undefined ? base : `${base}:${occ.boundDensity}:${occ.unit}:${occ.localSize.x},${occ.localSize.y},${occ.localSize.z}`;
}

/** BOM roll-up estimate: one row per (definition, material) group. Ported from 6.002. */
export function computeBomRows(
  occurrences: AssemblyOccurrence[],
  getMaterial: (id: string) => { name: string; density: number } | undefined,
): BomRow[] {
  const groups = new Map<string, AssemblyOccurrence[]>();
  for (const o of occurrences) {
    const key = estimateRowId(o);
    const arr = groups.get(key) ?? [];
    arr.push(o);
    groups.set(key, arr);
  }
  const rows: BomRow[] = [];
  for (const [, group] of groups) {
    const first = group[0];
    const v =
      toMetres(first.localSize.x, first.unit) *
      toMetres(first.localSize.y, first.unit) *
      toMetres(first.localSize.z, first.unit);
    const mat = getMaterial(first.materialId);
    const density = first.boundDensity === undefined ? mat?.density ?? DEFAULT_DENSITY_KG_M3 : first.boundDensity;
    const unitMass = density === null ? null : v * density;
    rows.push({
      bomRowId: estimateRowId(first),
      definitionId: first.definitionId,
      label: first.label,
      materialId: first.materialId,
      materialName: mat?.name ?? first.materialId,
      quantity: group.length,
      unit: first.unit,
      unitVolumeM3: v,
      unitMassKg: unitMass,
      totalMassKg: unitMass === null ? null : unitMass * group.length,
    });
  }
  return rows;
}

/** All overlapping occurrence pairs (offline AABB estimate). Ported from 6.002. */
export function computeClashPairs(
  occurrences: AssemblyOccurrence[],
): { i: string; j: string; labelI: string; labelJ: string }[] {
  const withAabb = occurrences.map(o => ({ o, ...computeWorldAabb(o) }));
  const pairs: { i: string; j: string; labelI: string; labelJ: string }[] = [];
  for (let a = 0; a < withAabb.length; a++) {
    for (let b = a + 1; b < withAabb.length; b++) {
      const ca = withAabb[a];
      const cb = withAabb[b];
      if (aabbOverlaps(ca.min, ca.max, cb.min, cb.max)) {
        pairs.push({ i: ca.o.occurrenceId, j: cb.o.occurrenceId, labelI: ca.o.label, labelJ: cb.o.label });
      }
    }
  }
  return pairs;
}

// ── Live assembly report: request builder + response parser ───────────────────
// Wire shapes mirror cad_service/main.py on this base (AssemblyReportRequest /
// AssemblySpec / AssemblyItem / _ItemDensity and the `assembly_report` payload).

export interface AssemblyItemSpecWire {
  kind: string;
  [key: string]: unknown;
}

export interface AssemblyItemWire {
  id: string;
  material_id: string;
  label: string;
  spec: AssemblyItemSpecWire;
  /** mm — the service mesh frame is millimetre-based. */
  x: number;
  y: number;
  z: number;
  /** degrees — `AssemblyItem.rx/ry/rz` (cad_service `_item_placement`). */
  rx: number;
  ry: number;
  rz: number;
}

export interface AssemblyReportRequestWire {
  spec: { kind: 'assembly'; items: AssemblyItemWire[] };
  density_kg_m3?: number;
  item_densities: { index: number; density_kg_m3: number }[];
}

/**
 * Occurrences that map onto a service `Spec`. Body `custom` geometry has no
 * service spec and is therefore estimate-only (never silently fabricated).
 * The list order defines the request/response `index` mapping.
 */
export function mappableOccurrences(occurrences: AssemblyOccurrence[]): AssemblyOccurrence[] {
  return occurrences.filter(o => {
    if (o.kind === 'member') return true;
    return o.definitionId === 'box' || o.definitionId === 'plate' || o.definitionId === 'cylinder';
  });
}

function occurrenceToSpec(occ: AssemblyOccurrence): AssemblyItemSpecWire {
  const sxMm = toMetres(occ.localSize.x, occ.unit) * M_TO_MM;
  const syMm = toMetres(occ.localSize.y, occ.unit) * M_TO_MM;
  const szMm = toMetres(occ.localSize.z, occ.unit) * M_TO_MM;
  if (occ.definitionId === 'cylinder') {
    // Service cylinders are Z-axis (trimesh.creation.cylinder); the occurrence
    // frame keeps height on Y. Radius/height/mass still reconcile; the live
    // bbox axis order follows the service convention (documented limit).
    return { kind: 'cylinder', radius: Math.min(sxMm, szMm) / 2, height: syMm };
  }
  // Box extents map axis-for-axis: trimesh.creation.box(extents=(length,width,height))
  // spans x/y/z exactly like the occurrence's canonical local box.
  return { kind: 'box', length: sxMm, width: syMm, height: szMm };
}

/** Build the exact `POST /cad/assembly-report` body for the current occurrences. */
export function buildAssemblyReportRequest(
  occurrences: AssemblyOccurrence[],
  getMaterial: (id: string) => { name: string; density: number } | undefined,
): { request: AssemblyReportRequestWire; sentOccurrenceIds: string[] } {
  const sent = mappableOccurrences(occurrences);
  const items: AssemblyItemWire[] = sent.map(occ => ({
    id: occ.occurrenceId,
    material_id: occ.materialId,
    label: occ.label,
    spec: occurrenceToSpec(occ),
    x: occ.placement.x * M_TO_MM,
    y: occ.placement.y * M_TO_MM,
    z: occ.placement.z * M_TO_MM,
    rx: occ.placement.rotationDeg.x,
    ry: occ.placement.rotationDeg.y,
    rz: occ.placement.rotationDeg.z,
  }));
  const item_densities = sent.flatMap((occ, index) => occ.boundDensity === null ? [] : [{
    index,
    density_kg_m3: occ.boundDensity ?? getMaterial(occ.materialId)?.density ?? DEFAULT_DENSITY_KG_M3,
  }]);
  return {
    request: {
      spec: { kind: 'assembly', items },
      item_densities,
    },
    sentOccurrenceIds: sent.map(o => o.occurrenceId),
  };
}

function num(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function mmTriple(value: unknown): [number, number, number] | null {
  if (!Array.isArray(value) || value.length < 3) return null;
  const a = num(value[0]);
  const b = num(value[1]);
  const c = num(value[2]);
  return a === null || b === null || c === null ? null : [a, b, c];
}

/**
 * Validate and normalize a `POST /cad/assembly-report` response. Returns null
 * for malformed payloads so the caller can mark the service 'failed' without
 * corrupting prior work (failing-control path).
 */
export function parseAssemblyReportResponse(json: unknown): AssemblyReportData | null {
  if (typeof json !== 'object' || json === null) return null;
  const raw = json as Record<string, unknown>;
  if (raw.status !== 'success') return null;
  if (!Array.isArray(raw.items) || !Array.isArray(raw.bom)) return null;
  const items: LiveAssemblyItem[] = [];
  for (const entry of raw.items) {
    if (typeof entry !== 'object' || entry === null) return null;
    const e = entry as Record<string, unknown>;
    const index = num(e.index);
    const volumeMm3 = num(e.volume_mm3);
    const com = mmTriple(e.center_of_mass_mm);
    const bbox = mmTriple(e.bbox_size_mm);
    if (index === null || volumeMm3 === null || com === null || bbox === null) return null;
    if (typeof e.occurrence_id !== 'string' || typeof e.material_id !== 'string'
        || typeof e.bom_row_id !== 'string' || index !== items.length) return null;
    items.push({
      occurrenceId: e.occurrence_id,
      materialId: e.material_id,
      bomRowId: e.bom_row_id,
      index,
      label: typeof e.label === 'string' ? e.label : `item-${index}`,
      volumeMm3,
      densityKgM3: num(e.density_kg_m3),
      massKg: num(e.mass_kg),
      centerOfMassMm: com,
      bboxSizeMm: bbox,
      triangles: num(e.triangles) ?? 0,
    });
  }
  const bom: LiveBomRow[] = [];
  for (const entry of raw.bom) {
    if (typeof entry !== 'object' || entry === null) return null;
    const e = entry as Record<string, unknown>;
    if (typeof e.label !== 'string' || typeof e.quantity !== 'number') return null;
    if (typeof e.row_id !== 'string') return null;
    bom.push({
      rowId: e.row_id,
      label: e.label,
      specKind: typeof e.spec_kind === 'string' ? e.spec_kind : '?',
      quantity: e.quantity,
      unitVolumeMm3: num(e.unit_volume_mm3) ?? 0,
      unitMassKg: num(e.unit_mass_kg),
      totalMassKg: num(e.total_mass_kg),
    });
  }
  const systemRaw = (typeof raw.system === 'object' && raw.system !== null ? raw.system : {}) as Record<string, unknown>;
  const totalRaw = (typeof raw.total === 'object' && raw.total !== null ? raw.total : {}) as Record<string, unknown>;
  return {
    status: raw.status,
    densityKgM3: num(raw.density_kg_m3),
    items,
    bom,
    system: {
      centerOfMassMm: Array.isArray(systemRaw.center_of_mass_mm) ? systemRaw.center_of_mass_mm.map(v => num(v) ?? 0) : null,
      bboxMinMm: Array.isArray(systemRaw.bbox_min_mm) ? systemRaw.bbox_min_mm.map(v => num(v) ?? 0) : null,
      bboxMaxMm: Array.isArray(systemRaw.bbox_max_mm) ? systemRaw.bbox_max_mm.map(v => num(v) ?? 0) : null,
      bboxSizeMm: Array.isArray(systemRaw.bbox_size_mm) ? systemRaw.bbox_size_mm.map(v => num(v) ?? 0) : null,
    },
    total: {
      count: num(totalRaw.count) ?? items.length,
      volumeMm3: num(totalRaw.volume_mm3) ?? 0,
      massKg: num(totalRaw.mass_kg),
    },
  };
}

/** Match one occurrence's row in an accepted response (index order + BOM roll-up). */
export function liveValuesForOccurrence(
  occ: AssemblyOccurrence,
  occurrences: AssemblyOccurrence[],
  data: AssemblyReportData,
  revision: number,
  _getMaterial: (id: string) => { name: string; density: number } | undefined,
): LiveOccurrenceValues | null {
  const sent = mappableOccurrences(occurrences);
  const requestIndex = sent.findIndex(o => o.occurrenceId === occ.occurrenceId);
  if (requestIndex < 0) return null;
  const item = data.items.find(i => i.index === requestIndex) ?? null;
  if (!item) return null;

  // Resolve the service's row ID. Equal masses and labels can refer to different parts.
  if (item.occurrenceId !== occ.occurrenceId || item.materialId !== occ.materialId) return null;
  const bomRow = data.bom.find(row => row.rowId === item.bomRowId) ?? null;

  return {
    revision,
    index: item.index,
    label: item.label,
    volumeMm3: item.volumeMm3,
    densityKgM3: item.densityKgM3,
    massKg: item.massKg,
    centerOfMassMm: item.centerOfMassMm,
    bboxSizeMm: item.bboxSizeMm,
    bomRow,
    system: data.system,
  };
}

/**
 * URL for the traced assembly report route. `VITE_CAD_SERVICE_URL` targets the
 * kernel service directly (`POST {base}/cad/assembly-report`); otherwise the
 * node-proxy convention is used (`/api/cad/assembly-report`, stripped to
 * `/cad/…` by webui/backend/server.js:2637, or by the vite dev proxy target).
 */
export function assemblyReportUrl(): string {
  const direct = (import.meta.env.VITE_CAD_SERVICE_URL as string | undefined)?.replace(/\/$/, '');
  if (direct) return `${direct}/cad/assembly-report`;
  const apiBase = (import.meta.env.VITE_FORGE_API_URL as string | undefined)?.replace(/\/$/, '') ?? '';
  return `${apiBase}/api/cad/assembly-report`;
}

/**
 * Health probe URL for the same CAD-service base as the report route.
 * 11.008 C3: an accepted live response must stop presenting as current
 * once the service actually dies — the socket must be observed, not assumed.
 */
export function cadHealthUrl(): string {
  const direct = (import.meta.env.VITE_CAD_SERVICE_URL as string | undefined)?.replace(/\/$/, '');
  if (direct) return `${direct}/cad/health`;
  const apiBase = (import.meta.env.VITE_FORGE_API_URL as string | undefined)?.replace(/\/$/, '') ?? '';
  return `${apiBase}/api/cad/health`;
}

/** Accepted-response + request-pipeline state (real service transitions only). */
export interface AssemblyLiveState {
  status: InspectorServiceStatus;
  /** Assembly revision of the accepted response, or null when none is current. */
  revision: number | null;
  /** Accepted response; cleared on edits and disconnects (only recomputed values become current). */
  response: AssemblyReportData | null;
  error: string | null;
  /** Highest assembly revision that ever carried accepted live values (stale notes). */
  lastSyncedRevision: number | null;
}

const IDLE_LIVE_STATE: AssemblyLiveState = {
  status: 'idle',
  revision: null,
  response: null,
  error: null,
  lastSyncedRevision: null,
};

export interface CustomMaterial {
  id: string;
  name: string;
  density: number; // kg/m³
  yieldStrength: number; // MPa
  restitution: number; // 0 to 1
  color: string; // hex color
  category: string;
}

export const DEFAULT_MATERIALS: CustomMaterial[] = [
  { id: 'm1', name: 'AISI 1020 Steel', density: 7870, yieldStrength: 295, restitution: 0.1, color: '#4444ff', category: 'steel' },
  { id: 'm2', name: 'Al 7075-T6', density: 2810, yieldStrength: 503, restitution: 0.3, color: '#aaaaaa', category: 'alu' },
  { id: 'm3', name: 'Al 6061-T6', density: 2700, yieldStrength: 276, restitution: 0.3, color: '#bbbbbb', category: 'alu' },
  { id: 'm4', name: 'Carbon Fiber (UD)', density: 1600, yieldStrength: 1500, restitution: 0.4, color: '#222222', category: 'composite' },
  { id: 'm5', name: 'Titanium Ti-6Al-4V', density: 4430, yieldStrength: 880, restitution: 0.2, color: '#8888aa', category: 'steel' },
  { id: 'm6', name: 'ABS Plastic', density: 1040, yieldStrength: 40, restitution: 0.6, color: '#dddddd', category: 'plastic' }
];

// A reopened empty project can contain a copy of the defaults. Compare the
// actual fields so edits under an existing material ID still count as work.
function hasCustomCatalogue(materials: CustomMaterial[]): boolean {
  if (materials === DEFAULT_MATERIALS) return false;
  return materials.length !== DEFAULT_MATERIALS.length || materials.some((row, index) => {
    const original = DEFAULT_MATERIALS[index];
    const keys = Object.keys(original) as (keyof CustomMaterial)[];
    return Object.keys(row).length !== keys.length || keys.some(key => row[key] !== original[key]);
  });
}

function getProjectPresetMembers(type: FurnitureType, materialId: string): StructuralMember[] | null {
  if (type === 'motor') return null;
  return getPresetMembers(type, materialId);
}

interface ProjectContextValue {
  project: ProjectState | null;
  parts: FurniturePart[];
  bodyParts: SceneObject[];
  setBodyParts: React.Dispatch<React.SetStateAction<SceneObject[]>>;
  bodyJoints: Joint[];
  setBodyJoints: React.Dispatch<React.SetStateAction<Joint[]>>;
  limits: LimitSweepRow[];
  aiInsights: AIInsightDto[];
  loading: boolean;
  error: string | null;
  furnitureType: FurnitureType;
  setFurnitureType: (t: FurnitureType) => void;
  members: StructuralMember[];
  selectedMemberId: string | null;
  setSelectedMemberId: (id: string | null) => void;
  lastAction: string | null;
  newProject: (name: string) => Promise<void>;
  buildFurniture: (materialId: string, loadKg: number) => Promise<void>;
  loadPreset: (preset: 'table' | 'chair' | 'ladder', materialId: string, loadKg: number) => Promise<void>;
  addMember: (
    kind: MemberKind,
    dims: { length: number; width: number; height: number },
    materialId: string,
    attachTo: string | null,
    attachEnd: AttachEnd
  ) => void;
  removeMember: (id: string) => void;
  updateSelectedMember: (patch: Partial<StructuralMember>) => void;
  solveAssembly: (materialId: string, loadKg: number) => Promise<void>;
  applyLoad: (loadKg: number) => Promise<void>;
  measureLimits: () => Promise<void>;
  improveWithAI: () => Promise<void>;
  previewLoad: (loadKg: number) => void;
  gearboxStudy?: GearboxStudy;
  updateGearboxStudy: (input: GearboxStudyInput) => boolean;
  /**
   * Canonical part/revision contract (assignment 005): authored definitions,
   * unit-bearing occurrences and shape/material-keyed results. Hydrated from
   * the saved file, or interpreted from legacy rows when the file predates it.
   */
  partContract: PartContract | null;
  /**
   * Move one occurrence's placement. Only that occurrence changes (its
   * revision increments); sibling occurrences, definitions and results keep
   * their identity. Throws for unknown occurrences or invalid placements.
   */
  setOccurrenceMaterialOverride: (instanceId: string, selection: PartMaterialSelection | null | undefined) => void;
  updateOccurrenceTransform: (instanceId: string, placement: Placement) => void;
  /** True only when the result's shape/material revision key is still current. */
  isPartResultCurrent: (result: PartResult) => boolean;
  hasActiveDocument: boolean;
  exportProjectFile: () => string;
  openProjectFile: (raw: string) => void;
  /** Persistent asset references and their stable placed occurrences. */
  assetRefs: AssetRefsProject | null;
  registerAssetOccurrence: (record: AssetRecord, receiptId: string, occurrence: AssetOccurrence) => void;
  removeAssetOccurrence: (occurrenceId: string) => void;
  customMaterials: CustomMaterial[];
  addMaterial: (mat: Omit<CustomMaterial, 'id'>) => void;
  saveMotorProject: (motorParts: any[], rpm: number) => void;
  /** Persistence state: what was saved/restored, degraded saves, warnings. */
  persistStatus: {
    restored: boolean;
    restoredParts: number;
    savedAt: number | null;
    degraded: boolean;
    warnings: string[];
    error: string | null;
  };
  /** Delete the locally persisted project snapshot. */
  clearSavedProject: () => void;
  /**
   * A 2D profile (from DXF import) waiting to be dropped into the Sketch
   * workspace as line segments — sketch model coordinates in **millimetres**,
   * y-up, at the drawing's authored position (no viewport scaling).
   */
  pendingSketchImport: SketchImportPayload | null;
  enqueueSketchImport: (payload: SketchImportPayload) => void;
  /** Read and clear the pending sketch import (single-shot handoff). */
  consumeSketchImport: () => SketchImportPayload | null;
  /** Constrained sketch model (assignment 013) — persisted across reload. */
  sketch: PersistedSketchModel | null;
  setSketch: React.Dispatch<React.SetStateAction<PersistedSketchModel | null>>;

  // ── Assembly inspector (10.007 · F25; ported from 6.002) ──────────────────
  /** Flat occurrence list; ids equal project-tree leaf ids (both directions). */
  occurrences: AssemblyOccurrence[];
  /** Monotonic assembly revision — bumped by every authored edit (7.001 semantics). */
  assemblyRevision: number;
  /** Currently inspected occurrence id, mirrored with the project-tree selection. */
  selectedOccurrenceId: string | null;
  selectOccurrence: (occurrenceId: string | null) => void;
  /** Shared resolver: revision-matched estimates + live values for one occurrence. */
  inspect: (request: InspectionRequest) => OccurrenceReport | null;
  /** Offline BOM estimate rows (labeled estimates; live rows ride on the report). */
  bomRows: BomRow[];
  /** Live request pipeline state (real service transitions only). */
  assemblyLive: AssemblyLiveState;
  /** Issue a real POST /cad/assembly-report for the current occurrences. */
  refreshAssemblyReport: () => Promise<void>;
  /** Kill the service from the UI/tests: discard pending + accepted live values. */
  disconnectAssemblyService: () => void;
}

/**
 * Sketch import handoff payload. `segments` are physical millimetres; the unit
 * decision made at the import boundary is carried along so the sketch can show
 * it and the project can re-export in the authored frame.
 */
export interface SketchImportPayload {
  name: string;
  segments: { p1: [number, number]; p2: [number, number] }[];
  warnings: string[];
  /** Human-readable record of the unit conversion, e.g. "$INSUNITS=1 (inches) → ×25.4". */
  unitNote?: string;
  /** Unit the drawing was authored in. */
  sourceUnit?: string;
  /** Physical drawing extents in millimetres (drives the sketch camera fit). */
  extentsMm?: { minX: number; minY: number; maxX: number; maxY: number; width: number; height: number };
  /** Translation applied at import; invert it to recover authored coordinates. */
  originOffsetMm?: [number, number];
}

// stressToParts removed since solveAssembly is removed.

const ProjectContext = createContext<ProjectContextValue | null>(null);

interface RemovedScene {
  ids: Set<string>;
  refs: AssetRefsProject | null;
  joints: Joint[];
  contract: PartContract | null;
}

// Restore only the deleted records, in their original order. A live record
// always wins: edits to siblings are not part of scene undo/redo.
function restoreRows<T>(saved: T[], current: T[], key: (row: T) => string, restore: (row: T) => boolean): T[] {
  const remaining = new Map(current.map(row => [key(row), row]));
  const rows: T[] = [];
  for (const prior of saved) {
    const id = key(prior);
    const live = remaining.get(id);
    if (live !== undefined) {
      rows.push(live);
      remaining.delete(id);
    } else if (restore(prior)) rows.push(prior);
  }
  return rows.concat([...remaining.values()]);
}

function restoreRemovedScene(saved: RemovedScene, refs: AssetRefsProject | null, joints: Joint[],
  contract: PartContract | null) {
  const { ids } = saved;
  if (saved.contract && contract) {
    const removedDefinitions = new Set(saved.contract.definitions.filter(d =>
      d.source.kind === 'legacy-scene-object' && ids.has(d.source.shapeId)).map(d => d.definitionId));
    contract = {
      ...contract,
      definitions: restoreRows(saved.contract.definitions, contract.definitions, d => d.definitionId,
        d => removedDefinitions.has(d.definitionId)),
      occurrences: restoreRows(saved.contract.occurrences, contract.occurrences, o => o.instanceId,
        o => removedDefinitions.has(o.definitionId)),
    };
  }
  if (saved.refs) {
    const deleted = new Map(saved.refs.assets.filter(asset =>
      asset.occurrences.some(o => ids.has(o.id))).map(asset => [asset.id, asset]));
    const assets = restoreRows(saved.refs.assets, refs?.assets ?? [], a => a.id, a => deleted.has(a.id))
      .map(asset => {
        const prior = deleted.get(asset.id);
        if (!prior) return asset;
        const live = refs?.assets.find(a => a.id === asset.id);
        if (live && prior.receiptId !== live.receiptId) throw new Error('Cannot restore a different receipt.');
        return { ...asset, occurrences: restoreRows(prior.occurrences, live?.occurrences ?? [],
          o => o.id, o => ids.has(o.id)) };
      });
    const solves = restoreRows(saved.refs.solves, refs?.solves ?? [], s => s.solveId,
      s => s.occurrenceId ? ids.has(s.occurrenceId) : deleted.has(s.assetId));
    refs = decodeAssetRefsProject({ ...saved.refs, assets, solves });
  }
  joints = restoreRows(saved.joints, joints, j => j.id, j => ids.has(j.partAId) || ids.has(j.partBId));
  return { refs, joints, contract };
}

export const ProjectProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Hydrate synchronously on first render so nothing flashes empty and later
  // restores. Version/corruption mismatches come back as warnings, not crashes.
  const [hydration] = useState(() => loadPersistedProject());
  const restored = hydration.data;

  const [project, setProject] = useState<ProjectState | null>(restored?.project ?? null);
  const [parts, setParts] = useState<FurniturePart[]>([]);
  const [bodyParts, setRawBodyParts] = useState<SceneObject[]>(restored?.bodyParts ?? []);
  const [bodyJoints, setRawBodyJoints] = useState<Joint[]>(restored?.bodyJoints ?? []);
  const [limits, setLimits] = useState<LimitSweepRow[]>([]);
  const [aiInsights, setAiInsights] = useState<AIInsightDto[]>([]);
  const [loading, setLoading] = useState(false);
  const operationLoading = useRef(loading);
  operationLoading.current = loading;
  const [error, setError] = useState<string | null>(null);
  const [furnitureType, setFurnitureType] = useState<FurnitureType>(
    restored?.project?.furnitureType ?? 'ladder',
  );
  const [lastAction, setLastAction] = useState<string | null>(() => {
    if (!restored) return null;
    const n = (restored.bodyParts?.length ?? 0) + (restored.members?.length ?? 0);
    return n > 0 ? `Restored saved project — ${n} component(s) recovered.` : null;
  });
  const [members, setRawMembers] = useState<StructuralMember[]>(restored?.members ?? []);
  const [selectedMemberId, setSelectedMemberId] = useState<string | null>(null);
  const activeSolves = useRef(0);
  const structuralRevision = useRef(0);
  const [gearboxStudy, setGearboxStudy] = useState(restored?.gearboxStudy);
  const [sketch, setSketch] = useState<PersistedSketchModel | null>(restored?.sketch ?? null);
  const [customMaterials, setCustomMaterials] = useState<CustomMaterial[]>(
    restored?.customMaterials?.length ? restored.customMaterials : DEFAULT_MATERIALS,
  );
  // Part contract: read the persisted section when the file carries one,
  // otherwise interpret the legacy rows in their previous (SI) interpretation.
  // No authored number is changed by this hydration.
  const [partContract, setPartContract] = useState<PartContract | null>(() =>
    restored?.partContract ?? (restored ? contractFromSceneShapes(restored.bodyParts) : null),
  );
  // Family definitions and their occurrences (assignment 13.001). Hydrated from
  // the persisted section and saved back unchanged; an unsupported future
  // family revision would have refused the load before this point.
  const [familyDocument, setFamilyDocument] = useState<FamilyDocument | null>(
    restored?.families ?? null,
  );
  const [assetRefs, setAssetRefs] = useState<AssetRefsProject | null>(
    restored?.assetRefs ?? null,
  );
  const assetRefsRef = useRef<AssetRefsProject | null>(assetRefs);
  assetRefsRef.current = assetRefs;
  const updateAssetRefs = useCallback((next: AssetRefsProject | null) => {
    assetRefsRef.current = next;
    setAssetRefs(next);
  }, []);
  const [persistStatus, setPersistStatus] = useState({
    restored: restored !== null,
    restoredParts: (restored?.bodyParts?.length ?? 0) + (restored?.members?.length ?? 0),
    savedAt: restored?.savedAt ?? null,
    degraded: false,
    warnings: hydration.warnings,
    error: null as string | null,
  });
  const persistTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // ── Assembly inspector live pipeline (10.007 · F25) ────────────────────────
  // Every authored edit bumps `assemblyRevision` and discards accepted live
  // values; every disconnect bumps `disconnectEpoch` and discards pending AND
  // accepted values. Responses carry (revision, epoch) captured at issue time
  // and are only accepted when both still match — late responses after edits or
  // disconnects are dropped, so only recomputed values become current.
  const [assemblyRevision, setAssemblyRevision] = useState(0);
  const assemblyRevisionRef = useRef(0);
  const disconnectEpochRef = useRef(0);
  const pendingRequestRef = useRef<{
    revision: number;
    epoch: number;
    controller: AbortController;
  } | null>(null);
  const [assemblyLive, setAssemblyLive] = useState<AssemblyLiveState>(IDLE_LIVE_STATE);

  const bumpAssemblyRevision = useCallback(() => {
    assemblyRevisionRef.current += 1;
    setAssemblyRevision(assemblyRevisionRef.current);
    // A changed input invalidates dependent results (7.001): the accepted
    // response is no longer revision-matched and must not be fed to the
    // inspector. Reachability is untouched — values simply go stale.
    pendingRequestRef.current?.controller.abort();
    setAssemblyLive(prev => ({
      ...prev, response: null, revision: null, status: prev.status === 'pending' ? 'idle' : prev.status,
    }));
  }, []);

  // The editor reuses exact row arrays for undo/redo. Keep the corresponding
  // removed bindings only while those arrays are reachable, within one project.
  const removedScenes = useRef(new WeakMap<SceneObject[], RemovedScene>());
  const rowsRef = useRef(bodyParts);
  const jointsRef = useRef(bodyJoints);
  const contractRef = useRef(partContract);
  contractRef.current = partContract;
  const intentionalEmpty = useRef(false);

  const setBodyJoints = useCallback<React.Dispatch<React.SetStateAction<Joint[]>>>(
    action => {
      const next = typeof action === 'function' ? action(jointsRef.current) : action;
      jointsRef.current = next;
      bumpAssemblyRevision();
      setRawBodyJoints(next);
    }, [bumpAssemblyRevision],
  );

  const setBodyParts = useCallback<React.Dispatch<React.SetStateAction<SceneObject[]>>>(action => {
    const previous = rowsRef.current;
    const rows = typeof action === 'function' ? action(previous) : action;
    if (rows === previous) return;
    const ids = new Set(rows.map(row => row.id));
    const removed = new Set(previous.filter(row => !ids.has(row.id)).map(row => row.id));
    const undo = removedScenes.current.get(rows);
    let refs = assetRefsRef.current;
    let joints = jointsRef.current;
    let before = contractRef.current;
    if (undo) {
      ({ refs, joints, contract: before } = restoreRemovedScene(undo, refs, joints, before));
    }
    if (removed.size) {
      for (const id of removed) refs = removeAssetOccurrenceFromProject(refs, id);
      joints = joints.filter(joint => !removed.has(joint.partAId) && !removed.has(joint.partBId));
    }
    refs = synchronizeAssetPoses(refs, rows);
    // Keep unbound legacy scenes lazy. Their first authored material still
    // starts at revision one when the project is opened or bound.
    const contract = before ? reconcileContractWithBodyShapes(before, rows)
      : refs ? contractFromSceneShapes(rows) : null;
    if (removed.size) {
      removedScenes.current.set(previous, {
        ids: removed, refs: assetRefsRef.current, joints: jointsRef.current, contract: contractRef.current,
      });
    }
    intentionalEmpty.current = !rows.length && previous.length > 0;
    // A display label alone cannot change the geometry, mass or placement.
    if (!contract || contract !== contractRef.current || refs !== assetRefsRef.current || joints !== jointsRef.current
      || rows.some((row, i) => row.id !== previous[i]?.id || row.customGeometry !== previous[i]?.customGeometry)) {
      bumpAssemblyRevision();
    }
    rowsRef.current = rows;
    jointsRef.current = joints;
    contractRef.current = contract;
    setRawBodyParts(rows);
    setRawBodyJoints(joints);
    setPartContract(contract);
    updateAssetRefs(refs);
  }, [bumpAssemblyRevision, updateAssetRefs]);

  const replaceScene = useCallback((rows: SceneObject[], joints: Joint[], refs: AssetRefsProject | null,
    contract: PartContract | null) => {
    removedScenes.current = new WeakMap();
    intentionalEmpty.current = false;
    rowsRef.current = rows;
    contractRef.current = contract;
    setRawBodyParts(rows);
    setBodyJoints(joints);
    setPartContract(contract);
    updateAssetRefs(refs);
  }, [setBodyJoints, updateAssetRefs]);

  const materialLookup = useCallback((id: string) => {
    const local = customMaterials.find(mat => mat.id === id);
    if (local) return { name: local.name, density: local.density };
    const m = getMaterialById(id);
    return m && m.density_kg_m3 != null && Number.isFinite(m.density_kg_m3) && m.density_kg_m3 > 0
      ? { name: m.name, density: m.density_kg_m3 } : undefined;
  }, [customMaterials]);

  const occurrences = useMemo(() => {
    const resolved = resolveOccurrences(bodyParts, members, { bodyUnit: 'm', memberUnit: 'm' });
    // Body rows precede members in resolveOccurrences. Never promote missing
    // evidence to a steel measurement or share density between instances.
    bodyParts.forEach((part, index) => {
      const selection = materialSelectionForOccurrence(partContract, 'occ-' + part.id);
      if (selection === undefined && part.materialId && materialLookup(part.materialId)) return;
      const occ = resolved[index];
      occ.materialId = selection === undefined ? part.materialId ?? 'unassigned' : selection?.materialId ?? 'unassigned';
      occ.boundDensity = inspectPartMass(null, selection ?? null).density.kgM3;
    });
    return resolved;
  }, [bodyParts, members, partContract, materialLookup]);
  // Latest-value ref: lets refreshAssemblyReport detect a stale closure whose
  // snapshot predates an edit (its request would carry pre-edit content).
  const occurrencesRef = useRef(occurrences);
  occurrencesRef.current = occurrences;

  const bomRows = useMemo(
    () => computeBomRows(occurrences, materialLookup),
    [occurrences, materialLookup],
  );

  const [selectedOccurrenceId, setSelectedOccurrenceIdState] = useState<string | null>(() =>
    loadSelectedOccurrence(),
  );

  const selectOccurrence = useCallback((occurrenceId: string | null) => {
    setSelectedOccurrenceIdState(occurrenceId);
    persistSelectedOccurrence(occurrenceId);
  }, []);

  const disconnectAssemblyService = useCallback(() => {
    // The epoch guard makes every request issued before this point unaccepted,
    // whenever its response arrives — "discard late values on reconnect" (F25).
    disconnectEpochRef.current += 1;
    pendingRequestRef.current?.controller.abort();
    setAssemblyLive(prev => ({
      status: 'unavailable',
      revision: null,
      response: null,
      error: 'CAD service disconnected — live values discarded; estimates remain available.',
      lastSyncedRevision: prev.lastSyncedRevision,
    }));
  }, []);

  // 11.008 C3: while accepted live values are displayed, poll the CAD health
  // route. A failed probe means the service died *after* the last report —
  // the same condition as disconnecting — so values stop presenting as
  // current immediately instead of lingering behind a green CAD LIVE chip.
  // The poll never resurrects values (no auto-fetch); the user still clicks
  // REFRESH to restore live data after the service returns.
  const assemblyLiveStatusRef = useRef(assemblyLive.status);
  assemblyLiveStatusRef.current = assemblyLive.status;
  useEffect(() => {
    if (assemblyLive.status !== 'available') return undefined;
    let cancelled = false;
    const probe = async () => {
      try {
        const res = await fetch(cadHealthUrl(), {
          method: 'GET',
          headers: { accept: 'application/json' },
          signal: AbortSignal.timeout(2000),
        });
        if (cancelled || !res.ok) throw new Error(`health HTTP ${res.status}`);
      } catch {
        if (cancelled) return;
        // Only discard values still shown as available (a refresh may have
        // raced us); the epoch bump drops any in-flight acceptance too.
        if (assemblyLiveStatusRef.current === 'available') {
          disconnectEpochRef.current += 1;
          pendingRequestRef.current?.controller.abort();
          setAssemblyLive(prev => (prev.status === 'available' ? {
            status: 'unavailable',
            revision: null,
            response: null,
            error: 'CAD service stopped responding — live values discarded; estimates remain available.',
            lastSyncedRevision: prev.lastSyncedRevision,
          } : prev));
        }
      }
    };
    void probe();
    const timer = setInterval(() => { void probe(); }, 1000);
    return () => { cancelled = true; clearInterval(timer); };
  }, [assemblyLive.status]);

  const refreshAssemblyReport = useCallback(async () => {
    if (occurrences.length === 0) {
      setAssemblyLive(prev => ({ ...prev, status: 'idle', response: null, revision: null, error: null }));
      return;
    }
    if (occurrencesRef.current !== occurrences) return; // stale closure — never request pre-edit content
    const { request, sentOccurrenceIds } = buildAssemblyReportRequest(occurrences, materialLookup);
    if (!sentOccurrenceIds.length) {
      setAssemblyLive({ ...IDLE_LIVE_STATE, error: 'No supported assembly geometry.' });
      return;
    }
    pendingRequestRef.current?.controller.abort();
    const revision = assemblyRevisionRef.current;
    const epoch = disconnectEpochRef.current;
    const controller = new AbortController();
    pendingRequestRef.current = { revision, epoch, controller };
    setAssemblyLive(prev => ({ ...prev, status: 'pending', error: null }));

    const superseded = () =>
      pendingRequestRef.current?.controller !== controller ||
      epoch !== disconnectEpochRef.current || // disconnect mid-flight → discard
      revision !== assemblyRevisionRef.current; // edit mid-flight → discard

    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const res = await fetch(assemblyReportUrl(), {
        method: 'POST',
        headers: { 'content-type': 'application/json', accept: 'application/json' },
        body: JSON.stringify(request),
        signal: controller.signal,
      });
      if (superseded()) return; // late after disconnect → discard silently
      if (!res.ok) {
        if (revision !== assemblyRevisionRef.current) return; // late after edit → discard
        setAssemblyLive(prev => ({
          ...prev,
          status: 'failed',
          response: null,
          revision: null,
          error: `Assembly report request rejected (HTTP ${res.status})`,
        }));
        return;
      }
      const json: unknown = await res.json().catch(() => null);
      const parsed = parseAssemblyReportResponse(json);
      if (superseded()) return; // late after disconnect → discard silently
      if (revision !== assemblyRevisionRef.current) return; // late after edit → discard
      if (!parsed || parsed.items.length !== sentOccurrenceIds.length ||
          parsed.items.some((item, i) => item.occurrenceId !== sentOccurrenceIds[i] ||
            item.materialId !== request.spec.items[i].material_id)) {
        setAssemblyLive(prev => ({
          ...prev,
          status: 'failed',
          response: null,
          revision: null,
          error: 'Malformed assembly report response — values discarded.',
        }));
        return;
      }
      setAssemblyLive({
        status: 'available',
        revision,
        response: parsed,
        error: null,
        lastSyncedRevision: revision,
      });
    } catch (cause) {
      if (superseded()) return; // cancelled/late — never surface fabricated state
      const aborted =
        (cause instanceof DOMException && cause.name === 'AbortError') ||
        (cause instanceof Error && cause.name === 'TimeoutError');
      setAssemblyLive(prev => ({
        ...prev,
        status: 'unavailable',
        response: null,
        revision: null,
        error: aborted
          ? 'Assembly report request timed out — service unreachable.'
          : 'CAD service unreachable — live assembly values unavailable.',
      }));
    } finally {
      clearTimeout(timer);
      if (pendingRequestRef.current?.controller === controller) pendingRequestRef.current = null;
    }
  }, [occurrences, materialLookup]);

  const inspect = useCallback(
    (request: InspectionRequest): OccurrenceReport | null => {
      const occ = occurrences.find(o => o.occurrenceId === request.occurrenceId);
      if (!occ) return null;
      if (request.revision !== undefined && request.revision !== assemblyRevision) return null;
      // Revision-matched live values only; estimates are always available and labeled.
      const live =
        assemblyLive.response !== null && assemblyLive.revision === assemblyRevision
          ? liveValuesForOccurrence(occ, occurrences, assemblyLive.response, assemblyRevision, materialLookup)
          : null;
      return computeOccurrenceReport(
        occ,
        occurrences,
        materialLookup,
        live,
        assemblyLive.status,
        assemblyLive.error,
        assemblyRevision,
      );
    },
    [occurrences, assemblyRevision, assemblyLive, materialLookup],
  );

  const setMembers = useCallback<React.Dispatch<React.SetStateAction<StructuralMember[]>>>(
    action => {
      bumpAssemblyRevision();
      setRawMembers(action);
    },
    [bumpAssemblyRevision],
  );

  const addMaterial = useCallback((mat: Omit<CustomMaterial, 'id'>) => {
    setCustomMaterials(prev => [...prev, { ...mat, id: `mat_${Date.now()}` }]);
    setLastAction(`Synthesized new material: ${mat.name}`);
  }, []);

  const hasActiveDocument =
    project !== null || gearboxStudy !== undefined ||
    members.length > 0 ||
    bodyParts.length > 0 ||
    bodyJoints.length > 0 ||
    sketch !== null || familyDocument !== null || assetRefs !== null ||
    hasCustomCatalogue(customMaterials) ||
    // An empty contract (e.g. interpreted from an empty restored snapshot)
    // is not content; persisting it would replace the recovery copy.
    (partContract !== null &&
      (partContract.definitions.length > 0 || partContract.occurrences.length > 0));

  // ── Auto-persist: debounced snapshot of the working project ──────────────
  // Only writes when there is something worth keeping, so an empty first
  // mount never clobbers a previously saved project.
  useEffect(() => {
    if (!hasActiveDocument && !intentionalEmpty.current) return undefined;

    if (persistTimer.current) clearTimeout(persistTimer.current);
    persistTimer.current = setTimeout(() => {
      // Edits and hydration have already reconciled the contract. Saving
      // must never publish a second revision or reissue a failed write.
      const result: PersistResult = persistProject({
        project,
        members,
        bodyParts,
        bodyJoints,
        parts: [],
        customMaterials,
        gearboxStudy,
        partContract,
        families: familyDocument,
        assetRefs,
        sketch,
      });
      setPersistStatus(prev => ({
        ...prev,
        savedAt: result.savedAt ?? prev.savedAt,
        degraded: result.degraded ?? false,
        error: result.ok ? null : (result.error ?? 'Save failed'),
        warnings: [
          ...prev.warnings.filter(w => w.startsWith('Custom geometry') === false),
          ...(result.droppedGeometry.length
            ? [`Custom geometry not saved for: ${result.droppedGeometry.join(', ')}`]
            : []),
        ],
      }));
    }, 400);
    return () => {
      if (persistTimer.current) clearTimeout(persistTimer.current);
    };
  }, [hasActiveDocument, project, members, bodyParts, bodyJoints, customMaterials, gearboxStudy, partContract, familyDocument, assetRefs, sketch]);

  const clearSavedProject = useCallback(() => {
    if (persistTimer.current) clearTimeout(persistTimer.current);
    intentionalEmpty.current = false;
    clearPersistedProject();
    setPersistStatus(prev => ({
      ...prev,
      restored: false,
      restoredParts: 0,
      savedAt: null,
      degraded: false,
      warnings: [],
      error: null,
    }));
    setLastAction('Saved project snapshot deleted.');
  }, []);

  // —— DXF → Sketch single-shot import handoff ————————————————
  const [pendingSketchImport, setPendingSketchImport] = useState<SketchImportPayload | null>(null);
  const pendingSketchImportRef = useRef(pendingSketchImport);
  pendingSketchImportRef.current = pendingSketchImport;

  const enqueueSketchImport = useCallback((payload: SketchImportPayload) => {
    setPendingSketchImport(payload);
  }, []);

  const consumeSketchImport = useCallback(() => {
    const current = pendingSketchImportRef.current;
    setPendingSketchImport(null);
    return current;
  }, []);

  const updateGearboxStudy = useCallback((input: GearboxStudyInput) => {
    if (!isGearboxStudy({ ...input, id: 'candidate', revision: 1 })) return false;
    const newId = crypto.randomUUID();
    setGearboxStudy(previous => {
      if (previous && previous.inputRpm === input.inputRpm && previous.inputTorqueNm === input.inputTorqueNm
        && previous.efficiency === input.efficiency && previous.outputTeeth === input.outputTeeth) return previous;
      return { ...input, id: previous?.id ?? newId, revision: (previous?.revision ?? 0) + 1 };
    });
    return true;
  }, []);

  const updateOccurrenceTransform = useCallback(
    (instanceId: string, placement: Placement) => {
      if (!partContract) {
        throw new Error('This project has no part contract to update.');
      }
      // Throws on unknown occurrence or invalid placement — before any state
      // changes. On success only this occurrence's revision increments.
      const next = updateOccurrencePlacement(partContract, instanceId, placement);
      const occurrence = partContract.occurrences.find(o => o.instanceId === instanceId)!;
      const definition = partContract.definitions.find(
        d => d.definitionId === occurrence.definitionId,
      );
      if (definition && definition.source.kind === 'legacy-scene-object') {
        // Legacy rows stay the transform authority for their own placement;
        // keep the row in step so the next reconcile cannot revert the move.
        const shapeId = definition.source.shapeId;
        const factor = lengthUnitToMetres(placement.unit) / lengthUnitToMetres(definition.unit);
        const { x, y, z } = placement.translation;
        setBodyParts(previous => previous.map(part => part.id === shapeId ? {
          ...part, position: { x: x * factor, y: y * factor, z: z * factor },
          rotation: placement.rotation,
        } : part));
      } else {
        setPartContract(next);
        bumpAssemblyRevision();
      }
      setLastAction(
        `Moved occurrence ${instanceId} — revision ${occurrence.revision} → ${occurrence.revision + 1}.`,
      );
    },
    [partContract, bumpAssemblyRevision, setBodyParts],
  );

  const setOccurrenceMaterialOverride = useCallback((instanceId: string, selection: PartMaterialSelection | null | undefined) => {
    const next = updateOccurrenceMaterial(contractRef.current ?? contractFromSceneShapes(rowsRef.current),
      instanceId, selection);
    contractRef.current = next;
    setPartContract(next);
    bumpAssemblyRevision();
  }, [bumpAssemblyRevision]);

  const isPartResultCurrent = useCallback(
    (result: PartResult) => partContract !== null && isResultCurrent(result, partContract.definitions),
    [partContract],
  );

  const registerAssetOccurrence = useCallback((
    record: AssetRecord,
    receiptId: string,
    occurrence: AssetOccurrence,
  ) => {
    // Validate and detach the complete next section before publishing it.  A
    // conflicting receipt or duplicate occurrence therefore changes nothing.
    const next = addAssetOccurrenceToProject(assetRefsRef.current, record, receiptId, occurrence);
    updateAssetRefs(next);
  }, [updateAssetRefs]);

  const removeAssetOccurrence = useCallback((occurrenceId: string) => {
    if (!assetRefsRef.current?.assets.some(asset => asset.occurrences.some(o => o.id === occurrenceId))) return;
    if (rowsRef.current.some(row => row.id === occurrenceId)) {
      setBodyParts(rows => rows.filter(row => row.id !== occurrenceId));
      return;
    }
    const next = removeAssetOccurrenceFromProject(assetRefsRef.current, occurrenceId);
    if (assetRefsRef.current && !next) intentionalEmpty.current = true;
    updateAssetRefs(next);
  }, [setBodyParts, updateAssetRefs]);

  const exportProjectFile = useCallback(() => encodeProjectFile({
    project, members, bodyParts, bodyJoints, parts: [], customMaterials, gearboxStudy, sketch,
    partContract: partContract ? reconcileContractWithBodyShapes(partContract, bodyParts) : null,
    families: familyDocument,
    assetRefs,
  }), [project, members, bodyParts, bodyJoints, customMaterials, gearboxStudy, partContract, familyDocument, assetRefs, sketch]);

  const invalidateStructuralResults = useCallback(() => {
    const revision = ++structuralRevision.current;
    setParts([]);
    setLimits([]);
    setAiInsights([]);
    return revision;
  }, []);

  const openProjectFile = useCallback((raw: string) => {
    if (operationLoading.current || activeSolves.current) throw new Error('Wait for the active project operation to finish.');
    const data = restoreProjectFile(raw);
    if (persistTimer.current) clearTimeout(persistTimer.current);
    setProject(data.project);
    setGearboxStudy(data.gearboxStudy);
    setMembers(data.members);
    replaceScene(data.bodyParts, data.bodyJoints, data.assetRefs ?? null,
      data.partContract ?? contractFromSceneShapes(data.bodyParts));
    setFamilyDocument(data.families ?? null);
    setCustomMaterials(data.customMaterials.length ? data.customMaterials : DEFAULT_MATERIALS);
    setSketch(data.sketch ?? null);
    setFurnitureType(data.project?.furnitureType ?? 'ladder');
    setSelectedMemberId(null);
    setPendingSketchImport(null);
    pendingSketchImportRef.current = null;
    invalidateStructuralResults();
    setError(null);
    setLastAction('Opened project file.');
    setPersistStatus({
      restored: true,
      restoredParts: data.bodyParts.length + data.members.length,
      savedAt: data.savedAt,
      degraded: false,
      warnings: [],
      error: null,
    });
  }, [invalidateStructuralResults, replaceScene]);

  const runLocalSolve = useCallback(
    async (mList: StructuralMember[], materialId: string, loadKg: number) => {
      const revision = invalidateStructuralResults();
      if (mList.length === 0) return null;

      activeSolves.current++;
      try {
        const res = await solveStructuralBackend(mList, materialId, loadKg);
        if (revision !== structuralRevision.current) return null;
        if (res?.ok && res.parts?.length) {
          setParts(res.parts);
          setError(null);
          return res.parts;
        }
        setError(res?.error ?? 'Solve failed');
        setParts([]);
        return null;
      } catch (cause) {
        if (revision === structuralRevision.current) {
          setError(cause instanceof Error ? cause.message : 'Solve failed');
        }
        return null;
      } finally {
        activeSolves.current--;
      }
    },
    [invalidateStructuralResults],
  );

  const newProject = useCallback(
    async (name: string) => {
      const next: ProjectState = {
        projectName: name, hasFurniture: false, furnitureType,
        materialId: 'MAT-STEEL-STRUCT', material: 'Structural Steel', loadKg: 200, aiImproved: false,
      };
      // Replace recovery in one validated write before discarding the old scene.
      const saved = persistProject({
        project: next, bodyParts: [], bodyJoints: [], members: [], parts: [], customMaterials,
      });
      if (!saved.ok) {
        setPersistStatus(previous => ({ ...previous, error: saved.error ?? 'Save failed' }));
        setError(saved.error ?? 'Save failed');
        return;
      }
      setPersistStatus({ restored: false, restoredParts: 0, savedAt: saved.savedAt ?? null,
        warnings: [], error: null, degraded: false });
      setError(null);
      if (persistTimer.current) clearTimeout(persistTimer.current);
      setGearboxStudy(undefined);
      invalidateStructuralResults();
      replaceScene([], [], null, null);
      setMembers([]);
      setSelectedMemberId(null);
      setFamilyDocument(null);
      setSketch(null);
      setProject(next);
      setLastAction(`Created project "${name}" — add members in KIT or pick a preset.`);
      setLoading(false);
    },
    [furnitureType, customMaterials, invalidateStructuralResults, replaceScene]
  );

  const loadPreset = useCallback(
    async (preset: 'table' | 'chair' | 'ladder', materialId: string, loadKg: number) => {
      setLoading(true);
      setError(null);
      const list = getPresetMembers(preset, materialId);
      setMembers(list);
      // A preset replaces the structural project. Do not carry family or asset
      // occurrences from the previous project into its exported file.
      const placed = new Set(assetRefsRef.current?.assets.flatMap(asset => asset.occurrences.map(o => o.id)));
      const rows = rowsRef.current.filter(row => !placed.has(row.id));
      const joints = jointsRef.current.filter(j => !placed.has(j.partAId) && !placed.has(j.partBId));
      const contract = contractRef.current;
      replaceScene(rows, joints, null, contract && reconcileContractWithBodyShapes(contract, rows));
      setFamilyDocument(null);
      setFurnitureType(preset);
      setProject({
        projectName: `${preset.charAt(0).toUpperCase()}${preset.slice(1)} Study`,
        hasFurniture: true,
        furnitureType: preset,
        materialId,
        material: list[0]?.materialId ?? materialId,
        loadKg,
        aiImproved: false,
      });
      setLastAction(`Loaded ${preset} preset (${list.length} members) — drag load or SOLVE.`);
      await runLocalSolve(list, materialId, loadKg);
      setLoading(false);
    },
    [runLocalSolve, replaceScene]
  );

  const addMember = useCallback(
    (
      kind: MemberKind,
      dims: { length: number; width: number; height: number },
      materialId: string,
      attachTo: string | null,
      attachEnd: AttachEnd
    ) => {
      const name = `${kind}-${members.length + 1}`;
      const m = createMember(kind, name, dims, materialId, attachTo, attachEnd, members);
      const next = [...members, m];
      setMembers(next);
      setSelectedMemberId(m.id);
      const load = project?.loadKg ?? 200;
      void runLocalSolve(next, materialId, load);
      setProject(prev => ({
        projectName: prev?.projectName ?? 'Structural Assembly',
        hasFurniture: true,
        furnitureType: prev?.furnitureType ?? 'table',
        materialId,
        material: materialId,
        loadKg: load,
        aiImproved: false,
      }));
      setLastAction(`Added ${name} (${kind})${attachTo ? ' — attached' : ''}.`);
    },
    [members, project, runLocalSolve]
  );

  const removeMember = useCallback(
    (id: string) => {
      const next = members.filter(m => m.id !== id);
      setMembers(next);
      if (selectedMemberId === id) setSelectedMemberId(null);
      void runLocalSolve(next, project?.materialId ?? 'MAT-STEEL-STRUCT', project?.loadKg ?? 200);
      setLastAction('Member removed.');
    },
    [members, selectedMemberId, project, runLocalSolve]
  );

  const updateSelectedMember = useCallback(
    (patch: Partial<StructuralMember>) => {
      if (!selectedMemberId) return;
      const next = members.map(m => {
        if (m.id !== selectedMemberId) return m;
        const updated = { ...m, ...patch };
        if (patch.attachTo !== undefined && patch.attachTo) {
          const parent = members.find(p => p.id === patch.attachTo);
          if (parent) Object.assign(updated, attachPosition(parent, updated, updated.attachEnd));
        }
        return updated;
      });
      setMembers(next);
      void runLocalSolve(next, project?.materialId ?? 'MAT-STEEL-STRUCT', project?.loadKg ?? 200);
      setLastAction('Member updated — stress recalculated.');
    },
    [selectedMemberId, members, project, runLocalSolve]
  );

  const solveAssemblyAction = useCallback(
    async (materialId: string, loadKg: number) => {
      setLoading(true);
      if (!members.length) {
        setError('Add members or load a preset first.');
        setLoading(false);
        return;
      }
      setProject(prev => ({
        projectName: prev?.projectName ?? 'Structural Assembly',
        hasFurniture: true,
        furnitureType: prev?.furnitureType ?? 'table',
        materialId,
        material: materialId,
        loadKg,
        aiImproved: false,
      }));
      const result = await runLocalSolve(members, materialId, loadKg);
      if (result) setLastAction(`Solved ${members.length} members — von Mises + beam bending + rod buckling check.`);
      setLoading(false);
    },
    [members, runLocalSolve]
  );

  const buildFurniture = useCallback(
    async (materialId: string, loadKg: number) => {
      setLoading(true);
      setError(null);
      const revision = invalidateStructuralResults();
      const res = await createFurniture(furnitureType, materialId, loadKg);
      if (revision !== structuralRevision.current) {
        setLoading(false);
        return;
      }
      const built = res?.parts ?? [];
      if (res?.members) setMembers(res.members);
      setParts(built);
      setProject(res?.project ?? {
        projectName: `${furnitureType} Study`,
        hasFurniture: true,
        furnitureType,
        materialId,
        material: built[0]?.material ?? materialId,
        loadKg,
        aiImproved: false,
      });
      setLastAction(
        `Built ${furnitureType} (${built.length} parts). Press APPLY LOAD or LIMITS.`,
      );
      setLoading(false);
    },
    [furnitureType, invalidateStructuralResults],
  );

  const applyLoad = useCallback(
    async (loadKg: number) => {
      setLoading(true);
      setError(null);
      const materialId = project?.materialId ?? 'MAT-STEEL-STRUCT';
      if (members.length > 0) {
        setProject(prev => (prev ? { ...prev, loadKg } : prev));
        const result = await runLocalSolve(members, materialId, loadKg);
        if (result) setLastAction(`Applied ${loadKg} kg to assembly — see 3D stress colors.`);
        setLoading(false);
        return;
      }
      setProject(prev => (prev ? { ...prev, loadKg } : prev));
      if (project?.hasFurniture) {
        const mList = getProjectPresetMembers(project.furnitureType ?? furnitureType, materialId);
        if (!mList) {
          setError('Structural analysis is unavailable for motor projects without structural members.');
          setLoading(false);
          return;
        }
        const revision = invalidateStructuralResults();
        const res = await apiSetLoad(loadKg, mList, materialId);
        if (revision !== structuralRevision.current) {
          setLoading(false);
          return;
        }
        if (res?.parts) setParts(res.parts);
      }
      setLastAction(`Applied ${loadKg} kg — check viewport (Stress mode) and Analysis → RESULTS.`);
      setLoading(false);
    },
    [project, members, furnitureType, runLocalSolve, invalidateStructuralResults],
  );

  const measureLimits = useCallback(async () => {
    setLoading(true);
    setError(null);
    const materialId = project?.materialId ?? 'MAT-STEEL-STRUCT';
    const mList = members.length > 0
      ? members
      : getProjectPresetMembers(project?.furnitureType ?? furnitureType, materialId);
    if (!mList) {
      setError('Structural analysis is unavailable for motor projects without structural members.');
      setLoading(false);
      return;
    }
    const revision = structuralRevision.current;
    const res = await apiLimits(mList, materialId);
    if (revision === structuralRevision.current && res?.results) {
      setLimits(res.results);
      setLastAction(
        `Limit sweep: safe up to ${res.maxSafeLoadKg ?? '?'} kg` +
          (res.firstFailureLoadKg != null ? `; failure near ${res.firstFailureLoadKg} kg.` : '.'),
      );
    }
    setLoading(false);
  }, [project, members, furnitureType]);

  const previewLoad = useCallback(
    (loadKg: number) => {
      const materialId = project?.materialId ?? 'MAT-STEEL-STRUCT';
      if (members.length > 0) {
        void runLocalSolve(members, materialId, loadKg);
        setProject(prev => (prev ? { ...prev, loadKg, hasFurniture: true } : prev));
        return;
      }
      if (project?.hasFurniture) {
        invalidateStructuralResults();
        setProject(prev => (prev ? { ...prev, loadKg } : prev));
      }
    },
    [project, members, runLocalSolve, invalidateStructuralResults],
  );

  const improveWithAI = useCallback(async () => {
    setLoading(true);
    setError(null);
    const materialId = project?.materialId ?? 'MAT-STEEL-STRUCT';
    const loadKg = project?.loadKg ?? 200;
    const mList = members.length > 0
      ? members
      : getProjectPresetMembers(project?.furnitureType ?? furnitureType, materialId);
    if (!mList) {
      setError('Structural analysis is unavailable for motor projects without structural members.');
      setLoading(false);
      return;
    }
    const revision = ++structuralRevision.current;
    setParts([]);
    setAiInsights([]);
    const res = await apiAI(mList, materialId, loadKg);
    if (revision !== structuralRevision.current) {
      setLoading(false);
      return;
    }
    if (res?.insights) setAiInsights(res.insights);
    if (res?.parts) setParts(res.parts);
    if (res?.materialId) {
      if (res.materialId !== materialId) {
        setLimits([]);
      }
      setProject(prev =>
        prev
          ? {
              ...prev,
              materialId: res.materialId!,
              material: res.materialId,
              aiImproved: true,
            }
          : prev,
      );
    } else {
      setProject(prev => (prev ? { ...prev, aiImproved: true } : prev));
    }
    setLastAction('AI improvements applied — review insights in Analysis panel.');
    setLoading(false);
  }, [project, members, furnitureType]);

  const saveMotorProject = useCallback((motorParts: any[], rpm: number) => {
    const newParts: FurniturePart[] = motorParts.map((p, i) => ({
      name: `${p.type.toUpperCase()}_${i}`,
      stress_MPa: 0,
      yield_MPa: 100,
      stressRatio: p.type === 'bearing' ? 0.8 : 0.2, // Arbitrary for visualization
      status: p.type === 'bearing' ? 'WARN' : 'ACTIVE',
      material: p.material || p.lubricant || 'Unknown',
    }));
    
    invalidateStructuralResults();
    setParts(newParts);
    setFurnitureType('motor');
    setProject({
      projectName: 'Custom Motor Design',
      hasFurniture: true,
      furnitureType: 'motor',
      materialId: 'mixed',
      material: 'Custom Assembly',
      loadKg: rpm, // Hijack loadKg to store RPM for display
      aiImproved: false,
    });
    setLastAction(`Saved Custom Motor Project with ${newParts.length} parts and ${rpm.toFixed(1)} RPM.`);
  }, [invalidateStructuralResults]);

  return (
    <ProjectContext.Provider
      value={{
        hasActiveDocument,
        project,
        parts,
        bodyParts,
        setBodyParts,
        bodyJoints,
        setBodyJoints,
        limits,
        aiInsights,
        loading,
        error,
        furnitureType,
        setFurnitureType,
        members,
        selectedMemberId,
        setSelectedMemberId,
        lastAction,
        newProject,
        buildFurniture,
        loadPreset,
        addMember,
        removeMember,
        updateSelectedMember,
        solveAssembly: solveAssemblyAction,
        applyLoad,
        measureLimits,
        improveWithAI,
        previewLoad,
        gearboxStudy,
        updateGearboxStudy,
        partContract,
        updateOccurrenceTransform,
        setOccurrenceMaterialOverride,
        isPartResultCurrent,
        exportProjectFile,
        openProjectFile,
        assetRefs,
        registerAssetOccurrence,
        removeAssetOccurrence,
        customMaterials,
        addMaterial,
        saveMotorProject,
        persistStatus,
        clearSavedProject,
        pendingSketchImport,
        enqueueSketchImport,
        consumeSketchImport,
        sketch,
        setSketch,
        occurrences,
        assemblyRevision,
        selectedOccurrenceId,
        selectOccurrence,
        inspect,
        bomRows,
        assemblyLive,
        refreshAssemblyReport,
        disconnectAssemblyService,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
};

export function useProject() {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error('useProject must be used within ProjectProvider');
  return ctx;
}

/**
 * Two-way link between the project-tree selection id and the inspected
 * occurrence id (10.007: "resolve selection by occurrence ID in both
 * directions"). Tree leaves carry `occurrenceId` as their node id, so:
 *
 * - tree → inspector: a tree/viewport selection that resolves to an occurrence
 *   becomes the inspected occurrence; a non-occurrence node clears the
 *   inspector WITHOUT hijacking the tree selection (navigation is preserved —
 *   the forcing revert from #79 is deliberately rejected here).
 * - inspector → tree: selecting an occurrence mirrors the same id back to the
 *   tree so the leaf highlights.
 *
 * First selection also connects the tree to live assembly results: when no
 * request has been made yet (`status === 'idle'`) and occurrences exist, a real
 * `POST /cad/assembly-report` is issued.
 *
 * Returns the click handler to pass to the tree (`setSelectedNode`).
 */
export function useTreeSelectionLink(
  treeSelectedNode: string | null,
  setTreeSelectedNode: (id: string | null) => void,
): (id: string | null) => void {
  const {
    occurrences,
    selectedOccurrenceId,
    selectOccurrence,
    assemblyLive,
    refreshAssemblyReport,
  } = useProject();
  const occurrenceIds = useMemo(
    () => new Set(occurrences.map(o => o.occurrenceId)),
    [occurrences],
  );
  // Latest-value mirror so the effects below never capture stale callbacks.
  const refreshRef = useRef(refreshAssemblyReport);
  refreshRef.current = refreshAssemblyReport;
  const liveStatusRef = useRef(assemblyLive.status);
  liveStatusRef.current = assemblyLive.status;

  // Each direction reacts only to a REAL change of its own input (change
  // detection via previous-value refs). Without this, the two mirrors chase
  // each other's writes and flip-flop forever.
  const prevTreeRef = useRef(treeSelectedNode);
  const prevOccRef = useRef(selectedOccurrenceId);

  // tree → inspector (covers clicks and viewport-driven store updates alike)
  useEffect(() => {
    const prev = prevTreeRef.current;
    prevTreeRef.current = treeSelectedNode;
    if (prev === treeSelectedNode) return; // not a tree change — ignore the echo
    const target = treeSelectedNode !== null && occurrenceIds.has(treeSelectedNode) ? treeSelectedNode : null;
    if (target !== selectedOccurrenceId) selectOccurrence(target);
  }, [treeSelectedNode, occurrenceIds, selectedOccurrenceId, selectOccurrence]);

  // inspector → tree
  useEffect(() => {
    const prev = prevOccRef.current;
    prevOccRef.current = selectedOccurrenceId;
    if (prev === selectedOccurrenceId) return; // not an occurrence change — ignore the echo
    if (selectedOccurrenceId === null) return; // clearing never hijacks the tree
    if (treeSelectedNode !== selectedOccurrenceId) setTreeSelectedNode(selectedOccurrenceId);
  }, [selectedOccurrenceId, treeSelectedNode, setTreeSelectedNode]);

  // connect tree selection to live assembly results (first connection only)
  useEffect(() => {
    if (selectedOccurrenceId === null) return;
    if (occurrences.length === 0) return;
    if (liveStatusRef.current !== 'idle') return;
    void refreshRef.current();
  }, [selectedOccurrenceId, occurrences]);

  return useCallback(
    (id: string | null) => {
      setTreeSelectedNode(id);
      selectOccurrence(id !== null && occurrenceIds.has(id) ? id : null);
    },
    [setTreeSelectedNode, selectOccurrence, occurrenceIds],
  );
}
