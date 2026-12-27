/**
 * CadWorkbench — parametric part workbench backed by the real CAD kernel.
 *
 * Assembly strategy (no kernel/UI code written from scratch):
 *   - Geometry: /api/cad/* -> cad_service (OpenCascade OCP or manifold3d+trimesh)
 *   - 3D preview: three.js + STLLoader pattern reused from new ui GeometryWorkspace
 *   - Material densities: bundled knowledge base (offline/materials.ts)
 */
import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { getAllMaterials, getMaterialById } from '../offline/materials';
import { materialCatalog } from '../workshop/structuralAssembly';
import {
  conflictBanner,
  describeDerived,
  isCadApiError,
  parseCadError,
  saveFailureHint,
  type CadApiError,
  type DerivedState,
} from '../utils/cadDocument';
import ThreadInspector, { type ThreadSelection } from './ThreadInspector';
import PlateFeatures, { makePlateFromExtrusion, type Plate } from './PlateFeatures';

type Kind = 'box' | 'cylinder' | 'sphere' | 'tube' | 'sketch' | 'boolean' | 'revolve' | 'library';

const KINDS: { id: Kind; label: string }[] = [
  { id: 'box', label: 'Box' },
  { id: 'cylinder', label: 'Cylinder' },
  { id: 'sphere', label: 'Sphere' },
  { id: 'tube', label: 'Tube' },
  { id: 'sketch', label: 'Sketch extrude' },
  { id: 'boolean', label: 'Boolean' },
  { id: 'revolve', label: 'Lathe' },
  { id: 'library', label: 'Std library' },
];

// ---- standard-parts catalog types (mirror of /api/cad/standard-parts) ------
// The catalogue-to-build guard lives in standardPartsCatalog.ts so it can be
// unit-tested with node --test (see standardPartsCatalog.test.mjs).
import {
  blockedReason,
  defaultParamsFor,
  describeLibError,
  optionStatus,
  type CatParam,
  type CatPart,
} from './standardPartsCatalog.ts';
interface LibPreset {
  label: string;
  note?: string;
  spec: Record<string, unknown>;
}

// Scale assembly item positions away from their centroid (exploded view).
function explodeSpec(spec: Record<string, unknown> | null, k: number): Record<string, unknown> | null {
  if (!spec || spec.kind !== 'assembly' || k <= 0) return spec;
  const items = (spec.items as Record<string, unknown>[]) ?? [];
  if (!items.length) return spec;
  const n = items.length;
  const cx = items.reduce((s, it) => s + Number(it.x ?? 0), 0) / n;
  const cy = items.reduce((s, it) => s + Number(it.y ?? 0), 0) / n;
  const cz = items.reduce((s, it) => s + Number(it.z ?? 0), 0) / n;
  const f = 1 + k;
  return {
    ...spec,
    items: items.map(it => ({
      ...it,
      x: cx + (Number(it.x ?? 0) - cx) * f,
      y: cy + (Number(it.y ?? 0) - cy) * f,
      z: cz + (Number(it.z ?? 0) - cz) * f,
    })),
  };
}

interface ClashPair {
  i: number; j: number; label_i: string; label_j: string;
  occurrence_id_i?: string; occurrence_id_j?: string;
  classification?: 'intersecting' | 'touching' | 'separated';
  overlap_volume_mm3?: number; clearance_mm?: number; min_gap_mm?: number; distance_mm?: number;
  transform_i?: number[][]; transform_j?: number[][];
  revision?: string | number | null; error?: string;
}
interface ClashResult {
  status: string; items: number; pairs_tested: number; clash_count: number;
  clashes: ClashPair[]; contacts: ClashPair[]; mate_exclusions?: ClashPair[];
  near_contacts: ClashPair[]; errors: ClashPair[]; revision?: string | number | null; tolerance_mm?: number;
  geometry_representation?: string; note?: string;
}
/** World-frame box as published by /api/cad/assembly-report (mm). */
interface WorldEnvelope {
  min_mm: number[]; max_mm: number[]; size_mm: number[];
  center_mm: number[]; diagonal_mm: number;
}
interface ReportFrame {
  name: string; description?: string; units: string; angles?: string;
}
interface ReportItem {
  index: number; label: string;
  occurrence_id?: string | null;
  bom_row_id?: string;
  material_id?: string | null;
  mass_kg?: number | null;
  world_matrix?: number[][];
  world_bounds?: WorldEnvelope;
  local_size_mm?: number[];
  placement?: { x: number; y: number; z: number; rx: number; ry: number; rz: number };
  pattern_index?: number | null;
}
interface BomRow {
  row_id: string; geometry_revision: string;
  label: string; spec_kind: string; quantity: number;
  material_id: string | null; material_grade: string | null; density_kg_m3: number | null;
  density_status?: string; item_indices: number[]; item_labels: string[];
  unit_volume_mm3: number; unit_mass_kg: number | null;
  known_total_mass_kg: number; total_mass_kg: number | null;
}
interface BomResult {
  status: string;
  frame?: ReportFrame;
  items?: ReportItem[];
  bom: BomRow[];
  item_to_bom_row: Record<string, string>;
  system: {
    center_of_mass_mm: number[] | null;
    inertia_kg_m2?: number[][] | null;
    bbox_min_mm?: number[] | null;
    bbox_max_mm?: number[] | null;
    bbox_size_mm: number[] | null;
    bounds?: WorldEnvelope | null;
  };
  total: {
    count: number;
    mass_kg: number | null;
    known_mass_kg: number;
    volume_mm3: number;
    mass_complete: boolean;
    unknown_density_item_indices: number[];
  };
}

function fmtMm(values: number[] | null | undefined, digits = 1): string {
  if (!values || values.length < 3) return '—';
  return values.map(v => v.toFixed(digits)).join(' × ');
}

export type ThreadDetailMode = 'simplified' | 'helical';
type SpecRecord = Record<string, any>;

function isDisplayThreadedSpec(value: SpecRecord): boolean {
  if (value.kind === 'thread') return true;
  if (value.kind !== 'fastener') return false;
  if (value.part === 'washer') return false;
  if ((value.part === 'hex_bolt' || value.part === 'shcs') && value.thread === 'none') return false;
  return true;
}

function isSpecRecord(value: unknown): value is SpecRecord {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Clone a spec and change only threaded-part display choices.
 *
 * In particular, assembly item ids, placements, patterns and BOM material fields
 * are copied verbatim.  The authored spec is never mutated by a preview switch.
 */
export function withThreadDisplay(value: unknown, mode: ThreadDetailMode): any {
  if (Array.isArray(value)) return value.map(entry => withThreadDisplay(entry, mode));
  if (!isSpecRecord(value)) return value;
  const copy: SpecRecord = {};
  for (const [key, entry] of Object.entries(value)) copy[key] = withThreadDisplay(entry, mode);
  if (isDisplayThreadedSpec(copy)) copy.display = mode;
  return copy;
}

export function hasThreadDefinition(value: unknown): boolean {
  if (Array.isArray(value)) return value.some(hasThreadDefinition);
  if (!isSpecRecord(value)) return false;
  if (isDisplayThreadedSpec(value)) return true;
  return Object.values(value).some(hasThreadDefinition);
}

export function authoredThreadDisplay(value: unknown): ThreadDetailMode | null {
  if (Array.isArray(value)) {
    for (const entry of value) {
      const found = authoredThreadDisplay(entry);
      if (found) return found;
    }
    return null;
  }
  if (!isSpecRecord(value)) return null;
  if (isDisplayThreadedSpec(value)) {
    return value.display === 'simplified' ? 'simplified' : 'helical';
  }
  for (const entry of Object.values(value)) {
    const found = authoredThreadDisplay(entry);
    if (found) return found;
  }
  return null;
}

/** Stable identity for grouping identical occurrence definitions. */
function stableSpecJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(stableSpecJson).join(',')}]`;
  if (!isSpecRecord(value)) return JSON.stringify(value) ?? 'null';
  return `{${Object.keys(value).sort().map(key => `${JSON.stringify(key)}:${stableSpecJson(value[key])}`).join(',')}}`;
}

function occurrenceMatrix(item: SpecRecord): THREE.Matrix4 {
  const degrees = (value: unknown) => Number(value ?? 0) * Math.PI / 180;
  const matrix = new THREE.Matrix4().makeTranslation(
    Number(item.x ?? 0), Number(item.y ?? 0), Number(item.z ?? 0),
  );
  // Backend authority: T(x,y,z) @ Rz @ Ry @ Rx, with degrees in the API.
  return matrix
    .multiply(new THREE.Matrix4().makeRotationZ(degrees(item.rz)))
    .multiply(new THREE.Matrix4().makeRotationY(degrees(item.ry)))
    .multiply(new THREE.Matrix4().makeRotationX(degrees(item.rx)));
}

export interface AssemblyPreviewOccurrence {
  id: string;
  spec: SpecRecord;
  matrix: THREE.Matrix4;
}

/** Expand ordinary and patterned items using the service's placement convention.
 * Mounting-generated plates/bolts are deliberately left to the existing STL path.
 */
export function assemblyPreviewOccurrences(spec: SpecRecord | null): AssemblyPreviewOccurrence[] | null {
  if (!spec || spec.kind !== 'assembly' || spec.mounting || !Array.isArray(spec.items)) return null;
  const occurrences: AssemblyPreviewOccurrence[] = [];
  spec.items.forEach((item: SpecRecord) => {
    const pattern = isSpecRecord(item.pattern) ? item.pattern : null;
    // ItemPattern defaults are polar with two copies when fields are omitted.
    const count = pattern ? Math.max(1, Number(pattern.count ?? 2)) : 1;
    const patternMode = pattern?.mode ?? 'polar';
    for (let k = 0; k < count; k += 1) {
      const occurrenceIndex = occurrences.length;
      const id = pattern
        ? (item.id ? `${item.id}#${k + 1}` : `occurrence-${occurrenceIndex}`)
        : (item.id ?? `occurrence-${occurrenceIndex}`);
      const placed: SpecRecord = { ...item };
      if (pattern && patternMode === 'polar') {
        const angle = (Number(pattern.start_deg ?? 0) + 360 * k / count) * Math.PI / 180;
        placed.x = Number(item.x ?? 0) + Number(pattern.radius ?? 0) * Math.cos(angle);
        placed.y = Number(item.y ?? 0) + Number(pattern.radius ?? 0) * Math.sin(angle);
        placed.rz = Number(item.rz ?? 0) + angle * 180 / Math.PI;
      } else if (pattern) {
        placed.x = Number(item.x ?? 0) + k * Number(pattern.dx ?? 0);
        placed.y = Number(item.y ?? 0) + k * Number(pattern.dy ?? 0);
        placed.z = Number(item.z ?? 0) + k * Number(pattern.dz ?? 0);
      }
      occurrences.push({
        id,
        spec: item.spec as SpecRecord,
        matrix: occurrenceMatrix(placed),
      });
    }
  });
  if (occurrences.length > 1024) {
    throw new Error('assembly preview exceeds the 1024-occurrence bounded limit');
  }
  return occurrences;
}

function presetRoute(p: LibPreset): { route: 'standard' | 'assembly'; part?: string } {
  const kind = p.spec?.kind as string | undefined;
  if (kind === 'assembly') return { route: 'assembly' };
  const map: Record<string, string> = { gear_pair: 'gear_pair', thread: 'threaded_rod' };
  return { route: 'standard', part: map[kind ?? ''] ?? (kind ?? '') };
}
interface CatalogJSON {
  catalog: Record<string, CatPart[]>;
  presets: LibPreset[];
  sources: string[];
}
interface ExportFormatCapability {
  supported: boolean;
  representation?: string | null;
  capability?: string;
  reason_code?: string | null;
  message?: string;
}
interface ExportCapabilities {
  spec_kind: string;
  part?: string | null;
  kernel: string;
  geometry_representation: string;
  source_revision: string;
  exports: Record<string, ExportFormatCapability>;
}

const REVOLVE_PRESETS: { label: string; profile: string }[] = [
  { label: 'Stepped shaft', profile: '0,0; 10,0; 10,5; 6,5; 6,20; 0,20' },
  { label: 'Cone', profile: '0,0; 15,0; 0,30' },
  { label: 'Tube (closed)', profile: '5,0; 10,0; 10,25; 5,25; 5,0' },
  { label: 'Pulley groove', profile: '0,0; 12,0; 12,6; 8,8; 8,12; 12,14; 12,20; 0,20' },
  { label: 'Flask', profile: '0,0; 4,0; 4,10; 14,22; 14,26; 12,28; 0,28' },
];

const DEFAULT_MATERIAL = 'MAT-STEEL-STRUCT';

function parsePoints(text: string): number[][] {
  return text
    .split(';')
    .map(s => s.trim())
    .filter(Boolean)
    .map(s => s.split(',').map(Number))
    .filter(p => p.length >= 2 && p.every(n => Number.isFinite(n)));
}

function fmtVal(v: unknown): string {
  if (typeof v !== 'number') return String(v ?? '—');
  if (Number.isInteger(v)) return String(v);
  return v >= 1000 ? v.toFixed(1) : v >= 1 ? v.toFixed(2) : v.toFixed(4);
}

function cadErrorMessage(detail: unknown, fallback: string): string {
  if (typeof detail === 'string') return detail;
  if (detail && typeof detail === 'object') {
    const fields = detail as Record<string, unknown>;
    const capability = typeof fields.capability === 'string' ? fields.capability : '';
    const code = typeof fields.code === 'string' ? fields.code : '';
    const message = typeof fields.message === 'string' ? fields.message : '';
    if (capability && message) return `${capability}: ${message}`;
    if (code && message) return `${code}: ${message}`;
    if (code) return code;
    if (message) return message;
    try { return JSON.stringify(detail); } catch { /* use fallback below */ }
  }
  return fallback;
}

function saveBlob(blob: Blob, filename: string) {
  if (!blob.size) throw new Error('Export returned an empty file');
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  try {
    anchor.click();
  } finally {
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  }
}

function parseHoles(text: string): { center: number[]; radius: number }[] {
  return text
    .split(';')
    .map(s => s.trim())
    .filter(Boolean)
    .map(s => s.split(',').map(Number))
    .filter(p => p.length >= 3 && p.every(n => Number.isFinite(n)))
    .map(p => ({ center: [p[0], p[1]], radius: p[2] }));
}

const chip =
  'rounded-md border border-white/10 bg-black/55 px-2.5 py-1.5 text-[11px] leading-tight text-slate-200 backdrop-blur';
const field =
  'w-full rounded bg-slate-800/80 px-2 py-1 text-[12px] text-slate-100 outline-none focus:ring-1 focus:ring-cyan-400/50';
const label = 'text-[10px] uppercase tracking-wide text-slate-400';

