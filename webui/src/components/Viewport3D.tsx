/**
 * Viewport3D — real WebGL viewport (three.js) for the SZM Forge dashboard.
 *
 * Assembly strategy: this component is glue only. All heavy lifting is reused
 * existing code transplanted into this app:
 *   - three.js (MIT, npm)                        -> renderer/scene/controls
 *   - new ui/src/workshop/structuralAssembly.ts  -> preset kits (table/chair/ladder)
 *   - new ui/src/offline/structuralSolver.ts     -> beam/rod stress solver
 *   - new ui/src/offline/materials.ts            -> bundled knowledge-base materials
 *   - new ui/src/utils/viewportFurniture3d.ts    -> stress colormap (stressToRgb)
 *   - new ui/src/components/ViewportThree.tsx    -> heatmap GLSL (thermal mode)
 *
 * Keeps the original props contract: { mode } so App.tsx is untouched.
 */
import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import {
  presetTable,
  presetChair,
  presetLadder,
  materialCatalog,
  type StructuralMember,
} from '../workshop/structuralAssembly';
import { solveStructural } from '../offline/structuralSolver';
import { getMaterialById } from '../offline/materials';
import { stressToRgb } from '../utils/viewportFurniture3d';

type ViewMode = 'geometry' | 'stress' | 'thermal' | 'electrical' | 'twin' | 'manufacturing';

interface Viewport3DProps {
  mode: ViewMode;
}

interface MemberVisual {
  mesh: THREE.Mesh;
  member: StructuralMember;
  stress: ReturnType<typeof solveStructural>['parts'][number] | undefined;
  baseColor: THREE.Color;
}

interface HoverInfo {
  name: string;
  stress_MPa: number;
  ratio: number;
  status: string;
  material: string;
  x: number;
  y: number;
}

const PRESETS = {
  table: { label: 'Workbench Table', build: presetTable },
  chair: { label: 'Chair Frame', build: presetChair },
  ladder: { label: 'Access Ladder', build: presetLadder },
} as const;

type PresetKey = keyof typeof PRESETS;

const DEFAULT_MATERIAL = 'MAT-STEEL-STRUCT';
const DEFAULT_LOAD_KG = 1500;

/** Base PBR look per material family (reuses catalog data for labels). */
function baseColorFor(materialId: string): THREE.Color {
  const id = materialId.toUpperCase();
  if (id.includes('AL')) return new THREE.Color(0xb8c2cc);
  if (id.includes('TI')) return new THREE.Color(0x6f7680);
  if (id.includes('CU')) return new THREE.Color(0xb87333);
  if (id.includes('CAST')) return new THREE.Color(0x565c66);
  if (id.includes('IRON')) return new THREE.Color(0x707880);
  return new THREE.Color(0x8a93a0); // structural steel
}

/** Thermal heatmap GLSL — ported from new ui ViewportThree.tsx. */
const HEAT_VERT = /* glsl */ `
  varying vec3 vWorldPosition;
  varying vec3 vNormal;
  void main() {
    vNormal = normalize(normalMatrix * normal);
    vec4 worldPosition = modelMatrix * vec4(position, 1.0);
    vWorldPosition = worldPosition.xyz;
    gl_Position = projectionMatrix * viewMatrix * worldPosition;
  }
`;

const HEAT_FRAG = /* glsl */ `
  uniform float uStressRatio;
  uniform float uTime;
  uniform float uBboxMin;
  uniform float uBboxMax;
  varying vec3 vWorldPosition;
  varying vec3 vNormal;

  vec3 getHeatmapColor(float t) {
    t = clamp(t, 0.0, 1.2);
    if (t < 0.25) return mix(vec3(0.0,0.0,0.5), vec3(0.12,0.31,0.78), t/0.25);
    if (t < 0.5)  return mix(vec3(0.12,0.31,0.78), vec3(0.0,0.78,1.0), (t-0.25)/0.25);
    if (t < 0.8)  return mix(vec3(0.0,0.78,1.0), vec3(1.0,0.67,0.2), (t-0.5)/0.3);
    return mix(vec3(1.0,0.67,0.2), vec3(1.0,0.13,0.0), min((t-0.8)/0.4, 1.0));
  }

  void main() {
    float h = (vWorldPosition.y - uBboxMin) / max(uBboxMax - uBboxMin, 0.01);
    h = clamp(h, 0.0, 1.0);
    float localHeat = uStressRatio * (0.55 + 0.45 * h);
    float scanline = sin(vWorldPosition.y * 20.0 - uTime * 3.0) * 0.5 + 0.5;
    localHeat += scanline * 0.12 * uStressRatio;
    vec3 color = getHeatmapColor(localHeat);
    float rim = pow(1.0 - abs(dot(normalize(vNormal), vec3(0.0, 0.0, 1.0))), 2.0);
    gl_FragColor = vec4(color + rim * 0.15 * uStressRatio, 1.0);
  }
`;

