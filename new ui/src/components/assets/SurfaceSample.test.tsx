// @vitest-environment jsdom
import React from 'react';
import { render, screen, cleanup, fireEvent, renderHook, act, within } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it } from 'vitest';
import { createHash } from 'node:crypto';
import { SurfaceSample, useSurfaceSample } from './SurfaceSample';
import {
  MATERIAL_REVISIONS,
  OWNED_STEEL_SHA256,
  OWNED_STEEL_TEXTURE_BASE64,
  SURFACE_SAMPLES,
  TEST_CUBE_EDGE_MM,
  bindSurface,
  cubeMass,
  formatMass,
  getSurfaceSample,
  resolveEngineeringMaterial,
  toSurfaceExchangeRecord,
} from './surfaceMetadata';

afterEach(cleanup);

const OWED_ID = 'surface-owned-steel-brushed';
const PROVIDER_ID = 'surface-provider-nvidia-physicalai-metal';
const ALUMINIUM = 'MAT-AL-6061-T6';

describe('selectable sample for the material UI', () => {
  it('renders the owned fixture and the separate provider result', () => {
    render(<SurfaceSample />);
    expect(screen.getByTestId('surface-sample-root')).toBeInTheDocument();
    expect(screen.getByTestId(`appearance-option-${OWED_ID}`)).toBeInTheDocument();
    expect(screen.getByTestId(`appearance-option-${PROVIDER_ID}`)).toBeInTheDocument();
    expect(screen.getByTestId('appearance-option-' + OWED_ID)).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('appearance-provider')).toHaveTextContent('owned');
  });

  it('shows the normal user action: a steel-looking shader on the aluminium cube keeps mass at 2.7 g', () => {
    render(<SurfaceSample />);
    // Default engineering material is the bundled 6061-T6 aluminium (2700 kg/m³).
    expect(screen.getByTestId('material-id')).toHaveTextContent(ALUMINIUM);
    expect(screen.getByTestId('density')).toHaveTextContent('2700 kg/m³');
    expect(screen.getByTestId('material-provenance')).toHaveTextContent('unverified');
    expect(screen.getByTestId('material-provenance')).toHaveTextContent('Machine Creation KB Part 1');
    expect(screen.getByTestId('appearance-metalness')).toHaveTextContent('1');
    // 10 mm cube × 2700 kg/m³ = 1e-6 m³ × 2700 = 0.0027 kg = 2.7 g.
    expect(screen.getByTestId('cube-mass')).toHaveTextContent('2.7 g');
    expect(screen.getByTestId('mass-status')).toHaveTextContent('known');
    expect(screen.getByTestId('cube-edge')).toHaveTextContent('10 mm');
  });

  it('keeps the mass when the provider appearance is selected over the same aluminium material', () => {
    render(<SurfaceSample />);
    fireEvent.click(screen.getByTestId(`appearance-option-${PROVIDER_ID}`));
    expect(screen.getByTestId('appearance-id')).toHaveTextContent(PROVIDER_ID);
    // Appearance changed; engineering record did not.
    expect(screen.getByTestId('material-id')).toHaveTextContent(ALUMINIUM);
    expect(screen.getByTestId('material-revision')).toHaveTextContent(
      MATERIAL_REVISIONS[ALUMINIUM],
    );
    expect(screen.getByTestId('cube-mass')).toHaveTextContent('2.7 g');
    expect(screen.getByTestId('binding')).toHaveTextContent(
      `appearance ${PROVIDER_ID} + material ${ALUMINIUM}@${MATERIAL_REVISIONS[ALUMINIUM]}`,
    );
  });

  it('removing the engineering material leaves mass unknown while the appearance stays selected', () => {
    render(<SurfaceSample />);
    fireEvent.click(screen.getByTestId('remove-material'));
    expect(screen.getByTestId('cube-mass')).toHaveTextContent('unknown');
    expect(screen.getByTestId('mass-status')).toHaveTextContent('unknown');
    expect(screen.getByTestId('mass-reason')).toHaveTextContent('engineering material removed');
    expect(screen.getByTestId('density')).toHaveTextContent('unknown');
    expect(screen.getByTestId('material-id')).toHaveTextContent('none');
    // Appearance selection survives the engineering removal.
    expect(screen.getByTestId('appearance-id')).toHaveTextContent(OWED_ID);
    expect(screen.getByTestId('appearance-metalness')).toHaveTextContent('1');
  });

  it('restores a different engineering material without touching the appearance', () => {
    render(<SurfaceSample />);
    fireEvent.click(screen.getByTestId('remove-material'));
    fireEvent.click(screen.getByTestId(`material-option-MAT-STEEL-4140`));
    expect(screen.getByTestId('material-id')).toHaveTextContent('MAT-STEEL-4140');
    expect(screen.getByTestId('density')).toHaveTextContent('7850 kg/m³');
    // 10 mm × 7850 kg/m³ = 7.85 g.
    expect(screen.getByTestId('cube-mass')).toHaveTextContent('7.85 g');
    expect(screen.getByTestId('appearance-id')).toHaveTextContent(OWED_ID);
  });

  it('never displays density or mass inside the appearance panel', () => {
    render(<SurfaceSample />);
    const panel = within(screen.getByTestId('appearance-panel'));
    expect(panel.queryByText(/density/i)).toBeNull();
    expect(panel.queryByText(/kg\/m/i)).toBeNull();
    expect(panel.queryByText(/mass/i)).toBeNull();
    const engineering = within(screen.getByTestId('engineering-panel'));
    expect(engineering.queryByText(/metalness/i)).toBeNull();
    expect(engineering.queryByText(/roughness/i)).toBeNull();
  });
});

