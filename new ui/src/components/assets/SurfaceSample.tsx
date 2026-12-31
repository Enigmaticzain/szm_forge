import React, { useCallback, useState } from 'react';
import { AlertTriangle, Box, Palette, Wrench } from 'lucide-react';
import {
  DEFAULT_APPEARANCE_ID,
  DEFAULT_MATERIAL_ID,
  EngineeringMaterial,
  MassResult,
  MapSlot,
  OFFERED_MATERIAL_IDS,
  SurfaceAppearance,
  SurfaceBinding,
  TEST_CUBE_EDGE_MM,
  bindSurface,
  cubeMass,
  formatMass,
  getSurfaceSample,
  resolveEngineeringMaterial,
  resolveMap,
  SURFACE_SAMPLES,
} from './surfaceMetadata';

/**
 * 10.021 · Selectable surface sample for the material UI.
 *
 * The APPEARANCE panel holds the NVIDIA / provider or owned shader identity
 * (appearance id, package, revision, base color, roughness, metalness, normal
 * convention, texture color space, per-map license and evidence). The
 * ENGINEERING panel holds the mechanical material id, its revision, density
 * and the resulting mass of the 10 mm test cube. The two records are stored
 * separately: selecting an appearance never changes the material or its
 * revision, and removing the engineering material leaves mass unknown while
 * the appearance stays selected. A missing texture map renders a visible
 * fallback badge instead of silently substituting pixels.
 */

// Isometric preview scale: 4 screen pixels per physical millimetre.
export const PREVIEW_PX_PER_MM = 4;

export interface SurfaceSampleController {
  appearanceId: string;
  appearance: SurfaceAppearance;
  materialId: string | null;
  material: EngineeringMaterial | null;
  binding: SurfaceBinding;
  mass: MassResult;
  massText: string;
  diagnostic: string | null;
  selectAppearance: (appearanceId: string) => void;
  selectMaterial: (materialId: string) => void;
  removeMaterial: () => void;
}

/**
 * Selection state for the surface sample. Exported so the test can exercise
 * the hook in an isolated overlay independently of the rendered component.
 */
export function useSurfaceSample(initial?: {
  appearanceId?: string;
  materialId?: string | null;
}): SurfaceSampleController {
  const [appearanceId, setAppearanceId] = useState<string>(() =>
    initial?.appearanceId && getSurfaceSample(initial.appearanceId)
      ? initial.appearanceId
      : DEFAULT_APPEARANCE_ID,
  );
  const [materialId, setMaterialId] = useState<string | null>(() =>
    initial?.materialId === undefined ? DEFAULT_MATERIAL_ID : initial.materialId,
  );
  const [diagnostic, setDiagnostic] = useState<string | null>(null);

  const appearance = getSurfaceSample(appearanceId) ?? getSurfaceSample(DEFAULT_APPEARANCE_ID)!;
  const material = resolveEngineeringMaterial(materialId);
  const { binding } = bindSurface(appearance.appearanceId, material);
  const mass = cubeMass(TEST_CUBE_EDGE_MM, material ? material.density_kg_m3 : null);

  const selectAppearance = useCallback((id: string) => {
    if (!getSurfaceSample(id)) {
      setDiagnostic(`unknown appearance id: ${id}`);
      return;
    }
    setDiagnostic(null);
    setAppearanceId(id);
  }, []);

  const selectMaterial = useCallback((id: string) => {
    setDiagnostic(null);
    setMaterialId(id);
  }, []);

  const removeMaterial = useCallback(() => {
    setDiagnostic(null);
    setMaterialId(null);
  }, []);

  return {
    appearanceId,
    appearance,
    materialId,
    material,
    binding: binding!,
    mass,
    massText: formatMass(mass),
    diagnostic,
    selectAppearance,
    selectMaterial,
    removeMaterial,
  };
}

const MAP_SLOTS: MapSlot[] = ['baseColor', 'roughness', 'metalness', 'normal'];

