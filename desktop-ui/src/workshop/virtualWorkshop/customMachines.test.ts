import { describe, it, expect, beforeEach } from 'vitest';
import { getCatalogItem, listCatalog } from './catalog';
import {
  commitCustomMachine,
  createCustomMachine,
  CUSTOM_MACHINE_DEFAULTS,
  loadCustomMachines,
  saveCustomMachines,
} from './customMachines';

class MemoryStorage {
  private map = new Map<string, string>();
  getItem(key: string): string | null {
    return this.map.has(key) ? (this.map.get(key) as string) : null;
  }
  setItem(key: string, value: string): void {
    this.map.set(key, String(value));
  }
  removeItem(key: string): void {
    this.map.delete(key);
  }
  clear(): void {
    this.map.clear();
  }
}

beforeEach(() => {
  (globalThis as unknown as { window: unknown }).window = { localStorage: new MemoryStorage() };
});

describe('custom machine builder', () => {
  it('builds a first-class machine catalogue item', () => {
    const item = createCustomMachine({
      ...CUSTOM_MACHINE_DEFAULTS,
      name: 'Bay 7 mill',
      axes: 5,
      maxSpindleRpm: 12000,
      powerKw: 22,
      accuracyMicron: 5,
      envelopeMm: { x: 1200, y: 800, z: 700 },
      payloadKg: 800,
    });
    expect(item.category).toBe('machine');
    expect(item.machine!.axes).toBe(5);
    expect(item.machine!.spindleRpm[1]).toBe(12000);
    expect(item.powerKw).toBe(22);
    expect(item.footprint.x).toBeCloseTo(1.2);
    expect(item.footprint.y).toBeCloseTo(0.8);
    expect(item.footprint.z).toBeCloseTo(0.7);
    expect(item.sku).toMatch(/^CUST-/);
    expect(item.machine!.workEnvelopeMm).toEqual([1200, 800, 700]);
  });

  it('sanitises implausible input instead of producing a broken machine', () => {
    const item = createCustomMachine({
      ...CUSTOM_MACHINE_DEFAULTS,
      name: '   ',
      axes: -3,
      maxSpindleRpm: 0,
      powerKw: 0,
      accuracyMicron: -1,
      envelopeMm: { x: 0, y: 0, z: 0 },
      payloadKg: 0,
    });
    // Invalid input falls back to the default (3), clamped into the valid range.
    expect(item.machine!.axes).toBe(3);
    expect(item.machine!.spindleRpm[1]).toBeGreaterThanOrEqual(100);
    expect(item.powerKw).toBeGreaterThan(0);
    expect(item.footprint.x).toBeGreaterThanOrEqual(0.3);
    expect(item.name.length).toBeGreaterThan(0);
  });

  it('registers built machines so the viewport and inventory resolve them', () => {
    const item = createCustomMachine({ ...CUSTOM_MACHINE_DEFAULTS, name: 'Registered mill' });
    commitCustomMachine(item, []);
    expect(getCatalogItem(item.id)?.name).toBe('Registered mill');
    expect(listCatalog('machine').some(m => m.id === item.id)).toBe(true);
  });

  it('persists and reloads built machines', () => {
    const item = createCustomMachine({ ...CUSTOM_MACHINE_DEFAULTS, name: 'Persisted mill' });
    saveCustomMachines([item]);
    const loaded = loadCustomMachines();
    expect(loaded).toHaveLength(1);
    expect(loaded[0].id).toBe(item.id);
    expect(loaded[0].machine!.axes).toBe(item.machine!.axes);
  });

  it('ignores corrupt persisted data', () => {
    window.localStorage.setItem('szm-virtual-workshop/custom-catalog/v1', '{not json');
    expect(loadCustomMachines()).toEqual([]);
  });
});
