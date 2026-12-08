import React, { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { AlertTriangle, Loader2, Plus, RotateCcw, Ruler, Search } from 'lucide-react';
import {
  PARAMETRIC_CATEGORY_LABELS,
  PARAMETRIC_DEFINITIONS,
  defaultParametricConfig,
  getParametricDefinition,
  materialDensity,
  parametricDesignation,
  parametricEnvelope,
  validateParametricConfig,
  type ParameterDefinition,
  type ParametricCategory,
  type ParametricConfig,
  type ParametricValue,
} from './parametricComponents';
import { createParametricGeometry, geometryVolumeMm3 } from './parametricGeometry';
import { ViewportGuard } from '../viewport/ViewportGuard';

interface Props {
  onAdd: (config: ParametricConfig) => void;
  busy?: boolean;
  defaultKind?: ParametricConfig['kind'];
}

const GROUPS: ParameterDefinition['group'][] = ['Dimensions', 'Thread', 'Specifications'];

export const ParametricComponentPanel: React.FC<Props> = ({ onAdd, busy = false, defaultKind = 'hex-bolt' }) => {
  const [category, setCategory] = useState<ParametricCategory>('fasteners');
  const [kind, setKind] = useState<ParametricConfig['kind']>(defaultKind);
  const [config, setConfig] = useState<ParametricConfig>(() => defaultParametricConfig(defaultKind));
  const [search, setSearch] = useState('');
  const definition = getParametricDefinition(kind);
  const errors = useMemo(() => validateParametricConfig(config), [config]);
  const deferredConfig = useDeferredValue(config);
  const preview = useMemo(() => {
    if (validateParametricConfig(deferredConfig).length) return null;
    try {
      const geometry = createParametricGeometry(deferredConfig);
      return { geometry, volumeMm3: geometryVolumeMm3(geometry) };
    } catch {
      return null;
    }
  }, [deferredConfig]);
  useEffect(() => () => preview?.geometry.dispose(), [preview]);

  const chooseKind = (next: ParametricConfig['kind']) => {
    setKind(next);
    setCategory(getParametricDefinition(next).category);
    setConfig(defaultParametricConfig(next));
  };
  const updateValue = (parameter: ParameterDefinition, value: ParametricValue) => {
    setConfig(previous => {
      const values = { ...previous.values, [parameter.key]: value };
      // Once a dimension is hand-edited, do not imply that the complete part
      // still matches a catalogue standard.
      if (parameter.key !== 'standard' && parameter.group !== 'Specifications' && values.standard !== 'Custom') {
        values.standard = 'Custom';
      }
      return { kind: previous.kind, values };
    });
  };
  const applyPreset = (presetId: string) => {
    const preset = definition.presets?.find(item => item.id === presetId);
    if (!preset) return;
    setConfig(previous => ({ ...previous, values: { ...previous.values, ...preset.values } }));
  };
  const visible = PARAMETRIC_DEFINITIONS.filter(item => {
    const needle = search.trim().toLowerCase();
    return (!needle || `${item.name} ${item.description} ${item.family}`.toLowerCase().includes(needle))
      && (needle || item.category === category);
  });
  const envelope = parametricEnvelope(config);
  const massKg = preview ? preview.volumeMm3 * materialDensity(String(config.values.materialGrade)) / 1e9 : 0;

  return (
    <section className="border-b border-forge-border/50 pb-4" aria-labelledby="parametric-components-title">
      <div className="mb-2 flex items-center justify-between">
        <h3 id="parametric-components-title" className="flex items-center gap-1.5 font-mono text-[10px] font-bold tracking-widest text-forge-text-dim">
          <Ruler size={13} className="text-forge-accent" /> EDITABLE MECHANICAL PARTS
        </h3>
        <span className="font-mono text-[9px] text-forge-text-muted">{PARAMETRIC_DEFINITIONS.length} TYPES</span>
      </div>
      <p className="mb-2 font-mono text-[9px] leading-relaxed text-forge-text-muted">
        Metric fasteners and power-transmission parts. Every dimension remains editable after adding.
      </p>

      <label className="flex items-center gap-1.5 rounded border border-forge-border bg-forge-dark px-2 py-1.5">
        <Search size={11} className="text-forge-text-muted" />
        <input
          value={search}
          onChange={event => setSearch(event.target.value)}
          aria-label="Search editable components"
          placeholder="Bolts, nuts, shafts, bearings…"
          className="w-full bg-transparent font-mono text-[10px] text-forge-text outline-none placeholder:text-forge-text-muted"
        />
      </label>
      {!search && (
        <div className="mt-2 flex gap-1" role="group" aria-label="Editable component categories">
          {(Object.keys(PARAMETRIC_CATEGORY_LABELS) as ParametricCategory[]).map(item => (
            <button
              key={item}
              onClick={() => setCategory(item)}
              aria-pressed={category === item}
              className={`rounded border px-2 py-1 font-mono text-[8px] ${category === item ? 'border-forge-accent/50 bg-forge-accent/10 text-forge-accent' : 'border-forge-border text-forge-text-muted hover:text-forge-text'}`}
            >
              {PARAMETRIC_CATEGORY_LABELS[item].toUpperCase()}
            </button>
          ))}
        </div>
      )}
      <div className="mt-2 grid max-h-40 grid-cols-2 gap-1 overflow-y-auto pr-1" role="group" aria-label="Editable component types">
        {visible.map(item => (
          <button
            key={item.kind}
            onClick={() => chooseKind(item.kind)}
            aria-pressed={kind === item.kind}
            className={`rounded border px-2 py-1.5 text-left font-mono text-[9px] leading-tight ${kind === item.kind ? 'border-forge-accent/50 bg-forge-accent/10 text-forge-accent' : 'border-forge-border/50 bg-forge-surface/30 text-forge-text-muted hover:text-forge-text'}`}
          >
            {item.name}
          </button>
        ))}
        {visible.length === 0 && <p className="col-span-2 py-2 text-center font-mono text-[9px] text-forge-text-muted">No matching components.</p>}
      </div>

      <div className="mt-3 rounded border border-forge-border/60 bg-black/40">
        <div className="h-36 w-full overflow-hidden">
          {preview ? (
            <ViewportGuard featureName="Parametric component preview" hint="Specification controls and Add remain available.">
              <ParametricPreview geometry={preview.geometry} name={definition.name} />
            </ViewportGuard>
          ) : (
            <div className="flex h-full items-center justify-center px-3 text-center font-mono text-[9px] text-forge-text-muted">
              Correct the highlighted specifications to preview this component.
            </div>
          )}
        </div>
        <div className="border-t border-forge-border/40 px-2 py-1.5">
          <div className="truncate font-mono text-[9px] text-forge-text" title={parametricDesignation(config)}>{parametricDesignation(config)}</div>
          <div className="mt-0.5 flex justify-between font-mono text-[8px] text-forge-text-muted">
            <span>BOUNDS {envelope.x.toFixed(1)} × {envelope.y.toFixed(1)} × {envelope.z.toFixed(1)} mm</span>
            <span>EST. {massKg < 0.001 ? massKg.toExponential(2) : massKg.toFixed(3)} kg</span>
          </div>
        </div>
      </div>

      {definition.presets && definition.presets.length > 0 && (
        <label className="mt-3 block font-mono text-[9px] text-forge-text-muted">
          METRIC / STANDARD PRESET
          <select
            value={definition.presets.some(preset => Object.entries(preset.values).every(([key, value]) => config.values[key] === value)) ? definition.presets.find(preset => Object.entries(preset.values).every(([key, value]) => config.values[key] === value))!.id : ''}
            onChange={event => applyPreset(event.target.value)}
            className="mt-1 w-full rounded border border-forge-border bg-forge-dark p-1.5 text-[10px] text-forge-text outline-none focus:border-forge-accent"
          >
            <option value="">Custom dimensions</option>
            {definition.presets.map(preset => <option key={preset.id} value={preset.id}>{preset.label}</option>)}
          </select>
        </label>
      )}

      <div className="mt-3 space-y-2">
        {GROUPS.map(group => {
          const parameters = definition.parameters.filter(parameter => parameter.group === group);
          if (!parameters.length) return null;
          return (
            <details key={group} open={group === 'Dimensions'} className="rounded border border-forge-border/40 bg-forge-surface/20 p-2">
              <summary className="cursor-pointer font-mono text-[9px] font-bold tracking-wider text-forge-text-dim">{group.toUpperCase()}</summary>
              <div className="mt-2 space-y-2">
                {parameters.map(parameter => (
                  <ParameterInput key={parameter.key} parameter={parameter} value={config.values[parameter.key]} onChange={value => updateValue(parameter, value)} />
                ))}
              </div>
            </details>
          );
        })}
      </div>

      {errors.length > 0 && (
        <div role="alert" className="mt-2 rounded border border-forge-red/40 bg-forge-red/10 p-2 font-mono text-[8px] leading-relaxed text-forge-red">
          <p className="mb-1 flex items-center gap-1 font-bold"><AlertTriangle size={10} /> CHECK SPECIFICATIONS</p>
          {errors.slice(0, 4).map(error => <p key={error}>{error}</p>)}
          {errors.length > 4 && <p>+{errors.length - 4} more issues</p>}
        </div>
      )}
      <p className="mt-2 font-mono text-[8px] leading-relaxed text-forge-text-muted">
        {definition.description} Thread ridges and gear teeth are visual approximations, not manufacturing-certified geometry. Standards and fits are references only.
      </p>
      <div className="mt-2 flex gap-1">
        <button
          onClick={() => onAdd({ kind: config.kind, values: { ...config.values } })}
          disabled={busy || errors.length > 0}
          aria-label={`Add ${definition.name} to scene`}
          className="flex flex-1 items-center justify-center gap-1 rounded border border-forge-green/40 bg-forge-green/15 px-2 py-1.5 font-mono text-[9px] font-bold text-forge-green hover:bg-forge-green/25 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy ? <Loader2 size={11} className="animate-spin" /> : <Plus size={11} />} ADD TO SCENE
        </button>
        <button
          onClick={() => setConfig(defaultParametricConfig(kind))}
          title="Reset specifications"
          aria-label={`Reset ${definition.name} specifications`}
          className="rounded border border-forge-border px-2 text-forge-text-muted hover:text-forge-text"
        >
          <RotateCcw size={11} />
        </button>
      </div>
    </section>
  );
};

export const ParameterInput: React.FC<{
  parameter: ParameterDefinition;
  value: ParametricValue | undefined;
  onChange: (value: ParametricValue) => void;
}> = ({ parameter, value, onChange }) => {
  const inputClass = 'w-[112px] rounded border border-forge-border bg-forge-dark px-1.5 py-1 text-right font-mono text-[10px] text-forge-text outline-none focus:border-forge-accent';
  return (
    <label className="block font-mono text-[9px] text-forge-text-muted" title={parameter.help}>
      <span className="mb-1 flex items-center justify-between gap-2">
        <span>{parameter.label}</span>
        {parameter.unit && <span className="text-[8px] text-forge-text-muted/70">{parameter.unit}</span>}
      </span>
      {parameter.type === 'number' ? (
        <input
          type="number"
          aria-label={parameter.label}
          min={parameter.min}
          max={parameter.max}
          step={parameter.step}
          value={typeof value === 'number' && Number.isFinite(value) ? value : ''}
          onChange={event => onChange(event.target.value === '' ? Number.NaN : Number(event.target.value))}
          className={`${inputClass} text-left`}
        />
      ) : parameter.type === 'select' ? (
        <select aria-label={parameter.label} value={String(value ?? '')} onChange={event => onChange(event.target.value)} className={`${inputClass} text-left`}>
          {parameter.options?.map(option => <option key={option} value={option}>{option}</option>)}
        </select>
      ) : (
        <span className="flex items-center justify-between rounded border border-forge-border/50 bg-forge-dark/40 px-2 py-1.5">
          <span className="text-[9px] text-forge-text">{value ? 'Enabled' : 'Disabled'}</span>
          <input type="checkbox" aria-label={parameter.label} checked={Boolean(value)} onChange={event => onChange(event.target.checked)} className="accent-forge-accent" />
        </span>
      )}
    </label>
  );
};

const ParametricPreview: React.FC<{ geometry: THREE.BufferGeometry; name: string }> = ({ geometry, name }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true });
    } catch {
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    container.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#0b0e13');
    const camera = new THREE.PerspectiveCamera(40, container.clientWidth / Math.max(1, container.clientHeight), 0.001, 10000);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.enablePan = false;
    scene.add(new THREE.AmbientLight(0xd5e4f4, 1.7));
    const key = new THREE.DirectionalLight(0xffffff, 2.8);
    key.position.set(2, 4, 3);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x66ccff, 1.5);
    rim.position.set(-3, 1, -2);
    scene.add(rim);
    const material = new THREE.MeshStandardMaterial({ color: '#9dc6d9', metalness: 0.55, roughness: 0.32 });
    const mesh = new THREE.Mesh(geometry, material);
    scene.add(mesh);
    geometry.computeBoundingBox();
    const size = geometry.boundingBox!.getSize(new THREE.Vector3());
    const radius = Math.max(size.x, size.y, size.z);
    const grid = new THREE.GridHelper(radius * 2.5, 12, 0x315466, 0x1d2933);
    scene.add(grid);
    camera.position.set(radius * 1.25, radius * 0.9, radius * 1.4);
    camera.near = radius / 100;
    camera.far = radius * 30;
    camera.updateProjectionMatrix();
    controls.target.set(0, size.y / 2, 0);
    controls.update();
    renderer.setAnimationLoop(() => {
      controls.update();
      renderer.render(scene, camera);
    });
    const observer = new ResizeObserver(() => {
      if (!container.clientWidth || !container.clientHeight) return;
      camera.aspect = container.clientWidth / container.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(container.clientWidth, container.clientHeight);
    });
    observer.observe(container);
    return () => {
      observer.disconnect();
      renderer.setAnimationLoop(null);
      controls.dispose();
      material.dispose();
      renderer.dispose();
      if (renderer.domElement.parentElement === container) container.removeChild(renderer.domElement);
    };
  }, [geometry, name]);
  return <div ref={containerRef} className="h-full w-full" aria-label={`3D preview of ${name}`} />;
};
