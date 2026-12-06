/**
 * Operator-defined machines.
 *
 * "Making a machine" in the virtual workshop means specifying its motion,
 * spindle, accuracy and envelope; the result is a first-class catalogue item
 * that can be placed, powered, tested and reported on exactly like a built-in
 * machine. Custom machines persist in localStorage and are registered into the
 * live catalogue on load.
 */
import { registerCatalogItems } from './catalog';
import type { CatalogItem } from './types';

export const CUSTOM_CATALOG_STORAGE_KEY = 'szm-virtual-workshop/custom-catalog/v1';

export interface CustomMachineInput {
  name: string;
  axes: number;
  maxSpindleRpm: number;
  powerKw: number;
  accuracyMicron: number;
  envelopeMm: { x: number; y: number; z: number };
  payloadKg: number;
  color?: string;
}

export const CUSTOM_MACHINE_DEFAULTS: CustomMachineInput = {
  name: '',
  axes: 3,
  maxSpindleRpm: 8000,
  powerKw: 15,
  accuracyMicron: 10,
  envelopeMm: { x: 800, y: 500, z: 500 },
  payloadKg: 250,
  color: '#3a6ea5',
};

const MIN_SPINDLE_STEP = 100;

function positive(value: number, fallback: number): number {
  return Number.isFinite(value) && value > 0 ? value : fallback;
}

/** Build a catalogue item from an operator specification. */
export function createCustomMachine(input: CustomMachineInput): CatalogItem {
  const envelope = {
    x: positive(input.envelopeMm?.x, 800),
    y: positive(input.envelopeMm?.y, 500),
    z: positive(input.envelopeMm?.z, 500),
  };
  const volume = (envelope.x / 1000) * (envelope.y / 1000) * (envelope.z / 1000);
  const payload = positive(input.payloadKg, 0);
  const massKg = Math.max(20, Math.round(Math.max(volume * 1800, payload * 2)));
  const maxRpm = Math.max(MIN_SPINDLE_STEP, Math.round(positive(input.maxSpindleRpm, 8000)));
  const axes = Math.min(9, Math.max(1, Math.round(positive(input.axes, 3))));
  const stamp = Date.now().toString(36);
  const id = `custom-machine-${stamp}`;

  return {
    id,
    sku: `CUST-${stamp.slice(-5).toUpperCase()}`,
    name: input.name.trim() || `Custom ${axes}-axis machine`,
    category: 'machine',
    shape: 'box',
    description: `Operator-defined ${axes}-axis machine specified and built in the Virtual Workshop.`,
    footprint: {
      x: Math.max(0.3, envelope.x / 1000),
      y: Math.max(0.3, envelope.y / 1000),
      z: Math.max(0.3, envelope.z / 1000),
    },
    massKg,
    powerKw: positive(input.powerKw, 1),
    material: 'Operator defined',
    color: input.color || '#3a6ea5',
    machine: {
      axes,
      control: 'Operator defined',
      spindleRpm: [0, maxRpm],
      maxFeedMmMin: 1000,
      accuracyMicron: positive(input.accuracyMicron, 10),
      hasCoolant: false,
      hasProbe: false,
      workEnvelopeMm: [envelope.x, envelope.y, envelope.z],
      payloadKg: payload,
    },
    specs: {
      builtIn: 'Virtual Workshop',
      custom: true,
      axes,
      accuracyMicron: positive(input.accuracyMicron, 10),
      workEnvelopeMm: `${envelope.x} × ${envelope.y} × ${envelope.z}`,
    },
  };
}

function isMachineItem(value: unknown): value is CatalogItem {
  const item = value as CatalogItem;
  return Boolean(
    item &&
    typeof item.id === 'string' &&
    typeof item.name === 'string' &&
    item.category === 'machine' &&
    item.machine &&
    item.footprint,
  );
}

export function loadCustomMachines(): CatalogItem[] {
  if (typeof window === 'undefined' || !window.localStorage) return [];
  try {
    const raw = window.localStorage.getItem(CUSTOM_CATALOG_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(isMachineItem);
  } catch {
    return [];
  }
}

export function saveCustomMachines(items: CatalogItem[]): void {
  if (typeof window === 'undefined' || !window.localStorage) return;
  try {
    window.localStorage.setItem(CUSTOM_CATALOG_STORAGE_KEY, JSON.stringify(items));
  } catch {
    /* storage full / unavailable — custom machines stay in memory */
  }
}

/** Persist and register a freshly built machine. */
export function commitCustomMachine(item: CatalogItem, existing: CatalogItem[]): CatalogItem[] {
  const next = [...existing, item];
  saveCustomMachines(next);
  registerCatalogItems([item]);
  return next;
}

// Restore previously built machines before the first render so placed instances
// and the viewport resolve them immediately.
registerCatalogItems(loadCustomMachines());