describe('appearance and engineering records are stored separately', () => {
  it('appearance records carry no mechanical properties at all', () => {
    for (const sample of SURFACE_SAMPLES) {
      const keys = Object.keys(sample);
      expect(keys).not.toContain('density_kg_m3');
      expect(keys).not.toContain('mass');
      expect(keys).not.toContain('yieldStrength_MPa');
      expect(JSON.stringify(sample)).not.toContain('density_kg_m3');
      expect(JSON.stringify(sample)).not.toContain('kg/m³');
    }
  });

  it('rejects an unknown appearance id without corrupting prior state', () => {
    const { result } = renderHook(() => useSurfaceSample());
    const before = result.current.appearanceId;
    act(() => result.current.selectAppearance('does-not-exist'));
    expect(result.current.appearanceId).toBe(before);
    expect(result.current.diagnostic).toContain('unknown appearance id: does-not-exist');
    expect(result.current.binding.appearanceId).toBe(before);
    expect(result.current.massText).toBe('2.7 g');
  });

  it('binds the appearance id separately from the material id and revision', () => {
    const material = resolveEngineeringMaterial(ALUMINIUM);
    expect(material).not.toBeNull();
    const steel = getSurfaceSample(OWED_ID)!;
    const bound = steel;
    expect(bound.appearanceId).toBe(OWED_ID);
    expect(bound).not.toHaveProperty('materialId');
    expect(bound).not.toHaveProperty('materialRevision');
    const { binding, diagnostic } = bindSurface(OWED_ID, material);
    expect(diagnostic).toBeNull();
    expect(binding).toEqual({
      appearanceId: OWED_ID,
      materialId: ALUMINIUM,
      materialRevision: MATERIAL_REVISIONS[ALUMINIUM],
    });
  });
});

