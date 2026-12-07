/**
 * CadWorkbench — parametric part workbench backed by the real CAD kernel.
 *
 * Assembly strategy (no kernel/UI code written from scratch):
 *   - Geometry: /api/cad/* -> cad_service (OpenCascade OCP or manifold3d+trimesh)
 *   - 3D preview: three.js + STLLoader pattern reused from new ui GeometryWorkspace
 *   - Material densities: bundled knowledge base (offline/materials.ts)
 */
import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { getMaterialById } from '../offline/materials';
import { materialCatalog } from '../workshop/structuralAssembly';

type Kind = 'box' | 'cylinder' | 'sphere' | 'tube' | 'sketch' | 'boolean';

const KINDS: { id: Kind; label: string }[] = [
  { id: 'box', label: 'Box' },
  { id: 'cylinder', label: 'Cylinder' },
  { id: 'sphere', label: 'Sphere' },
  { id: 'tube', label: 'Tube' },
  { id: 'sketch', label: 'Sketch extrude' },
  { id: 'boolean', label: 'Boolean' },
];

const DEFAULT_MATERIAL = 'MAT-STEEL-STRUCT';

function parsePoints(text: string): number[][] {
  return text
    .split(';')
    .map(s => s.trim())
    .filter(Boolean)
    .map(s => s.split(',').map(Number))
    .filter(p => p.length >= 2 && p.every(n => Number.isFinite(n)));
}

function parseHoles(text: string): { center: number[]; radius: number }[] {
  return text
    .split(';')
    .map(s => s.trim())
    .filter(Boolean)
    .map(s => s.split(',').map(Number))
    .filter(p => p.length >= 3 && p.every(n => Number.isFinite(n)))
    .map(p => ({ center: [p[0], p[1]], radius: p[2] }));
}

const chip =
  'rounded-md border border-white/10 bg-black/55 px-2.5 py-1.5 text-[11px] leading-tight text-slate-200 backdrop-blur';
const field =
  'w-full rounded bg-slate-800/80 px-2 py-1 text-[12px] text-slate-100 outline-none focus:ring-1 focus:ring-cyan-400/50';
const label = 'text-[10px] uppercase tracking-wide text-slate-400';

