import { describe, it, expect } from 'vitest';
import {
  CATALOG,
  catalogCategories,
  getCatalogItem,
  isMachine,
  listCatalog,
} from './catalog';

describe('virtual workshop catalogue', () => {
  it('has unique ids and skus', () => {
    const ids = new Set(CATALOG.map(item => item.id));
    const skus = new Set(CATALOG.map(item => item.sku));
    expect(ids.size).toBe(CATALOG.length);
    expect(skus.size).toBe(CATALOG.length);
  });

  it('gives every item a positive footprint and mass', () => {
    for (const item of CATALOG) {
      expect(item.footprint.x).toBeGreaterThan(0);
      expect(item.footprint.y).toBeGreaterThan(0);
      expect(item.footprint.z).toBeGreaterThan(0);
      expect(item.massKg).toBeGreaterThan(0);
    }
  });

  it('machines carry capability blocks; non-machines do not', () => {
    const machines = CATALOG.filter(item => item.category === 'machine');
    expect(machines.length).toBeGreaterThan(0);
    for (const machine of machines) {
      expect(isMachine(machine)).toBe(true);
      expect(machine.machine).toBeDefined();
      expect(machine.machine!.axes).toBeGreaterThanOrEqual(0);
      expect(machine.machine!.spindleRpm[1]).toBeGreaterThanOrEqual(machine.machine!.spindleRpm[0]);
    }
    for (const item of CATALOG.filter(i => i.category !== 'machine')) {
      expect(isMachine(item)).toBe(false);
    }
  });

  it('filters by category and exposes the category order', () => {
    expect(listCatalog('machine').every(item => item.category === 'machine')).toBe(true);
    expect(listCatalog().length).toBe(CATALOG.length);
    expect(catalogCategories()).toContain('machine');
    expect(catalogCategories()).toContain('safety');
  });

  it('resolves catalogue items by id', () => {
    expect(getCatalogItem('mac-cnc-mill')?.name).toContain('CNC');
    expect(getCatalogItem('does-not-exist')).toBeUndefined();
  });
});
