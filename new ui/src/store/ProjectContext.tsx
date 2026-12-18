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
  isResultCurrent,
  reconcileContractWithBodyShapes,
  updateOccurrencePlacement,
  type PartContract,
  type PartResult,
  type Placement,
} from '../offline/partContract';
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
import { getMaterialById } from '../offline/materials';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { Joint } from '../components/BodyDesign/BodyDesignLayout';

// ── Assembly inspector: shared request/response boundary ──────────────────────
// Reused from the webui CAD reporting contract (ClashResult / BomResult, see
// webui/src/components/CadWorkbench.tsx) and the project-tree selection id. The
// world pose reuses Three.js Object3D.updateWorldMatrix semantics (the pinned
// reference in 6.002). Local geometry is kept strictly distinct from the world
// frame so the inspector never conflates the two — a FreeCAD subelement-style
// reference (PropertyLinkSub) maps the occurrence id to one placed instance.

export type InspectionUnit = 'm' | 'mm';
export type InspectorServiceStatus = 'available' | 'unavailable' | 'failed';

export interface Vec3 {
  x: number;
  y: number;
  z: number;
}

/**
 * One placed instance of a shared part definition. The `occurrenceId` is also the
 * project-tree selection id, so the tree and the viewport share a single source
 * of selection truth (the plan's "reuse the project tree's existing selection
 * id"). `instanceIndex` counts occurrences that share `definitionId` and is
 * stable across save/reload because it is derived from authored order.
 */
export interface AssemblyOccurrence {
  occurrenceId: string;
  definitionId: string;
  instanceIndex: number;
  label: string;
  kind: 'body' | 'member';
  materialId: string;
  /** Unit of the authored `localSize`. */
  unit: InspectionUnit;
  localSize: Vec3;
  placement: { x: number; y: number; z: number; rotY: number };
  revision: number;
}

/** The shared request the inspector and the dashboard reporting API both issue. */
export interface InspectionRequest {
  occurrenceId: string;
  /** Optional revision guard; the report is only served when it matches. */
  revision?: number;
}

/** Response served to the desktop inspector and the dashboard report alike. */
export interface OccurrenceReport {
  occurrenceId: string;
  definitionId: string;
  instanceIndex: number;
  label: string;
  materialId: string;
  materialName: string;
  densityKgM3: number;
  unit: InspectionUnit;
  /** Authored geometry, canonical metres — never the world frame. */
  local: {
    size: Vec3;
    volumeM3: number;
    massKg: number;
    center: Vec3;
  };
  /** Geometry transformed to world via Three.js updateWorldMatrix. */
  world: {
    position: Vec3;
    size: Vec3;
    min: Vec3;
    max: Vec3;
    center: Vec3;
  };
  /** BOM row this occurrence rolls up into. */
  bomRowId: string;
  /** Other occurrence ids whose world AABB overlaps this one (offline estimate). */
  clashes: string[];
  /** How the world bounds were produced: always offline-first (Three.js). */
  boundsSource: 'local';
  serviceStatus: InspectorServiceStatus;
  reportError: string | null;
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
  unitMassKg: number;
  totalMassKg: number;
}

export interface ClashReport {
  source: 'local' | 'service' | 'stale';
  pairs: {
    i: string;
    j: string;
    labelI: string;
    labelJ: string;
    overlapMm3?: number;
    minGapMm?: number;
  }[];
  serviceStatus: InspectorServiceStatus;
  error: string | null;
}

function toMetres(value: number, unit: InspectionUnit): number {
  return unit === 'mm' ? value * 0.001 : value;
}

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
 * of the `box` definition (instanceIndex 0 and 1) — the basis of the prove step.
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
    const instanceIndex = defCounts[definitionId] ?? 0;
    defCounts[definitionId] = instanceIndex + 1;
    occurrences.push({
      occurrenceId: `body:${index}`,
      definitionId,
      instanceIndex,
      label: bp.name || `${bp.type} ${index + 1}`,
      kind: 'body',
      materialId: bp.materialId ?? 'MAT-STEEL-STRUCT',
      unit: bodyUnit,
      localSize: { ...bp.size },
      placement: { x: bp.position.x, y: bp.position.y, z: bp.position.z, rotY: 0 },
      revision: 0,
    });
  });

  const memberDefCounts: Record<string, number> = {};
  members.forEach((m, index) => {
    const definitionId = `member:${m.kind}`;
    const instanceIndex = memberDefCounts[definitionId] ?? 0;
    memberDefCounts[definitionId] = instanceIndex + 1;
    occurrences.push({
      occurrenceId: `member:${index}`,
      definitionId,
      instanceIndex,
      label: m.name || `${m.kind} ${index + 1}`,
      kind: 'member',
      materialId: m.materialId,
      unit: memberUnit,
      localSize: { x: m.length, y: m.height, z: m.width },
      placement: { x: m.cx, y: m.cy, z: m.cz, rotY: m.rotY },
      revision: 0,
    });
  });

  return occurrences;
}