export default function Viewport3D({ mode }: Viewport3DProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const visualsRef = useRef<MemberVisual[]>([]);
  const meshesRef = useRef<THREE.Mesh[]>([]);
  const heatUniformsRef = useRef<{ uStressRatio: { value: number }; uTime: { value: number }; uBboxMin: { value: number }; uBboxMax: { value: number } } | null>(null);
  const explodeRef = useRef(0);
  const autoRotateRef = useRef(false);
  const hoveredRef = useRef<THREE.Mesh | null>(null);
  /* Rapier physics (npm @dimforge/rapier3d-compat, Apache-2.0) */
  const physicsRef = useRef<{ world: any; entries: { body: any; mesh: THREE.Mesh }[] } | null>(null);
  const physicsActiveRef = useRef(false);

  const [presetKey, setPresetKey] = useState<PresetKey>('table');
  const [materialId, setMaterialId] = useState(DEFAULT_MATERIAL);
  const [loadKg, setLoadKg] = useState(1500);
  const [autoRotate, setAutoRotate] = useState(false);
  const [hover, setHover] = useState<HoverInfo | null>(null);
  const [maxRatio, setMaxRatio] = useState(0);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [physicsBodies, setPhysicsBodies] = useState(0);
  const [relScale, setRelScale] = useState(true);

  const catalog = useMemo(() => materialCatalog().slice(0, 10), []);

  // ---- Rapier rigid-body drop (reuses library code; glue only) --------------
  const resetPhysics = () => {
    const p = physicsRef.current;
    if (!p) return;
    for (const e of p.entries) p.world.removeRigidBody(e.body);
    try { p.world.free?.(); } catch { /* older builds */ }
    physicsRef.current = null;
    physicsActiveRef.current = false;
    setPhysicsBodies(0);
  };

  const dropPhysics = async () => {
    if (physicsActiveRef.current || !visualsRef.current.length) return;
    const RAPIER = (await import('@dimforge/rapier3d-compat')).default;
    await RAPIER.init();
    const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
    world.timestep = 1 / 60;
    // ground plane (top surface at y=0, matching the grid)
    const ground = world.createRigidBody(
      RAPIER.RigidBodyDesc.fixed().setTranslation(0, -0.05, 0)
    );
    world.createCollider(RAPIER.ColliderDesc.cuboid(20, 0.05, 20).setFriction(0.9), ground);
    const entries: { body: any; mesh: THREE.Mesh }[] = [];
    for (const v of visualsRef.current) {
      const m = v.member;
      const mesh = v.mesh;
      // A deterministic gravity drop; no random engineering input is invented.
      const lift = 0.35;
      const body = world.createRigidBody(
        RAPIER.RigidBodyDesc.dynamic()
          .setTranslation(mesh.position.x, mesh.position.y + lift, mesh.position.z)
          .setRotation({
            x: mesh.quaternion.x, y: mesh.quaternion.y,
            z: mesh.quaternion.z, w: mesh.quaternion.w,
          })
          .setLinearDamping(0.05)
          .setAngularDamping(0.2)
      );
      // real densities from the bundled materials knowledge base
      const density = getMaterialById(m.materialId)?.density_kg_m3;
      if (density === undefined || !Number.isFinite(density) || density <= 0) continue;
      const rodRadius = Math.max(m.width / 2, 0.005);
      const rodBorderRadius = Math.min(0.005, rodRadius / 2);
      const cd =
        m.kind === 'rod'
          ? RAPIER.ColliderDesc.roundCylinder(m.length / 2, rodRadius, rodBorderRadius)
          : RAPIER.ColliderDesc.cuboid(
              Math.max(m.width / 2, 0.005),
              Math.max(m.length / 2, 0.005),
              Math.max(m.height / 2, 0.005)
            );
      cd.setDensity(density).setRestitution(0.12).setFriction(0.85);
      world.createCollider(cd, body);
      entries.push({ body, mesh });
    }
    physicsRef.current = { world, entries };
    physicsActiveRef.current = true;
    setPhysicsBodies(entries.length);
  };

  // ---- one-time scene setup -------------------------------------------------
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b0f16);
    scene.fog = new THREE.Fog(0x0b0f16, 8, 18);
    sceneRef.current = scene;

    const camera = new THREE.PerspectiveCamera(50, 1, 0.05, 100);
    camera.position.set(1.9, 1.5, 2.3);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    container.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.target.set(0, 0.45, 0);
    controls.minDistance = 0.6;
    controls.maxDistance = 8;
    controls.maxPolarAngle = Math.PI * 0.52;
    controlsRef.current = controls;

    // Lighting rig (studio-style: hemisphere fill + key + rim)
    scene.add(new THREE.HemisphereLight(0xbfd4ff, 0x20242c, 0.85));
    const key = new THREE.DirectionalLight(0xffffff, 1.6);
    key.position.set(3, 5, 2.5);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x88aaff, 0.7);
    rim.position.set(-3, 2, -3);
    scene.add(rim);

    // Ground grid + soft disc
    const grid = new THREE.GridHelper(8, 40, 0x2a3550, 0x1a2233);
    (grid.material as THREE.Material).transparent = true;
    (grid.material as THREE.Material).opacity = 0.55;
    scene.add(grid);
    const disc = new THREE.Mesh(
      new THREE.CircleGeometry(3.2, 48),
      new THREE.MeshStandardMaterial({ color: 0x11161f, roughness: 0.95, metalness: 0 })
    );
    disc.rotation.x = -Math.PI / 2;
    disc.position.y = -0.002;
    scene.add(disc);

    const resize = () => {
      const rect = container.getBoundingClientRect();
      const w = Math.max(1, Math.floor(rect.width));
      const h = Math.max(1, Math.floor(rect.height));
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = `${w}px`;
      renderer.domElement.style.height = `${h}px`;
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(container);

    // Hover raycasting
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const onPointerMove = (ev: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hit = raycaster.intersectObjects(meshesRef.current, false)[0];
      const mesh = (hit?.object as THREE.Mesh) ?? null;
      if (hoveredRef.current && hoveredRef.current !== mesh) {
        const v = visualsRef.current.find(v => v.mesh === hoveredRef.current);
        if (v) (v.mesh.material as THREE.MeshStandardMaterial).emissive?.setHex(0x000000);
      }
      hoveredRef.current = mesh;
      if (mesh) {
        const v = visualsRef.current.find(v => v.mesh === mesh);
        if (v?.stress) {
          const mat = v.mesh.material as THREE.MeshStandardMaterial;
          if (mat.emissive) mat.emissive.setHex(0x224466);
          setHover({
            name: v.member.name,
            stress_MPa: v.stress?.stress_MPa ?? 0,
            ratio: v.stress?.stressRatio ?? 0,
            status: v.stress?.status ?? '—',
            material: v.stress?.material ?? '',
            x: ev.clientX - rect.left,
            y: ev.clientY - rect.top,
          });
        }
      } else {
        setHover(null);
      }
    };
    renderer.domElement.addEventListener('pointermove', onPointerMove);

    let frame = 0;
    const clock = new THREE.Clock();
    const animate = () => {
      frame = requestAnimationFrame(animate);
      const t = clock.getElapsedTime();
      controls.autoRotate = autoRotateRef.current || mode === 'twin';
      controls.autoRotateSpeed = 1.1;
      controls.update();
      if (heatUniformsRef.current) heatUniformsRef.current.uTime.value = t;
      const phys = physicsRef.current;
      if (phys) {
        // Rapier: step the world and sync mesh transforms from rigid bodies
        phys.world.step();
        for (const e of phys.entries) {
          const tr = e.body.translation();
          const ro = e.body.rotation();
          e.mesh.position.set(tr.x, tr.y, tr.z);
          e.mesh.quaternion.set(ro.x, ro.y, ro.z, ro.w);
        }
      } else {
      // exploded-view easing (manufacturing mode)
      const targetExplode = mode === 'manufacturing' ? 1 : 0;
      explodeRef.current += (targetExplode - explodeRef.current) * 0.08;
      for (const v of visualsRef.current) {
        const m = v.member;
        const radial = new THREE.Vector3(m.cx, 0, m.cz);
        if (radial.lengthSq() > 1e-6) radial.normalize().multiplyScalar(explodeRef.current * 0.35);
        const baseY = m.kind === 'rod' ? m.cy : m.cy + m.length / 2;
        v.mesh.position.set(m.cx + radial.x, baseY + explodeRef.current * 0.12, m.cz + radial.z);
        if (mode === 'electrical') {
          const mat = v.mesh.material as THREE.MeshStandardMaterial;
          if (mat.emissive) mat.emissive.setScalar(0.25 + 0.2 * Math.sin(t * 4 + m.cx * 3));
        }
      }
      }
      renderer.render(scene, camera);
    };
    animate();

    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      renderer.domElement.removeEventListener('pointermove', onPointerMove);
      if (physicsRef.current) {
        try { physicsRef.current.world.free?.(); } catch { /* older builds */ }
        physicsRef.current = null;
        physicsActiveRef.current = false;
      }
      controls.dispose();
      scene.traverse(obj => {
        const mesh = obj as THREE.Mesh;
        if (mesh.geometry) mesh.geometry.dispose();
        const mat = mesh.material as THREE.Material | THREE.Material[] | undefined;
        if (Array.isArray(mat)) mat.forEach(mm => mm.dispose());
        else mat?.dispose();
      });
      renderer.dispose();
      container.removeChild(renderer.domElement);
      visualsRef.current = [];
      meshesRef.current = [];
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ---- rebuild members when preset / material / mode changes ----------------
  useEffect(() => {
    const scene = sceneRef.current;
    const camera = cameraRef.current;
    if (!scene || !camera) return;
    // members are about to be rebuilt — drop any live rigid bodies first
    resetPhysics();

    // clear old member meshes
    for (const v of visualsRef.current) {
      scene.remove(v.mesh);
      v.mesh.geometry.dispose();
      (v.mesh.material as THREE.Material).dispose();
    }
    visualsRef.current = [];
    meshesRef.current = [];

    const members = PRESETS[presetKey].build(materialId);
    const solved = solveStructural(members, materialId, loadKg);
    setAnalysisError(solved.ok ? null : solved.error ?? 'Structural analysis unavailable');
    const stressByName = new Map(solved.parts.map((part) => [part.name, part]));
    let maxR = 0;
    for (const part of solved.parts) {
      maxR = Math.max(maxR, part.stressRatio);
    }
    setMaxRatio(solved.ok ? maxR : 0);

    const showHeat = mode === 'thermal' && solved.ok;
    const box = new THREE.Box3();

    for (const m of members) {
      const stress = stressByName.get(m.name);
      const ratio = stress?.stressRatio ?? 0;
      let geometry: THREE.BufferGeometry;
      if (m.kind === 'rod') {
        geometry = new THREE.CylinderGeometry(m.width / 2, m.width / 2, m.length, 20);
      } else {
        geometry = new THREE.BoxGeometry(m.width, m.length, m.height);
      }

      let material: THREE.Material;
      if (showHeat) {
        if (!heatUniformsRef.current) {
          heatUniformsRef.current = {
            uStressRatio: { value: 0.3 },
            uTime: { value: 0 },
            uBboxMin: { value: 0 },
            uBboxMax: { value: 1 },
          };
        }
        material = new THREE.ShaderMaterial({
          vertexShader: HEAT_VERT,
          fragmentShader: HEAT_FRAG,
          uniforms: heatUniformsRef.current,
        });
      } else {
        const base =
          mode === 'stress' && solved.ok
            ? new THREE.Color().setRGB(
                stressToRgb(relScale ? ratio / Math.max(maxR, 1e-6) : ratio).r / 255,
                stressToRgb(relScale ? ratio / Math.max(maxR, 1e-6) : ratio).g / 255,
                stressToRgb(relScale ? ratio / Math.max(maxR, 1e-6) : ratio).b / 255,
                THREE.SRGBColorSpace
              )
            : baseColorFor(m.materialId || materialId);
        material = new THREE.MeshStandardMaterial({
          color: base,
          metalness: mode === 'electrical' ? 0.3 : 0.85,
          roughness: mode === 'geometry' || mode === 'twin' ? 0.35 : 0.55,
          emissive: mode === 'electrical' ? new THREE.Color(0x113355) : new THREE.Color(0x000000),
        });
      }

      const mesh = new THREE.Mesh(geometry, material);
      if (m.kind === 'rod') mesh.rotation.z = Math.PI / 2;
      mesh.rotation.y = m.rotY;
      const baseY = m.kind === 'rod' ? m.cy : m.cy + m.length / 2;
      mesh.position.set(m.cx, baseY, m.cz);
      scene.add(mesh);
      visualsRef.current.push({ mesh, member: m, stress, baseColor: baseColorFor(m.materialId || materialId) });
      meshesRef.current.push(mesh);
      box.expandByObject(mesh);
    }

    if (heatUniformsRef.current) {
      heatUniformsRef.current.uStressRatio.value = Math.min(Math.max(maxR, 0.05), 1.1);
      heatUniformsRef.current.uBboxMin.value = box.min.y;
      heatUniformsRef.current.uBboxMax.value = box.max.y;
    }

    // re-frame camera on the new assembly
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3()).length();
    if (controlsRef.current) {
      controlsRef.current.target.copy(center);
      const dist = Math.max(size * 1.35, 1.2);
      const dir = camera.position.clone().sub(center).normalize();
      camera.position.copy(center).add(dir.multiplyScalar(dist));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [presetKey, materialId, loadKg, mode, relScale]);

  useEffect(() => {
    autoRotateRef.current = autoRotate;
  }, [autoRotate]);

  const worst = useMemo(() => {
    if (analysisError) return 'UNAVAILABLE';
    const statuses = visualsRef.current
      .map((visual) => visual.stress?.status)
      .filter((status): status is string => typeof status === 'string');
    if (statuses.some((status) => status === 'ABOVE_YIELD')) return 'ABOVE_YIELD';
    if (statuses.some((status) => status === 'REVIEW_REQUIRED')) return 'REVIEW_REQUIRED';
    return 'CALCULATED';
  }, [maxRatio, presetKey, materialId, loadKg, analysisError]);

  const chip =
    'pointer-events-auto rounded-md border border-white/10 bg-black/55 px-2.5 py-1.5 text-[11px] leading-tight text-slate-200 backdrop-blur';

  return (
    <div ref={containerRef} className="relative h-full w-full overflow-hidden">
      {/* HUD — top left: analysis state */}
      <div className="pointer-events-none absolute left-3 top-3 flex flex-col gap-1.5">
        <div className={chip}>
          <span className="font-semibold uppercase tracking-wide text-cyan-300">{mode}</span>
          <span className="mx-1.5 text-slate-500">|</span>
          {PRESETS[presetKey].label}
        </div>
        <div className={chip}>
          <span className="font-semibold uppercase tracking-wide text-amber-300">Local approximation — not certified FEA</span>
        </div>
        {analysisError ? (
          <div className={chip}>
            <span className="font-semibold text-amber-300">ANALYSIS UNAVAILABLE: {analysisError}</span>
          </div>
        ) : (
        <div className={chip}>
          Load <span className="font-mono text-amber-300">{loadKg} kg</span>
          <span className="mx-1.5 text-slate-500">|</span>
          Peak utilization{' '}
          <span className={`font-mono ${maxRatio >= 1 ? 'text-red-400' : maxRatio >= 0.8 ? 'text-amber-300' : 'text-emerald-300'}`}>
            {(maxRatio * 100).toFixed(0)}%
          </span>
          <span className="mx-1.5 text-slate-500">|</span>
          <span className={worst === 'ABOVE_YIELD' ? 'text-red-400' : worst === 'REVIEW_REQUIRED' ? 'text-amber-300' : 'text-cyan-300'}>ESTIMATE: {worst}</span>
        </div>
        )}
        {physicsBodies > 0 && (
          <div className={chip}>
            <span className="font-semibold text-emerald-300">Rapier physics (illustrative)</span>
            <span className="mx-1.5 text-slate-500">|</span>
            <span className="font-mono">{physicsBodies}</span> rigid bodies · g = 9.81 m/s²
          </div>
        )}
      </div>

      {/* HUD — top right: controls */}
      <div className="absolute right-3 top-3 flex flex-col items-end gap-1.5">
        <div className={`${chip} flex items-center gap-2`}>
          <select
            value={presetKey}
            onChange={e => setPresetKey(e.target.value as PresetKey)}
            className="rounded bg-slate-800 px-1.5 py-0.5 text-[11px] text-slate-100 outline-none"
          >
            {(Object.keys(PRESETS) as PresetKey[]).map(k => (
              <option key={k} value={k}>{PRESETS[k].label}</option>
            ))}
          </select>
          <select
            value={materialId}
            onChange={e => setMaterialId(e.target.value)}
            className="max-w-[150px] rounded bg-slate-800 px-1.5 py-0.5 text-[11px] text-slate-100 outline-none"
          >
            {catalog.map(m => (
              <option key={m.id} value={m.id}>{m.label}</option>
            ))}
          </select>
          <button
            onClick={() => setAutoRotate(v => !v)}
            className={`rounded px-2 py-0.5 text-[11px] ${autoRotate ? 'bg-cyan-500/30 text-cyan-200' : 'bg-slate-800 text-slate-300'}`}
          >
            Spin
          </button>
          <button
            onClick={dropPhysics}
            disabled={physicsBodies > 0}
            className={`rounded px-2 py-0.5 text-[11px] ${physicsBodies > 0 ? 'bg-slate-800/50 text-slate-500' : 'bg-emerald-500/25 text-emerald-200 hover:bg-emerald-500/40'}`}
            title="Rapier rigid-body simulation"
          >
            Drop
          </button>
          <button
            onClick={resetPhysics}
            disabled={physicsBodies === 0}
            className={`rounded px-2 py-0.5 text-[11px] ${physicsBodies === 0 ? 'bg-slate-800/50 text-slate-500' : 'bg-amber-500/25 text-amber-200 hover:bg-amber-500/40'}`}
          >
            Reset
          </button>
        </div>
        {mode === 'stress' && (
          <button
            onClick={() => setRelScale(v => !v)}
            className={`${chip} hover:border-cyan-400/40`}
            title="Toggle colormap scale"
          >
            Scale: <span className="text-cyan-300">{relScale ? 'REL (vs peak)' : 'ABS (% yield)'}</span>
          </button>
        )}
        {(mode === 'stress' || mode === 'thermal') && (
          <div className={`${chip} flex items-center gap-2`}>
            <span className="text-slate-400">Load</span>
            <input
              type="range"
              min={0}
              max={5000}
              step={25}
              value={loadKg}
              onChange={e => setLoadKg(Number(e.target.value))}
              className="w-28 accent-amber-400"
            />
            <span className="w-12 text-right font-mono text-amber-300">{loadKg} kg</span>
          </div>
        )}
      </div>

      {/* Legend — bottom right (stress/thermal) */}
      {(mode === 'stress' || mode === 'thermal') && (
        <div className={`${chip} absolute bottom-3 right-3`}>
          <div
            className="mb-1 h-2 w-40 rounded"
            style={{ background: 'linear-gradient(90deg,#1e50c8,#00c7ff,#35d07a,#ffc55e,#ff2100)' }}
          />
          <div className="flex justify-between text-[10px] text-slate-400">
            <span>0%</span>
            <span>{mode === 'stress' && relScale ? 'of peak' : 'of yield'}</span>
            <span>{mode === 'stress' && relScale ? '100%' : '100%+'}</span>
          </div>
        </div>
      )}

      {/* Hover tooltip */}
      {hover && (
        <div
          className="pointer-events-none absolute z-10 rounded-md border border-cyan-400/30 bg-black/80 px-2.5 py-1.5 text-[11px] text-slate-100 backdrop-blur"
          style={{ left: hover.x + 14, top: hover.y + 10 }}
        >
          <div className="font-semibold text-cyan-300">{hover.name}</div>
          <div>σ {hover.stress_MPa.toFixed(1)} MPa · {(hover.ratio * 100).toFixed(0)}% yield</div>
          <div className={hover.status === 'ABOVE_YIELD' ? 'text-red-400' : hover.status === 'REVIEW_REQUIRED' ? 'text-amber-300' : 'text-cyan-300'}>
            ESTIMATE: {hover.status} · {hover.material || getMaterialById(materialId)?.name}
          </div>
        </div>
      )}
    </div>
  );
}