describe('owned texture fixture (offline)', () => {
  it('hashes the fixture bytes to the recorded SHA-256 before use', () => {
    const bytes = Buffer.from(OWNED_STEEL_TEXTURE_BASE64, 'base64');
    expect(bytes.byteLength).toBe(1311);
    expect(bytes.byteLength).toBeLessThan(4096);
    const digest = createHash('sha256').update(bytes).digest('hex');
    expect(digest).toBe(OWNED_STEEL_SHA256);
    expect(OWNED_STEEL_SHA256).toMatch(/^[0-9a-f]{64}$/);
  });

  it('renders the owned base color map as an image and the absent normal map as a visible fallback', () => {
    render(<SurfaceSample />);
    const img = screen.getByTestId('map-image-baseColor');
    expect(img.getAttribute('src')).toMatch(/^data:image\/png;base64,/);
    const fallback = screen.getByTestId('map-fallback-normal');
    expect(fallback).toBeInTheDocument();
    expect(fallback.getAttribute('title')).toContain('normal map');
    expect(screen.getByTestId('map-status-normal')).toHaveTextContent('missing');
    expect(screen.getByTestId('map-license-normal')).toHaveTextContent('project-owned');
    expect(screen.getByTestId('map-evidence-normal')).toHaveTextContent('surfaceMetadata.ts');
  });
});

describe('separate provider result (metadata only)', () => {
  it('shows a visible fallback for every provider map that has no committed payload', () => {
    render(<SurfaceSample />);
    fireEvent.click(screen.getByTestId(`appearance-option-${PROVIDER_ID}`));
    for (const slot of ['baseColor', 'roughness', 'metalness', 'normal']) {
      expect(screen.getByTestId(`map-fallback-${slot}`)).toBeInTheDocument();
      expect(screen.queryByTestId(`map-image-${slot}`)).toBeNull();
    }
    expect(screen.getByTestId('appearance-base-color')).toHaveTextContent('unknown');
    expect(screen.getByTestId('appearance-roughness')).toHaveTextContent('unknown');
    expect(screen.getByTestId('appearance-preview-eligible')).toHaveTextContent('false');
  });

  it('commits no third-party payload with the provider result', () => {
    const provider = getSurfaceSample(PROVIDER_ID)!;
    expect(provider.payloadPath).toBeNull();
    const serialized = JSON.stringify(provider);
    expect(serialized).not.toContain('data:image');
    expect(serialized).not.toContain('base64');
    for (const map of provider.maps) {
      expect(map.path).toBeNull();
      expect(map.sha256).toBeNull();
    }
    expect(provider.diagnostics.join(' ')).toContain('no texture bytes committed');
    // Rights come from the pinned MIT-0 terms, evidenced by the license file.
    expect(provider.rights).toEqual({ view: 'allowed', redistribute: 'allowed' });
    expect(provider.maps[0].terms.license).toBe('MIT-0');
    expect(provider.maps[0].terms.evidence).toContain('LICENSE.md');
    expect(provider.source?.sha).toBe('8f80fbd1e5e2fe1d861a1a7589748341f216d17d');
  });

  it('keeps license and evidence attached to every texture slot of both samples', () => {
    for (const sample of SURFACE_SAMPLES) {
      expect(sample.maps.length).toBeGreaterThan(0);
      for (const map of sample.maps) {
        expect(map.terms.license.length).toBeGreaterThan(0);
        expect(map.terms.attribution.length).toBeGreaterThan(0);
        expect(map.terms.evidence).toMatch(/^(https?:\/\/|new ui\/)/);
      }
    }
  });
});

