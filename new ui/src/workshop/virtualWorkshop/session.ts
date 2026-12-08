/**
 * Workshop session model — a pure, serialisable reducer plus localStorage
 * persistence. Keeping it framework-free makes it trivially testable and lets
 * the C++/Python backend mirror the exact same state.
 */
import { getCatalogItem, isMachine } from './catalog';
import { getProfile } from './profiles';
import { WORKSHOP_STORAGE_KEY } from './types';
import { isParametricConfig, parametricEnvelope, type ParametricConfig } from '../../components/library/parametricComponents';
import type {
  MachineState,
  PlacedItem,
  TestRun,
  WorkshopSession,
  XRMode,
} from './types';

export interface Vec3 {
  x: number;
  y: number;
  z: number;
}

export type WorkshopAction =
  | { type: 'rename'; name: string }
  | { type: 'setXRMode'; mode: XRMode }
  | { type: 'place'; catalogId: string; position?: Vec3; parametric?: ParametricConfig; massKg?: number }
  | { type: 'updateParametric'; instanceId: string; parametric: ParametricConfig; massKg?: number }
  | { type: 'move'; instanceId: string; position: Vec3 }
  | { type: 'rotate'; instanceId: string; deltaDeg: number }
  | { type: 'remove'; instanceId: string }
  | { type: 'setState'; instanceId: string; state: MachineState }
  | { type: 'assignProfile'; instanceId: string; profileId?: string }
  | { type: 'recordRun'; run: TestRun }
  | { type: 'load'; session: WorkshopSession }
  | { type: 'reset'; name?: string };

let instanceCounter = 0;

function uid(prefix: string): string {
  instanceCounter += 1;
  return `${prefix}-${Date.now().toString(36)}-${instanceCounter.toString(36)}`;
}

export function createSession(name = 'Untitled Workshop'): WorkshopSession {
  const now = new Date().toISOString();
  return {
    id: uid('ws'),
    name,
    createdAt: now,
    updatedAt: now,
    xrMode: 'desktop',
    placed: [],
    runs: [],
  };
}