export default function CadWorkbench() {
  const mountRef = useRef<HTMLDivElement>(null);
  const threeRef = useRef<{
    renderer: THREE.WebGLRenderer;
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    controls: OrbitControls;
    current: THREE.Object3D | null;
    obstacle?: THREE.Object3D | null;
    } | null>(null);

  const [kind, setKind] = useState<Kind>('box');
  const [dims, setDims] = useState<Record<string, number>>({
    length: 60, width: 40, height: 12, radius: 10, outer_radius: 16, inner_radius: 7,
  });
  const [sketchPts, setSketchPts] = useState('0,0; 60,0; 60,40; 0,40');
  const [sketchHoles, setSketchHoles] = useState('30,20,6');
  const [boolOp, setBoolOp] = useState<'fuse' | 'cut' | 'intersect'>('cut');
  // lathe / revolve
  const [revolveProfile, setRevolveProfile] = useState(REVOLVE_PRESETS[0].profile);
  const [revolveAngle, setRevolveAngle] = useState(360);
  const [revolveSections, setRevolveSections] = useState(64);
  // array-cut pattern overlay
  const [patternOn, setPatternOn] = useState(false);
  const [patternMode, setPatternMode] = useState<'polar' | 'linear'>('polar');
  const [patternCount, setPatternCount] = useState(6);
  const [patternRadius, setPatternRadius] = useState(24);
  const [patternPhase, setPatternPhase] = useState(0);
  const [patternDx, setPatternDx] = useState(15);
  const [patternDy, setPatternDy] = useState(0);
  const [cutterRadius, setCutterRadius] = useState(4);
  const [cutterHeight, setCutterHeight] = useState(40);
  // section + beam analysis
  const [sectionPlane, setSectionPlane] = useState<'xy' | 'xz' | 'yz'>('xy');
  const [sectionOffset, setSectionOffset] = useState(0);
  const [section, setSection] = useState<{
    rings: { hole: boolean; points: [number, number][] }[];
    area_mm2: number;
    note?: string;
    bbox_mm?: { min_x: number; max_x: number; min_y: number; max_y: number };
  } | null>(null);
  const [beamProps, setBeamProps] = useState<Record<string, any> | null>(null);
  const [toolErr, setToolErr] = useState<string | null>(null);
  // clash check
  const [obstacle, setObstacle] = useState<Record<string, number | string | boolean>>({
    kind: 'cylinder', radius: 10, height: 20, length: 20, width: 20,
    x: 0, y: 0, z: 0, showInPreview: false,
  });
  const [clash, setClash] = useState<Record<string, any> | null>(null);
  const dxfInputRef = useRef<HTMLInputElement>(null);
  const [materialId, setMaterialId] = useState(DEFAULT_MATERIAL);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [props, setProps] = useState<Record<string, any> | null>(null);
  const [threadSelection, setThreadSelection] = useState<ThreadSelection | null>(null);
  const [threadReference, setThreadReference] = useState<ThreadSelection | null>(null);
  // Null means "preserve the authored display". A user choice creates a derived
  // preview spec; opening/saving a document never silently rewrites its threads.
  const [detailMode, setDetailMode] = useState<ThreadDetailMode | null>(null);
  const [previewTelemetry, setPreviewTelemetry] = useState<Record<string, any> | null>(null);
  const [kernel, setKernel] = useState<{ kernel: string; step_capable: boolean } | null>(null);
  const [exportCapabilities, setExportCapabilities] = useState<{
    specKey: string;
    sourceRevision: string;
    data: ExportCapabilities;
  } | null>(null);
  const [partName, setPartName] = useState('szm-part');
  const [dfm, setDfm] = useState<Record<string, any> | null>(null);
  const [cam, setCam] = useState<Record<string, any> | null>(null);
  const [dfmBusy, setDfmBusy] = useState(false);
  const [camBusy, setCamBusy] = useState(false);
  const [mfgErr, setMfgErr] = useState<string | null>(null);
  const [documents, setDocuments] = useState<Record<string, any>[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState('');
  const [documentRevision, setDocumentRevision] = useState(0);
  const [documentBusy, setDocumentBusy] = useState(false);
  const [documentMessage, setDocumentMessage] = useState<string | null>(null);
  const [documentConflict, setDocumentConflict] = useState<CadApiError | null>(null);
  const [documentDerived, setDocumentDerived] = useState<DerivedState | null>(null);
  const [loadedSpec, setLoadedSpec] = useState<Record<string, unknown> | null>(null);
  const [loadedDocumentId, setLoadedDocumentId] = useState('');
  const [selectedPlateFeature, setSelectedPlateFeature] = useState('hole-1');
  const [aiBusy, setAiBusy] = useState(false);
  const [aiErr, setAiErr] = useState<string | null>(null);

  // ---- standard-parts library ----
  const [lib, setLib] = useState<CatalogJSON | null>(null);
  const [libCat, setLibCat] = useState('');
  const [libPart, setLibPart] = useState('');
  const [libParams, setLibParams] = useState<Record<string, unknown>>({});
  const [libSpec, setLibSpec] = useState<Record<string, unknown> | null>(null);
  const [libComputed, setLibComputed] = useState<Record<string, unknown> | null>(null);
  const [libBusy, setLibBusy] = useState(false);
  const [libErr, setLibErr] = useState<string | null>(null);

  // ---- assembly tools (clash matrix, BOM, exploded view) ----
  const [explodeK, setExplodeK] = useState(0);
  const [asmClash, setAsmClash] = useState<ClashResult | null>(null);
  const [asmBom, setAsmBom] = useState<BomResult | null>(null);
  const [asmBusy, setAsmBusy] = useState<string | null>(null);
  const [asmErr, setAsmErr] = useState<string | null>(null);
  const [bomDensity, setBomDensity] = useState('');
  // 6.002 assembly inspector: which assembly item is being inspected (occurrence).
  const [selectedAsmItem, setSelectedAsmItem] = useState<number | null>(null);
  const explodeTimer = useRef<number | null>(null);
  // Browser-side derived buffers are bounded and keyed by the complete preview
  // spec (including display) plus the source revision. Authored specs are not stored here.
  const previewBufferCache = useRef(new Map<string, {
    buffer: ArrayBuffer; bytes: number; representation?: string; familyRevision?: string;
  }>());
  const previewBufferBytes = useRef(0);

  const isAssembly = kind === 'library' && libSpec?.kind === 'assembly';
  const mount = libSpec?.mounting as {
    pitch_mm: number; radius_mm: number; diameter_mm: number; count: number;
    suppressed: number[]; mode: 'linear' | 'polar';
  } | undefined;
  const mountDimension = mount?.mode === 'polar' ? 'radius_mm' : 'pitch_mm';
  const [previousMount, setPreviousMount] = useState<Record<string, unknown> | null>(null);
  const assemblyBusy = busy || libBusy || documentBusy || asmBusy !== null;

  // Preserve the selected document's optimistic revision on edits, but never
  // query its old geometry for an unsaved placement or pattern.
  function assemblySource() {
    return selectedDocumentId && loadedDocumentId === selectedDocumentId && loadedSpec === libSpec
      ? { document_id: selectedDocumentId, expected_revision: documentRevision }
      : { spec: libSpec };
  }

  function editAssembly(next: Record<string, unknown>) {
    setLoadedDocumentId('');
    setLoadedSpec(next);
    setLibSpec(next);
    setAsmBom(null);
    setAsmClash(null);
    setDocumentDerived(null);
    setDocumentMessage('Assembly changed · unsaved');
    setAsmErr(null);
    setLibErr(null);
  }

  async function rebuildAssembly(next: Record<string, unknown>, insert = false) {
    if (explodeTimer.current) window.clearTimeout(explodeTimer.current);
    if (!(await build(next))) return;
    if (insert) {
      setSelectedDocumentId('');
      setDocumentRevision(0);
      setPartName('linked-mounting-plate');
    }
    setPreviousMount(!insert && mount ? libSpec : null);
    setSelectedAsmItem(null);
    setLibComputed(null);
    setPatternOn(false);
    setExplodeK(0);
    editAssembly(next);
  }

  // Flat occurrence list for the assembly inspector — mirrors the desktop
  // ProjectContext.resolveOccurrences() request/response boundary (6.002).
  const asmItems = (libSpec?.items as Record<string, unknown>[] | undefined) ?? [];
  // Expanded rows, unlike their source definition, identify each patterned
  // occurrence. Resolve the BOM using its row ID, never a nonunique label.
  const inspectedItems = asmBom?.items?.length ? asmBom.items : asmItems;
  const cadServiceUp = asmErr == null;

  function onExplodeChange(k: number) {
    setExplodeK(k);
    if (!libSpec || libSpec.kind !== 'assembly') return;
    if (explodeTimer.current) window.clearTimeout(explodeTimer.current);
    explodeTimer.current = window.setTimeout(() => {
      void build(explodeSpec(libSpec, k) as Record<string, unknown>);
    }, 250);
  }

  async function runAsmClash() {
    if (!libSpec || libSpec.kind !== 'assembly') return;
    setAsmBusy('clash');
    setAsmErr(null);
    setAsmClash(null);
    try {
      const body = { ...assemblySource(), search_length: 5 };
      const res = await fetch('/api/cad/assembly-clash', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(body),
      });
      const j = await res.json().catch(() => null);
      if (!res.ok) throw new Error(j?.detail ? JSON.stringify(j.detail).slice(0, 200) : `HTTP ${res.status}`);
      setAsmClash(j as ClashResult);
    } catch (e) {
      setAsmErr(e instanceof Error ? e.message : String(e));
    } finally {
      setAsmBusy(null);
    }
  }

  async function runAsmBom() {
    if (!libSpec || libSpec.kind !== 'assembly') return;
    setAsmBusy('bom');
    setAsmErr(null);
    setAsmBom(null);
    try {
      const res = await fetch('/api/cad/assembly-report', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ ...assemblySource(), density_kg_m3: bomDensity === '' ? null : Number(bomDensity) }),
      });
      const j = await res.json().catch(() => null);
      if (!res.ok) throw new Error(j?.detail ? JSON.stringify(j.detail).slice(0, 200) : `HTTP ${res.status}`);
      setAsmBom(j as BomResult);
    } catch (e) {
      setAsmErr(e instanceof Error ? e.message : String(e));
    } finally {
      setAsmBusy(null);
    }
  }

  function setAssemblyItemMaterial(itemIndex: number, materialId: string) {
    if (!libSpec || libSpec.kind !== 'assembly') return;
    const items = [...((libSpec.items as Record<string, unknown>[]) ?? [])];
    const item = { ...(items[itemIndex] ?? {}) };
    if (!materialId) {
      delete item.material_id;
      delete item.density_kg_m3;
      delete item.material_grade;
    } else if (materialId === 'unknown') {
      item.material_id = 'unknown';
      delete item.density_kg_m3;
      delete item.material_grade;
    } else {
      const material = getMaterialById(materialId);
      if (!material) return;
      item.material_id = material.id;
      item.density_kg_m3 = material.density_kg_m3;
      item.material_grade = undefined;
    }
    items[itemIndex] = item;
    editAssembly({ ...libSpec, items });
    setPreviousMount(null);
  }
  const [aiPlan, setAiPlan] = useState<{
    success: boolean;
    reward: number;
    chosen: string;
    justification: string;
    confidence: number;
    steps: string[];
    thicknessMm: number | null;
    episodeId: string;
  } | null>(null);
  const [aiProblem, setAiProblem] = useState(
    'Design a rectangular bracket plate 60mm long for a 300kg static load'
  );
  const catalog = materialCatalog().slice(0, 10);

  const setDim = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setLoadedSpec(null);
    setDims(d => ({ ...d, [k]: Number(e.target.value) }));
  };

  function baseSpec(): Record<string, unknown> {
    switch (kind) {
      case 'box':
        return { kind: 'box', length: dims.length, width: dims.width, height: dims.height };
      case 'cylinder':
        return { kind: 'cylinder', radius: dims.radius, height: dims.height };
      case 'sphere':
        return { kind: 'sphere', radius: dims.radius };
      case 'tube':
        return { kind: 'tube', outer_radius: dims.outer_radius, inner_radius: dims.inner_radius, height: dims.height };
      case 'sketch':
        return { kind: 'sketch', points: parsePoints(sketchPts), height: dims.height, holes: parseHoles(sketchHoles) };
      case 'boolean':
        return {
          kind: 'boolean',
          op: boolOp,
          a: { kind: 'box', length: dims.length, width: dims.width, height: dims.height },
          b: { kind: 'cylinder', radius: dims.radius, height: dims.height * 3 },
        };
      case 'revolve':
        return {
          kind: 'revolve',
          profile: parsePoints(revolveProfile),
          angle_deg: revolveAngle,
          sections: revolveSections,
        };
      case 'library':
        if (!libSpec) return { kind: 'box', length: dims.length, width: dims.width, height: dims.height };
        return libSpec;
      default:
        return { kind: 'box', length: dims.length, width: dims.width, height: dims.height };
    }
  }

  function specFor(): Record<string, unknown> {
    if (loadedSpec) return loadedSpec;
    const base = baseSpec();
    if (patternOn) {
      return {
        kind: 'pattern',
        base,
        cutter: { kind: 'cylinder', radius: cutterRadius, height: cutterHeight },
        pattern: {
          mode: patternMode,
          count: patternCount,
          circle_radius: patternRadius,
          phase_deg: patternPhase,
          dx: patternDx,
          dy: patternDy,
        },
      };
    }
    return base;
  }

  function sourceRevisionForExport(): string | undefined {
    return selectedDocumentId && documentRevision > 0
      ? `${selectedDocumentId}@${documentRevision}`
      : undefined;
  }

  // Capability checks describe the detailed export, not whichever lightweight
  // representation happens to be visible in the viewport.
  const currentExportSpecKey = JSON.stringify(withThreadDisplay(specFor(), 'helical'));
  const currentExportSourceRevision = sourceRevisionForExport() ?? 'unsaved';

  const refreshDocuments = async () => {
    try {
      const response = await fetch('/api/cad/documents');
      if (!response.ok) throw new Error(`document list HTTP ${response.status}`);
      const data = await response.json();
      setDocuments(Array.isArray(data.documents) ? data.documents : []);
    } catch (e) {
      setDocumentMessage(e instanceof Error ? e.message : String(e));
    }
  };

  /**
   * Report a failed CAD document call on the editing surface. A revision
   * conflict keeps its structured data so the banner can offer RELOAD or
   * REAPPLY; every other failure explains what is still on disk.
   */
  const reportDocumentError = (error: unknown, prefix: string) => {
    if (isCadApiError(error)) {
      setDocumentConflict(error.kind === 'revision_conflict' ? error : null);
      setDocumentMessage(`${prefix}: ${error.message}. ${saveFailureHint(error)}`);
      return;
    }
    setDocumentMessage(`${prefix}: ${error instanceof Error ? error.message : String(error)}`);
  };

  /** Apply a stored revision to the editing surface (no geometry work). */
  const applyDocumentToEditor = (data: Record<string, any>) => {
    const saved = data.spec as Record<string, any>;
    setPartName(data.name);
    setMaterialId(data.material_id || DEFAULT_MATERIAL);
    setSelectedDocumentId(data.id);
    setDocumentRevision(data.revision);
    setLoadedSpec(saved);
    setLoadedDocumentId(data.id);
    setAsmClash(null);
    setAsmBom(null);
    setAsmErr(null);
    setPreviousMount(null);
    setSelectedAsmItem(null);
    setExplodeK(0);
    setPatternOn(false);
    setLibComputed(null);
    setLibSpec(null);
    setDocumentDerived(describeDerived(data));
    setDetailMode(null);
    if (saved.kind === 'extrusion') {
      setExtrusionThickness(saved.thickness);
      setExtrusionDirection(saved.direction);
      setExtrusionSuppressed(saved.suppressed);
    }
    if (saved.kind === 'plate') {
      const hole = (saved.history?.features ?? []).find((f: { kind: string }) => f.kind === 'hole');
      if (hole) setSelectedPlateFeature(hole.id);
    }
    if (['box', 'cylinder', 'sphere', 'tube', 'sketch', 'boolean', 'revolve', 'library'].includes(saved.kind)) {
      setKind(saved.kind as Kind);
    }
    if (saved.kind === 'assembly') {
      setKind('library');
      setLibSpec(saved);
    }
    if (saved.kind === 'fastener' || saved.kind === 'thread') {
      setKind('library');
      setLibSpec(saved);
      setLibComputed(null);
    }
    if (saved.kind === 'box') setDims(d => ({ ...d, length: saved.length, width: saved.width, height: saved.height }));
    if (saved.kind === 'cylinder') setDims(d => ({ ...d, radius: saved.radius, height: saved.height }));
    if (saved.kind === 'sphere') setDims(d => ({ ...d, radius: saved.radius }));
    if (saved.kind === 'tube') setDims(d => ({ ...d, outer_radius: saved.outer_radius, inner_radius: saved.inner_radius, height: saved.height }));
    if (saved.kind === 'sketch') {
      setDims(d => ({ ...d, height: saved.height }));
      setSketchPts(saved.points.map((p: number[]) => p.join(',')).join('; '));
      setSketchHoles((saved.holes || []).map((h: { center: number[]; radius: number }) => [...h.center, h.radius].join(',')).join('; '));
    }
    if (saved.kind === 'boolean') setBoolOp(saved.op);
  };

  /** Open one stored revision and rebuild the geometry from its parameters. */
  const openDocument = async (documentId?: string) => {
    const id = documentId ?? selectedDocumentId;
    if (!id) return;
    setDocumentBusy(true);
    setDocumentMessage(null);
    setDocumentConflict(null);
    try {
      const response = await fetch(`/api/cad/documents/${id}`);
      const data = await response.json().catch(() => null);
      if (!response.ok) throw parseCadError(response.status, data, `document open HTTP ${response.status}`);
      applyDocumentToEditor(data);
      if (data.spec.kind === 'extrusion' && data.spec.suppressed) {
        const current = threeRef.current;
        if (current?.current) { current.scene.remove(current.current); current.current = null; }
        setProps(null);
      } else {
        const rebuilt = await build(
          data.spec,
          { id: data.id, revision: data.revision },
          data.density_kg_m3 ?? getMaterialById(data.material_id || DEFAULT_MATERIAL)?.density_kg_m3,
          null,
        );
        if (!rebuilt) throw new Error("Document loaded, but geometry recomputation failed");
      }
      setDocumentMessage(`Reopened ${data.name} · revision ${data.revision}; geometry recomputed from saved parameters`);
    } catch (e) {
      reportDocumentError(e, 'Open failed');
    } finally {
      setDocumentBusy(false);
    }
  };

  /** Save with the revision this editor opened; a stale base is a conflict. */
  const saveDocument = async () => {
    setDocumentBusy(true);
    setDocumentMessage(null);
    setDocumentConflict(null);
    try {
      const material = getMaterialById(materialId);
      const savedSpec = { ...specFor() };
      if (savedSpec.kind === 'assembly' && Array.isArray(savedSpec.items)) {
        savedSpec.items = savedSpec.items.map((item: Record<string, unknown>) => ({
          ...item, id: item.id || crypto.randomUUID(),
        }));
      }
      const body: Record<string, unknown> = {
        name: partName.trim() || 'CAD Part',
        spec: savedSpec,
        material_id: materialId,
        density_kg_m3: material?.density_kg_m3,
      };
      const updating = Boolean(selectedDocumentId && documentRevision > 0);
      if (updating) body.expected_revision = documentRevision;
      const response = await fetch(
        updating ? `/api/cad/documents/${selectedDocumentId}` : '/api/cad/documents',
        {
          method: updating ? 'PUT' : 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify(body),
        }
      );
      const data = await response.json().catch(() => null);
      if (!response.ok) throw parseCadError(response.status, data, `document save HTTP ${response.status}`);
      applyDocumentToEditor(data);
      setDocumentMessage(
        `Saved ${data.name} · revision ${data.revision}; ${describeDerived(data).label} (derived output rebuilt on the next build)`
      );
      await refreshDocuments();
    } catch (e) {
      reportDocumentError(e, 'Save failed');
      await refreshDocuments();
    } finally {
      setDocumentBusy(false);
    }
  };

  /** Explicit overwrite of the stored revision with this editor's definition. */
  const reapplyDocument = async () => {
    if (!selectedDocumentId || documentRevision <= 0) return;
    setDocumentBusy(true);
    setDocumentMessage(null);
    try {
      const material = getMaterialById(materialId);
      const response = await fetch(`/api/cad/documents/${selectedDocumentId}`, {
        method: 'PUT',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          expected_revision: documentRevision,
          spec: specFor(),
          name: partName.trim() || 'CAD Part',
          material_id: materialId,
          density_kg_m3: material?.density_kg_m3,
          on_conflict: 'reapply',
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw parseCadError(response.status, data, `document reapply HTTP ${response.status}`);
      applyDocumentToEditor(data);
      if (data.spec.kind === 'extrusion' && data.spec.suppressed) {
        const current = threeRef.current;
        if (current?.current) { current.scene.remove(current.current); current.current = null; }
        setProps(null);
      } else {
        await build(
          data.spec,
          { id: data.id, revision: data.revision },
          data.density_kg_m3 ?? getMaterialById(data.material_id || DEFAULT_MATERIAL)?.density_kg_m3,
          null,
        );
      }
      const audit = Array.isArray(data.write_audit) ? data.write_audit[data.write_audit.length - 1] : null;
      setDocumentMessage(
        `Reapplied over revision ${audit?.superseded_revision ?? '?'} → revision ${data.revision}; the discarded revision is recorded in the write audit`
      );
      await refreshDocuments();
    } catch (e) {
      reportDocumentError(e, 'Reapply failed');
    } finally {
      setDocumentBusy(false);
    }
  };

  const [extrusionThickness, setExtrusionThickness] = useState(6);
  const [extrusionDirection, setExtrusionDirection] = useState<'positive' | 'negative' | 'symmetric'>('positive');
  const [extrusionSuppressed, setExtrusionSuppressed] = useState(false);

  const recomputeExtrusion = async (suppressed = extrusionSuppressed) => {
    if (!selectedDocumentId || loadedDocumentId !== selectedDocumentId || !loadedSpec) return;
    setDocumentBusy(true);
    setDocumentMessage(null);
    setDocumentConflict(null);
    try {
      const response = await fetch(`/api/cad/documents/${selectedDocumentId}/extrusion`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          expected_revision: documentRevision,
          thickness: extrusionThickness,
          direction: extrusionDirection,
          suppressed,
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw parseCadError(response.status, data, `extrusion HTTP ${response.status}`);
      const document = data.document as Record<string, any>;
      applyDocumentToEditor(document);
      setDocumentDerived(describeDerived(document));
      setExtrusionThickness(document.spec.thickness);
      setExtrusionDirection(document.spec.direction);
      setExtrusionSuppressed(document.spec.suppressed);
      if (document.spec.suppressed) {
        const current = threeRef.current;
        if (current?.current) { current.scene.remove(current.current); current.current = null; }
        setProps(null);
      } else {
        await build(document.spec, { id: document.id, revision: document.revision }, document.density_kg_m3, null);
      }
      setDocumentMessage(`Extrusion ${document.spec.suppressed ? 'suppressed' : 'recomputed'} · revision ${document.revision}`);
      await refreshDocuments();
    } catch (error) {
      reportDocumentError(error, 'Extrusion failed');
    } finally {
      setDocumentBusy(false);
    }
  };

  /** Wrap the loaded extrusion feature in a plate history (datum + 9 mm through hole). */
  const drillPlateFeatures = async () => {
    if (!selectedDocumentId || loadedDocumentId !== selectedDocumentId || !loadedSpec || loadedSpec.kind !== 'extrusion') return;
    setDocumentBusy(true);
    setDocumentMessage(null);
    setDocumentConflict(null);
    try {
      const plateSpec = makePlateFromExtrusion(loadedSpec as Record<string, unknown>);
      const material = getMaterialById(materialId);
      const response = await fetch(`/api/cad/documents/${selectedDocumentId}`, {
        method: 'PUT',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          expected_revision: documentRevision,
          spec: plateSpec,
          name: partName.trim() || 'CAD Part',
          material_id: materialId,
          density_kg_m3: material?.density_kg_m3,
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw parseCadError(response.status, data, `plate HTTP ${response.status}`);
      applyDocumentToEditor(data);
      await build(data.spec, { id: data.id, revision: data.revision }, data.density_kg_m3 ?? getMaterialById(data.material_id || DEFAULT_MATERIAL)?.density_kg_m3, null);
      setDocumentMessage(`Plate features attached · revision ${data.revision} · bore Ø9 mm on the center datum (history saved with stable extrusion id)`);
      await refreshDocuments();
    } catch (error) {
      reportDocumentError(error, 'Plate feature creation failed');
    } finally {
      setDocumentBusy(false);
    }
  };

  /** Discard local edits and reopen the revision that is actually stored. */
  const reloadDocument = async () => {
    if (!selectedDocumentId) return;
    setDocumentConflict(null);
    await openDocument(selectedDocumentId);
  };

  useEffect(() => { void refreshDocuments(); }, []);

  function obstacleSpec(): Record<string, unknown> {
    const inner =
      obstacle.kind === 'box'
        ? { kind: 'box', length: obstacle.length, width: obstacle.width, height: obstacle.height }
        : obstacle.kind === 'sphere'
          ? { kind: 'sphere', radius: obstacle.radius }
          : { kind: 'cylinder', radius: obstacle.radius, height: obstacle.height };
    return { kind: 'translate', spec: inner, x: obstacle.x, y: obstacle.y, z: obstacle.z };
  }

  // ---- standard-parts library: fetch catalog, init params, insert ----------
  useEffect(() => {
    fetch('/api/cad/standard-parts')
      .then(r => (r.ok ? r.json() : null))
      .then((j: CatalogJSON | null) => {
        if (!j) return;
        setLib(j);
        const firstCat = Object.keys(j.catalog)[0];
        if (firstCat) {
          setLibCat(firstCat);
          const firstPart = j.catalog[firstCat][0];
          setLibPart(firstPart.part);
          setLibParams(defaultParamsFor(firstPart));
        }
      })
      .catch(() => setLibErr('library catalog unavailable'));
  }, []);

  const libPresets: LibPreset[] | null = lib?.presets?.length ? lib.presets : null;

  const libParts: CatPart[] = lib && libCat ? (lib.catalog[libCat] ?? []) : [];
  const libCurrent: CatPart | undefined = libParts.find(p => p.part === libPart);

  // Pre-flight mirror of the service contract: a stale or hand-entered value
  // keeps its row visible, is marked unavailable, and explains why Insert is
  // disabled. See standardPartsCatalog.ts for the tested rules.
  const libRows = (pm: CatParam) => optionStatus(pm, libParams[pm.key]);
  const libBlocked = blockedReason(libCurrent, libParams);

  useEffect(() => {
    if (libCurrent) setLibParams(defaultParamsFor(libCurrent));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [libPart]);

  /**
   * Pre-flight mirror of the service contract: the catalogue only advertises
   * options the builders accept, so a valid form should never reach a 422.
   * When it does, this surfaces the rejected parameter (and the nearest
   * supported value) instead of a generic failure line.
   */
  async function postStandardPart(part: string, params: Record<string, unknown>) {
    const res = await fetch('/api/cad/standard-part', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ part, params }),
    });
    const j = await res.json().catch(() => null);
    if (!res.ok) throw new Error(describeLibError(res.status, j));
    return j;
  }

  async function insertStandardPart() {
    if (!libCurrent) return;
    setLibBusy(true);
    setLibErr(null);
    try {
      const j = await postStandardPart(libCurrent.part, libParams);
      setLoadedSpec(null);
      setLibSpec(j.spec as Record<string, unknown>);
      setLibComputed((j.computed ?? null) as Record<string, unknown> | null);
      setPartName(j.spec?.part ? `${j.spec.part}-${j.spec.size ?? ''}` : libCurrent.part);
      setExplodeK(0);
      setAsmClash(null);
      setAsmBom(null);
      setSelectedAsmItem(null);
      setPreviousMount(null);
      setDetailMode(null);
      await build({ ...(j.spec as Record<string, unknown>) }, undefined, undefined, null);
    } catch (e) {
      setLibErr(e instanceof Error ? e.message : String(e));
    } finally {
      setLibBusy(false);
    }
  }

  async function insertPreset(pre: LibPreset) {
    setLibBusy(true);
    setLibErr(null);
    try {
      const { route, part } = presetRoute(pre);
      let builtSpec = pre.spec;
      if (route === 'assembly') {
        setKind('library');
        setLoadedSpec(null);
        setLoadedDocumentId('');
        setSelectedDocumentId('');
        setDocumentRevision(0);
        setLibSpec(pre.spec);
        setLoadedSpec(null);
        setLibComputed(null);
      } else {
        const j = await postStandardPart(String(part), pre.spec as Record<string, unknown>);
        builtSpec = j.spec as Record<string, unknown>;
        setLibSpec(builtSpec);
        setLibComputed((j.computed ?? null) as Record<string, unknown> | null);
      }
      setPartName(pre.label.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 40));
      setExplodeK(0);
      setAsmClash(null);
      setAsmBom(null);
      setLoadedSpec(null);
      setSelectedAsmItem(null);
      setPreviousMount(null);
      setDetailMode(null);
      await build(builtSpec, undefined, undefined, null);
    } catch (e) {
      setLibErr(e instanceof Error ? e.message : String(e));
    } finally {
      setLibBusy(false);
    }
  }

  // obstacle overlay follows the obstacle inputs live (was build-only before)
  useEffect(() => {
    if (!obstacle.showInPreview) return;
    const t = setTimeout(() => void refreshObstacleMesh(), 200);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [obstacle.kind, obstacle.radius, obstacle.height, obstacle.length,
      obstacle.width, obstacle.x, obstacle.y, obstacle.z, obstacle.showInPreview]);

  // ---- three.js preview setup (one-time) ------------------------------------
  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b0f16);
    const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 5000);
    camera.position.set(90, 70, 110);
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    mount.appendChild(renderer.domElement);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    scene.add(new THREE.HemisphereLight(0xbfd4ff, 0x20242c, 0.9));
    const key = new THREE.DirectionalLight(0xffffff, 1.5);
    key.position.set(120, 200, 150);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x88aaff, 0.6);
    rim.position.set(-150, 60, -120);
    scene.add(rim);
    const grid = new THREE.GridHelper(400, 40, 0x2a3550, 0x1a2233);
    scene.add(grid);

    const resize = () => {
      const r = mount.getBoundingClientRect();
      const w = Math.max(1, Math.floor(r.width));
      const h = Math.max(1, Math.floor(r.height));
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = `${w}px`;
      renderer.domElement.style.height = `${h}px`;
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(mount);

    let frame = 0;
    const animate = () => {
      frame = requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    threeRef.current = { renderer, scene, camera, controls, current: null };
    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      controls.dispose();
      renderer.dispose();
      if (renderer.domElement.parentElement === mount) mount.removeChild(renderer.domElement);
      threeRef.current = null;
    };
  }, []);

  // ---- kernel probe ----------------------------------------------------------
  useEffect(() => {
    fetch('/api/cad/health')
      .then(r => (r.ok ? r.json() : null))
      .then(j => j && setKernel({ kernel: j.kernel, step_capable: j.step_capable }))
      .catch(() => setKernel(null));
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setExportCapabilities(null);
    fetch('/api/cad/export/capabilities', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        spec: JSON.parse(currentExportSpecKey),
        source_revision: currentExportSourceRevision,
      }),
      signal: controller.signal,
    })
      .then(response => {
        if (!response.ok) throw new Error(`export capabilities HTTP ${response.status}`);
        return response.json() as Promise<ExportCapabilities>;
      })
      .then(data => {
        if (!controller.signal.aborted) {
          setExportCapabilities({
            specKey: currentExportSpecKey,
            sourceRevision: currentExportSourceRevision,
            data,
          });
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setExportCapabilities(null);
      });
    return () => controller.abort();
  }, [currentExportSpecKey, currentExportSourceRevision]);

  function fitCameraToObject(obj: THREE.Object3D) {
    const t = threeRef.current;
    if (!t) return;
    const box = new THREE.Box3().setFromObject(obj);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3()).length() || 50;
    t.controls.target.copy(center);
    const dir = new THREE.Vector3(1, 0.75, 1.15).normalize();
    t.camera.position.copy(center).add(dir.multiplyScalar(size * 1.5));
    t.camera.near = Math.max(size / 100, 0.1);
    t.camera.far = size * 20;
    t.camera.updateProjectionMatrix();
  }

  function installPreviewGroup(group: THREE.Group) {
    const t = threeRef.current;
    if (!t) return;
    if (t.current) {
      t.scene.remove(t.current);
      t.current.traverse(o => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        const mat = m.material as THREE.Material | THREE.Material[] | undefined;
        if (Array.isArray(mat)) mat.forEach(x => x.dispose());
        else mat?.dispose();
      });
      t.current = null;
    }
    t.scene.add(group);
    t.current = group;
    fitCameraToObject(group);
  }

  async function fetchPreviewBuffer(spec: SpecRecord, sourceRevision: string) {
    const key = `${sourceRevision}:${stableSpecJson(spec)}`;
    const cached = previewBufferCache.current.get(key);
    if (cached) return {
      buffer: cached.buffer,
      cacheStatus: 'CLIENT_HIT',
      representation: cached.representation ?? 'mesh_native',
      familyRevision: cached.familyRevision,
    };
    const response = await fetch('/api/cad/export', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ spec, format: 'stl', source_revision: sourceRevision }),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(cadErrorMessage(body?.detail, `preview export HTTP ${response.status}`));
    }
    const buffer = await response.arrayBuffer();
    const bytes = buffer.byteLength;
    // A small bounded browser cache complements the service's bounded mesh LRU.
    while (previewBufferCache.current.size > 0 &&
      (previewBufferCache.current.size >= 16 || previewBufferBytes.current + bytes > 64 * 1024 * 1024)) {
      const oldestKey = previewBufferCache.current.keys().next().value as string | undefined;
      if (!oldestKey) break;
      const oldest = previewBufferCache.current.get(oldestKey)!;
      previewBufferBytes.current -= oldest.bytes;
      previewBufferCache.current.delete(oldestKey);
    }
    if (bytes <= 64 * 1024 * 1024) {
      previewBufferCache.current.set(key, {
        buffer, bytes,
        representation: response.headers.get('X-SZM-Display-Representation')
          ?? response.headers.get('X-SZM-Geometry-Representation') ?? undefined,
        familyRevision: response.headers.get('X-SZM-Family-Revision') ?? undefined,
      });
      previewBufferBytes.current += bytes;
    }
    return {
      buffer,
      cacheStatus: response.headers.get('X-SZM-Mesh-Cache') ?? 'MISS',
      representation: response.headers.get('X-SZM-Display-Representation')
        ?? response.headers.get('X-SZM-Geometry-Representation') ?? 'mesh_native',
      familyRevision: response.headers.get('X-SZM-Family-Revision') ?? undefined,
    };
  }

  function loadMeshFromSTL(buffer: ArrayBuffer) {
    // STLLoader pattern reused from new ui GeometryWorkspace
    const geometry = new STLLoader().parse(buffer);
    geometry.computeVertexNormals();
    const mesh = new THREE.Mesh(
      geometry,
      new THREE.MeshStandardMaterial({ color: 0x9fb0c0, metalness: 0.75, roughness: 0.35 })
    );
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(geometry, 18),
      new THREE.LineBasicMaterial({ color: 0x00d4ff, transparent: true, opacity: 0.35 })
    );
    const group = new THREE.Group();
    group.add(mesh);
    group.add(edges);
    installPreviewGroup(group);
    const positions = geometry.getAttribute('position');
    return {
      vertices: positions?.count ?? 0,
      triangles: geometry.index ? geometry.index.count / 3 : (positions?.count ?? 0) / 3,
    };
  }

  async function loadAssemblyPreview(spec: SpecRecord, sourceRevision: string) {
    const occurrences = assemblyPreviewOccurrences(spec);
    if (!occurrences) return null;
    const groups = new Map<string, { spec: SpecRecord; occurrences: AssemblyPreviewOccurrence[] }>();
    for (const occurrence of occurrences) {
      const key = stableSpecJson(occurrence.spec);
      const group = groups.get(key) ?? { spec: occurrence.spec, occurrences: [] };
      group.occurrences.push(occurrence);
      groups.set(key, group);
    }
    const started = performance.now();
    const built = await Promise.all(Array.from(groups.values()).map(async group => {
      const result = await fetchPreviewBuffer(group.spec, sourceRevision);
      const geometry = new STLLoader().parse(result.buffer);
      geometry.computeVertexNormals();
      const instanced = new THREE.InstancedMesh(
        geometry,
        new THREE.MeshStandardMaterial({ color: 0x9fb0c0, metalness: 0.75, roughness: 0.35 }),
        group.occurrences.length,
      );
      group.occurrences.forEach((occurrence, index) => instanced.setMatrixAt(index, occurrence.matrix));
      instanced.instanceMatrix.needsUpdate = true;
      instanced.computeBoundingBox();
      instanced.computeBoundingSphere();
      const positions = geometry.getAttribute('position');
      return {
        instanced,
        vertices: positions?.count ?? 0,
        triangles: geometry.index ? geometry.index.count / 3 : (positions?.count ?? 0) / 3,
        cacheStatus: result.cacheStatus,
        representation: result.representation,
        familyRevision: result.familyRevision,
      };
    }));
    const group = new THREE.Group();
    for (const entry of built) group.add(entry.instanced);
    installPreviewGroup(group);
    const cacheStatuses = Array.from(new Set(built.map(entry => entry.cacheStatus)));
    const representations = Array.from(new Set(built.map(entry => entry.representation)));
    const familyRevisions = Array.from(new Set(
      built.map(entry => entry.familyRevision).filter((revision): revision is string => Boolean(revision)),
    ));
    return {
      vertices: built.reduce((sum, entry) => sum + entry.vertices, 0),
      triangles: built.reduce((sum, entry) => sum + entry.triangles, 0),
      sceneVertices: built.reduce((sum, entry) => sum + entry.vertices * entry.instanced.count, 0),
      sceneTriangles: built.reduce((sum, entry) => sum + entry.triangles * entry.instanced.count, 0),
      occurrenceCount: occurrences.length,
      occurrenceIds: occurrences.map(occurrence => occurrence.id),
      cacheStatus: cacheStatuses.join(','),
      representation: representations.length === 1 ? representations[0] : 'mixed',
      representations,
      familyRevision: familyRevisions.length === 1 ? familyRevisions[0] : undefined,
      familyRevisions,
      generationTimeMs: performance.now() - started,
    };
  }

  function renderObstacleMesh(buffer: ArrayBuffer) {
    const t = threeRef.current;
    if (!t) return;
    if (t.obstacle) {
      t.scene.remove(t.obstacle);
      t.obstacle.traverse(o => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        (m.material as THREE.Material | undefined)?.dispose();
      });
      t.obstacle = null;
    }
    const geometry = new STLLoader().parse(buffer);
    geometry.computeVertexNormals();
    const group = new THREE.Group();
    group.add(
      new THREE.Mesh(
        geometry,
        new THREE.MeshStandardMaterial({
          color: 0xff4d5e, metalness: 0.2, roughness: 0.5,
          transparent: true, opacity: 0.55, depthWrite: false,
        })
      )
    );
    t.scene.add(group);
    t.obstacle = group;
  }

  const build = async (
    specOverride?: Record<string, unknown>,
    documentRef?: { id: string; revision: number },
    densityOverride?: number,
    displayOverride?: ThreadDetailMode | null,
  ) => {
    setBusy(true);
    setErr(null);
    try {
      const authoredSpec = (specOverride ?? specFor()) as SpecRecord;
      const authoredMode = authoredThreadDisplay(authoredSpec);
      const mode = displayOverride !== undefined
        ? (displayOverride ?? authoredMode ?? 'helical')
        : (detailMode ?? authoredMode ?? 'helical');
      const derivedDisplay = displayOverride !== undefined
        ? displayOverride !== null
        : detailMode !== null;
      const spec = derivedDisplay
        ? withThreadDisplay(authoredSpec, mode) as SpecRecord
        : authoredSpec;
      const occurrences = assemblyPreviewOccurrences(spec);
      const density = densityOverride ?? getMaterialById(materialId)?.density_kg_m3;
      const post = (url: string, body: unknown) =>
        fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
      const meshDocument = derivedDisplay
        ? undefined
        : documentRef ?? (
          !specOverride && selectedDocumentId && loadedDocumentId === selectedDocumentId && loadedSpec
            ? { id: selectedDocumentId, revision: documentRevision }
            : undefined
        );
      // A derived or newly supplied spec is not the saved document revision.
      // Use the actual document identity only when that document source was selected.
      const sourceRevision = meshDocument
        ? `${meshDocument.id}@${meshDocument.revision}`
        : 'unsaved';
      const instancedAssembly = occurrences !== null;
      // Instanced assembly previews fetch one mesh per unique item below. A null
      // whole-assembly request avoids building the same 100 copies on the server.
      const stlRequest = instancedAssembly
        ? null
        : meshDocument
          ? fetch(`/api/cad/documents/${meshDocument.id}/mesh?expected_revision=${meshDocument.revision}`, { method: 'POST' })
          : post('/api/cad/export', {
            spec,
            format: 'stl',
            source_revision: sourceRevision,
          });
      // The report route reuses one local mesh per unique definition instead of
      // measuring every patterned occurrence through a whole-assembly mass call.
      // A saved, unmodified assembly keeps its document revision as the source.
      const documentAssemblySource = instancedAssembly && meshDocument && !derivedDisplay
        ? { document_id: meshDocument.id, expected_revision: meshDocument.revision }
        : null;
      const measurementStarted = performance.now();
      const measurementRequest = instancedAssembly
        ? post('/api/cad/assembly-report', {
          ...(documentAssemblySource ?? { spec }),
          density_kg_m3: density ?? null,
        })
        : meshDocument
          ? fetch(
              `/api/cad/documents/${meshDocument.id}/mass-properties?expected_revision=${meshDocument.revision}`,
              { method: 'POST' }
            )
          : post('/api/cad/mass-properties', { spec, density_kg_m3: density });
      const [mpRes, stlRes] = await Promise.all([measurementRequest, stlRequest]);
      if (!mpRes.ok || (stlRes !== null && !stlRes.ok)) {
        const failed = !mpRes.ok ? mpRes : stlRes!;
        const body = await failed.json().catch(() => null);
        const error = parseCadError(failed.status, body, `build HTTP ${failed.status}`);
        if (error.kind === 'revision_conflict') {
          // Another session moved the stored revision; stop pretending the open
          // document matches it and surface RELOAD/REAPPLY.
          setDocumentConflict(error);
          setLoadedDocumentId('');
        }
        // Keep the capability-qualified message for structured 501 details (#34).
        throw new Error(error.kind === 'revision_conflict'
          ? error.message
          : cadErrorMessage(body?.detail, error.message));
      }
      const rawPropsJson = (await mpRes.json()) as Record<string, any>;
      const measurementTimeMs = performance.now() - measurementStarted;
      const propsJson = (instancedAssembly ? {
        ...rawPropsJson,
        // Adapt the existing report shape to the current properties panel. The
        // report remains available as assembly_report for occurrence/BOM data.
        volume_mm3: rawPropsJson.total?.volume_mm3,
        mass_kg: rawPropsJson.total?.mass_kg ?? undefined,
        known_mass_kg: rawPropsJson.total?.known_mass_kg,
        mass_complete: rawPropsJson.total?.mass_complete,
        unknown_density_item_indices: rawPropsJson.total?.unknown_density_item_indices ?? [],
        center_of_mass_mm: rawPropsJson.system?.center_of_mass_mm,
        bounding_box_mm: {
          min: rawPropsJson.system?.bbox_min_mm,
          max: rawPropsJson.system?.bbox_max_mm,
          size: rawPropsJson.system?.bbox_size_mm ?? rawPropsJson.system?.bounds?.size_mm,
        },
        fea_mesh: { status: 'not_generated', valid_for_fea: false },
        assembly_report: rawPropsJson,
      } : rawPropsJson) as Record<string, any>;
      const measurement = (propsJson.measurement ?? propsJson) as Record<string, any>;
      let meshStats: Record<string, any> | null = null;
      if (occurrences !== null) {
        meshStats = await loadAssemblyPreview(spec, sourceRevision);
      } else {
        meshStats = loadMeshFromSTL(await stlRes!.arrayBuffer());
      }
      // Publish only after both measurement and replacement geometry succeed.
      setProps(measurement);
      if (meshDocument && !instancedAssembly) {
        setDocumentDerived(
          describeDerived({
            revision: meshDocument.revision,
            derived_mesh: {
              state: 'current', source_revision: meshDocument.revision,
              representation: mode, role: 'surface_rendering_only',
            },
            derived_results: propsJson.derived_results ?? { state: 'not_measured' },
          })
        );
      }
      setPreviewTelemetry({
        ...(meshStats ?? {}),
        display: derivedDisplay ? mode : (authoredMode ?? 'authored'),
        sourceRevision,
        measurementTimeMs,
        cacheStatus: meshStats?.cacheStatus ?? stlRes?.headers.get('X-SZM-Mesh-Cache') ?? 'unknown',
        representation: meshStats?.representation
          ?? stlRes?.headers.get('X-SZM-Display-Representation')
          ?? stlRes?.headers.get('X-SZM-Geometry-Representation') ?? 'mesh_native',
        familyRevision: meshStats?.familyRevision
          ?? stlRes?.headers.get('X-SZM-Family-Revision') ?? undefined,
      });
      const partRecord = measurement.part_record ?? propsJson.part_record;
      setThreadSelection(partRecord ? { record: partRecord, spec } : null);
      if (obstacle.showInPreview) void refreshObstacleMesh();
      return measurement;
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
      return null;
    } finally {
      setBusy(false);
    }
  };

  const changeDetailMode = async (mode: ThreadDetailMode) => {
    if (mode === detailMode || assemblyBusy) return;
    const previous = detailMode;
    const source = (loadedSpec ?? libSpec ?? specFor()) as SpecRecord;
    setDetailMode(mode);
    const result = await build(source, undefined, undefined, mode);
    if (!result) setDetailMode(previous);
  };

  const downloadStep = async () => {
    setErr(null);
    try {
      const sourceRevision = sourceRevisionForExport() ?? 'unsaved';
      const res = await fetch('/api/cad/export', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          // Exact-format capability is checked against the detailed thread, never
          // against a lightweight envelope that could make STEP appear available.
          spec: withThreadDisplay(specFor(), 'helical'),
          format: 'step',
          source_revision: sourceRevision,
        }),
      });
      if (!res.ok) {
        const j = await res.json().catch(() => null);
        throw new Error(cadErrorMessage(j?.detail, `STEP HTTP ${res.status}`));
      }
      saveBlob(await res.blob(), 'szm-part.step');
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const downloadFormat = async (format: string) => {
    setErr(null);
    try {
      const sourceRevision = sourceRevisionForExport() ?? 'unsaved';
      const res = await fetch('/api/cad/export', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          // A detailed export always uses the validated helical builder. The
          // viewport's simplified mode is not an export-format instruction.
          spec: withThreadDisplay(specFor(), 'helical'),
          format,
          source_revision: sourceRevision,
        }),
      });
      if (!res.ok) {
        const j = await res.json().catch(() => null);
        throw new Error(cadErrorMessage(j?.detail, `${format.toUpperCase()} HTTP ${res.status}`));
      }
      saveBlob(await res.blob(), `szm-part.${format}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  // ---- section slicing → canvas + beam properties + DXF --------------------
  const runSection = async () => {
    setToolErr(null);
    setBeamProps(null);
    try {
      const res = await fetch('/api/cad/section', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ spec: specFor(), plane: sectionPlane, offset: sectionOffset }),
      });
      const j = await res.json();
      if (!res.ok) throw new Error(j?.detail ? String(j.detail) : `section HTTP ${res.status}`);
      if (!j.rings?.length) {
        setSection(null);
        setToolErr(j.note || 'Plane does not intersect the solid');
        return;
      }
      const xs: number[] = j.rings.flatMap((r: { points: number[][] }) => r.points.map((p: number[]) => p[0]));
      const ys: number[] = j.rings.flatMap((r: { points: number[][] }) => r.points.map((p: number[]) => p[1]));
      setSection({
        rings: j.rings,
        area_mm2: j.area_mm2,
        note: j.note,
        bbox_mm: {
          min_x: Math.min(...xs), max_x: Math.max(...xs),
          min_y: Math.min(...ys), max_y: Math.max(...ys),
        },
      });
    } catch (e) {
      setToolErr(e instanceof Error ? e.message : String(e));
      setSection(null);
    }
  };

  const runBeamProps = async () => {
    if (!section?.rings?.length) {
      setToolErr('Slice the part first');
      return;
    }
    setToolErr(null);
    try {
      const res = await fetch('/api/mechanical/section-properties', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ rings: section.rings.map(r => r.points) }),
      });
      const j = await res.json();
      if (!res.ok) throw new Error(j?.detail ? String(j.detail) : `beam props HTTP ${res.status}`);
      setBeamProps(j);
    } catch (e) {
      setToolErr(e instanceof Error ? e.message : String(e));
      setBeamProps(null);
    }
  };

  const downloadSectionDxf = async () => {
    setToolErr(null);
    try {
      const res = await fetch('/api/cad/dxf/export', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ spec: specFor(), plane: sectionPlane, offset: sectionOffset }),
      });
      if (!res.ok) {
        const j = await res.json().catch(() => null);
        throw new Error(j?.detail ? String(j.detail) : `DXF HTTP ${res.status}`);
      }
      const blob = await res.blob();
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `${partName || 'szm-part'}-section.dxf`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      setToolErr(e instanceof Error ? e.message : String(e));
    }
  };

  const downloadDrawingDxf = async () => {
    setToolErr(null);
    try {
      const docRef =
        selectedDocumentId && loadedDocumentId === selectedDocumentId && loadedSpec
          ? { id: selectedDocumentId, revision: documentRevision }
          : undefined;
      // Saved documents carry their authored drawing metadata (part ID,
      // revision, tolerances); one-off sheets take it from the part name.
      const body: Record<string, unknown> = docRef
        ? { document_id: docRef.id, expected_revision: docRef.revision }
        : {
            spec: specFor(),
            drawing: {
              part_id: partName.trim() || 'szm-part',
              revision: 'A',
              units: 'mm',
              scale: 1,
            },
          };
      const res = await fetch('/api/cad/drawing/export', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(body),
      });
      const j = await res.json().catch(() => null);
      if (!res.ok) throw new Error(j?.detail ? String(j.detail) : `drawing HTTP ${res.status}`);
      if (Array.isArray(j.stale) && j.stale.length > 0) {
        setToolErr(
          `Stale dimension references: ${j.stale.join(', ')} — regenerated without re-pointing them (see STALE notes on the sheet)`
        );
      }
      const blob = new Blob([j.dxf as string], { type: 'application/dxf' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `${partName || 'szm-part'}-drawing.dxf`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      setToolErr(e instanceof Error ? e.message : String(e));
    }
  };

  const importDxf = async (file: File) => {
    setToolErr(null);
    try {
      const content = await file.text();
      const res = await fetch('/api/cad/dxf/import', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ content }),
      });
      const j = await res.json();
      if (!res.ok) throw new Error(j?.detail ? String(j.detail) : `DXF import HTTP ${res.status}`);
      setKind('sketch');
      setSketchPts((j.points as number[][]).map(p => `${p[0]},${p[1]}`).join('; '));
      setSketchHoles((j.holes as { center: number[]; radius: number }[])
        .map(h => `${h.center[0]},${h.center[1]},${h.radius}`).join('; '));
    } catch (e) {
      setToolErr(e instanceof Error ? e.message : String(e));
    }
  };

  const refreshObstacleMesh = async () => {
    try {
      const res = await fetch('/api/cad/export', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ spec: obstacleSpec(), format: 'stl' }),
      });
      if (!res.ok) return;
      renderObstacleMesh(await res.arrayBuffer());
    } catch {
      /* preview overlay is best-effort */
    }
  };

  const runClash = async () => {
    setToolErr(null);
    setClash(null);
    try {
      const res = await fetch('/api/cad/interference', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ a: specFor(), b: obstacleSpec(), search_length: 200 }),
      });
      const j = await res.json();
      if (!res.ok) throw new Error(j?.detail ? String(j.detail) : `clash HTTP ${res.status}`);
      setClash(j);
    } catch (e) {
      setToolErr(e instanceof Error ? e.message : String(e));
    }
  };

  // ---- DFM & CAM via ai_service (proxied through :8000) --------------------
  const postMfg = async (url: string, body: unknown) => {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body),
    });
    const j = await res.json().catch(() => null);
    if (!res.ok) throw new Error(j?.detail ? JSON.stringify(j.detail).slice(0, 200) : `HTTP ${res.status}`);
    return j;
  };

  const runDFM = async (p?: Record<string, any> | null) => {
    const useProps = p ?? props;
    if (!useProps) return;
    setDfmBusy(true);
    setMfgErr(null);
    try {
      const size: number[] = useProps.bounding_box_mm?.size ?? [10, 10, 10];
      // validator expects metres (thickness default 0.05 == 50 mm)
      const m = size.map(v => Math.max(v, 0.1) / 1000);
      setDfm(
        await postMfg('/api/manufacturability/validate', {
          component_name: partName || 'szm-part',
          parameters: { thickness: Math.min(m[0], m[1], m[2]), length: m[0], width: m[1], height: m[2] },
          process: 'CNC',
        })
      );
    } catch (e) {
      setMfgErr(e instanceof Error ? e.message : String(e));
    } finally {
      setDfmBusy(false);
    }
  };

  const runCAM = async (p?: Record<string, any> | null) => {
    const useProps = p ?? props;
    if (!useProps) return;
    setCamBusy(true);
    setMfgErr(null);
    try {
      const size: number[] = useProps.bounding_box_mm?.size ?? [60, 40, 12];
      // generator's _bounds_mm expects metres by default (scales x1000 -> mm)
      setCam(
        await postMfg('/api/manufacturability/cnc-toolpath', {
          component_name: partName || 'szm-part',
          bounds: { length: size[0] / 1000, width: size[1] / 1000, height: size[2] / 1000 },
          operation: 'pocket',
          tool_diameter_mm: 10,
          stepdown_mm: 2,
        })
      );
    } catch (e) {
      setMfgErr(e instanceof Error ? e.message : String(e));
    } finally {
      setCamBusy(false);
    }
  };

  const downloadGcode = () => {
    if (!cam?.gcode) return;
    const blob = new Blob([cam.gcode], { type: 'text/plain' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${partName || 'szm-part'}.nc`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  // ---- one-click pipeline: AI episode -> kernel build -> DFM -> G-code ------
  const runAIPipeline = async () => {
    setAiBusy(true);
    setAiErr(null);
    setMfgErr(null);
    try {
      const plan = await postMfg('/api/ai/solve-design-problem', {
        problem_description: aiProblem || 'Design a rectangular bracket plate for static load',
        objectives: ['design_validity'],
      });
      const r = plan?.result ?? plan;
      const reasoning = (r?.reasoning ?? {}) as Record<string, any>;
      const chosen = String(reasoning.chosen_design ?? '');
      const m = /Thickness:\s*([0-9.]+)\s*m/i.exec(chosen);
      const thicknessMm = m ? Math.max(Math.round(Number(m[1]) * 1000), 1) : null;
      setAiPlan({
        success: Boolean(r?.success),
        reward: Number(r?.reward ?? 0),
        chosen,
        justification: String(reasoning.justification ?? ''),
        confidence: Number(reasoning.confidence ?? 0),
        steps: Array.isArray(reasoning.reasoning_steps) ? reasoning.reasoning_steps.map(String) : [],
        thicknessMm,
        episodeId: String(r?.episode_id ?? ''),
      });
      if (thicknessMm) {
        // apply the AI hypothesis to the part spec and chain the pipeline
        setLoadedSpec(null);
        setKind('box');
        setDims(d => ({ ...d, height: thicknessMm }));
        const spec = {
          kind: 'box',
          length: dims.length,
          width: dims.width,
          height: thicknessMm,
        };
        const built = await build(spec);
        if (built) {
          await runDFM(built);
          await runCAM(built);
        }
      }
    } catch (e) {
      setAiErr(e instanceof Error ? e.message : String(e));
    } finally {
      setAiBusy(false);
    }
  };

  const activeExportCapabilities =
    exportCapabilities?.specKey === currentExportSpecKey &&
    exportCapabilities.sourceRevision === currentExportSourceRevision
      ? exportCapabilities.data
      : null;
  const exportFormatCapabilities = activeExportCapabilities?.exports ?? null;
  const stepCapability = exportFormatCapabilities?.step;

  const num = (k: string, text: string) => (
    <div>
      <div className={label}>{text}</div>
      <input type="number" className={field} value={dims[k]} onChange={setDim(k)} step="any" />
    </div>
  );

  return (
    <div className="flex h-full">
      {/* ---- left: spec builder ---- */}
      <div className="w-80 shrink-0 overflow-y-auto border-r border-white/10 bg-[#0d1219] p-3">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-[13px] font-semibold tracking-wide text-cyan-300">CAD WORKBENCH</h2>
          {kernel && (
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] ${kernel.kernel === 'opencascade' ? 'bg-emerald-900/70 text-emerald-200' : 'bg-amber-900/70 text-amber-200'}`}
              title={kernel.kernel === 'opencascade' ? 'Exact OpenCascade B-Rep path' : 'Mesh-only fallback; STEP and editable B-Rep operations are unavailable'}
            >
              {kernel.kernel === 'opencascade' ? 'OCCT B-Rep' : 'Mesh fallback only'}
            </span>
          )}
        </div>

        {kernel && kernel.kernel !== 'opencascade' && (
          <div className="mb-2 rounded border border-amber-500/30 bg-amber-950/30 p-2 text-[10px] leading-snug text-amber-200">
            Mesh-only mode is active. The preview and mesh measurements are not an editable B-Rep, STEP export is disabled, and no volumetric FEA mesh is available.
          </div>
        )}

        <div className="mb-2 grid grid-cols-3 gap-1">
          {KINDS.map(k => (
            <button
              key={k.id}
              onClick={() => { setLoadedSpec(null); setKind(k.id); }}
              className={`rounded px-1.5 py-1 text-[11px] ${
                kind === k.id ? 'bg-cyan-500/30 text-cyan-100' : 'bg-slate-800/70 text-slate-300 hover:bg-slate-700/70'
              }`}
            >
              {k.label}
            </button>
          ))}
        </div>

        <div className="mb-2 grid grid-cols-2 gap-2">
          {kind === 'library' && (
            <div className="col-span-2 space-y-2">
              {lib ? (
                <>
                  <div className="flex gap-1">
                    {Object.keys(lib.catalog).map(c => (
                      <button
                        key={c}
                        onClick={() => setLibCat(c)}
                        className={`flex-1 rounded px-1.5 py-1 text-[11px] capitalize ${
                          libCat === c ? 'bg-amber-500/30 text-amber-100' : 'bg-slate-800/70 text-slate-300 hover:bg-slate-700/70'
                        }`}
                      >
                        {c}
                      </button>
                    ))}
                  </div>
                  <select
                    className={field}
                    aria-label="Standard part"
                    value={libPart}
                    onChange={e => setLibPart(e.target.value)}
                  >
                    {libParts.map(p => (
                      <option key={p.part} value={p.part}>{p.label}</option>
                    ))}
                  </select>
                  {libCurrent && (
                    <div className="grid grid-cols-2 gap-2">
                      {libCurrent.params.map(pm => (
                        <div key={pm.key} className={pm.type === 'select' ? 'col-span-2' : ''}>
                          {pm.type === 'number' && (
                            <>
                              <label className={label}>{pm.label}{pm.unit ? ` (${pm.unit})` : ''}</label>
                              <input
                                type="number"
                                className={field}
                                aria-label={pm.label}
                                value={String(libParams[pm.key] ?? '')}
                                min={pm.min}
                                max={pm.max}
                                step={pm.step ?? 'any'}
                                onChange={e => setLibParams(prev => ({ ...prev, [pm.key]: parseFloat(e.target.value) || 0 }))}
                              />
                            </>
                          )}
                          {pm.type === 'select' && (
                            <>
                              <label className={label}>
                                {pm.label}
                                {libCurrent?.option_sets?.[pm.key]?.count ? (
                                  <span className="ml-1 normal-case text-slate-500">
                                    ({libCurrent.option_sets[pm.key].count} buildable)
                                  </span>
                                ) : null}
                              </label>
                              <select
                                className={field}
                                aria-label={pm.label}
                                value={String(libParams[pm.key] ?? '')}
                                onChange={e => setLibParams(prev => ({ ...prev, [pm.key]: e.target.value }))}
                              >
                                {libRows(pm).map(o => (
                                  <option key={o.value} value={o.value} disabled={!o.supported}>
                                    {o.label}{o.supported ? '' : ' — not buildable (choose another)'}
                                  </option>
                                ))}
                              </select>
                              {!libRows(pm).every(o => o.supported) && (
                                <div className="text-[10px] text-amber-300">
                                  current value is not offered by the builder
                                </div>
                              )}
                            </>
                          )}
                          {pm.type === 'bool' && (
                            <label className="flex items-center gap-2 text-[11px] text-slate-300">
                              <input
                                type="checkbox"
                                checked={Boolean(libParams[pm.key])}
                                onChange={e => setLibParams(prev => ({ ...prev, [pm.key]: e.target.checked }))}
                              />
                              {pm.label}
                            </label>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="flex gap-2">
                    <button
                      onClick={insertStandardPart}
                      disabled={assemblyBusy || Boolean(libBlocked)}
                      title={libBlocked ?? 'Build and insert the selected standard part'}
                      className="flex-1 rounded bg-amber-500/80 px-2 py-1.5 text-[12px] font-semibold text-slate-900 hover:bg-amber-400 disabled:opacity-40"
                    >
                      {libBusy ? '…' : 'Insert standard part'}
                    </button>
                  </div>
                  {libBlocked && libCurrent && (
                    <div className="rounded border border-amber-400/40 bg-amber-500/10 px-2 py-1 text-[10px] text-amber-200">
                      {libBlocked}
                      {libCurrent.params.some(pm => pm.type === 'select') && (
                        <button
                          className="ml-2 underline decoration-dotted"
                          onClick={() => setLibParams(defaultParamsFor(libCurrent))}
                        >
                          reset to buildable defaults
                        </button>
                      )}
                    </div>
                  )}
                  <button className="w-full rounded bg-cyan-700/40 p-2 text-xs text-cyan-100 disabled:opacity-50" disabled={assemblyBusy} onClick={() => void rebuildAssembly({
                    kind: 'assembly', items: [{ id: 'plate', label: 'Plate', spec: { kind: 'box', length: 120, width: 80, height: 6 } }],
                    mounting: { definition_id: 'mount', mode: 'linear', count: 2, pitch_mm: 40, radius_mm: 20, diameter_mm: 6, suppressed: [] },
                  }, true)}>Insert plate with linked bolts</button>
                  {mount && libSpec && (
                    <fieldset disabled={assemblyBusy} className="grid grid-cols-2 gap-2 text-xs">
                      <label>Mounting layout<select className={field} value={mount.mode}
                        onChange={e => {
                          const layout = e.target.value === 'polar'
                            ? { mode: 'polar', count: 4, x: 5, y: 4, radius_mm: 20 }
                            : { mode: 'linear', count: 2, x: -20, y: 0 };
                          void rebuildAssembly({ ...libSpec, mounting: { ...mount, ...layout,
                            suppressed: mount.suppressed.filter(i => i <= layout.count) } });
                        }}>
                        <option value="linear">Linear row</option>
                        <option value="polar">Bolt circle</option>
                      </select></label>
                      <label>Positions<select className={field} value={mount.count}
                        onChange={e => void rebuildAssembly({ ...libSpec, mounting: { ...mount, count: +e.target.value,
                          suppressed: mount.suppressed.filter(i => i <= +e.target.value) } })}>
                        {Array.from({ length: Math.max(mount.count, mount.mode === 'polar' ? 4 : 2) }, (_, i) =>
                          <option key={i} value={i + 1}>{i + 1}</option>)}
                      </select></label>
                      <label key={`${mountDimension}:${mount[mountDimension]}`}>
                        {mount.mode === 'polar' ? 'Circle radius' : 'Pitch'} (mm)
                        <input className={field} type="number" required step="any" min={14} max={mount.mode === 'polar' ? 29 : 70}
                          defaultValue={mount[mountDimension]} onBlur={e => {
                            if (!e.target.validity.valid) {
                              e.target.value = String(mount[mountDimension]);
                              setLibErr('Outside preset limits. Previous dimension retained.');
                            } else if (+e.target.value !== mount[mountDimension]) {
                              void rebuildAssembly({ ...libSpec, mounting: { ...mount, [mountDimension]: +e.target.value } });
                            }
                          }} />
                      </label>
                      <label>Bolt diameter<select className={field} value={mount.diameter_mm}
                        onChange={e => void rebuildAssembly({ ...libSpec, mounting: { ...mount, diameter_mm: +e.target.value } })}>
                        {[3,4,5,6,8,10,12].map(d => <option key={d} value={d}>M{d}</option>)}
                      </select></label>
                      {Array.from({ length: mount.count }, (_, i) => i + 1).map(index => (
                        <label className="block" key={index}>
                          <input type="checkbox" checked={mount.suppressed.includes(index)}
                            onChange={e => void rebuildAssembly({ ...libSpec, mounting: { ...mount, suppressed: e.target.checked
                              ? [...mount.suppressed, index] : mount.suppressed.filter(i => i !== index) } })} /> Suppress position {index}
                        </label>
                      ))}
                      {previousMount && <button className="col-span-2 rounded bg-slate-800 px-2 py-1" onClick={() => void rebuildAssembly(previousMount)}>Undo mounting edit</button>}
                    </fieldset>
                  )}
                  {libPresets && (
                    <div>
                      <div className={label}>Assembly presets</div>
                      <div className="flex flex-wrap gap-1">
                        {libPresets.map(p => (
                          <button
                            key={p.label}
                            title={p.note}
                            onClick={() => insertPreset(p)}
                            disabled={assemblyBusy}
                            className="rounded bg-slate-800/70 px-1.5 py-0.5 text-[10px] text-slate-300 hover:bg-slate-700/70 disabled:opacity-40"
                          >
                            {p.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                  <div className="text-[10px] text-slate-500">
                    {(libCurrent && lib.catalog[libCat] && libCurrent.part) ? (
                      <span>source: {(libCurrent.source || '—')}</span>
                    ) : null}
                  </div>
                  {libErr && (
                    <div className="flex items-start gap-2 rounded border border-rose-400/40 bg-rose-500/10 px-2 py-1 text-[10px] text-rose-300">
                      <span className="flex-1">{libErr}</span>
                      {libCurrent && (
                        <button
                          className="shrink-0 underline decoration-dotted"
                          onClick={() => { setLibErr(null); setLibParams(defaultParamsFor(libCurrent)); }}
                        >
                          reset parameters
                        </button>
                      )}
                    </div>
                  )}
                </>
              ) : (
                <div className="text-[11px] text-slate-500">
                  {libErr ?? 'loading standard-parts catalog…'}
                </div>
              )}
            </div>
          )}
          {kind !== 'library' && kind === 'box' && (<> {num('length', 'Length X')} {num('width', 'Width Y')} {num('height', 'Height Z')} </>)}
          {kind === 'cylinder' && (<> {num('radius', 'Radius')} {num('height', 'Height')} </>)}
          {kind === 'sphere' && num('radius', 'Radius')}
          {kind === 'tube' && (<> {num('outer_radius', 'Outer R')} {num('inner_radius', 'Inner R')} {num('height', 'Height')} </>)}
          {kind === 'boolean' && (<> {num('length', 'Box X')} {num('width', 'Box Y')} {num('height', 'Box Z')} {num('radius', 'Cyl R')} </>)}
          {kind === 'sketch' && num('height', 'Extrude height')}
          {kind === 'revolve' && (<> {num('sections', 'Revolve steps')} {num('angle', 'Sweep °')} </>)}
        </div>

        {kind === 'revolve' && (
          <div className="mb-2 space-y-2">
            <div>
              <div className={label}>Profile (r,z points — r≥0, first point on axis for solid)</div>
              <textarea className={`${field} h-16 font-mono`} value={revolveProfile} onChange={e => setRevolveProfile(e.target.value)} />
            </div>
            <div className="flex flex-wrap gap-1">
              {REVOLVE_PRESETS.map(p => (
                <button
                  key={p.label}
                  onClick={() => setRevolveProfile(p.profile)}
                  className="rounded bg-slate-800/70 px-1.5 py-0.5 text-[10px] text-slate-300 hover:bg-slate-700/70"
                >
                  {p.label}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              {[180, 270, 360].map(a => (
                <button
                  key={a}
                  onClick={() => setRevolveAngle(a)}
                  className={`flex-1 rounded px-1.5 py-1 text-[11px] ${
                    revolveAngle === a ? 'bg-cyan-500/30 text-cyan-100' : 'bg-slate-800/70 text-slate-300'
                  }`}
                >
                  {a}°
                </button>
              ))}
            </div>
          </div>
        )}

        {kind !== 'boolean' && (
          <div className="mb-2">
            <label className="flex items-center gap-2 text-[11px] text-slate-300">
              <input type="checkbox" checked={patternOn} onChange={e => setPatternOn(e.target.checked)} />
              Array-cut pattern (drill holes into this part)
            </label>
            {patternOn && (
              <div className="mt-1.5 space-y-1.5">
                <div className="flex gap-1">
                  {(['polar', 'linear'] as const).map(m => (
                    <button
                      key={m}
                      onClick={() => setPatternMode(m)}
                      className={`flex-1 rounded px-1.5 py-1 text-[11px] capitalize ${
                        patternMode === m ? 'bg-fuchsia-500/30 text-fuchsia-100' : 'bg-slate-800/70 text-slate-300'
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                  <input
                    type="number" value={patternCount} min={1} max={64} step={1}
                    onChange={e => setPatternCount(+e.target.value)}
                    className={`${field} w-14 !mt-0`} title="count"
                  />
                </div>
                {patternMode === 'polar' ? (
                  <div className="grid grid-cols-3 gap-1.5">
                    <input type="number" step="any" value={patternRadius} onChange={e => setPatternRadius(+e.target.value)} className={field} title="bolt circle R" />
                    <input type="number" step="any" value={patternPhase} onChange={e => setPatternPhase(+e.target.value)} className={field} title="phase °" />
                    <input type="number" step="any" value={cutterRadius} onChange={e => setCutterRadius(+e.target.value)} className={field} title="cutter R" />
                  </div>
                ) : (
                  <div className="grid grid-cols-3 gap-1.5">
                    <input type="number" step="any" value={patternDx} onChange={e => setPatternDx(+e.target.value)} className={field} title="pitch dx" />
                    <input type="number" step="any" value={patternDy} onChange={e => setPatternDy(+e.target.value)} className={field} title="pitch dy" />
                    <input type="number" step="any" value={cutterRadius} onChange={e => setCutterRadius(+e.target.value)} className={field} title="cutter R" />
                  </div>
                )}
                <div className="grid grid-cols-2 gap-1.5">
                  <input type="number" step="any" value={cutterHeight} onChange={e => setCutterHeight(+e.target.value)} className={field} title="cutter height" />
                </div>
                <div className="text-[10px] text-slate-500">
                  {patternMode === 'polar' ? 'R / phase° / cutter R' : 'pitch dx / dy / cutter R'} — cutter height {cutterHeight}
                </div>
              </div>
            )}
          </div>
        )}

        {kind === 'boolean' && (
          <div className="mb-2">
            <div className={label}>Operation (box − / + cylinder)</div>
            <div className="mt-1 grid grid-cols-3 gap-1">
              {(['cut', 'fuse', 'intersect'] as const).map(op => (
                <button
                  key={op}
                  onClick={() => { setLoadedSpec(null); setBoolOp(op); }}
                  className={`rounded px-1.5 py-1 text-[11px] capitalize ${
                    boolOp === op ? 'bg-amber-500/30 text-amber-100' : 'bg-slate-800/70 text-slate-300'
                  }`}
                >
                  {op}
                </button>
              ))}
            </div>
          </div>
        )}

        {kind === 'sketch' && (
          <div className="mb-2 space-y-2">
            <div>
              <div className={label}>Polygon points (x,y; x,y; …)</div>
              <textarea className={`${field} h-16 font-mono`} value={sketchPts} onChange={e => { setLoadedSpec(null); setSketchPts(e.target.value); }} />
            </div>
            <div>
              <div className={label}>Holes (cx,cy,r; …)</div>
              <textarea className={`${field} h-10 font-mono`} value={sketchHoles} onChange={e => { setLoadedSpec(null); setSketchHoles(e.target.value); }} />
            </div>
          </div>
        )}

        <div className="mb-3">
          <div className={label}>Material (density for mass)</div>
          <select className={field} value={materialId} onChange={e => setMaterialId(e.target.value)}>
            {catalog.map(m => (
              <option key={m.id} value={m.id}>{m.label}</option>
            ))}
          </select>
        </div>

        <div className="mb-2 rounded border border-white/10 bg-black/20 p-2">
          <div className={label}>Parametric document · schema v3 · revision-aware</div>
          <select
            className={`${field} mt-1`}
            aria-label="Saved CAD documents"
            disabled={assemblyBusy}
            value={selectedDocumentId}
            onChange={e => {
              const id = e.target.value;
              setDocumentConflict(null);
              if (!id) {
                setSelectedDocumentId('');
                setDocumentRevision(0);
                setLoadedDocumentId('');
                setDocumentDerived(null);
                return;
              }
              const doc = documents.find(item => item.id === id);
              setSelectedDocumentId(id);
              setDocumentRevision(doc?.revision ?? 0);
              void openDocument(id);
            }}
          >
            <option value="">New document</option>
            {documents.map(doc => <option key={doc.id} value={doc.id}>{doc.name} · r{doc.revision}</option>)}
          </select>
          <div className="mt-1 flex gap-1">
            <button
              onClick={saveDocument}
              disabled={assemblyBusy}
              className="flex-1 rounded bg-emerald-500/20 px-2 py-1 text-[10px] font-semibold text-emerald-100 disabled:opacity-40"
            >
              {documentBusy ? 'SAVING…' : selectedDocumentId ? `SAVE AS r${documentRevision + 1}` : 'SAVE NEW'}
            </button>
            <button
              onClick={() => void openDocument(selectedDocumentId)}
              disabled={!selectedDocumentId || assemblyBusy}
              className="flex-1 rounded bg-slate-800 px-2 py-1 text-[10px] text-slate-200 disabled:opacity-40"
            >
              REOPEN + RECOMPUTE
            </button>
          </div>
          {selectedDocumentId && (
            <div className="mt-1 text-[10px] text-slate-400">
              Editing revision <span className="font-mono text-slate-200">{documentRevision}</span>
              {documentDerived && (
                <>
                  {' · '}
                  <span className={documentDerived.stale ? 'text-amber-300' : 'text-emerald-300'}>
                    {documentDerived.label}
                  </span>
                </>
              )}
            </div>
          )}
          {documentConflict && (() => {
            const banner = conflictBanner(documentConflict, {
              documentName: partName,
              myRevision: documentRevision,
            });
            if (!banner) return null;
            return (
              <div className="mt-1 rounded border border-amber-400/50 bg-amber-950/40 p-2 text-[10px] text-amber-100">
                <div className="font-semibold">{banner.title}</div>
                <div className="mt-0.5">{banner.detail}</div>
                <div className="mt-1 flex flex-col gap-1">
                  {banner.actions.map(action => (
                    <button
                      key={action.id}
                      title={action.hint}
                      onClick={() => { void (action.id === 'reload' ? reloadDocument() : reapplyDocument()); }}
                      disabled={documentBusy}
                      className={
                        action.id === 'reapply'
                          ? 'rounded bg-amber-500/30 px-2 py-1 font-semibold text-amber-50 disabled:opacity-40'
                          : 'rounded bg-slate-800 px-2 py-1 text-slate-100 disabled:opacity-40'
                      }
                    >
                      {action.label}
                    </button>
                  ))}
                </div>
              </div>
            );
          })()}
          <fieldset
            data-testid="exact-extrusion-controls"
            disabled={!selectedDocumentId || loadedDocumentId !== selectedDocumentId
              || !loadedSpec || !['sketch', 'extrusion'].includes(String(loadedSpec.kind)) || documentBusy}
            className="mt-2 space-y-1 border-t border-white/10 pt-2"
          >
            <legend className="text-xs">Exact sketch extrusion · mm</legend>
            <label className="text-xs">Thickness (mm)
              <input aria-label="Extrusion thickness (mm)" type="number" min="0.001" step="1"
                className={field} value={extrusionThickness} onChange={e => setExtrusionThickness(Number(e.target.value))} />
            </label>
            <select aria-label="Extrusion direction" className={field} value={extrusionDirection}
              onChange={e => setExtrusionDirection(e.target.value as typeof extrusionDirection)}>
              <option value="positive">+Z</option><option value="negative">−Z</option><option value="symmetric">Symmetric about XY</option>
            </select>
            <button className="mr-2 text-xs text-cyan-200" onClick={() => void recomputeExtrusion()}>
              CREATE / EDIT + RECOMPUTE
            </button>
            <button className="text-xs text-amber-200" onClick={() => void recomputeExtrusion(!extrusionSuppressed)}>
              {extrusionSuppressed ? 'UNSUPPRESS' : 'SUPPRESS'}
            </button>
            {loadedSpec?.kind === 'extrusion' && (
              <button
                className="mt-1 w-full rounded border border-cyan-400/40 bg-cyan-950/40 px-2 py-1 text-[11px] text-cyan-100 hover:bg-cyan-900/50 disabled:opacity-40"
                onClick={() => void drillPlateFeatures()}
              >
                DRILL PLATE + CENTER 9 MM HOLE
              </button>
            )}
            <p className="text-[10px] text-slate-400">
              Save a sketch first. Errors preserve saved inputs and the last valid solid. Reopen after a revision conflict.
            </p>
          </fieldset>
          {loadedSpec?.kind === 'plate' && (
            <PlateFeatures
              plate={loadedSpec as unknown as Plate}
              selected={selectedPlateFeature}
              onSelect={setSelectedPlateFeature}
              onEdit={(next) => { setLoadedSpec(next as unknown as Record<string, unknown>); setLoadedDocumentId(''); }}
              disabled={documentBusy}
            />
          )}
          {documentMessage && <div className="mt-1 text-[10px] text-cyan-200">{documentMessage}</div>}
        </div>

        <div className="mb-2 flex gap-2">
          <button
            onClick={() => void build()}
            disabled={busy}
            className="flex-1 rounded bg-cyan-500/25 px-3 py-1.5 text-[12px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40"
          >
            {busy ? 'BUILDING…' : loadedSpec?.kind === 'plate' ? 'RECOMPUTE PLATE' : '⬢ BUILD PART'}
          </button>
          <button
            onClick={downloadStep}
            disabled={!stepCapability?.supported}
            title={stepCapability?.supported
              ? stepCapability.message ?? 'Download exact STEP from the B-Rep'
              : stepCapability?.message ?? 'Checking exact STEP capability for this spec…'}
            aria-label="Export exact STEP"
            className="rounded bg-slate-800/70 px-3 py-1.5 text-[12px] text-slate-200 hover:bg-slate-700/70 disabled:opacity-40"
          >
            STEP
          </button>
        </div>
        <div className="mb-1 text-[10px] text-slate-500" role="status">
          {activeExportCapabilities ? (
            <>
              <div>Representation: {activeExportCapabilities.geometry_representation} · {stepCapability?.supported ? 'exact STEP available' : stepCapability?.reason_code ?? 'STEP unsupported for this spec'}</div>
              {!stepCapability?.supported && stepCapability?.message && (
                <div className="mt-0.5 text-amber-300/80">{stepCapability.message}</div>
              )}
            </>
          ) : 'Checking per-spec export capabilities…'}
        </div>
        <div className="mb-2 flex flex-wrap gap-1">
          {(['stl', 'obj', '3mf', 'ply', 'glb', 'dae', 'off'] as const).map(f => {
            const capability = exportFormatCapabilities?.[f];
            return (
              <button
                key={f}
                onClick={() => downloadFormat(f)}
                disabled={busy || !capability?.supported}
                title={capability?.supported
                  ? `${f.toUpperCase()} via ${capability.representation ?? 'native mesh'}`
                  : capability?.message ?? 'Checking export capability…'}
                className="rounded bg-slate-800/50 px-2 py-1 text-[10px] uppercase text-slate-300 hover:bg-slate-700/70 disabled:opacity-40"
              >
                ⬇ {f}
              </button>
            );
          })}
        </div>

        {err && <div className="mb-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{err}</div>}

        {props && (
          <div className={`${chip} space-y-1 !bg-black/40`}>
            <div className="font-semibold text-cyan-300">Mass properties</div>
            <div>Volume: <span className="font-mono text-amber-200">{props.volume_mm3?.toLocaleString()} mm³</span></div>
            {props.surface_area_mm2 != null && (
              <div>Surface: <span className="font-mono">{props.surface_area_mm2.toLocaleString()} mm²</span></div>
            )}
            {props.mass_kg != null && (
              <div>Mass @ {(getMaterialById(materialId)?.name ?? materialId)}: <span className="font-mono text-emerald-300">{props.mass_kg} kg</span></div>
            )}
            {props.mass_complete === false && (
              <div className="text-amber-300">Mass unavailable: item densities are unknown.</div>
            )}
            <div>COM: <span className="font-mono">[{(props.center_of_mass_mm || []).map((v: number) => v.toFixed(1)).join(', ')}]</span> mm</div>
            <div>BBox: <span className="font-mono">[{(props.bounding_box_mm?.size || []).map((v: number) => v.toFixed(0)).join(' × ')}]</span></div>
            {(props.watertight != null || props.triangles != null) && (
              <div className="text-slate-400">
                {props.watertight ? 'watertight ✓' : 'not watertight'} · {props.triangles} triangles
              </div>
            )}
            <div className="text-amber-300">
              {props.geometry_representation === 'exact_brep' ? 'B-Rep measurements' : 'Mesh-derived measurement'} · FEA volume mesh: {props.fea_mesh?.valid_for_fea ? 'available' : 'not generated'}
            </div>
            {props.bore && (
              <div className="text-emerald-300">
                Selected bore · Ø{props.bore.diameter_mm?.toFixed?.(3) ?? props.bore.diameter_mm} mm · center ({(props.bore.center_mm || []).map((v: number) => v.toFixed(1)).join(', ')}) mm · <span className="font-mono">{props.bore.face_ref}</span>
              </div>
            )}
            {props.feature_report?.needs_repair && (
              <div className="text-amber-300">
                Feature needs repair — the bore references a deleted datum. Products refuse to build until it is restored.
              </div>
            )}
            {props.principal_inertia_kg_mm2 && (
              <div className="text-slate-400">
                I<sub>1..3</sub>: <span className="font-mono">{(props.principal_inertia_kg_mm2 as number[]).map(v => v.toExponential(2)).join(' / ')}</span>
              </div>
            )}
          </div>
        )}

        {/* ---- AI design pipeline ---- */}
        <div className="mt-3 border-t border-white/10 pt-3">
          <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-violet-300">
            ⚡ AI Design Pipeline
          </div>
          <textarea
            value={aiProblem}
            onChange={e => setAiProblem(e.target.value)}
            className={`${field} mb-1.5 h-12`}
            placeholder="Describe the design problem…"
          />
          <button
            onClick={runAIPipeline}
            disabled={aiBusy || busy}
            className="mb-2 w-full rounded bg-violet-500/25 px-3 py-1.5 text-[11px] font-semibold text-violet-100 hover:bg-violet-500/40 disabled:opacity-40"
          >
            {aiBusy ? 'RUNNING EPISODE…' : '⚡ AI DESIGN → BUILD → DFM → G-CODE'}
          </button>
          {aiErr && (
            <div className="mb-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{aiErr}</div>
          )}
          {aiPlan && (
            <div className={`${chip} mb-1 !bg-black/40`}>
              <div className="mb-1 flex items-center justify-between gap-1">
                <span className="font-semibold text-slate-200">Episode {aiPlan.episodeId}</span>
                <span className="flex gap-1">
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] ${
                      aiPlan.success ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/20 text-red-300'
                    }`}
                  >
                    {aiPlan.success ? 'SUCCESS' : 'FAILED'}
                  </span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                    reward {aiPlan.reward.toFixed(2)}
                  </span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                    conf {(aiPlan.confidence * 100).toFixed(0)}%
                  </span>
                </span>
              </div>
              <div className="text-[11px] text-slate-300">{aiPlan.chosen || '—'}</div>
              {aiPlan.justification && (
                <div className="text-[10px] italic text-slate-500">{aiPlan.justification}</div>
              )}
              {aiPlan.thicknessMm && (
                <div className="mt-1 text-[10px] text-violet-300">
                  Applied to spec: box height = {aiPlan.thicknessMm} mm → part rebuilt, DFM checked, toolpath generated
                </div>
              )}
              {aiPlan.steps.length > 0 && (
                <details className="mt-1">
                  <summary className="cursor-pointer text-[10px] text-slate-400">
                    reasoning trace ({aiPlan.steps.length})
                  </summary>
                  <ol className="mt-1 list-decimal space-y-0.5 pl-4 text-[10px] text-slate-400">
                    {aiPlan.steps.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ol>
                </details>
              )}
            </div>
          )}
        </div>

        {kind === 'library' && hasThreadDefinition(libSpec ?? specFor()) && (
          <div className="mt-3 space-y-1 border-t border-white/10 pt-3" data-testid="thread-detail-control">
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="text-slate-400">Preview representation</span>
              <button
                type="button"
                aria-pressed={(detailMode ?? authoredThreadDisplay(specFor())) === 'simplified'}
                disabled={assemblyBusy}
                onClick={() => void changeDetailMode('simplified')}
                className={`rounded border px-2 py-1 ${(detailMode ?? authoredThreadDisplay(specFor())) === 'simplified' ? 'border-amber-400 bg-amber-400/20 text-amber-200' : 'border-white/10 bg-white/5 text-slate-300'}`}
              >
                Lightweight envelope
              </button>
              <button
                type="button"
                aria-pressed={(detailMode ?? authoredThreadDisplay(specFor())) === 'helical'}
                disabled={assemblyBusy}
                onClick={() => void changeDetailMode('helical')}
                className={`rounded border px-2 py-1 ${(detailMode ?? authoredThreadDisplay(specFor())) === 'helical' ? 'border-amber-400 bg-amber-400/20 text-amber-200' : 'border-white/10 bg-white/5 text-slate-300'}`}
              >
                Detailed helical
              </button>
            </div>
            <div className="text-[10px] text-slate-500">
              Display only; authored occurrences and BOM are unchanged. Mesh/STEP downloads explicitly use detailed helical geometry.
            </div>
          </div>
        )}

        {previewTelemetry && (
          <div className="mt-1 text-[10px] text-slate-400" data-testid="preview-telemetry">
            {String(previewTelemetry.display)} · {String(previewTelemetry.representation ?? 'unknown representation')} · cache {String(previewTelemetry.cacheStatus)} ·{' '}
            {previewTelemetry.occurrenceCount ?? 1} occurrence(s) ·{' '}
            {previewTelemetry.triangles ?? '—'} unique triangles · {previewTelemetry.vertices ?? '—'} render vertices
            {previewTelemetry.generationTimeMs != null ? ` · preview ${Number(previewTelemetry.generationTimeMs).toFixed(1)} ms` : ''}
            {previewTelemetry.measurementTimeMs != null ? ` · measure ${Number(previewTelemetry.measurementTimeMs).toFixed(1)} ms` : ''}
            {previewTelemetry.sceneTriangles != null ? ` · ${previewTelemetry.sceneTriangles} scene triangles` : ''}
            {previewTelemetry.familyRevision ? ` · family ${String(previewTelemetry.familyRevision).slice(0, 12)}` : ''}
          </div>
        )}

        {kind === 'library' && threadSelection && (
          <ThreadInspector
            key={`${threadSelection.record.revision}:${threadReference?.record.revision ?? ''}`}
            current={threadSelection}
            reference={threadReference}
            setReference={setThreadReference}
            meshSize={props?.bounding_box_mm?.size}
          />
        )}

        {/* ---- Standard part · computed engineering data ---- */}
        {kind === 'library' && libComputed && (
          <div className="mt-3 border-t border-white/10 pt-3">
            <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-amber-300">
              ⚙ computed properties
            </div>
            <div className="grid grid-cols-2 gap-1">
              {Object.entries(libComputed).map(([k, v]) => (
                <div key={k} className="flex items-baseline justify-between gap-2 rounded bg-black/30 px-1.5 py-1">
                  <span className="text-[10px] text-slate-400">{k.replace(/_/g, ' ')}</span>
                  <span className="truncate font-mono text-[10px] text-slate-200" title={String(v)}>{fmtVal(v)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ---- Section · Assembly tools ---- */}
        {isAssembly && (
          <div className="mt-3 border-t border-white/10 pt-3">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-amber-300">
                🧩 Assembly tools
              </span>
              <span className="text-[9px] text-slate-500">
                {mount ? `${mount.count - mount.suppressed.length} active positions` : `${asmItems.length} items`}
              </span>
            </div>

            <label className="mb-2 block">
              <div className="mb-0.5 flex items-center justify-between text-[10px] text-slate-400">
                <span>Exploded view</span>
                <span className="font-mono text-slate-300">{explodeK.toFixed(2)}×</span>
              </div>
              <input
                type="range"
                min={0}
                max={1.5}
                step={0.05}
                value={explodeK}
                disabled={!!mount || assemblyBusy}
                onChange={e => onExplodeChange(parseFloat(e.target.value))}
                className="w-full accent-amber-400"
              />
            </label>

            <div className="mb-1.5 grid grid-cols-2 gap-1.5">
              <button
                onClick={() => void runAsmClash()}
                disabled={assemblyBusy}
                className="rounded border border-white/10 bg-white/5 px-2 py-1.5 text-[11px] text-slate-200 transition hover:bg-white/10 disabled:opacity-50"
              >
                {asmBusy === 'clash' ? '⏳ checking…' : '⚠ Clash check'}
              </button>
              <button
                onClick={() => void runAsmBom()}
                disabled={assemblyBusy}
                className="rounded border border-white/10 bg-white/5 px-2 py-1.5 text-[11px] text-slate-200 transition hover:bg-white/10 disabled:opacity-50"
              >
                {asmBusy === 'bom' ? '⏳ weighing…' : '📋 BOM & mass'}
              </button>
            </div>
            <div className="mb-2 flex items-center gap-1.5">
              <span className="text-[10px] text-slate-400">Assumed density kg/m³ (blank = unknown)</span>
              <input
                type="number"
                value={bomDensity}
                step={10}
                disabled={assemblyBusy}
                onChange={e => { setBomDensity(e.target.value); setAsmBom(null); }}
                className="w-24 rounded border border-white/10 bg-black/40 px-1.5 py-0.5 font-mono text-[10px] text-slate-200"
              />
            </div>
            <div className="mb-2 space-y-1 rounded border border-white/5 bg-black/20 p-1.5">
              <div className="text-[10px] text-slate-400">Per-item BOM material (saved with the assembly)</div>
              {(((libSpec?.items as Record<string, unknown>[]) ?? [])).map((item, index) => (
                <label key={`${index}-${String(item.label ?? '')}`} className="flex items-center gap-2 text-[10px]">
                  <span className="min-w-0 flex-1 truncate text-slate-300">
                    {String(item.label || `Item ${index + 1}`)}
                  </span>
                  <select
                    aria-label={`Material for ${String(item.label || `item ${index + 1}`)}`}
                    value={String(item.material_id ?? '')}
                    disabled={assemblyBusy}
                    onChange={e => setAssemblyItemMaterial(index, e.target.value)}
                    className="max-w-40 rounded border border-white/10 bg-slate-900 px-1.5 py-1 text-[10px] text-slate-200"
                  >
                    <option value="">Use assembly default</option>
                    <option value="unknown">Unknown density</option>
                    {getAllMaterials().map(material => (
                      <option key={material.id} value={material.id}>{material.name}</option>
                    ))}
                  </select>
                </label>
              ))}
            </div>

            {!mount && libSpec && (
              <fieldset disabled={assemblyBusy} className="mb-2 space-y-1 text-[10px] text-slate-300">
                <legend>World placement · X (mm)</legend>
                {asmItems.map((row, index) => {
                  const id = String(row.id ?? row.label ?? index);
                  const x = Number(row.x ?? 0);
                  return (
                    <label key={`${index}:${id}:${x}`} className="flex items-center justify-between gap-2">
                      <span className="truncate">{String(row.label ?? id)}</span>
                      <input aria-label={`X (mm) for ${id}`} type="number" step="any"
                        className="w-24 rounded border border-white/10 bg-black/40 px-1 py-0.5 font-mono"
                        defaultValue={x} required onBlur={e => {
                          const value = e.target.valueAsNumber;
                          if (!Number.isFinite(value)) {
                            e.target.value = String(x);
                            setLibErr('Enter a finite placement. Previous value retained.');
                          } else if (value !== x) {
                            const items = asmItems.map((other, i) => i === index ? { ...other, x: value } : other);
                            void rebuildAssembly({ ...libSpec, items });
                          }
                        }}/>
                    </label>
                  );
                })}
              </fieldset>
            )}

            {asmErr && <div className="mb-1.5 text-[10px] text-rose-400">{asmErr}</div>}

            {asmClash && (
              <div className="mb-2 rounded border border-white/10 bg-black/30 p-2 text-[10px]">
                {asmClash.errors?.length > 0 ? (
                  <div className="text-amber-300">Incomplete check · {asmClash.errors.length} pair errors</div>
                ) : asmClash.clash_count > 0 ? (
                  <div className="mb-1 font-semibold text-rose-300">
                    ✖ {asmClash.clash_count} interference{asmClash.clash_count > 1 ? 's' : ''} detected
                  </div>
                ) : (
                  <div className="mb-1 font-semibold text-emerald-300">✓ no interference — {asmClash.pairs_tested} pair(s) checked</div>
                )}
                {asmClash.clashes.map((c, ix) => (
                  <div key={`c${ix}`} className="flex items-baseline justify-between gap-2 text-rose-200/90">
                    <span className="truncate" title={`${c.label_i} ↔ ${c.label_j}`}>{c.label_i} ↔ {c.label_j}</span>
                    <span className="shrink-0 font-mono">{c.overlap_volume_mm3 != null ? c.overlap_volume_mm3.toFixed(1) + ' mm³' : ''}</span>
                  </div>
                ))}
                {asmClash.contacts?.length > 0 && (
                  <details className="mt-1">
                    <summary className="cursor-pointer text-amber-300">touching ({asmClash.contacts.length})</summary>
                    {asmClash.contacts.map((c, ix) => (
                      <div key={`t${ix}`} className="flex items-baseline justify-between gap-2 text-amber-200">
                        <span className="truncate" title={`${c.occurrence_id_i ?? c.label_i} ↔ ${c.occurrence_id_j ?? c.label_j}`}>{c.label_i} ↔ {c.label_j}</span>
                        <span className="shrink-0 font-mono">{c.distance_mm?.toFixed(4)} mm</span>
                      </div>
                    ))}
                  </details>
                )}
                {(asmClash.mate_exclusions?.length ?? 0) > 0 && (
                  <details className="mt-1">
                    <summary className="cursor-pointer text-emerald-300">intentional mate contacts ({asmClash.mate_exclusions!.length})</summary>
                    {asmClash.mate_exclusions!.map((c, ix) => (
                      <div key={`m${ix}`} className="text-emerald-200/80">
                        {c.label_i} ↔ {c.label_j} · excluded by explicit mate rule
                      </div>
                    ))}
                  </details>
                )}
                {asmClash.near_contacts.length > 0 && (
                  <details className="mt-1">
                    <summary className="cursor-pointer text-slate-400">
                      near contacts ({asmClash.near_contacts.length})
                    </summary>
                    {asmClash.near_contacts.map((c, ix) => (
                      <div key={`n${ix}`} className="flex items-baseline justify-between gap-2 text-slate-300">
                        <span className="truncate" title={`${c.label_i} ↔ ${c.label_j}`}>{c.label_i} ↔ {c.label_j}</span>
                        <span className="shrink-0 font-mono">{(c.clearance_mm ?? c.min_gap_mm) != null ? (c.clearance_mm ?? c.min_gap_mm)!.toFixed(2) + ' mm' : ''}</span>
                      </div>
                    ))}
                  </details>
                )}
                <div className="mt-1 text-slate-500">
                  {asmClash.geometry_representation ?? 'unknown representation'}
                  {asmClash.tolerance_mm != null ? ` · tolerance ${asmClash.tolerance_mm} mm` : ''}
                  {asmClash.revision != null ? ` · revision ${asmClash.revision}` : ''}
                </div>
                {asmClash.note && <div className="mt-1 text-slate-500">{asmClash.note}</div>}
              </div>
            )}

            {asmBom && (
              <div className="rounded border border-white/10 bg-black/30 p-2 text-[10px]">
                <div className="mb-1 font-semibold text-slate-200">
                  Bill of materials · {asmBom.total.count} items ·{' '}
                  {asmBom.total.mass_kg != null ? `${asmBom.total.mass_kg.toFixed(6)} kg` : 'mass unavailable (unknown density)'}
                </div>
                {!asmBom.total.mass_complete && <div className="text-amber-300">Unknown density: item indices {asmBom.total.unknown_density_item_indices.join(', ')}</div>}
                <div className="grid grid-cols-[1fr_auto_auto_auto] gap-x-2 gap-y-0.5">
                  <span className="text-slate-500">item</span>
                  <span className="text-right text-slate-500">qty</span>
                  <span className="text-right text-slate-500">unit kg</span>
                  <span className="text-right text-slate-500">total kg</span>
                  {asmBom.bom.map((r, ix) => (
                    <div key={`b${ix}`} className="contents">
                      <span className="truncate text-slate-300" title={`${r.label} (${r.spec_kind})`}>{r.label} · {r.material_id ?? `${r.density_kg_m3 ?? 'unknown'} kg/m³`}</span>
                      <span className="text-right font-mono text-slate-300">{r.quantity}</span>
                      <span className="text-right font-mono text-slate-300">{r.unit_mass_kg != null ? r.unit_mass_kg.toFixed(4) : '—'}</span>
                      <span className="text-right font-mono text-slate-300">{r.total_mass_kg != null ? r.total_mass_kg.toFixed(4) : '—'}</span>
                    </div>
                  ))}
                </div>
                {asmBom.system.center_of_mass_mm && (
                  <div className="mt-1 font-mono text-slate-400">
                    COM [{asmBom.system.center_of_mass_mm.map(v => v.toFixed(1)).join(', ')}] mm
                  </div>
                )}
                {asmBom.system.bounds && (
                  <div className="mt-1.5 border-t border-white/10 pt-1 font-mono text-[10px] text-emerald-200/90">
                    <div data-testid="assembly-world-bounds">
                      world bounds {(asmBom.frame?.name ?? 'assembly_world')} mm ·{' '}
                      {fmtMm(asmBom.system.bounds.size_mm)}
                    </div>
                    <div className="text-slate-400">
                      min [{asmBom.system.bounds.min_mm.map(v => v.toFixed(1)).join(', ')}] · max [
                      {asmBom.system.bounds.max_mm.map(v => v.toFixed(1)).join(', ')}]
                    </div>
                  </div>
                )}
                {mount && asmBom.items?.map(item => (
                  <div key={item.index} data-testid="mount-position" className="font-mono text-slate-300">
                    {item.occurrence_id ?? item.label} · {item.world_matrix
                      ? item.world_matrix.slice(0, 3).map(row => row[3].toFixed(2)).join(', ') + ' mm'
                      : 'position unavailable'}
                  </div>
                ))}
                {asmBom.items && asmBom.items.length > 0 && (
                  <details className="mt-1">
                    <summary className="cursor-pointer text-slate-400">
                      placed occurrences ({asmBom.items.length}) · world extents
                    </summary>
                    <div className="mt-0.5 grid grid-cols-[1fr_auto_auto] gap-x-2 gap-y-0.5 font-mono">
                      <span className="text-slate-500">item</span>
                      <span className="text-right text-slate-500">world mm</span>
                      <span className="text-right text-slate-500">local mm</span>
                      {asmBom.items.map(it => (
                        <div key={`o${it.index}`} className="contents">
                          <span className="truncate text-slate-300" title={it.label}>{it.label}</span>
                          <span className="text-right text-slate-300">
                            {fmtMm(it.world_bounds?.size_mm)}
                          </span>
                          <span data-testid="assembly-local-size" className="text-right text-slate-500">{fmtMm(it.local_size_mm)}</span>
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            )}

            {/* CAD service availability (acceptance #2): the optional kernel may be
                stopped. We keep navigation + local authoring and mark the report stale. */}
            {!cadServiceUp && (
              <div role="alert" className="mb-2 rounded border border-amber-500/40 bg-amber-500/10 px-2 py-1.5 text-[10px] text-amber-300">
                ⚠ CAD service unavailable — interference & BOM report is stale. Local part authoring and
                placement are preserved.
              </div>
            )}

            {/* Occurrence inspector — authored (local) vs world placement, BOM link.
                Reuses the same request/response semantics as the desktop 6.002 inspector. */}
            <div className="mt-3 border-t border-white/10 pt-2">
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-amber-300">
                🔍 Occurrence inspector
              </div>
              {inspectedItems.length === 0 ? (
                <div className="text-[10px] text-slate-500">No items to inspect.</div>
              ) : (
                <>
                  <div className="mb-2 flex flex-wrap gap-1">
                    {inspectedItems.map((it, ix) => (
                      <button
                        key={ix}
                        onClick={() => setSelectedAsmItem(ix)}
                        className={`rounded border px-1.5 py-0.5 text-[10px] font-mono ${
                          selectedAsmItem === ix
                            ? 'border-amber-400 bg-amber-400/20 text-amber-200'
                            : 'border-white/10 bg-white/5 text-slate-300'
                        }`}
                      >
                        {String((it as Record<string, unknown>).label ?? (it as Record<string, unknown>).part ?? `#${ix + 1}`)}
                      </button>
                    ))}
                  </div>
                  {selectedAsmItem !== null && inspectedItems[selectedAsmItem] && (() => {
                    const it = inspectedItems[selectedAsmItem] as Record<string, unknown>;
                    const report = asmBom?.items?.[selectedAsmItem];
                    const wx = Number(report?.placement?.x ?? it.x ?? 0);
                    const wy = Number(report?.placement?.y ?? it.y ?? 0);
                    const wz = Number(report?.placement?.z ?? it.z ?? 0);
                    const mat = String(it.material ?? it.material_id ?? '—');
                    const label = String(it.label ?? it.part ?? report?.occurrence_id ?? '—');
                    const bomRow = asmBom?.bom.find(b => b.row_id === report?.bom_row_id);
                    return (
                      <div className="rounded border border-white/10 bg-black/30 p-2 text-[10px]">
                        <div className="mb-1 flex items-baseline justify-between">
                          <span className="font-semibold text-slate-200">{label}</span>
                          <span className="font-mono text-slate-500">item {selectedAsmItem + 1}/{inspectedItems.length}</span>
                        </div>
                        <div className="flex items-baseline justify-between">
                          <span className="text-slate-400">World position</span>
                          <span className="font-mono text-slate-200">({wx.toFixed(1)}, {wy.toFixed(1)}, {wz.toFixed(1)}) mm</span>
                        </div>
                        <div className="flex items-baseline justify-between">
                          <span className="text-slate-400">Local dims</span>
                          <span className="font-mono text-slate-200">{fmtMm(report?.local_size_mm)} mm</span>
                        </div>
                        <div className="flex items-baseline justify-between">
                          <span className="text-slate-400">World extents</span>
                          <span className="font-mono text-slate-200">{fmtMm(report?.world_bounds?.size_mm)} mm</span>
                        </div>
                        <div className="flex items-baseline justify-between">
                          <span className="text-slate-400">Occurrence ID</span>
                          <span className="font-mono text-slate-200">{report?.occurrence_id ?? String(it.id ?? '—')}</span>
                        </div>
                        <div className="flex items-baseline justify-between">
                          <span className="text-slate-400">Occurrence mass</span>
                          <span className="font-mono text-slate-200">{report?.mass_kg == null ? '—' : report.mass_kg.toFixed(6) + ' kg'}</span>
                        </div>
                        <div className="flex items-baseline justify-between">
                          <span className="text-slate-400">Material</span>
                          <span className="font-mono text-slate-200">{mat}</span>
                        </div>
                        <div className="flex items-baseline justify-between">
                          <span className="text-slate-400">BOM row</span>
                          <span className="font-mono text-slate-200">
                            {bomRow
                              ? `${bomRow.quantity}× · ${bomRow.total_mass_kg != null ? bomRow.total_mass_kg.toFixed(4) + ' kg' : '—'}`
                              : 'run BOM & mass'}
                          </span>
                        </div>
                      </div>
                    );
                  })()}
                </>
              )}
            </div>
          </div>
        )}

        {/* ---- Section · Clash · DXF ---- */}
        <div className="mt-3 border-t border-white/10 pt-3">
          <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-fuchsia-300">
            ✂ Section · Clash · DXF
          </div>
          <div className="mb-1.5 grid grid-cols-3 gap-1.5">
            <select
              className={field}
              value={sectionPlane}
              onChange={e => setSectionPlane(e.target.value as 'xy' | 'xz' | 'yz')}
            >
              <option value="xy">XY (top view)</option>
              <option value="xz">XZ (front view)</option>
              <option value="yz">YZ (side view)</option>
            </select>
            <input
              type="number" step="any" value={sectionOffset}
              onChange={e => setSectionOffset(+e.target.value)}
              className={field} title="offset along plane normal (mm)"
            />
            <button
              onClick={runSection}
              className="rounded bg-fuchsia-500/20 px-2 py-1.5 text-[11px] font-semibold text-fuchsia-100 hover:bg-fuchsia-500/35"
            >
              SLICE
            </button>
          </div>
          {section && section.bbox_mm && (
            <div className="mb-1.5 rounded border border-white/10 bg-black/50 p-1.5">
              <SectionRingsCanvas rings={section.rings} bbox={section.bbox_mm} area={section.area_mm2} />
            </div>
          )}
          <div className="mb-2 flex flex-wrap gap-1">
            <button
              onClick={runBeamProps}
              disabled={!section}
              title="Beam properties of the sliced cross-section (sectionproperties FEM)"
              className="rounded bg-slate-800/70 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700/70 disabled:opacity-40"
            >
              ∑ BEAM PROPS
            </button>
            <button
              onClick={downloadSectionDxf}
              disabled={!section}
              className="rounded bg-slate-800/70 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700/70 disabled:opacity-40"
            >
              ⬇ section DXF
            </button>
            <button
              onClick={downloadDrawingDxf}
              title="Dimensioned top + side drawing (DXF) with width/height/thickness/hole dimensions from the saved document or current spec"
              className="rounded bg-slate-800/70 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700/70"
            >
              ⬇ drawing DXF
            </button>
            <button
              onClick={() => dxfInputRef.current?.click()}
              className="rounded bg-slate-800/70 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700/70"
            >
              ⬆ import DXF → sketch
            </button>
            <input
              ref={dxfInputRef}
              type="file"
              accept=".dxf"
              className="hidden"
              onChange={e => {
                const f = e.target.files?.[0];
                if (f) void importDxf(f);
                e.target.value = '';
              }}
            />
          </div>
          {beamProps && (
            <div className={`${chip} mb-2 !bg-black/40`}>
              <div className="mb-1 font-semibold text-cyan-300">Beam section properties</div>
              {(beamProps.outputs as Record<string, any>[]).map((o, i) => (
                <div key={i} className="flex justify-between gap-2 text-[11px]">
                  <span className="text-slate-300">{o.label}</span>
                  <span className="font-mono text-amber-200">{o.value} {o.unit}</span>
                </div>
              ))}
            </div>
          )}

          <div className="mt-2 border-t border-white/5 pt-2">
            <div className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-400">Clash check (obstacle vs part)</div>
            <div className="mb-1.5 flex gap-1.5">
              <select
                className={field}
                value={String(obstacle.kind)}
                onChange={e => setObstacle({ ...obstacle, kind: e.target.value })}
              >
                <option value="box">box</option>
                <option value="cylinder">cylinder</option>
                <option value="sphere">sphere</option>
              </select>
              {obstacle.kind !== 'sphere' && (
                <input type="number" step="any" className={field} title="height / length"
                  value={Number(obstacle.height)} onChange={e => setObstacle({ ...obstacle, height: +e.target.value })} />
              )}
              {obstacle.kind !== 'sphere' && (
                <input type="number" step="any" className={field} title="radius / width"
                  value={Number(obstacle.radius)} onChange={e => setObstacle({ ...obstacle, radius: +e.target.value })} />
              )}
              {obstacle.kind === 'box' && (
                <input type="number" step="any" className={field} title="width"
                  value={Number(obstacle.width)} onChange={e => setObstacle({ ...obstacle, width: +e.target.value })} />
              )}
            </div>
            <div className="mb-1.5 grid grid-cols-3 gap-1.5">
              {(['x', 'y', 'z'] as const).map(ax => (
                <input
                  key={ax} type="number" step="any" title={`obstacle ${ax} (mm)`}
                  className={field} value={Number(obstacle[ax])}
                  onChange={e => setObstacle({ ...obstacle, [ax]: +e.target.value })}
                />
              ))}
            </div>
            <div className="mb-1.5 flex gap-1.5">
              <button
                onClick={runClash}
                className="flex-1 rounded bg-red-500/20 px-2 py-1.5 text-[11px] font-semibold text-red-100 hover:bg-red-500/35"
              >
                ⚠ CHECK CLASH
              </button>
              <label className="flex items-center gap-1.5 rounded bg-slate-800/50 px-2 text-[10px] text-slate-300">
                <input
                  type="checkbox"
                  checked={Boolean(obstacle.showInPreview)}
                  onChange={e => {
                    const next = { ...obstacle, showInPreview: e.target.checked };
                    setObstacle(next);
                    if (next.showInPreview) void refreshObstacleMesh();
                  }}
                />
                show
              </label>
            </div>
            {clash && (
              <div className={`${chip} mb-2 !bg-black/40`}>
                <div className={`mb-1 font-semibold ${clash.interfering ? 'text-red-300' : 'text-emerald-300'}`}>
                  {clash.interfering ? `CLASH — ${clash.overlap_volume_mm3?.toFixed(0)} mm³ overlap` : 'No interference ✓'}
                </div>
                <div className="text-[11px] text-slate-300">
                  min gap: <span className="font-mono text-amber-200">{clash.min_gap_mm?.toFixed(2)} mm</span>
                  {clash.min_gap_mm === 0 && !clash.interfering && ' (touching)'}
                </div>
              </div>
            )}
          </div>
          {toolErr && <div className="mt-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{toolErr}</div>}
        </div>

        {/* ---- DFM & CAM ---- */}
        <div className="mt-3 border-t border-white/10 pt-3">
          <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-amber-300">DFM &amp; CAM</div>
          <input
            value={partName}
            onChange={e => setPartName(e.target.value)}
            placeholder="part name"
            className={`${field} mb-1.5`}
          />
          <div className="mb-2 flex gap-2">
            <button
              onClick={runDFM}
              disabled={!props || dfmBusy}
              title={props ? 'Design-for-manufacturing check (ai_service)' : 'Build the part first'}
              className="flex-1 rounded bg-emerald-500/20 px-2 py-1.5 text-[11px] font-semibold text-emerald-100 hover:bg-emerald-500/35 disabled:opacity-40"
            >
              {dfmBusy ? 'CHECKING…' : '✓ DFM CHECK'}
            </button>
            <button
              onClick={runCAM}
              disabled={!props || camBusy}
              title={props ? 'Generate CNC pocket toolpath G-code' : 'Build the part first'}
              className="flex-1 rounded bg-amber-500/20 px-2 py-1.5 text-[11px] font-semibold text-amber-100 hover:bg-amber-500/35 disabled:opacity-40"
            >
              {camBusy ? 'MILLING…' : '⚙ TOOLPATH'}
            </button>
            <button
              onClick={downloadGcode}
              disabled={!cam?.gcode}
              className="rounded bg-slate-800/70 px-2 py-1.5 text-[11px] text-slate-200 hover:bg-slate-700/70 disabled:opacity-40"
            >
              ⬇ .nc
            </button>
          </div>
          {!props && <div className="mb-2 text-[10px] text-slate-500">Build the part first — DFM &amp; CAM use its bounding box.</div>}
          {mfgErr && <div className="mb-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{mfgErr}</div>}

          {dfm && (
            <div className={`${chip} mb-2 !bg-black/40`}>
              <div className="mb-1 flex items-center justify-between">
                <span className="font-semibold text-slate-200">DFM · {dfm.process}</span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] ${
                    dfm.is_valid ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/20 text-red-300'
                  }`}
                >
                  {dfm.is_valid ? 'VALID' : 'NOT VALID'}
                </span>
              </div>
              {((dfm.results || dfm.checks || []) as Record<string, string>[]).map((r, i: number) => (
                <div key={i} className="flex justify-between gap-2 text-[11px]">
                  <span className="shrink-0 text-slate-300">{r.check}</span>
                  <span
                    className={`text-right ${
                      r.result === 'PASS' ? 'text-emerald-300' : r.result === 'WARNING' ? 'text-amber-300' : 'text-red-300'
                    }`}
                  >
                    {r.result} · {r.value}
                  </span>
                </div>
              ))}
            </div>
          )}

          {cam && (
            <div className={`${chip} !bg-black/40`}>
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-200">CNC {cam.operation}</span>
                <span className="truncate rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300" title={cam.engine_used}>
                  {cam.engine_used}
                </span>
              </div>
              <div className="mb-1 text-[11px] text-slate-300">
                cut <span className="font-mono text-cyan-300">{cam.metrics?.cut_length_mm?.toFixed(0)} mm</span> ·{' '}
                passes <span className="font-mono">{cam.metrics?.passes}</span> · est{' '}
                <span className="font-mono">{cam.metrics?.estimated_cycle_time_min} min</span>
              </div>
              {(cam.warnings || []).length > 0 && (
                <div className="mb-1 text-[10px] text-amber-300">{(cam.warnings as string[]).join(' · ')}</div>
              )}
              <pre className="max-h-40 overflow-auto rounded bg-black/60 p-2 font-mono text-[10px] leading-tight text-emerald-200">
                {String(cam.gcode || '').split('\n').slice(0, 60).join('\n')}
              </pre>
              <div className="mt-1 text-[10px] text-slate-500">
                {cam.metrics?.line_count} lines total — download for the full program
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ---- right: 3D preview ---- */}
      <div className="relative flex-1">
        <div ref={mountRef} className="h-full w-full" />
        <div className={`${chip} pointer-events-none absolute left-3 top-3`}>
          Live kernel preview — orbit/zoom · STL tessellation of the built solid
        </div>
      </div>
    </div>
  );
}

/**
 * SectionRingsCanvas — draws CAD slice rings (mm) with hole fills, like a
 * real cross-section hatch view. Reuses the drawing idea of MechanicalView's
 * SectionCanvas but for arbitrary CAD output.
 */
function SectionRingsCanvas({
  rings, bbox, area,
}: {
  rings: { hole: boolean; points: [number, number][] }[];
  bbox: { min_x: number; max_x: number; min_y: number; max_y: number };
  area: number;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);

    const pad = 14;
    const w = Math.max(bbox.max_x - bbox.min_x, 1e-6);
    const h = Math.max(bbox.max_y - bbox.min_y, 1e-6);
    const scale = Math.min((W - pad * 2) / w, (H - pad * 2) / h);
    const ox = (W - w * scale) / 2 - bbox.min_x * scale;
    const oy = (H - h * scale) / 2 - bbox.min_y * scale;
    const px = (x: number) => ox + x * scale;
    const py = (y: number) => H - (oy + y * scale);

    // grid every 10 mm
    ctx.strokeStyle = 'rgba(148,163,184,0.10)';
    ctx.lineWidth = 1;
    const gstep = 10 * scale;
    if (gstep > 6) {
      for (let gx = ox % gstep; gx < W; gx += gstep) {
        ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, H); ctx.stroke();
      }
      for (let gy = py(0) % gstep; gy < H; gy += gstep) {
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W, gy); ctx.stroke();
      }
    }

    const drawRing = (pts: [number, number][], close = true) => {
      if (!pts.length) return;
      ctx.beginPath();
      ctx.moveTo(px(pts[0][0]), py(pts[0][1]));
      for (let i = 1; i < pts.length; i++) ctx.lineTo(px(pts[i][0]), py(pts[i][1]));
      if (close) ctx.closePath();
    };

    const outer = rings.filter(r => !r.hole);
    const holes = rings.filter(r => r.hole);
    // solid material fill
    ctx.fillStyle = 'rgba(34,211,238,0.28)';
    for (const r of outer) { drawRing(r.points); ctx.fill(); }
    ctx.fillStyle = 'rgba(2,6,12,1)';
    for (const r of holes) { drawRing(r.points); ctx.fill(); }
    // outlines
    ctx.strokeStyle = 'rgba(103,232,249,0.9)';
    ctx.lineWidth = 1.5;
    for (const r of outer) { drawRing(r.points); ctx.stroke(); }
    ctx.strokeStyle = 'rgba(251,191,36,0.85)';
    ctx.lineWidth = 1.2;
    for (const r of holes) { drawRing(r.points); ctx.stroke(); }
  }, [rings, bbox]);

  return (
    <div>
      <canvas ref={ref} className="h-40 w-full" />
      <div className="mt-0.5 flex justify-between text-[10px] text-slate-400">
        <span>
          {rings.length} ring{rings.length === 1 ? '' : 's'} · cut area{' '}
          <span className="font-mono text-cyan-300">{area?.toFixed(1)} mm²</span>
        </span>
        <span>
          {bbox.min_x.toFixed(0)}…{bbox.max_x.toFixed(0)} × {bbox.min_y.toFixed(0)}…{bbox.max_y.toFixed(0)} mm
        </span>
      </div>
    </div>
  );
}
