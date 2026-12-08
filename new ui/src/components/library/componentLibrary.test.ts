// @vitest-environment jsdom
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import {
  COMPONENT_LIBRARY,
  LIBRARY_CATEGORIES,
  libraryFootprint,
  librarySizeLabel,
} from './componentLibrary';
import { parseGlbGeometry, parseStlGeometry } from './modelLoader';

const bundleRoot = resolve(process.cwd(), 'public/models/workshop');
const repoRoot = resolve(process.cwd(), '..');

function assetPath(url: string): string {
  return resolve(bundleRoot, url.split('/').pop()!);
}

function assetBuffer(url: string): ArrayBuffer {
  const bytes = readFileSync(assetPath(url));
  const copy = new ArrayBuffer(bytes.byteLength);
  new Uint8Array(copy).set(bytes);
  return copy;
}

describe('3D component library', () => {
  it('contains unique, categorized and dimensioned models', () => {
    expect(COMPONENT_LIBRARY.length).toBeGreaterThanOrEqual(46);
    expect(new Set(COMPONENT_LIBRARY.map(model => model.id)).size).toBe(COMPONENT_LIBRARY.length);
    expect(new Set(COMPONENT_LIBRARY.map(model => model.url)).size).toBe(COMPONENT_LIBRARY.length);
    expect(LIBRARY_CATEGORIES).toEqual(['mechanical', 'robotics', 'electronics', 'reference']);
    for (const model of COMPONENT_LIBRARY) {
      expect(Object.values(model.dimensions).every(value => value > 0 && Number.isFinite(value))).toBe(true);
      expect(librarySizeLabel(model)).toContain(model.units);
      expect(Object.values(libraryFootprint(model)).every(value => value > 0)).toBe(true);
    }
  });

  it('ships every asset with a matching SHA-256 and valid GLB headers', () => {
    for (const model of COMPONENT_LIBRARY) {
      const bytes = readFileSync(assetPath(model.url));
      expect(createHash('sha256').update(bytes).digest('hex')).toBe(model.sha256);
      if (model.format === 'glb') {
        expect(bytes.subarray(0, 4).toString()).toBe('glTF');
        expect(bytes.readUInt32LE(4)).toBe(2);
        expect(bytes.readUInt32LE(8)).toBe(bytes.length);
      }
    }
  });

  it('retains source hashes and third-party license files', () => {
    for (const model of COMPONENT_LIBRARY) {
      expect(model.source.sha256).toMatch(/^[a-f0-9]{64}$/);
      if (model.source.repository) {
        // KiCad STEP sources stay in the pinned external repository rather than
        // adding a second multi-megabyte source tree to this application repo.
        expect(model.source.repository.url).toMatch(/^https:\/\/github\.com\//);
        expect(model.source.repository.revision).toMatch(/^[a-f0-9]{40}$/);
        expect(model.source.repository.path).toBe(model.source.dataset?.sourceFile);
        expect(model.source.dataset?.id).toBe('codepawl/kicad-3d-glb');
      } else {
        const source = readFileSync(resolve(repoRoot, model.source.path));
        expect(createHash('sha256').update(source).digest('hex')).toBe(model.source.sha256);
      }
      const licenseFile = model.source.licenseFile;
      if (licenseFile) {
        expect(() => readFileSync(resolve(bundleRoot, licenseFile))).not.toThrow();
      }
      const attributionFile = model.source.attributionFile;
      if (attributionFile) {
        expect(() => readFileSync(resolve(bundleRoot, attributionFile))).not.toThrow();
      }
      for (const input of model.source.inputs ?? []) {
        const bytes = readFileSync(resolve(repoRoot, input.path));
        expect(createHash('sha256').update(bytes).digest('hex')).toBe(input.sha256);
      }
    }
  });

  it('ships the curated KiCad electronics subset with real millimetre geometry', async () => {
    const electronics = COMPONENT_LIBRARY.filter(model => model.category === 'electronics');
    const selection = JSON.parse(readFileSync(
      resolve(repoRoot, 'scripts/kicad_dataset_selection.json'), 'utf8',
    ));
    expect(electronics).toHaveLength(37);
    expect(electronics).toHaveLength(selection.models.length);
    for (const selected of selection.models) {
      const model = electronics.find(entry => entry.id === `asset-kicad-${selected.slug}`);
      expect(model).toBeDefined();
      expect(model?.source.dataset?.sourceFile).toBe(selected.sourceFile);
      expect(model?.designation).toBe(selected.designation);
    }
    for (const model of electronics) {
      expect(model.format).toBe('glb');
      expect(model.units).toBe('mm');
      expect(model.upAxis).toBe('Y');
      expect(model.source.license).toBe('CC-BY-SA-4.0');
      expect(model.tags).toContain('codepawl/kicad-3d-glb');
      const bytes = readFileSync(assetPath(model.url));
      const jsonLength = bytes.readUInt32LE(12);
      const gltf = JSON.parse(bytes.subarray(20, 20 + jsonLength).toString('utf8'));
      expect(gltf.asset.extras.dataset.id).toBe('codepawl/kicad-3d-glb');
      expect(gltf.asset.extras.sourceSha256).toBe(model.source.sha256);
      expect(gltf.asset.extras.units).toBe('mm');
      const geometry = await parseGlbGeometry(assetBuffer(model.url));
      geometry.computeBoundingBox();
      const size = geometry.boundingBox!.getSize(new THREE.Vector3());
      expect(size.x).toBeCloseTo(model.dimensions.x, 4);
      expect(size.y).toBeCloseTo(model.dimensions.y, 4);
      expect(size.z).toBeCloseTo(model.dimensions.z, 4);
      geometry.dispose();
    }
    const usbC = electronics.find(model => model.id === 'asset-kicad-usb-c-gct-usb4105');
    expect(usbC?.dimensions).toEqual({ x: 8.94, y: 4.26, z: 7.78 });
    const footprint = libraryFootprint(usbC!);
    expect(footprint.x).toBeCloseTo(0.00894, 8);
    expect(footprint.y).toBeCloseTo(0.00426, 8);
    expect(footprint.z).toBeCloseTo(0.00778, 8);
  }, 30000);

  it('parses every bundled STL and GLB into finite, non-empty geometry', async () => {
    for (const model of COMPONENT_LIBRARY) {
      const buffer = assetBuffer(model.url);
      const geometry = model.format === 'stl' ? parseStlGeometry(buffer) : await parseGlbGeometry(buffer);
      expect(geometry.getAttribute('position').count).toBeGreaterThan(0);
      geometry.computeBoundingBox();
      const size = geometry.boundingBox!.getSize(new THREE.Vector3());
      expect(Number.isFinite(size.x + size.y + size.z)).toBe(true);
      expect(size.length()).toBeGreaterThan(0);
      // All library geometry is grounded at y=0 for predictable placement.
      expect(geometry.boundingBox!.min.y).toBeCloseTo(0, 5);
      geometry.dispose();
    }
  }, 30000);
});