export default function CadWorkbench() {
  const mountRef = useRef<HTMLDivElement>(null);
  const threeRef = useRef<{
    renderer: THREE.WebGLRenderer;
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    controls: OrbitControls;
    current: THREE.Object3D | null;
  } | null>(null);

  const [kind, setKind] = useState<Kind>('box');
  const [dims, setDims] = useState<Record<string, number>>({
    length: 60, width: 40, height: 12, radius: 10, outer_radius: 16, inner_radius: 7,
  });
  const [sketchPts, setSketchPts] = useState('0,0; 60,0; 60,40; 0,40');
  const [sketchHoles, setSketchHoles] = useState('30,20,6');
  const [boolOp, setBoolOp] = useState<'fuse' | 'cut' | 'intersect'>('cut');
  const [materialId, setMaterialId] = useState(DEFAULT_MATERIAL);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [props, setProps] = useState<Record<string, any> | null>(null);
  const [kernel, setKernel] = useState<{ kernel: string; step_capable: boolean } | null>(null);
  const [partName, setPartName] = useState('szm-part');
  const [dfm, setDfm] = useState<Record<string, any> | null>(null);
  const [cam, setCam] = useState<Record<string, any> | null>(null);
  const [dfmBusy, setDfmBusy] = useState(false);
  const [camBusy, setCamBusy] = useState(false);
  const [mfgErr, setMfgErr] = useState<string | null>(null);
  const [documents, setDocuments] = useState<Record<string, any>[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState('');
  const [documentRevision, setDocumentRevision] = useState(0);
  const [documentBusy, setDocumentBusy] = useState(false);
  const [documentMessage, setDocumentMessage] = useState<string | null>(null);
  const [loadedSpec, setLoadedSpec] = useState<Record<string, unknown> | null>(null);
  const [loadedDocumentId, setLoadedDocumentId] = useState('');
  const [aiBusy, setAiBusy] = useState(false);
  const [aiErr, setAiErr] = useState<string | null>(null);
  const [aiPlan, setAiPlan] = useState<{
    success: boolean;
    reward: number;
    chosen: string;
    justification: string;
    confidence: number;
    steps: string[];
    thicknessMm: number | null;
    episodeId: string;
  } | null>(null);
  const [aiProblem, setAiProblem] = useState(
    'Design a rectangular bracket plate 60mm long for a 300kg static load'
  );
  const catalog = materialCatalog().slice(0, 10);

  const setDim = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setLoadedSpec(null);
    setDims(d => ({ ...d, [k]: Number(e.target.value) }));
  };

  function specFor(): Record<string, unknown> {
    if (loadedSpec) return loadedSpec;
    switch (kind) {
      case 'box':
        return { kind: 'box', length: dims.length, width: dims.width, height: dims.height };
      case 'cylinder':
        return { kind: 'cylinder', radius: dims.radius, height: dims.height };
      case 'sphere':
        return { kind: 'sphere', radius: dims.radius };
      case 'tube':
        return { kind: 'tube', outer_radius: dims.outer_radius, inner_radius: dims.inner_radius, height: dims.height };
      case 'sketch':
        return { kind: 'sketch', points: parsePoints(sketchPts), height: dims.height, holes: parseHoles(sketchHoles) };
      case 'boolean':
        return {
          kind: 'boolean',
          op: boolOp,
          a: { kind: 'box', length: dims.length, width: dims.width, height: dims.height },
          b: { kind: 'cylinder', radius: dims.radius, height: dims.height * 3 },
        };
    }
  }

  const refreshDocuments = async () => {
    try {
      const response = await fetch('/api/cad/documents');
      if (!response.ok) throw new Error(`document list HTTP ${response.status}`);
      const data = await response.json();
      setDocuments(Array.isArray(data.documents) ? data.documents : []);
    } catch (e) {
      setDocumentMessage(e instanceof Error ? e.message : String(e));
    }
  };

  const saveDocument = async () => {
    setDocumentBusy(true);
    setDocumentMessage(null);
    try {
      const material = getMaterialById(materialId);
      const body: Record<string, unknown> = {
        name: partName.trim() || 'CAD Part',
        spec: specFor(),
        material_id: materialId,
        density_kg_m3: material?.density_kg_m3,
      };
      const updating = Boolean(selectedDocumentId && documentRevision > 0);
      if (updating) body.expected_revision = documentRevision;
      const response = await fetch(
        updating ? `/api/cad/documents/${selectedDocumentId}` : '/api/cad/documents',
        {
          method: updating ? 'PUT' : 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify(body),
        }
      );
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(data?.detail ? String(data.detail) : `document save HTTP ${response.status}`);
      setSelectedDocumentId(data.id);
      setDocumentRevision(data.revision);
      setPartName(data.name);
      setLoadedSpec(data.spec);
      setLoadedDocumentId(data.id);
      setDocumentMessage(`Saved ${data.name} · revision ${data.revision}`);
      await refreshDocuments();
    } catch (e) {
      setDocumentMessage(e instanceof Error ? e.message : String(e));
    } finally {
      setDocumentBusy(false);
    }
  };

  const reopenDocument = async () => {
    if (!selectedDocumentId) return;
    setDocumentBusy(true);
    setDocumentMessage(null);
    try {
      const response = await fetch(`/api/cad/documents/${selectedDocumentId}`);
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(data?.detail ? String(data.detail) : `document load HTTP ${response.status}`);
      const saved = data.spec as Record<string, any>;
      setPartName(data.name);
      setMaterialId(data.material_id || DEFAULT_MATERIAL);
      setSelectedDocumentId(data.id);
      setDocumentRevision(data.revision);
      setLoadedSpec(saved);
      setLoadedDocumentId(data.id);
      if (['box', 'cylinder', 'sphere', 'tube', 'sketch', 'boolean'].includes(saved.kind)) {
        setKind(saved.kind as Kind);
      }
      if (saved.kind === 'box') setDims(d => ({ ...d, length: saved.length, width: saved.width, height: saved.height }));
      if (saved.kind === 'cylinder') setDims(d => ({ ...d, radius: saved.radius, height: saved.height }));
      if (saved.kind === 'sphere') setDims(d => ({ ...d, radius: saved.radius }));
      if (saved.kind === 'tube') setDims(d => ({ ...d, outer_radius: saved.outer_radius, inner_radius: saved.inner_radius, height: saved.height }));
      if (saved.kind === 'sketch') {
        setDims(d => ({ ...d, height: saved.height }));
        setSketchPts(saved.points.map((p: number[]) => p.join(',')).join('; '));
        setSketchHoles((saved.holes || []).map((h: { center: number[]; radius: number }) => [...h.center, h.radius].join(',')).join('; '));
      }
      if (saved.kind === 'boolean') setBoolOp(saved.op);
      await build(
        saved,
        { id: data.id, revision: data.revision },
        data.density_kg_m3 ?? getMaterialById(data.material_id || DEFAULT_MATERIAL)?.density_kg_m3,
      );
      setDocumentMessage(`Reopened ${data.name} · revision ${data.revision}; geometry recomputed from saved parameters`);
    } catch (e) {
      setDocumentMessage(e instanceof Error ? e.message : String(e));
    } finally {
      setDocumentBusy(false);
    }
  };

  useEffect(() => { void refreshDocuments(); }, []);

  // ---- three.js preview setup (one-time) ------------------------------------
  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b0f16);
    const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 5000);
    camera.position.set(90, 70, 110);
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    mount.appendChild(renderer.domElement);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    scene.add(new THREE.HemisphereLight(0xbfd4ff, 0x20242c, 0.9));
    const key = new THREE.DirectionalLight(0xffffff, 1.5);
    key.position.set(120, 200, 150);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x88aaff, 0.6);
    rim.position.set(-150, 60, -120);
    scene.add(rim);
    const grid = new THREE.GridHelper(400, 40, 0x2a3550, 0x1a2233);
    scene.add(grid);

    const resize = () => {
      const r = mount.getBoundingClientRect();
      const w = Math.max(1, Math.floor(r.width));
      const h = Math.max(1, Math.floor(r.height));
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = `${w}px`;
      renderer.domElement.style.height = `${h}px`;
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(mount);

    let frame = 0;
    const animate = () => {
      frame = requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    threeRef.current = { renderer, scene, camera, controls, current: null };
    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      controls.dispose();
      renderer.dispose();
      if (renderer.domElement.parentElement === mount) mount.removeChild(renderer.domElement);
      threeRef.current = null;
    };
  }, []);

  // ---- kernel probe ----------------------------------------------------------
  useEffect(() => {
    fetch('/api/cad/health')
      .then(r => (r.ok ? r.json() : null))
      .then(j => j && setKernel({ kernel: j.kernel, step_capable: j.step_capable }))
      .catch(() => setKernel(null));
  }, []);

  function fitCameraToObject(obj: THREE.Object3D) {
    const t = threeRef.current;
    if (!t) return;
    const box = new THREE.Box3().setFromObject(obj);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3()).length() || 50;
    t.controls.target.copy(center);
    const dir = new THREE.Vector3(1, 0.75, 1.15).normalize();
    t.camera.position.copy(center).add(dir.multiplyScalar(size * 1.5));
    t.camera.near = Math.max(size / 100, 0.1);
    t.camera.far = size * 20;
    t.camera.updateProjectionMatrix();
  }

  function loadMeshFromSTL(buffer: ArrayBuffer) {
    const t = threeRef.current;
    if (!t) return;
    if (t.current) {
      t.scene.remove(t.current);
      t.current.traverse(o => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        const mat = m.material as THREE.Material | THREE.Material[] | undefined;
        if (Array.isArray(mat)) mat.forEach(x => x.dispose());
        else mat?.dispose();
      });
      t.current = null;
    }
    // STLLoader pattern reused from new ui GeometryWorkspace
    const geometry = new STLLoader().parse(buffer);
    geometry.computeVertexNormals();
    const mesh = new THREE.Mesh(
      geometry,
      new THREE.MeshStandardMaterial({ color: 0x9fb0c0, metalness: 0.75, roughness: 0.35 })
    );
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(geometry, 18),
      new THREE.LineBasicMaterial({ color: 0x00d4ff, transparent: true, opacity: 0.35 })
    );
    const group = new THREE.Group();
    group.add(mesh);
    group.add(edges);
    t.scene.add(group);
    t.current = group;
    fitCameraToObject(group);
  }

  const build = async (
    specOverride?: Record<string, unknown>,
    documentRef?: { id: string; revision: number },
    densityOverride?: number,
  ) => {
    setBusy(true);
    setErr(null);
    try {
      const spec = specOverride ?? specFor();
      const density = densityOverride ?? getMaterialById(materialId)?.density_kg_m3;
      const post = (url: string, body: unknown) =>
        fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
      const meshDocument = documentRef ?? (
        selectedDocumentId && loadedDocumentId === selectedDocumentId && loadedSpec
          ? { id: selectedDocumentId, revision: documentRevision }
          : undefined
      );
      const stlRequest = meshDocument
        ? fetch(`/api/cad/documents/${meshDocument.id}/mesh?expected_revision=${meshDocument.revision}`, { method: 'POST' })
        : post('/api/cad/export', { spec, format: 'stl' });
      const [mpRes, stlRes] = await Promise.all([
        post('/api/cad/mass-properties', { spec, density_kg_m3: density }),
        stlRequest,
      ]);
      if (!mpRes.ok) {
        const j = await mpRes.json().catch(() => null);
        throw new Error(j?.detail ? JSON.stringify(j.detail) : `mass-properties HTTP ${mpRes.status}`);
      }
      if (!stlRes.ok) throw new Error(`STL export HTTP ${stlRes.status}`);
      const propsJson = (await mpRes.json()) as Record<string, any>;
      setProps(propsJson);
      loadMeshFromSTL(await stlRes.arrayBuffer());
      return propsJson;
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
      return null;
    } finally {
      setBusy(false);
    }
  };

  const downloadStep = async () => {
    setErr(null);
    try {
      const res = await fetch('/api/cad/export', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ spec: specFor(), format: 'step' }),
      });
      if (!res.ok) {
        const j = await res.json().catch(() => null);
        throw new Error(j?.detail ? String(j.detail) : `STEP HTTP ${res.status}`);
      }
      const blob = await res.blob();
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'szm-part.step';
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  // ---- DFM & CAM via ai_service (proxied through :8000) --------------------
  const postMfg = async (url: string, body: unknown) => {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body),
    });
    const j = await res.json().catch(() => null);
    if (!res.ok) throw new Error(j?.detail ? JSON.stringify(j.detail).slice(0, 200) : `HTTP ${res.status}`);
    return j;
  };

  const runDFM = async (p?: Record<string, any> | null) => {
    const useProps = p ?? props;
    if (!useProps) return;
    setDfmBusy(true);
    setMfgErr(null);
    try {
      const size: number[] = useProps.bounding_box_mm?.size ?? [10, 10, 10];
      // validator expects metres (thickness default 0.05 == 50 mm)
      const m = size.map(v => Math.max(v, 0.1) / 1000);
      setDfm(
        await postMfg('/api/manufacturability/validate', {
          component_name: partName || 'szm-part',
          parameters: { thickness: Math.min(m[0], m[1], m[2]), length: m[0], width: m[1], height: m[2] },
          process: 'CNC',
        })
      );
    } catch (e) {
      setMfgErr(e instanceof Error ? e.message : String(e));
    } finally {
      setDfmBusy(false);
    }
  };

  const runCAM = async (p?: Record<string, any> | null) => {
    const useProps = p ?? props;
    if (!useProps) return;
    setCamBusy(true);
    setMfgErr(null);
    try {
      const size: number[] = useProps.bounding_box_mm?.size ?? [60, 40, 12];
      // generator's _bounds_mm expects metres by default (scales x1000 -> mm)
      setCam(
        await postMfg('/api/manufacturability/cnc-toolpath', {
          component_name: partName || 'szm-part',
          bounds: { length: size[0] / 1000, width: size[1] / 1000, height: size[2] / 1000 },
          operation: 'pocket',
          tool_diameter_mm: 10,
          stepdown_mm: 2,
        })
      );
    } catch (e) {
      setMfgErr(e instanceof Error ? e.message : String(e));
    } finally {
      setCamBusy(false);
    }
  };

  const downloadGcode = () => {
    if (!cam?.gcode) return;
    const blob = new Blob([cam.gcode], { type: 'text/plain' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${partName || 'szm-part'}.nc`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  // ---- one-click pipeline: AI episode -> kernel build -> DFM -> G-code ------
  const runAIPipeline = async () => {
    setAiBusy(true);
    setAiErr(null);
    setMfgErr(null);
    try {
      const plan = await postMfg('/api/ai/solve-design-problem', {
        problem_description: aiProblem || 'Design a rectangular bracket plate for static load',
        objectives: ['design_validity'],
      });
      const r = plan?.result ?? plan;
      const reasoning = (r?.reasoning ?? {}) as Record<string, any>;
      const chosen = String(reasoning.chosen_design ?? '');
      const m = /Thickness:\s*([0-9.]+)\s*m/i.exec(chosen);
      const thicknessMm = m ? Math.max(Math.round(Number(m[1]) * 1000), 1) : null;
      setAiPlan({
        success: Boolean(r?.success),
        reward: Number(r?.reward ?? 0),
        chosen,
        justification: String(reasoning.justification ?? ''),
        confidence: Number(reasoning.confidence ?? 0),
        steps: Array.isArray(reasoning.reasoning_steps) ? reasoning.reasoning_steps.map(String) : [],
        thicknessMm,
        episodeId: String(r?.episode_id ?? ''),
      });
      if (thicknessMm) {
        // apply the AI hypothesis to the part spec and chain the pipeline
        setLoadedSpec(null);
        setKind('box');
        setDims(d => ({ ...d, height: thicknessMm }));
        const spec = {
          kind: 'box',
          length: dims.length,
          width: dims.width,
          height: thicknessMm,
        };
        const built = await build(spec);
        if (built) {
          await runDFM(built);
          await runCAM(built);
        }
      }
    } catch (e) {
      setAiErr(e instanceof Error ? e.message : String(e));
    } finally {
      setAiBusy(false);
    }
  };

  const num = (k: string, text: string) => (
    <div>
      <div className={label}>{text}</div>
      <input type="number" className={field} value={dims[k]} onChange={setDim(k)} step="any" />
    </div>
  );

  return (
    <div className="flex h-full">
      {/* ---- left: spec builder ---- */}
      <div className="w-80 shrink-0 overflow-y-auto border-r border-white/10 bg-[#0d1219] p-3">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-[13px] font-semibold tracking-wide text-cyan-300">CAD WORKBENCH</h2>
          {kernel && (
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] ${kernel.kernel === 'opencascade' ? 'bg-emerald-900/70 text-emerald-200' : 'bg-amber-900/70 text-amber-200'}`}
              title={kernel.kernel === 'opencascade' ? 'Exact OpenCascade B-Rep path' : 'Mesh-only fallback; STEP and editable B-Rep operations are unavailable'}
            >
              {kernel.kernel === 'opencascade' ? 'OCCT B-Rep' : 'Mesh fallback only'}
            </span>
          )}
        </div>

        {kernel && kernel.kernel !== 'opencascade' && (
          <div className="mb-2 rounded border border-amber-500/30 bg-amber-950/30 p-2 text-[10px] leading-snug text-amber-200">
            Mesh-only mode is active. The preview and mesh measurements are not an editable B-Rep, STEP export is disabled, and no volumetric FEA mesh is available.
          </div>
        )}

        <div className="mb-2 grid grid-cols-3 gap-1">
          {KINDS.map(k => (
            <button
              key={k.id}
              onClick={() => { setLoadedSpec(null); setKind(k.id); }}
              className={`rounded px-1.5 py-1 text-[11px] ${
                kind === k.id ? 'bg-cyan-500/30 text-cyan-100' : 'bg-slate-800/70 text-slate-300 hover:bg-slate-700/70'
              }`}
            >
              {k.label}
            </button>
          ))}
        </div>

        <div className="mb-2 grid grid-cols-2 gap-2">
          {kind === 'box' && (<> {num('length', 'Length X')} {num('width', 'Width Y')} {num('height', 'Height Z')} </>)}
          {kind === 'cylinder' && (<> {num('radius', 'Radius')} {num('height', 'Height')} </>)}
          {kind === 'sphere' && num('radius', 'Radius')}
          {kind === 'tube' && (<> {num('outer_radius', 'Outer R')} {num('inner_radius', 'Inner R')} {num('height', 'Height')} </>)}
          {kind === 'boolean' && (<> {num('length', 'Box X')} {num('width', 'Box Y')} {num('height', 'Box Z')} {num('radius', 'Cyl R')} </>)}
          {kind === 'sketch' && num('height', 'Extrude height')}
        </div>

        {kind === 'boolean' && (
          <div className="mb-2">
            <div className={label}>Operation (box − / + cylinder)</div>
            <div className="mt-1 grid grid-cols-3 gap-1">
              {(['cut', 'fuse', 'intersect'] as const).map(op => (
                <button
                  key={op}
                  onClick={() => { setLoadedSpec(null); setBoolOp(op); }}
                  className={`rounded px-1.5 py-1 text-[11px] capitalize ${
                    boolOp === op ? 'bg-amber-500/30 text-amber-100' : 'bg-slate-800/70 text-slate-300'
                  }`}
                >
                  {op}
                </button>
              ))}
            </div>
          </div>
        )}

        {kind === 'sketch' && (
          <div className="mb-2 space-y-2">
            <div>
              <div className={label}>Polygon points (x,y; x,y; …)</div>
              <textarea className={`${field} h-16 font-mono`} value={sketchPts} onChange={e => { setLoadedSpec(null); setSketchPts(e.target.value); }} />
            </div>
            <div>
              <div className={label}>Holes (cx,cy,r; …)</div>
              <textarea className={`${field} h-10 font-mono`} value={sketchHoles} onChange={e => { setLoadedSpec(null); setSketchHoles(e.target.value); }} />
            </div>
          </div>
        )}

        <div className="mb-3">
          <div className={label}>Material (density for mass)</div>
          <select className={field} value={materialId} onChange={e => setMaterialId(e.target.value)}>
            {catalog.map(m => (
              <option key={m.id} value={m.id}>{m.label}</option>
            ))}
          </select>
        </div>

        <div className="mb-2 rounded border border-white/10 bg-black/20 p-2">
          <div className={label}>Parametric document · schema v1</div>
          <select
            className={`${field} mt-1`}
            aria-label="Saved CAD documents"
            value={selectedDocumentId}
            onChange={e => {
              const id = e.target.value;
              setSelectedDocumentId(id);
              const doc = documents.find(item => item.id === id);
              setDocumentRevision(doc?.revision ?? 0);
            }}
          >
            <option value="">New document</option>
            {documents.map(doc => <option key={doc.id} value={doc.id}>{doc.name} · r{doc.revision}</option>)}
          </select>
          <div className="mt-1 flex gap-1">
            <button
              onClick={saveDocument}
              disabled={documentBusy}
              className="flex-1 rounded bg-emerald-500/20 px-2 py-1 text-[10px] font-semibold text-emerald-100 disabled:opacity-40"
            >
              {documentBusy ? 'SAVING…' : selectedDocumentId ? 'SAVE REVISION' : 'SAVE NEW'}
            </button>
            <button
              onClick={reopenDocument}
              disabled={!selectedDocumentId || documentBusy}
              className="flex-1 rounded bg-slate-800 px-2 py-1 text-[10px] text-slate-200 disabled:opacity-40"
            >
              REOPEN + RECOMPUTE
            </button>
          </div>
          {documentMessage && <div className="mt-1 text-[10px] text-cyan-200">{documentMessage}</div>}
        </div>

        <div className="mb-2 flex gap-2">
          <button
            onClick={build}
            disabled={busy}
            className="flex-1 rounded bg-cyan-500/25 px-3 py-1.5 text-[12px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40"
          >
            {busy ? 'BUILDING…' : '⬢ BUILD PART'}
          </button>
          <button
            onClick={downloadStep}
            disabled={!kernel?.step_capable}
            title={kernel?.step_capable ? 'Download STEP (B-Rep)' : 'STEP needs the OpenCascade backend (system libGL)'}
            className="rounded bg-slate-800/70 px-3 py-1.5 text-[12px] text-slate-200 hover:bg-slate-700/70 disabled:opacity-40"
          >
            STEP
          </button>
        </div>

        {err && <div className="mb-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{err}</div>}

        {props && (
          <div className={`${chip} space-y-1 !bg-black/40`}>
            <div className="font-semibold text-cyan-300">Mass properties</div>
            <div>Volume: <span className="font-mono text-amber-200">{props.volume_mm3?.toLocaleString()} mm³</span></div>
            <div>Surface: <span className="font-mono">{props.surface_area_mm2?.toLocaleString()} mm²</span></div>
            {props.mass_kg !== undefined && (
              <div>Mass @ {(getMaterialById(materialId)?.name ?? materialId)}: <span className="font-mono text-emerald-300">{props.mass_kg} kg</span></div>
            )}
            <div>COM: <span className="font-mono">[{(props.center_of_mass_mm || []).map((v: number) => v.toFixed(1)).join(', ')}]</span> mm</div>
            <div>BBox: <span className="font-mono">[{(props.bounding_box_mm?.size || []).map((v: number) => v.toFixed(0)).join(' × ')}]</span></div>
            <div className="text-slate-400">
              {props.watertight ? 'watertight ✓' : 'not watertight'} · {props.triangles} triangles
            </div>
            <div className="text-amber-300">
              {props.geometry_representation === 'exact_brep' ? 'B-Rep measurements' : 'Mesh-derived measurement'} · FEA volume mesh: {props.fea_mesh?.valid_for_fea ? 'available' : 'not generated'}
            </div>
          </div>
        )}

        {/* ---- AI design pipeline ---- */}
        <div className="mt-3 border-t border-white/10 pt-3">
          <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-violet-300">
            ⚡ AI Design Pipeline
          </div>
          <textarea
            value={aiProblem}
            onChange={e => setAiProblem(e.target.value)}
            className={`${field} mb-1.5 h-12`}
            placeholder="Describe the design problem…"
          />
          <button
            onClick={runAIPipeline}
            disabled={aiBusy || busy}
            className="mb-2 w-full rounded bg-violet-500/25 px-3 py-1.5 text-[11px] font-semibold text-violet-100 hover:bg-violet-500/40 disabled:opacity-40"
          >
            {aiBusy ? 'RUNNING EPISODE…' : '⚡ AI DESIGN → BUILD → DFM → G-CODE'}
          </button>
          {aiErr && (
            <div className="mb-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{aiErr}</div>
          )}
          {aiPlan && (
            <div className={`${chip} mb-1 !bg-black/40`}>
              <div className="mb-1 flex items-center justify-between gap-1">
                <span className="font-semibold text-slate-200">Episode {aiPlan.episodeId}</span>
                <span className="flex gap-1">
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] ${
                      aiPlan.success ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/20 text-red-300'
                    }`}
                  >
                    {aiPlan.success ? 'SUCCESS' : 'FAILED'}
                  </span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                    reward {aiPlan.reward.toFixed(2)}
                  </span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                    conf {(aiPlan.confidence * 100).toFixed(0)}%
                  </span>
                </span>
              </div>
              <div className="text-[11px] text-slate-300">{aiPlan.chosen || '—'}</div>
              {aiPlan.justification && (
                <div className="text-[10px] italic text-slate-500">{aiPlan.justification}</div>
              )}
              {aiPlan.thicknessMm && (
                <div className="mt-1 text-[10px] text-violet-300">
                  Applied to spec: box height = {aiPlan.thicknessMm} mm → part rebuilt, DFM checked, toolpath generated
                </div>
              )}
              {aiPlan.steps.length > 0 && (
                <details className="mt-1">
                  <summary className="cursor-pointer text-[10px] text-slate-400">
                    reasoning trace ({aiPlan.steps.length})
                  </summary>
                  <ol className="mt-1 list-decimal space-y-0.5 pl-4 text-[10px] text-slate-400">
                    {aiPlan.steps.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ol>
                </details>
              )}
            </div>
          )}
        </div>

        {/* ---- DFM & CAM ---- */}
        <div className="mt-3 border-t border-white/10 pt-3">
          <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-amber-300">DFM &amp; CAM</div>
          <input
            value={partName}
            onChange={e => setPartName(e.target.value)}
            placeholder="part name"
            className={`${field} mb-1.5`}
          />
          <div className="mb-2 flex gap-2">
            <button
              onClick={runDFM}
              disabled={!props || dfmBusy}
              title={props ? 'Design-for-manufacturing check (ai_service)' : 'Build the part first'}
              className="flex-1 rounded bg-emerald-500/20 px-2 py-1.5 text-[11px] font-semibold text-emerald-100 hover:bg-emerald-500/35 disabled:opacity-40"
            >
              {dfmBusy ? 'CHECKING…' : '✓ DFM CHECK'}
            </button>
            <button
              onClick={runCAM}
              disabled={!props || camBusy}
              title={props ? 'Generate CNC pocket toolpath G-code' : 'Build the part first'}
              className="flex-1 rounded bg-amber-500/20 px-2 py-1.5 text-[11px] font-semibold text-amber-100 hover:bg-amber-500/35 disabled:opacity-40"
            >
              {camBusy ? 'MILLING…' : '⚙ TOOLPATH'}
            </button>
            <button
              onClick={downloadGcode}
              disabled={!cam?.gcode}
              className="rounded bg-slate-800/70 px-2 py-1.5 text-[11px] text-slate-200 hover:bg-slate-700/70 disabled:opacity-40"
            >
              ⬇ .nc
            </button>
          </div>
          {!props && <div className="mb-2 text-[10px] text-slate-500">Build the part first — DFM &amp; CAM use its bounding box.</div>}
          {mfgErr && <div className="mb-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{mfgErr}</div>}

          {dfm && (
            <div className={`${chip} mb-2 !bg-black/40`}>
              <div className="mb-1 flex items-center justify-between">
                <span className="font-semibold text-slate-200">DFM · {dfm.process}</span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] ${
                    dfm.is_valid ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/20 text-red-300'
                  }`}
                >
                  {dfm.is_valid ? 'VALID' : 'NOT VALID'}
                </span>
              </div>
              {((dfm.results || dfm.checks || []) as Record<string, string>[]).map((r, i: number) => (
                <div key={i} className="flex justify-between gap-2 text-[11px]">
                  <span className="shrink-0 text-slate-300">{r.check}</span>
                  <span
                    className={`text-right ${
                      r.result === 'PASS' ? 'text-emerald-300' : r.result === 'WARNING' ? 'text-amber-300' : 'text-red-300'
                    }`}
                  >
                    {r.result} · {r.value}
                  </span>
                </div>
              ))}
            </div>
          )}

          {cam && (
            <div className={`${chip} !bg-black/40`}>
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-200">CNC {cam.operation}</span>
                <span className="truncate rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300" title={cam.engine_used}>
                  {cam.engine_used}
                </span>
              </div>
              <div className="mb-1 text-[11px] text-slate-300">
                cut <span className="font-mono text-cyan-300">{cam.metrics?.cut_length_mm?.toFixed(0)} mm</span> ·{' '}
                passes <span className="font-mono">{cam.metrics?.passes}</span> · est{' '}
                <span className="font-mono">{cam.metrics?.estimated_cycle_time_min} min</span>
              </div>
              {(cam.warnings || []).length > 0 && (
                <div className="mb-1 text-[10px] text-amber-300">{(cam.warnings as string[]).join(' · ')}</div>
              )}
              <pre className="max-h-40 overflow-auto rounded bg-black/60 p-2 font-mono text-[10px] leading-tight text-emerald-200">
                {String(cam.gcode || '').split('\n').slice(0, 60).join('\n')}
              </pre>
              <div className="mt-1 text-[10px] text-slate-500">
                {cam.metrics?.line_count} lines total — download for the full program
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ---- right: 3D preview ---- */}
      <div className="relative flex-1">
        <div ref={mountRef} className="h-full w-full" />
        <div className={`${chip} pointer-events-none absolute left-3 top-3`}>
          Live kernel preview — orbit/zoom · STL tessellation of the built solid
        </div>
      </div>
    </div>
  );
}
