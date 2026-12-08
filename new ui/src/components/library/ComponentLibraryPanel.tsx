import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { Box, Loader2, Plus, Search } from 'lucide-react';
import {
  COMPONENT_LIBRARY,
  FAMILY_LABELS,
  LIBRARY_CATEGORIES,
  LIBRARY_CATEGORY_LABELS,
  librarySizeLabel,
  type LibraryCategory,
  type LibraryModel,
} from './componentLibrary';
import { geometryInMillimetres, loadLibraryGeometry } from './modelLoader';
import { ViewportGuard } from '../viewport/ViewportGuard';

interface Props {
  onAdd: (model: LibraryModel) => void;
  busyId?: string | null;
}

export const ComponentLibraryPanel: React.FC<Props> = ({ onAdd, busyId }) => {
  const [category, setCategory] = useState<LibraryCategory>('mechanical');
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<LibraryModel>(COMPONENT_LIBRARY[0]);

  const models = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return COMPONENT_LIBRARY.filter(model =>
      model.category === category && (!needle ||
        model.name.toLowerCase().includes(needle) ||
        model.family.toLowerCase().includes(needle) ||
        model.designation?.toLowerCase().includes(needle) ||
        model.tags?.some(tag => tag.toLowerCase().includes(needle)) ||
        model.description.toLowerCase().includes(needle)),
    );
  }, [category, search]);

  useEffect(() => {
    if (models.length > 0 && !models.some(model => model.id === selected.id)) setSelected(models[0]);
  }, [models, selected.id]);

  return (
    <section className="border-b border-forge-border/50 pb-4" aria-labelledby="component-library-title">
      <div className="flex items-center justify-between mb-2">
        <h3 id="component-library-title" className="text-[10px] font-bold tracking-widest text-forge-text-dim flex items-center gap-1.5">
          <Box size={13} className="text-forge-accent" /> 3D COMPONENT LIBRARY
        </h3>
        <span className="text-[9px] font-mono text-forge-text-muted">{COMPONENT_LIBRARY.length} MODELS</span>
      </div>

      <label className="flex items-center gap-1.5 rounded border border-forge-border bg-forge-dark px-2 py-1.5">
        <Search size={11} className="text-forge-text-muted" />
        <input
          value={search}
          onChange={event => setSearch(event.target.value)}
          aria-label="Search 3D components"
          placeholder="Search 3D components"
          className="w-full bg-transparent font-mono text-[10px] text-forge-text outline-none placeholder:text-forge-text-muted"
        />
      </label>

      <div className="flex flex-wrap gap-1 mt-2" role="group" aria-label="3D component categories">
        {LIBRARY_CATEGORIES.map(item => (
          <button
            key={item}
            onClick={() => setCategory(item)}
            aria-pressed={category === item}
            className={`rounded border px-2 py-1 font-mono text-[8px] transition-colors ${
              category === item
                ? 'border-forge-accent/50 bg-forge-accent/10 text-forge-accent'
                : 'border-forge-border text-forge-text-muted hover:text-forge-text'
            }`}
          >
            {LIBRARY_CATEGORY_LABELS[item].toUpperCase()}
          </button>
        ))}
      </div>

      <div className="mt-2 overflow-hidden rounded border border-forge-border/60 bg-black/40">
        <ViewportGuard featureName="3D component preview" hint="The component list and Add buttons remain available.">
          <ModelPreview model={selected} />
        </ViewportGuard>
        <div className="flex items-center justify-between border-t border-forge-border/40 px-2 py-1">
          <span className="truncate font-mono text-[9px] text-forge-text">{selected.name}</span>
          <span className="ml-2 shrink-0 font-mono text-[8px] text-forge-purple">{selected.format.toUpperCase()}</span>
        </div>
      </div>

      <div className="mt-2 max-h-64 space-y-1.5 overflow-y-auto pr-1">
        {models.length === 0 && <p className="py-3 text-center font-mono text-[10px] text-forge-text-muted">No models match.</p>}
        {models.map(model => (
          <div
            key={model.id}
            className={`rounded border p-2 transition-colors ${selected.id === model.id ? 'border-forge-accent/50 bg-forge-accent/5' : 'border-forge-border/50 bg-forge-surface/30'}`}
          >
            <button onClick={() => setSelected(model)} className="block w-full text-left">
              <div className="truncate font-mono text-[10px] text-forge-text">{model.name}</div>
              <div className="mt-0.5 font-mono text-[8px] text-forge-text-muted">
                {FAMILY_LABELS[model.family] ?? model.family} · {librarySizeLabel(model)}
              </div>
            </button>
            <div className="mt-1.5 flex items-center justify-between gap-2">
              <span className="font-mono text-[8px] text-forge-text-muted">{model.source.license}</span>
              <button
                onClick={() => onAdd(model)}
                disabled={busyId === model.id}
                aria-label={`Add ${model.name} to scene`}
                className="flex shrink-0 items-center gap-1 rounded border border-forge-green/40 bg-forge-green/15 px-2 py-0.5 font-mono text-[9px] text-forge-green hover:bg-forge-green/25 disabled:opacity-50"
              >
                {busyId === model.id ? <Loader2 size={10} className="animate-spin" /> : <Plus size={10} />} ADD
              </button>
            </div>
          </div>
        ))}
      </div>

      <details className="mt-2 rounded border border-forge-border/40 bg-forge-surface/20 p-2">
        <summary className="cursor-pointer font-mono text-[9px] text-forge-text-muted">Source &amp; limitations</summary>
        <div className="mt-1.5 space-y-1 font-mono text-[8px] leading-relaxed text-forge-text-dim">
          <p className="break-all">SOURCE: {selected.source.path}</p>
          {selected.source.repository && (
            <p className="break-all">REVISION: {selected.source.repository.revision}</p>
          )}
          {selected.source.dataset && (
            <p className="break-all">DATASET: {selected.source.dataset.id}</p>
          )}
          <p>
            LICENSE: {selected.source.license}
            {selected.source.licenseFile && (
              <a
                className="ml-1 text-forge-accent underline"
                href={`/models/workshop/${selected.source.licenseFile}`}
                target="_blank"
                rel="noreferrer"
                aria-label="View license"
              >
                VIEW
              </a>
            )}
          </p>
          {selected.source.attributionFile && (
            <p>
              ATTRIBUTION:
              <a
                className="ml-1 text-forge-accent underline"
                href={`/models/workshop/${selected.source.attributionFile}`}
                target="_blank"
                rel="noreferrer"
                aria-label="View attribution"
              >
                VIEW
              </a>
            </p>
          )}
          <p className="break-all">SHA-256: {selected.sha256}</p>
          <p>{selected.notes}</p>
        </div>
      </details>
    </section>
  );
};