const MapRow: React.FC<{ appearance: SurfaceAppearance; slot: MapSlot }> = ({ appearance, slot }) => {
  const resolved = resolveMap(appearance, slot);
  const record = appearance.maps.find(m => m.slot === slot);
  return (
    <div className="flex items-start gap-2 py-1 border-b border-forge-border/40" data-testid={`map-row-${slot}`}>
      <span className="w-16 text-[8px] font-mono text-forge-text-dim flex-shrink-0">{slot}</span>
      <div className="flex-1 min-w-0">
        {resolved.state === 'image' ? (
          <img
            src={resolved.uri}
            alt={`${slot} texture`}
            data-testid={`map-image-${slot}`}
            className="w-10 h-10 rounded border border-forge-border/60 object-cover"
          />
        ) : (
          <div
            data-testid={`map-fallback-${slot}`}
            className="w-10 h-10 rounded border border-dashed border-forge-yellow/70 bg-forge-yellow/10 flex items-center justify-center"
            title={resolved.reason}
          >
            <AlertTriangle size={12} className="text-forge-yellow" />
          </div>
        )}
        <div className="text-[7px] font-mono text-forge-text-muted mt-0.5 break-all" data-testid={`map-status-${slot}`}>
          {record?.status ?? 'missing'} · {record?.colorSpace ?? '—'}
          {resolved.state === 'fallback' ? ` · ${resolved.reason}` : ''}
        </div>
        <div className="text-[7px] font-mono text-forge-text-dim" data-testid={`map-license-${slot}`}>
          license: {record?.terms.license ?? 'unknown'}
        </div>
        <div className="text-[7px] font-mono text-forge-accent break-all" data-testid={`map-evidence-${slot}`}>
          evidence: {record?.terms.evidence ?? 'unknown'}
        </div>
      </div>
    </div>
  );
};

const AppearancePanel: React.FC<{ appearance: SurfaceAppearance }> = ({ appearance }) => (
  <div
    className="p-3 rounded-lg border border-forge-purple/40 bg-forge-purple/5"
    data-testid="appearance-panel"
  >
    <div className="flex items-center gap-1.5 mb-2">
      <Palette size={12} className="text-forge-purple" />
      <span className="text-[8px] font-mono tracking-wider text-forge-purple">
        APPEARANCE · SHADER ONLY
      </span>
    </div>
    <div className="space-y-1 text-[9px] font-mono">
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">appearance id</span>
        <span data-testid="appearance-id">{appearance.appearanceId}</span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">provider</span>
        <span data-testid="appearance-provider">{appearance.provider}</span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">package</span>
        <span data-testid="appearance-package">{appearance.packageId}</span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">revision</span>
        <span data-testid="appearance-revision">{appearance.revision}</span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">base color</span>
        <span data-testid="appearance-base-color">{appearance.baseColorHex ?? 'unknown'}</span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">roughness</span>
        <span data-testid="appearance-roughness">
          {appearance.roughness == null ? 'unknown' : appearance.roughness}
        </span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">metalness</span>
        <span data-testid="appearance-metalness">
          {appearance.metalness == null ? 'unknown' : appearance.metalness}
        </span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">normal convention</span>
        <span data-testid="appearance-normal-convention">{appearance.normalConvention}</span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">rights (view / redistribute)</span>
        <span data-testid="appearance-rights">
          {appearance.rights.view} / {appearance.rights.redistribute}
        </span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">eligible preview</span>
        <span data-testid="appearance-preview-eligible">{String(appearance.eligible.preview)}</span>
      </div>
      <div className="flex justify-between gap-2">
        <span className="text-forge-text-dim">source</span>
        <span data-testid="appearance-source" className="break-all text-right">
          {appearance.source ? `${appearance.source.url} @ ${appearance.source.sha ?? '?'}` : 'owned — no external source'}
        </span>
      </div>
    </div>
    <div className="mt-2 pt-2 border-t border-forge-purple/20">
      <div className="text-[8px] font-mono text-forge-text-muted mb-1">texture maps</div>
      {MAP_SLOTS.filter(slot => appearance.maps.some(m => m.slot === slot)).map(slot => (
        <MapRow key={slot} appearance={appearance} slot={slot} />
      ))}
    </div>
    {appearance.diagnostics.length > 0 && (
      <ul className="mt-2 space-y-0.5" data-testid="appearance-diagnostics">
        {appearance.diagnostics.map(d => (
          <li key={d} className="text-[7px] font-mono text-forge-yellow break-all">· {d}</li>
        ))}
      </ul>
    )}
  </div>
);

