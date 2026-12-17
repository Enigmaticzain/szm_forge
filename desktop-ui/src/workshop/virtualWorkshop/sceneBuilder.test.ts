import { describe, it, expect } from 'vitest';
import * as THREE from 'three';
import { CATALOG, getCatalogItem } from './catalog';
import {
  buildItemMesh,
  buildStatusBeacon,
  buildWorkshopEnvironment,
  disposeObject,
  STATE_COLORS,
  WORKSHOP_FLOOR_SIZE,
} from './sceneBuilder';

describe('workshop scene builder', () => {
  it('builds a non-empty environment with a floor, grid and lights', () => {
    const env = buildWorkshopEnvironment();
    expect(env.children.length).toBeGreaterThan(5);
    const names = env.children.map(c => c.name);
    expect(names).toContain('floor');
    const hasLight = env.children.some(c => c instanceof THREE.Light);
    expect(hasLight).toBe(true);
    expect(WORKSHOP_FLOOR_SIZE).toBeGreaterThan(10);
  });

  it('builds a mesh for every catalogue item with a positive bounding box', () => {
    for (const item of CATALOG) {
      const mesh = buildItemMesh(item);
      expect(mesh).toBeInstanceOf(THREE.Group);
      expect(mesh.children.length).toBeGreaterThan(0);
      mesh.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(mesh);
      const size = new THREE.Vector3();
      box.getSize(size);
      expect(size.x).toBeGreaterThan(0);
      expect(size.y).toBeGreaterThan(0);
      expect(size.z).toBeGreaterThan(0);
      expect(Number.isFinite(size.x + size.y + size.z)).toBe(true);
      // Every mesh carries the catalogue id for selection lookups.
      expect(mesh.userData.catalogId).toBe(item.id);
    }
  });

  it('matches the real footprint for rectilinear machines', () => {
    for (const id of ['mac-cnc-mill', 'mac-cnc-lathe', 'mac-welder']) {
      const item = getCatalogItem(id)!;
      const mesh = buildItemMesh(item);
      mesh.updateMatrixWorld(true);
      const size = new THREE.Vector3();
      new THREE.Box3().setFromObject(mesh).getSize(size);
      // The plinth is 2 % larger than the nominal footprint.
      expect(size.x).toBeGreaterThanOrEqual(item.footprint.x * 0.95);
      expect(size.x).toBeLessThanOrEqual(item.footprint.x * 1.05);
      expect(size.z).toBeGreaterThanOrEqual(item.footprint.z * 0.95);
      expect(size.z).toBeLessThanOrEqual(item.footprint.z * 1.05);
    }
  });

  it('exposes a status lamp and covers every machine state', () => {
    const beacon = buildStatusBeacon(2);
    expect(beacon.userData.lamp).toBeInstanceOf(THREE.Mesh);
    for (const state of ['idle', 'running', 'fault', 'maintenance'] as const) {
      expect(STATE_COLORS[state]).toBeDefined();
    }
  });

  it('disposes geometries and materials without throwing', () => {
    const mesh = buildItemMesh(getCatalogItem('mac-robot-arm')!);
    expect(() => disposeObject(mesh)).not.toThrow();
    const env = buildWorkshopEnvironment();
    expect(() => disposeObject(env)).not.toThrow();
  });
});