/** World-space axis-aligned bounds, computed through Three.js world matrix. */
function computeWorldAabb(occ: AssemblyOccurrence): { min: Vec3; max: Vec3 } {
  const sx = toMetres(occ.localSize.x, occ.unit) / 2;
  const sy = toMetres(occ.localSize.y, occ.unit) / 2;
  const sz = toMetres(occ.localSize.z, occ.unit) / 2;
  const obj = new THREE.Object3D();
  obj.position.set(occ.placement.x, occ.placement.y, occ.placement.z);
  obj.rotation.set(0, occ.placement.rotY, 0);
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
 * The single occurrence-aware, unit-aware resolver shared by the inspector and
 * the dashboard report (Fixes the 4.002 / F22 unit bug: dimensions are converted
 * through the authored `unit` before any volume or mass arithmetic, so a 10 mm
 * edge and a 0.01 m edge resolve to the same 7.8 g at 7800 kg/m³).
 */
export function computeOccurrenceReport(
  occ: AssemblyOccurrence,
  all: AssemblyOccurrence[],
  getMaterial: (id: string) => { name: string; density: number | null | undefined } | undefined,
  serviceStatus: InspectorServiceStatus = 'available',
): OccurrenceReport {
  const sizeM: Vec3 = {
    x: toMetres(occ.localSize.x, occ.unit),
    y: toMetres(occ.localSize.y, occ.unit),
    z: toMetres(occ.localSize.z, occ.unit),
  };
  const volumeM3 = sizeM.x * sizeM.y * sizeM.z;
  const mat = getMaterial(occ.materialId);
  const density = mat?.density ?? 7850;
  const massKg = volumeM3 * density;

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
    bomRowId: `bom:${occ.definitionId}:${occ.materialId}`,
    clashes,
    boundsSource: 'local',
    serviceStatus,
    reportError: serviceStatus === 'failed' ? 'Clash calculation failed' : null,
    revision: occ.revision,
  };
}

/** BOM roll-up: one row per (definition, material) group with quantity + masses. */
export function computeBomRows(
  occurrences: AssemblyOccurrence[],
  getMaterial: (id: string) => { name: string; density: number | null | undefined } | undefined,
): BomRow[] {
  const groups = new Map<string, AssemblyOccurrence[]>();
  for (const o of occurrences) {
    const key = `${o.definitionId}:${o.materialId}`;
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
    const density = mat?.density ?? 7850;
    const unitMass = v * density;
    rows.push({
      bomRowId: `bom:${first.definitionId}:${first.materialId}`,
      definitionId: first.definitionId,
      label: first.label,
      materialId: first.materialId,
      materialName: mat?.name ?? first.materialId,
      quantity: group.length,
      unit: first.unit,
      unitVolumeM3: v,
      unitMassKg: unitMass,
      totalMassKg: unitMass * group.length,
    });
  }
  return rows;
}

/** All overlapping occurrence pairs (offline AABB). Shared by the inspector, the
 *  tree highlight and runClashCheck so every surface agrees on the same clashes. */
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
  updateOccurrenceTransform: (instanceId: string, placement: Placement) => void;
  /** True only when the result's shape/material revision key is still current. */
  isPartResultCurrent: (result: PartResult) => boolean;
  exportProjectFile: () => string;
  openProjectFile: (raw: string) => void;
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

  // ── Assembly inspector (6.002) ───────────────────────────────────────────
  /** Flat occurrence list the inspector reasons over; ids equal tree selection ids. */
  occurrences: AssemblyOccurrence[];
  /** Currently inspected occurrence id, mirrored into the project-tree selection. */
  selectedOccurrenceId: string | null;
  selectOccurrence: (occurrenceId: string | null) => void;
  /** The shared request/response resolver used by the inspector and the report. */
  inspect: (request: InspectionRequest) => OccurrenceReport | null;
  /** BOM rows grouped by (definition, material). */
  bomRows: BomRow[];
  /** Authoritative clash report (CAD service when reachable, else stale/offline). */
  clashReport: ClashReport | null;
  runClashCheck: () => void;
  /** Optional CAD service reachability — toggled when the service is stopped. */
  cadServiceStatus: InspectorServiceStatus;
  setCadServiceStatus: (status: InspectorServiceStatus) => void;
  /** Last inspector/report error (failed calculation, etc.). */
  reportError: string | null;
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