/** Axis-aligned footprint in the XZ plane, used for collision-free placement. */
interface Rect {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

function rectFor(item: PlacedItem, halfX: number, halfZ: number): Rect {
  return {
    minX: item.position.x - halfX,
    maxX: item.position.x + halfX,
    minZ: item.position.z - halfZ,
    maxZ: item.position.z + halfZ,
  };
}

function overlaps(a: Rect, b: Rect, margin: number): boolean {
  return (
    a.minX - margin < b.maxX &&
    a.maxX + margin > b.minX &&
    a.minZ - margin < b.maxZ &&
    a.maxZ + margin > b.minZ
  );
}

/**
 * Find a sensible free spot for an item, scanning a grid and skipping
 * footprints that would intersect an existing item. Falls back to the origin.
 */
export function findFreeSlot(
  placed: PlacedItem[],
  halfX: number,
  halfZ: number,
): Vec3 {
  const margin = 0.35;
  const cols = 8;
  const spacing = 3.2;
  const candidate = rectFor({ position: { x: 0, y: 0, z: 0 } } as PlacedItem, halfX, halfZ);
  for (let i = 0; i < cols * cols; i += 1) {
    const col = i % cols;
    const row = Math.floor(i / cols);
    const x = (col - (cols - 1) / 2) * spacing;
    const z = (row - (cols - 1) / 2) * spacing;
    const rect: Rect = {
      minX: x - halfX,
      maxX: x + halfX,
      minZ: z - halfZ,
      maxZ: z + halfZ,
    };
    const clash = placed.some(p => {
      const other = getCatalogItem(p.catalogId);
      const envelope = p.parametric ? parametricEnvelope(p.parametric) : undefined;
      const hx = envelope ? envelope.x / 2000 : other ? other.footprint.x / 2 : 0.5;
      const hz = envelope ? envelope.z / 2000 : other ? other.footprint.z / 2 : 0.5;
      return overlaps(rect, rectFor(p, hx, hz), margin);
    });
    if (!clash) {
      void candidate;
      return { x, y: 0, z };
    }
  }
  return { x: 0, y: 0, z: 0 };
}

function makePlacedItem(catalogId: string, position: Vec3, parametric?: ParametricConfig, massKg?: number): PlacedItem {
  const item = getCatalogItem(catalogId);
  const count = 1 + instanceCounter;
  return {
    instanceId: uid('inst'),
    catalogId,
    name: item ? `${item.name} #${count.toString().padStart(2, '0')}` : catalogId,
    category: item?.category ?? 'component',
    position,
    rotationDeg: 0,
    state: 'idle',
    parametric,
    massKg,
  };
}

function touch(session: WorkshopSession): WorkshopSession {
  return { ...session, updatedAt: new Date().toISOString() };
}

export function workshopReducer(state: WorkshopSession, action: WorkshopAction): WorkshopSession {
  switch (action.type) {
    case 'rename':
      return touch({ ...state, name: action.name.slice(0, 80) || state.name });

    case 'setXRMode':
      return touch({ ...state, xrMode: action.mode });

    case 'place': {
      const item = getCatalogItem(action.catalogId);
      if (!item) return state;
      const envelope = action.parametric ? parametricEnvelope(action.parametric) : undefined;
      const halfX = envelope ? envelope.x / 2000 : item.footprint.x / 2;
      const halfZ = envelope ? envelope.z / 2000 : item.footprint.z / 2;
      const position = action.position ?? findFreeSlot(state.placed, halfX, halfZ);
      const parametric = action.parametric && isParametricConfig(action.parametric)
        ? { kind: action.parametric.kind, values: { ...action.parametric.values } }
        : undefined;
      const placed = makePlacedItem(action.catalogId, position, parametric, action.massKg);
      return touch({ ...state, placed: [...state.placed, placed] });
    }

    case 'updateParametric': {
      if (!isParametricConfig(action.parametric)) return state;
      const parametric = { kind: action.parametric.kind, values: { ...action.parametric.values } };
      const placed = state.placed.map(p => p.instanceId === action.instanceId && p.parametric?.kind === parametric.kind
        ? { ...p, parametric, massKg: action.massKg }
        : p);
      return touch({ ...state, placed });
    }

    case 'move': {
      const placed = state.placed.map(p =>
        p.instanceId === action.instanceId ? { ...p, position: action.position } : p,
      );
      return touch({ ...state, placed });
    }

    case 'rotate': {
      const placed = state.placed.map(p =>
        p.instanceId === action.instanceId
          ? { ...p, rotationDeg: (p.rotationDeg + action.deltaDeg + 360) % 360 }
          : p,
      );
      return touch({ ...state, placed });
    }

    case 'remove': {
      const placed = state.placed.filter(p => p.instanceId !== action.instanceId);
      const runs = state.runs.filter(r => r.instanceId !== action.instanceId);
      return touch({ ...state, placed, runs });
    }

    case 'setState': {
      const placed = state.placed.map(p =>
        p.instanceId === action.instanceId ? { ...p, state: action.state } : p,
      );
      return touch({ ...state, placed });
    }

    case 'assignProfile': {
      const placed = state.placed.map(p =>
        p.instanceId === action.instanceId
          ? { ...p, testProfileId: action.profileId }
          : p,
      );
      return touch({ ...state, placed });
    }

    case 'recordRun':
      return touch({ ...state, runs: [action.run, ...state.runs].slice(0, 200) });

    case 'load':
      return { ...action.session, updatedAt: new Date().toISOString() };

    case 'reset':
      return touch({ ...createSession(action.name ?? state.name), xrMode: state.xrMode });

    default:
      return state;
  }
}

// ── Persistence ──────────────────────────────────────────────────────────────

function storageAvailable(): boolean {
  try {
    return typeof window !== 'undefined' && Boolean(window.localStorage);
  } catch {
    return false;
  }
}

export function saveSession(session: WorkshopSession): boolean {
  if (!storageAvailable()) return false;
  try {
    window.localStorage.setItem(WORKSHOP_STORAGE_KEY, JSON.stringify(session));
    return true;
  } catch {
    return false;
  }
}

export function loadSession(): WorkshopSession | null {
  if (!storageAvailable()) return null;
  try {
    const raw = window.localStorage.getItem(WORKSHOP_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as WorkshopSession;
    if (!parsed || !Array.isArray(parsed.placed) || !Array.isArray(parsed.runs)) return null;
    if (parsed.placed.some(item => (item.parametric !== undefined && !isParametricConfig(item.parametric))
      || (item.massKg !== undefined && !Number.isFinite(item.massKg)))) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function clearSession(): void {
  if (!storageAvailable()) return;
  try {
    window.localStorage.removeItem(WORKSHOP_STORAGE_KEY);
  } catch {
    /* ignore */
  }
}

// ── Import / export ──────────────────────────────────────────────────────────

export function serialiseSession(session: WorkshopSession): string {
  return JSON.stringify(session, null, 2);
}

export function parseSession(json: string): WorkshopSession {
  const parsed = JSON.parse(json) as WorkshopSession;
  if (!parsed || typeof parsed !== 'object' || !Array.isArray(parsed.placed) || !Array.isArray(parsed.runs)) {
    throw new Error('Not a valid workshop session file');
  }
  if (parsed.placed.some(item => (item.parametric !== undefined && !isParametricConfig(item.parametric))
    || (item.massKg !== undefined && !Number.isFinite(item.massKg)))) {
    throw new Error('Workshop contains an invalid parametric component.');
  }
  const now = new Date().toISOString();
  return {
    ...createSession(parsed.name ?? 'Imported Workshop'),
    ...parsed,
    placed: parsed.placed.filter(p => getCatalogItem(p.catalogId)),
    runs: parsed.runs,
    updatedAt: now,
  };
}

/** A placed item can only be test-run if its catalogue entry is a machine. */
export function canTest(placed: PlacedItem | null | undefined): boolean {
  return Boolean(placed) && isMachine(getCatalogItem(placed!.catalogId));
}

/** Machine-readable inventory summary for the backend / digital twin. */
export function inventorySummary(session: WorkshopSession) {
  const byCategory: Record<string, number> = {};
  let totalMassKg = 0;
  let totalPowerKw = 0;
  for (const p of session.placed) {
    const item = getCatalogItem(p.catalogId);
    if (!item) continue;
    byCategory[item.category] = (byCategory[item.category] ?? 0) + 1;
    totalMassKg += p.massKg ?? item.massKg;
    totalPowerKw += item.powerKw ?? 0;
  }
  return {
    placedCount: session.placed.length,
    byCategory,
    totalMassKg: Math.round(totalMassKg * 1000) / 1000,
    totalPowerKw: Number(totalPowerKw.toFixed(2)),
    testRuns: session.runs.length,
    passedRuns: session.runs.filter(r => r.status === 'passed').length,
    profiles: session.placed
      .map(p => p.testProfileId)
      .filter((id): id is string => Boolean(id))
      .map(id => getProfile(id)?.name)
      .filter(Boolean),
  };
}
