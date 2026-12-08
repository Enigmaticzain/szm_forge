import { describe, it, expect } from 'vitest';
import {
  CATALOG,
  catalogCategories,
  getCatalogItem,
  isMachine,
  listCatalog,
} from './catalog';
import { getLibraryModel } from '../../components/library/componentLibrary';

describe('virtual workshop catalogue', () => {
  it('has unique ids and skus', () => {
    const ids = new Set(CATALOG.map(item => item.id));
    const skus = new Set(CATALOG.map(item => item.sku));
    expect(ids.size).toBe(CATALOG.length);
    expect(skus.size).toBe(CATALOG.length);
  });

  it('gives every item a positive footprint and never invents model mass', () => {
    for (const item of CATALOG) {
      expect(item.footprint.x).toBeGreaterThan(0);
      expect(item.footprint.y).toBeGreaterThan(0);
      expect(item.footprint.z).toBeGreaterThan(0);
      expect(item.massKg).toBeGreaterThanOrEqual(0);
      // Mesh assets and editable recipes get an honest per-instance estimate
      // when placed; zero is only the catalogue placeholder.
      if (item.assetId || item.parametricKind) expect(item.massKg).toBe(0);
      else expect(item.massKg).toBeGreaterThan(0);
    }
  });

  it('links mesh-backed catalogue entries to the shared 3D library', () => {
    const models = CATALOG.filter(item => item.assetId);
    expect(models.length).toBeGreaterThanOrEqual(8);
    for (const item of models) {
      const model = getLibraryModel(item.assetId!);
      expect(model).toBeDefined();
      expect(item.category).toBe('component');
      expect(item.specs.visualOnly).toBe(true);
      expect(item.specs.massKg).toBe('unknown');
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

  it('links the KiCad electronics subset with metre footprints and attribution', () => {
    const electronics = CATALOG.filter(item => item.specs.dataset === 'codepawl/kicad-3d-glb');
    expect(electronics).toHaveLength(37);
    for (const item of electronics) {
      const model = getLibraryModel(item.assetId!);
      expect(model?.category).toBe('electronics');
      expect(item.specs.license).toBe('CC-BY-SA-4.0');
      expect(item.footprint.x).toBeCloseTo(model!.dimensions.x / 1000, 8);
      expect(item.footprint.y).toBeCloseTo(model!.dimensions.y / 1000, 8);
      expect(item.footprint.z).toBeCloseTo(model!.dimensions.z / 1000, 8);
    }
    expect(getCatalogItem('asset-kicad-usb-c-gct-usb4105')?.specs.designation)
      .toBe('USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal');
  });
});