const ModelPreview: React.FC<{ model: LibraryModel }> = ({ model }) => {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    let cancelled = false;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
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
    const camera = new THREE.PerspectiveCamera(45, container.clientWidth / Math.max(1, container.clientHeight), 0.001, 1000);
    camera.position.set(2, 1.5, 2.5);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.enablePan = false;
    scene.add(new THREE.AmbientLight(0xc8d8f0, 1.4));
    const key = new THREE.DirectionalLight(0xffffff, 2.4);
    key.position.set(3, 5, 4);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x66ccff, 1.2);
    rim.position.set(-3, 2, -2);
    scene.add(rim);

    let mesh: THREE.Mesh | null = null;
    void loadLibraryGeometry(model).then(source => {
      if (cancelled) {
        source.dispose();
        return;
      }
      const geometry = geometryInMillimetres(model, source);
      geometry.computeBoundingBox();
      const size = geometry.boundingBox!.getSize(new THREE.Vector3());
      const radius = Math.max(size.x, size.y, size.z);
      const material = new THREE.MeshStandardMaterial({ color: '#8fc7dc', metalness: 0.35, roughness: 0.45 });
      mesh = new THREE.Mesh(geometry, material);
      scene.add(mesh);
      const grid = new THREE.GridHelper(radius * 2.5, 12, 0x315466, 0x1d2933);
      scene.add(grid);
      camera.position.set(radius * 1.25, radius * 0.9, radius * 1.45);
      camera.near = radius / 100;
      camera.far = radius * 30;
      camera.updateProjectionMatrix();
      controls.target.set(0, size.y / 2, 0);
      controls.update();
    }).catch(() => {
      // The surrounding library still reports load failures when adding. A
      // preview failure must not make the component list unusable.
    });

    renderer.setAnimationLoop(() => {
      controls.update();
      renderer.render(scene, camera);
    });
    const observer = new ResizeObserver(() => {
      if (container.clientWidth === 0 || container.clientHeight === 0) return;
      camera.aspect = container.clientWidth / container.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(container.clientWidth, container.clientHeight);
    });
    observer.observe(container);

    return () => {
      cancelled = true;
      observer.disconnect();
      renderer.setAnimationLoop(null);
      controls.dispose();
      scene.traverse(object => {
        if (object instanceof THREE.Mesh || object instanceof THREE.LineSegments) {
          object.geometry.dispose();
          const materials = Array.isArray(object.material) ? object.material : [object.material];
          materials.forEach(material => material.dispose());
        }
      });
      renderer.dispose();
      if (renderer.domElement.parentElement === container) container.removeChild(renderer.domElement);
    };
  }, [model]);

  return <div ref={containerRef} className="h-40 w-full" aria-label={`3D preview of ${model.name}`} />;
};