const EngineeringPanel: React.FC<{ controller: SurfaceSampleController }> = ({ controller }) => {
  const { material, mass, massText, materialId } = controller;
  return (
    <div
      className="p-3 rounded-lg border border-forge-accent/40 bg-forge-accent/5"
      data-testid="engineering-panel"
    >
      <div className="flex items-center gap-1.5 mb-2">
        <Wrench size={12} className="text-forge-accent" />
        <span className="text-[8px] font-mono tracking-wider text-forge-accent">
          ENGINEERING · MASS PROPERTIES
        </span>
      </div>
      <div className="flex flex-wrap gap-1 mb-2">
        {OFFERED_MATERIAL_IDS.map(id => (
          <button
            key={id}
            type="button"
            data-testid={`material-option-${id}`}
            aria-pressed={materialId === id}
            onClick={() => controller.selectMaterial(id)}
            className={`px-1.5 py-0.5 rounded text-[7px] font-mono border transition-all ${
              materialId === id
                ? 'border-forge-accent/60 bg-forge-accent/15 text-forge-accent'
                : 'border-forge-border/60 text-forge-text-muted hover:text-forge-text-dim'
            }`}
          >
            {id}
          </button>
        ))}
        <button
          type="button"
          data-testid="remove-material"
          onClick={controller.removeMaterial}
          className="px-1.5 py-0.5 rounded text-[7px] font-mono border border-forge-red/50 text-forge-red hover:bg-forge-red/10"
        >
          remove engineering material
        </button>
      </div>
      <div className="space-y-1 text-[9px] font-mono">
        <div className="flex justify-between gap-2">
          <span className="text-forge-text-dim">material id</span>
          <span data-testid="material-id">{material ? material.materialId : 'none'}</span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-forge-text-dim">material revision</span>
          <span data-testid="material-revision">{material ? material.revision : 'none'}</span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-forge-text-dim">density</span>
          <span data-testid="density">
            {material && material.density_kg_m3 !== null ? `${material.density_kg_m3} kg/m³` : 'unknown'}
          </span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-forge-text-dim">density provenance</span>
          <span data-testid="material-provenance" className="text-right break-all">
            {material ? `${material.provenance} · ${material.source}` : 'none'}
          </span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-forge-text-dim">cube edge</span>
          <span data-testid="cube-edge">{TEST_CUBE_EDGE_MM} mm</span>
        </div>
        <div className="flex justify-between gap-2 items-baseline">
          <span className="text-forge-text-dim">cube mass</span>
          <span
            data-testid="cube-mass"
            className={`text-[13px] font-bold ${mass.status === 'known' ? 'text-forge-green' : 'text-forge-yellow'}`}
          >
            {massText}
          </span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-forge-text-dim">mass status</span>
          <span data-testid="mass-status">{mass.status}</span>
        </div>
        {mass.status === 'unknown' && (
          <div className="text-[8px] text-forge-yellow" data-testid="mass-reason">
            {mass.reason}
          </div>
        )}
        {mass.status === 'known' && (
          <div className="text-[7px] text-forge-text-muted break-all" data-testid="mass-source">
            {mass.source}
          </div>
        )}
      </div>
    </div>
  );
};