export const ProjectProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Hydrate synchronously on first render so nothing flashes empty and later
  // restores. Version/corruption mismatches come back as warnings, not crashes.
  const [hydration] = useState(() => loadPersistedProject());
  const restored = hydration.data;

  const [project, setProject] = useState<ProjectState | null>(restored?.project ?? null);
  const [parts, setParts] = useState<FurniturePart[]>([]);
  const [bodyParts, setBodyParts] = useState<SceneObject[]>(restored?.bodyParts ?? []);
  const [bodyJoints, setBodyJoints] = useState<Joint[]>(restored?.bodyJoints ?? []);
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
  const [members, setMembers] = useState<StructuralMember[]>(restored?.members ?? []);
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
  const [persistStatus, setPersistStatus] = useState({
    restored: restored !== null,
    restoredParts: (restored?.bodyParts?.length ?? 0) + (restored?.members?.length ?? 0),
    savedAt: restored?.savedAt ?? null,
    degraded: false,
    warnings: hydration.warnings,
    error: null as string | null,
  });
  const persistTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const addMaterial = useCallback((mat: Omit<CustomMaterial, 'id'>) => {
    setCustomMaterials(prev => [...prev, { ...mat, id: `mat_${Date.now()}` }]);
    setLastAction(`Synthesized new material: ${mat.name}`);
  }, []);

  // ── Auto-persist: debounced snapshot of the working project ──────────────
  // Only writes when there is something worth keeping, so an empty first
  // mount never clobbers a previously saved project.
  useEffect(() => {
    const hasContent =
      project !== null || gearboxStudy !== undefined ||
      members.length > 0 ||
      bodyParts.length > 0 ||
      bodyJoints.length > 0 ||
      sketch !== null ||
      // An empty contract (e.g. interpreted from an empty restored snapshot)
      // is not content; persisting it would replace the recovery copy.
      (partContract !== null &&
        (partContract.definitions.length > 0 || partContract.occurrences.length > 0));
    if (!hasContent) return undefined;

    if (persistTimer.current) clearTimeout(persistTimer.current);
    persistTimer.current = setTimeout(() => {
      // Reconcile keeps the contract a faithful authority for legacy rows:
      // placements follow the rows, changed geometry/material bump revisions.
      // reconcile is idempotent, so the state update below cannot loop.
      const reconciled = partContract ? reconcileContractWithBodyShapes(partContract, bodyParts) : null;
      if (reconciled !== partContract) setPartContract(reconciled);
      const result: PersistResult = persistProject({
        project,
        members,
        bodyParts,
        bodyJoints,
        parts: [],
        customMaterials,
        gearboxStudy,
        partContract: reconciled,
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
  }, [project, members, bodyParts, bodyJoints, customMaterials, gearboxStudy, partContract, sketch]);

  const clearSavedProject = useCallback(() => {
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
      setPartContract(next);
      if (definition && definition.source.kind === 'legacy-scene-object') {
        // Legacy rows stay the transform authority for their own placement;
        // keep the row in step so the next reconcile cannot revert the move.
        const shapeId = definition.source.shapeId;
        setBodyParts(previous => previous.map(part =>
          part.id === shapeId ? { ...part, position: { ...placement.translation } } : part,
        ));
      }
      setLastAction(
        `Moved occurrence ${instanceId} — revision ${occurrence.revision} → ${occurrence.revision + 1}.`,
      );
    },
    [partContract],
  );

  const isPartResultCurrent = useCallback(
    (result: PartResult) => partContract !== null && isResultCurrent(result, partContract.definitions),
    [partContract],
  );

  const exportProjectFile = useCallback(() => encodeProjectFile({
    project, members, bodyParts, bodyJoints, parts: [], customMaterials, gearboxStudy, sketch,
    partContract: partContract ? reconcileContractWithBodyShapes(partContract, bodyParts) : null,
  }), [project, members, bodyParts, bodyJoints, customMaterials, gearboxStudy, partContract, sketch]);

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
    setBodyParts(data.bodyParts);
    setBodyJoints(data.bodyJoints);
    setPartContract(data.partContract ?? contractFromSceneShapes(data.bodyParts));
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
  }, [invalidateStructuralResults]);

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
      setLoading(true);
      setError(null);
      if (persistTimer.current) clearTimeout(persistTimer.current);
      clearPersistedProject();
      setGearboxStudy(undefined);
      invalidateStructuralResults();
      setBodyParts([]);
      setBodyJoints([]);
      setMembers([]);
      setSelectedMemberId(null);
      setPartContract(null);
      setSketch(null);
      setProject({
        projectName: name,
        hasFurniture: false,
        furnitureType,
        materialId: 'MAT-STEEL-STRUCT',
        material: 'Structural Steel',
        loadKg: 200,
        aiImproved: false,
      });
      setLastAction(`Created project "${name}" — add members in KIT or pick a preset.`);
      setLoading(false);
    },
    [furnitureType, invalidateStructuralResults]
  );

  const loadPreset = useCallback(
    async (preset: 'table' | 'chair' | 'ladder', materialId: string, loadKg: number) => {
      setLoading(true);
      setError(null);
      const list = getPresetMembers(preset, materialId);
      setMembers(list);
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
    [runLocalSolve]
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

  // ── Assembly inspector (6.002) ──────────────────────────────────────────────
  // Offline-first: occurrences, BOM and world bounds are always computable from
  // authored state. The optional CAD service only adds authoritative clash data;
  // losing it preserves navigation and local authoring (acceptance check #2).
  const materialLookup = useCallback(
    (id: string) => {
      const m = getMaterialById(id);
      return m ? { name: m.name, density: m.density_kg_m3 } : undefined;
    },
    [],
  );

  const occurrences = useMemo(
    () => resolveOccurrences(bodyParts, members, { bodyUnit: 'm', memberUnit: 'm' }),
    [bodyParts, members],
  );

  const bomRows = useMemo(() => computeBomRows(occurrences, materialLookup), [occurrences, materialLookup]);

  const [cadServiceStatus, setCadServiceStatusState] = useState<InspectorServiceStatus>('available');
  const [clashReport, setClashReport] = useState<ClashReport | null>(null);
  const [selectedOccurrenceId, setSelectedOccurrenceIdState] = useState<string | null>(() =>
    loadSelectedOccurrence(),
  );
  const [reportError, setReportError] = useState<string | null>(null);

  const inspect = useCallback(
    (request: InspectionRequest): OccurrenceReport | null => {
      const occ = occurrences.find(o => o.occurrenceId === request.occurrenceId);
      if (!occ) return null;
      if (request.revision !== undefined && request.revision !== occ.revision) return null;
      return computeOccurrenceReport(occ, occurrences, materialLookup, cadServiceStatus);
    },
    [occurrences, materialLookup, cadServiceStatus],
  );

  const selectOccurrence = useCallback((occurrenceId: string | null) => {
    setSelectedOccurrenceIdState(occurrenceId);
    persistSelectedOccurrence(occurrenceId);
  }, []);

  const setCadServiceStatus = useCallback((status: InspectorServiceStatus) => {
    setCadServiceStatusState(status);
    if (status === 'available') return;
    // Service lost: keep authoring, mark the authoritative clash report stale.
    setClashReport(prev => ({
      source: 'stale',
      pairs: prev?.source === 'service' ? prev.pairs : [],
      serviceStatus: status,
      error:
        status === 'unavailable'
          ? 'CAD service unavailable — interference check unavailable'
          : 'Clash calculation failed',
    }));
  }, []);

  const runClashCheck = useCallback(() => {
    if (cadServiceStatus !== 'available') {
      setClashReport({
        source: 'stale',
        pairs: clashReport?.source === 'service' ? clashReport.pairs : [],
        serviceStatus: cadServiceStatus,
        error:
          cadServiceStatus === 'unavailable'
            ? 'CAD service unavailable — interference check unavailable'
            : 'Clash calculation failed',
      });
      setReportError(cadServiceStatus === 'failed' ? 'Clash calculation failed' : null);
      return;
    }
    const pairs: ClashReport['pairs'] = computeClashPairs(occurrences).map(p => ({
      i: p.i,
      j: p.j,
      labelI: p.labelI,
      labelJ: p.labelJ,
    }));
    setClashReport({ source: 'local', pairs, serviceStatus: 'available', error: null });
    setReportError(null);
  }, [occurrences, cadServiceStatus, clashReport]);

  return (
    <ProjectContext.Provider
      value={{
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
        isPartResultCurrent,
        exportProjectFile,
        openProjectFile,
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
        selectedOccurrenceId,
        selectOccurrence,
        inspect,
        bomRows,
        clashReport,
        runClashCheck,
        cadServiceStatus,
        setCadServiceStatus,
        reportError,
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