describe('asset-contract exchange record', () => {
  it('matches the contract shape for the owned sample and the aluminium material', () => {
    const record = toSurfaceExchangeRecord(
      getSurfaceSample(OWED_ID)!,
      resolveEngineeringMaterial(ALUMINIUM),
    );
    expect(record.provider).toBe('owned');
    expect(record.package_id).toBe('szm-owned-surface-samples');
    expect(record.revision).toBe('r1');
    expect(record.path).toBe('embedded:steel_brushed_32.png');
    expect(record.sha256).toMatch(/^[0-9a-f]{64}$/);
    expect(record.sha256).toBe(OWNED_STEEL_SHA256);
    expect(record.dependencies).toEqual([]);
    expect(record.source).toEqual({ metres_per_unit: 0.001, up: 'Y', hand: 'right' });
    const occ = record.occurrences[0];
    expect(occ.parent).toBeNull();
    expect(occ.translation_m).toEqual([0, 0, 0]);
    const quatNorm = Math.hypot(...occ.rotation_xyzw);
    expect(quatNorm).toBeCloseTo(1, 12);
    expect(record.rights.view).toBe('allowed');
    expect(record.eligible).toEqual({
      preview: true,
      collision: false,
      dynamics: false,
      manufacture: false,
    });
    expect(record.properties.engineering).toMatchObject({
      material_id: ALUMINIUM,
      material_revision: MATERIAL_REVISIONS[ALUMINIUM],
      density_kg_m3: 2700,
      edge_mm: TEST_CUBE_EDGE_MM,
      mass_status: 'known',
    });
    expect(record.properties.engineering.mass_kg).toBeCloseTo(0.0027, 12);
    // Appearance values ride along in their own namespace only.
    expect(record.properties.appearance.appearance_id).toBe(OWED_ID);
    expect(record.properties.appearance.metalness).toBe(1);
  });

  it('reports mass unknown in the record once the engineering material is removed', () => {
    const record = toSurfaceExchangeRecord(getSurfaceSample(OWED_ID)!, null);
    expect(record.properties.engineering.material_id).toBeNull();
    expect(record.properties.engineering.density_kg_m3).toBeNull();
    expect(record.properties.engineering.mass_kg).toBeNull();
    expect(record.properties.engineering.mass_status).toBe('unknown');
    expect(record.properties.appearance.base_color).toBe('#8f9196');
  });
});

describe('hook exercised in an isolated overlay', () => {
  it('drives selection, mass and diagnostics without any surrounding app', () => {
    const wrapper: React.FC<{ children?: React.ReactNode }> = ({ children }) => (
      <div data-testid="isolated-overlay">{children}</div>
    );
    const { result } = renderHook(() => useSurfaceSample(), { wrapper });
    expect(screen.getByTestId('isolated-overlay')).toBeInTheDocument();
    expect(result.current.appearanceId).toBe(OWED_ID);
    expect(result.current.massText).toBe('2.7 g');

    act(() => result.current.selectAppearance(PROVIDER_ID));
    expect(result.current.appearance.appearanceId).toBe(PROVIDER_ID);
    expect(result.current.massText).toBe('2.7 g');
    expect(result.current.binding).toEqual({
      appearanceId: PROVIDER_ID,
      materialId: ALUMINIUM,
      materialRevision: MATERIAL_REVISIONS[ALUMINIUM],
    });

    act(() => result.current.removeMaterial());
    expect(result.current.mass.status).toBe('unknown');
    expect(result.current.binding.materialId).toBeNull();
    expect(result.current.appearanceId).toBe(PROVIDER_ID);

    act(() => result.current.selectAppearance('bogus'));
    expect(result.current.appearanceId).toBe(PROVIDER_ID);
    expect(result.current.diagnostic).toContain('unknown appearance id: bogus');
  });
});

describe('test-cube geometry and mass math (independent of appearance)', () => {
  it('computes the reference masses with no appearance input in the signature', () => {
    const alu = resolveEngineeringMaterial(ALUMINIUM)!;
    const mass = cubeMass(10, alu.density_kg_m3);
    expect(mass.status).toBe('known');
    if (mass.status === 'known') {
      expect(mass.mass_g).toBeCloseTo(2.7, 9);
      expect(mass.mass_kg).toBeCloseTo(0.0027, 12);
    }
    expect(formatMass(mass)).toBe('2.7 g');
    expect(formatMass(cubeMass(10, null))).toBe('unknown');
    expect(cubeMass(Number.NaN, 2700).status).toBe('unknown');
    expect(cubeMass(10, -5).status).toBe('unknown');
  });

  it('draws the preview at the declared physical scale', () => {
    render(<SurfaceSample />);
    const preview = screen.getByTestId('cube-preview');
    expect(preview).toHaveAttribute('data-edge-mm', '10');
    expect(preview).toHaveAttribute('data-px-per-mm', '4');
    expect(screen.getByTestId('cube-scale')).toHaveTextContent('10 mm edge · 4 px/mm');
  });
});