const CubePreview: React.FC<{ edgeMm: number }> = ({ edgeMm }) => {
  const edgePx = edgeMm * PREVIEW_PX_PER_MM;
  const w = Math.round(edgePx * 1.8);
  const h = Math.round(edgePx * 1.6);
  const half = edgePx / 2;
  const depth = edgePx * 0.45;
  return (
    <div className="flex items-center gap-3" data-testid="cube-preview" data-edge-mm={edgeMm} data-px-per-mm={PREVIEW_PX_PER_MM}>
      <svg width={w} height={h} role="img" aria-label={`${edgeMm} mm test cube preview`}>
        <polygon
          points={`${half},0 ${w - depth / 2},${depth / 2} ${w / 2},${depth} ${depth / 2},${depth / 2}`}
          fill="#6a6a80"
        />
        <polygon
          points={`${depth / 2},${depth / 2} ${w / 2},${depth} ${w / 2},${h - half} ${depth / 2},${h - depth / 2}`}
          fill="#4a4a5e"
        />
        <polygon
          points={`${w / 2},${depth} ${w - depth / 2},${depth / 2} ${w - depth / 2},${h - depth - depth / 2} ${w / 2},${h - half}`}
          fill="#8f9196"
        />
        <line x1={depth / 2} y1={h - depth / 2} x2={depth / 2 + edgePx} y2={h - depth / 2} stroke="#ff3355" strokeWidth="1.5" />
        <line x1={depth / 2} y1={h - depth / 2} x2={depth / 2} y2={h - depth / 2 - edgePx} stroke="#00ff88" strokeWidth="1.5" />
        <line x1={depth / 2} y1={h - depth / 2} x2={depth / 2 - depth / 2} y2={h - depth / 2 + depth / 2} stroke="#00d4ff" strokeWidth="1.5" />
      </svg>
      <div className="text-[7px] font-mono text-forge-text-muted" data-testid="cube-scale">
        {edgeMm} mm edge · {PREVIEW_PX_PER_MM} px/mm · axes X red / Y green / Z cyan
      </div>
    </div>
  );
};

export const SurfaceSample: React.FC<{
  initialAppearanceId?: string;
  initialMaterialId?: string | null;
}> = ({ initialAppearanceId, initialMaterialId }) => {
  const controller = useSurfaceSample({
    appearanceId: initialAppearanceId,
    materialId: initialMaterialId,
  });
  const { appearance } = controller;

  return (
    <div className="rounded-lg border border-forge-border bg-forge-panel p-3" data-testid="surface-sample-root">
      <div className="flex items-center gap-2 mb-2">
        <Box size={12} className="text-forge-text-dim" />
        <span className="text-[9px] font-bold tracking-widest text-forge-text">SURFACE SAMPLE</span>
        <span className="text-[7px] font-mono px-1.5 py-0.5 rounded bg-forge-purple/15 text-forge-purple border border-forge-purple/30">
          appearance id stored separately from material + revision
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-[200px_1fr_1fr] gap-3">
        <div className="space-y-1" role="listbox" aria-label="surface samples">
          {SURFACE_SAMPLES.map(sample => (
            <button
              key={sample.appearanceId}
              type="button"
              role="option"
              aria-selected={sample.appearanceId === appearance.appearanceId}
              data-testid={`appearance-option-${sample.appearanceId}`}
              onClick={() => controller.selectAppearance(sample.appearanceId)}
              className={`w-full p-2 rounded border text-left transition-all ${
                sample.appearanceId === appearance.appearanceId
                  ? 'border-forge-purple/60 bg-forge-purple/10'
                  : 'border-forge-border/60 bg-forge-surface/30 hover:border-forge-purple/30'
              }`}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="text-[9px] font-semibold text-forge-text truncate">{sample.label}</span>
                {sample.appearanceId === appearance.appearanceId && (
                  <span className="text-[7px] text-forge-green" data-testid="selected-marker">●</span>
                )}
              </div>
              <div className="text-[7px] font-mono text-forge-text-muted">
                {sample.provider} · {sample.revision}
              </div>
            </button>
          ))}
          <div className="text-[7px] font-mono text-forge-text-muted pt-1">
            appearance selection never edits the engineering material
          </div>
        </div>

        <AppearancePanel appearance={appearance} />
        <EngineeringPanel controller={controller} />
      </div>

      <div className="mt-3 pt-3 border-t border-forge-border/60 flex flex-wrap items-center gap-4">
        <CubePreview edgeMm={TEST_CUBE_EDGE_MM} />
        {controller.binding.materialId && (
          <div className="text-[7px] font-mono text-forge-text-muted" data-testid="binding">
            bound: appearance {controller.binding.appearanceId} + material{' '}
            {controller.binding.materialId}@{controller.binding.materialRevision}
          </div>
        )}
      </div>

      {controller.diagnostic && (
        <div className="mt-2 text-[8px] font-mono text-forge-red" data-testid="diagnostic" role="alert">
          {controller.diagnostic}
        </div>
      )}
    </div>
  );
};

export default SurfaceSample;
