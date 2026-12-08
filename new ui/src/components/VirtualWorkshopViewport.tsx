/**
 * VirtualWorkshopViewport — the immersive 3D surface of the virtual workshop.
 *
 *  - Desktop: orbit / pan / zoom, click to select, drag machines across the floor
 *  - VR / AR: WebXR session with controller rays, select and thumbstick locomotion
 *  - Simulated HMD: eye-height (1.6 m) rehearsal mode for headless hardware
 *
 * Built-in equipment is procedural Three.js; library components load their
 * bundled STL/GLB files locally. No backend or external model host is required.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import type { XRTargetRaySpace } from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import {
  buildItemMesh,
  buildStatusBeacon,
  buildWorkshopEnvironment,
  disposeObject,
  STATE_COLORS,
  WORKSHOP_FLOOR_SIZE,
} from '../workshop/virtualWorkshop/sceneBuilder';
import { getCatalogItem } from '../workshop/virtualWorkshop/catalog';
import { loadCatalogModelGroup } from './library/modelLoader';
import { createParametricGeometry } from './library/parametricGeometry';
import { parametricEnvelope } from './library/parametricComponents';
import type { PlacedItem } from '../workshop/virtualWorkshop/types';
import { XRSessionManager } from '../workshop/virtualWorkshop/xr';
import type { Vec3 } from '../workshop/virtualWorkshop/session';
import type {
  WorkshopSession,
  XRMode,
  XRSupport,
} from '../workshop/virtualWorkshop/types';

interface Props {
  session: WorkshopSession;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  onMove: (id: string, position: Vec3) => void;
  xrMode: XRMode;
  xrSupport: XRSupport | null;
  onXRModeChange: (mode: XRMode) => void;
  onError: (message: string) => void;
  onStatus?: (message: string) => void;
  runningInstanceId?: string | null;
}

const XR_BUTTONS: { mode: XRMode; label: string; hint: string }[] = [
  { mode: 'desktop', label: 'DESKTOP', hint: 'Orbit + drag layout' },
  { mode: 'simulated', label: 'SIM HMD', hint: 'Eye-height rehearsal' },
  { mode: 'vr', label: 'VR', hint: 'Immersive headset' },
  { mode: 'ar', label: 'AR', hint: 'Place workshop in the room' },
];

function instanceIdOf(object: THREE.Object3D): string | null {
  let node: THREE.Object3D | null = object;
  while (node) {
    if (typeof node.userData.instanceId === 'string') return node.userData.instanceId as string;
    node = node.parent;
  }
  return null;
}

function buildParametricPlacedMesh(placed: PlacedItem, color: string): THREE.Group {
  if (!placed.parametric) throw new Error('No parametric recipe is attached.');
  const geometry = createParametricGeometry(placed.parametric);
  const material = new THREE.MeshStandardMaterial({ color, metalness: 0.5, roughness: 0.35 });
  const model = new THREE.Mesh(geometry, material);
  model.scale.setScalar(0.001); // CAD millimetres → workshop metres.
  model.castShadow = true;
  model.receiveShadow = true;
  const group = new THREE.Group();
  group.name = `parametric:${placed.catalogId}`;
  group.add(model);
  return group;
}

export const VirtualWorkshopViewport: React.FC<Props> = ({
  session,
  selectedId,
  onSelect,
  onMove,
  xrMode,
  xrSupport,
  onXRModeChange,
  onError,
  onStatus,
  runningInstanceId,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const itemsGroupRef = useRef<THREE.Group | null>(null);
  const itemMeshesRef = useRef<Map<string, THREE.Group>>(new Map());
  const xrManagerRef = useRef<XRSessionManager | null>(null);
  const rigRef = useRef<THREE.Group | null>(null);
  const draggingRef = useRef<string | null>(null);
  const movedDuringDragRef = useRef(false);
  const pointerRef = useRef(new THREE.Vector2());
  const raycasterRef = useRef(new THREE.Raycaster());
  const floorPlaneRef = useRef(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0));
  const clockRef = useRef(new THREE.Clock());
  const presentingRef = useRef(false);

  const selectedIdRef = useRef<string | null>(selectedId);
  const placedRef = useRef<PlacedItem[]>(session.placed);
  const runningRef = useRef<string | null>(runningInstanceId ?? null);
  const callbacksRef = useRef({ onSelect, onMove, onXRModeChange, onError, onStatus });

  const [fps, setFps] = useState(0);
  const [presenting, setPresenting] = useState(false);

  useEffect(() => { selectedIdRef.current = selectedId; }, [selectedId]);
  useEffect(() => { placedRef.current = session.placed; }, [session.placed]);
  useEffect(() => { runningRef.current = runningInstanceId ?? null; }, [runningInstanceId]);
  useEffect(() => {
    callbacksRef.current = { onSelect, onMove, onXRModeChange, onError, onStatus };
  });

  // ── Initialisation (mount once) ────────────────────────────────────────────
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.xr.enabled = true;
    renderer.xr.setReferenceSpaceType('local-floor');
    container.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#0c0f14');
    scene.fog = new THREE.Fog('#0c0f14', 24, 46);
    sceneRef.current = scene;

    const rig = new THREE.Group();
    rig.name = 'camera-rig';
    scene.add(rig);
    rigRef.current = rig;

    const camera = new THREE.PerspectiveCamera(
      55,
      container.clientWidth / Math.max(1, container.clientHeight),
      0.05,
      120,
    );
    camera.position.set(9, 7.5, 11);
    rig.add(camera);
    cameraRef.current = camera;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 1, 0);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.maxPolarAngle = Math.PI / 2 - 0.03;
    controls.minDistance = 1.2;
    controls.maxDistance = 30;
    controlsRef.current = controls;

    scene.add(buildWorkshopEnvironment());

    const itemsGroup = new THREE.Group();
    itemsGroup.name = 'placed-items';
    scene.add(itemsGroup);
    itemsGroupRef.current = itemsGroup;

    raycasterRef.current = new THREE.Raycaster();
    clockRef.current = new THREE.Clock();

    // ── XR controllers (rays + grips) ────────────────────────────────────────
    const controllerLines: THREE.Line[] = [];
    const grips: THREE.Group[] = [];
    for (let i = 0; i < 2; i += 1) {
      const controller = renderer.xr.getController(i);
      const geometry = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(0, 0, 0),
        new THREE.Vector3(0, 0, -1),
      ]);
      const line = new THREE.Line(
        geometry,
        new THREE.LineBasicMaterial({ color: 0x00d4ff, transparent: true, opacity: 0.55 }),
      );
      line.name = 'target-ray';
      line.scale.z = 4;
      controller.add(line);
      controllerLines.push(line);
      controller.addEventListener('selectstart', () => handleXRSelect(controller));
      scene.add(controller);

      const grip = renderer.xr.getControllerGrip(i);
      const gripMesh = new THREE.Mesh(
        new THREE.BoxGeometry(0.05, 0.05, 0.16),
        new THREE.MeshStandardMaterial({ color: 0x9aa4b2, roughness: 0.5, metalness: 0.3 }),
      );
      grip.add(gripMesh);
      scene.add(grip);
      grips.push(grip);
    }

    const xrManager = new XRSessionManager(renderer, {
      onSessionStart: () => {
        presentingRef.current = true;
        setPresenting(true);
        controls.enabled = false;
        callbacksRef.current.onStatus?.('Immersive session active');
      },
      onSessionEnd: () => {
        presentingRef.current = false;
        setPresenting(false);
        controls.enabled = true;
        rig.position.set(0, 0, 0);
        callbacksRef.current.onStatus?.('Immersive session ended');
        callbacksRef.current.onXRModeChange('desktop');
      },
      onError: message => {
        callbacksRef.current.onError(message);
        callbacksRef.current.onXRModeChange('desktop');
      },
    });
    xrManagerRef.current = xrManager;

    // ── Pointer interaction (desktop) ────────────────────────────────────────
    const updatePointer = (event: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointerRef.current.x = ((event.clientX - rect.left) / Math.max(1, rect.width)) * 2 - 1;
      pointerRef.current.y = -((event.clientY - rect.top) / Math.max(1, rect.height)) * 2 + 1;
    };

    const handleXRSelect = (controller: XRTargetRaySpace) => {
      const raycaster = raycasterRef.current;
      const group = itemsGroupRef.current;
      if (!raycaster || !group) return;
      raycaster.setFromXRController(controller);
      const hits = raycaster.intersectObjects(group.children, true);
      const hit = hits.find(h => instanceIdOf(h.object));
      if (hit) {
        const id = instanceIdOf(hit.object);
        if (id) callbacksRef.current.onSelect(id);
      }
    };

    const onPointerDown = (event: PointerEvent) => {
      if (presentingRef.current) return;
      updatePointer(event);
      const raycaster = raycasterRef.current;
      const group = itemsGroupRef.current;
      if (!raycaster || !group) return;
      raycaster.setFromCamera(pointerRef.current, camera);
      const hits = raycaster.intersectObjects(group.children, true);
      const hit = hits.find(h => instanceIdOf(h.object));
      if (hit) {
        const id = instanceIdOf(hit.object);
        if (!id) return;
        callbacksRef.current.onSelect(id);
        draggingRef.current = id;
        movedDuringDragRef.current = false;
        controls.enabled = false;
        renderer.domElement.setPointerCapture(event.pointerId);
      } else {
        callbacksRef.current.onSelect(null);
      }
    };

    const onPointerMove = (event: PointerEvent) => {
      const id = draggingRef.current;
      if (!id || presentingRef.current) return;
      updatePointer(event);
      const raycaster = raycasterRef.current;
      const mesh = itemMeshesRef.current.get(id);
      if (!raycaster || !mesh) return;
      raycaster.setFromCamera(pointerRef.current, camera);
      const point = new THREE.Vector3();
      if (raycaster.ray.intersectPlane(floorPlaneRef.current, point)) {
        const half = WORKSHOP_FLOOR_SIZE / 2 - 0.5;
        const x = THREE.MathUtils.clamp(point.x, -half, half);
        const z = THREE.MathUtils.clamp(point.z, -half, half);
        mesh.position.set(x, mesh.position.y, z);
        movedDuringDragRef.current = true;
      }
    };

    const finishDrag = () => {
      const id = draggingRef.current;
      if (!id) return;
      draggingRef.current = null;
      controls.enabled = true;
      const mesh = itemMeshesRef.current.get(id);
      if (mesh && movedDuringDragRef.current) {
        callbacksRef.current.onMove(id, {
          x: Number(mesh.position.x.toFixed(3)),
          y: 0,
          z: Number(mesh.position.z.toFixed(3)),
        });
      }
    };

    renderer.domElement.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', finishDrag);

    // ── Render loop ──────────────────────────────────────────────────────────
    let fpsFrames = 0;
    let fpsLast = performance.now();
    const animate = () => {
      const dt = Math.min(clockRef.current.getDelta(), 0.05);
      const elapsed = clockRef.current.elapsedTime;

      if (!presentingRef.current) controls.update();

      // Animate status beacons from live machine state.
      for (const [id, mesh] of itemMeshesRef.current) {
        const placed = placedRef.current.find(p => p.instanceId === id);
        const beacon = mesh.userData.beacon as THREE.Group | undefined;
        const lamp = beacon?.userData.lamp as THREE.Mesh | undefined;
        if (lamp) {
          const material = lamp.material as THREE.MeshStandardMaterial;
          const state = placed?.state ?? 'idle';
          const colors = STATE_COLORS[state] ?? STATE_COLORS.idle;
          material.color.set(colors.color);
          material.emissive.set(colors.emissive);
          material.emissiveIntensity = state === 'running'
            ? 1.1 + Math.sin(elapsed * 6) * 0.5
            : state === 'fault'
              ? 0.6 + Math.abs(Math.sin(elapsed * 8)) * 1.4
              : 0.8;
        }
      }

      updateLocomotion(dt);
      renderer.render(scene, camera);

      fpsFrames += 1;
      const now = performance.now();
      if (now - fpsLast >= 1000) {
        setFps(Math.round((fpsFrames * 1000) / (now - fpsLast)));
        fpsFrames = 0;
        fpsLast = now;
      }
    };

    const updateLocomotion = (dt: number) => {
      const xrSession = xrManager.currentSession;
      const rig = rigRef.current;
      if (!xrSession || !rig) return;
      const move = new THREE.Vector3();
      for (const source of xrSession.inputSources) {
        const gamepad = source.gamepad;
        if (!gamepad || gamepad.axes.length < 4) continue;
        const x = gamepad.axes[2] ?? 0;
        const y = gamepad.axes[3] ?? 0;
        if (Math.abs(x) < 0.12 && Math.abs(y) < 0.12) continue;
        move.add(new THREE.Vector3(x, 0, y).normalize().multiplyScalar(1.8 * dt));
      }
      if (move.lengthSq() > 0) {
        const forward = new THREE.Vector3();
        camera.getWorldDirection(forward);
        forward.y = 0;
        forward.normalize();
        const right = new THREE.Vector3().crossVectors(forward, new THREE.Vector3(0, 1, 0));
        rig.position.addScaledVector(right, move.x).addScaledVector(forward, -move.z);
        const half = WORKSHOP_FLOOR_SIZE / 2 - 1;
        rig.position.x = THREE.MathUtils.clamp(rig.position.x, -half, half);
        rig.position.z = THREE.MathUtils.clamp(rig.position.z, -half, half);
      }
    };

    renderer.setAnimationLoop(animate);

    const observer = new ResizeObserver(() => {
      const width = container.clientWidth;
      const height = container.clientHeight;
      if (width === 0 || height === 0) return;
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      renderer.setSize(width, height);
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      renderer.setAnimationLoop(null);
      renderer.domElement.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', finishDrag);
      xrManager.dispose();
      controls.dispose();
      for (const line of controllerLines) {
        line.geometry.dispose();
        (line.material as THREE.Material).dispose();
      }
      for (const grip of grips) disposeObject(grip);
      disposeObject(scene);
      renderer.dispose();
      if (renderer.domElement.parentElement === container) {
        container.removeChild(renderer.domElement);
      }
      itemMeshesRef.current.clear();
      rendererRef.current = null;
      sceneRef.current = null;
      cameraRef.current = null;
      controlsRef.current = null;
      itemsGroupRef.current = null;
      xrManagerRef.current = null;
      rigRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Rebuild placed-item meshes when the layout changes ────────────────────
  useEffect(() => {
    const group = itemsGroupRef.current;
    if (!group) return;
    let cancelled = false;
    while (group.children.length > 0) {
      const child = group.children[0];
      group.remove(child);
      disposeObject(child);
    }
    itemMeshesRef.current.clear();

    for (const placed of session.placed) {
      const item = getCatalogItem(placed.catalogId);
      if (!item) continue;
      // Parametric parts are generated directly from their saved recipe;
      // static assets retain a procedural fallback until their file loads.
      let mesh: THREE.Group;
      if (placed.parametric) {
        try {
          mesh = buildParametricPlacedMesh(placed, item.color);
          mesh.userData.catalogId = item.id;
          mesh.userData.modelLoaded = true;
        } catch (error) {
          callbacksRef.current.onError(`Could not regenerate ${placed.name}: ${error instanceof Error ? error.message : String(error)}`);
          mesh = buildItemMesh(item);
        }
      } else {
        mesh = buildItemMesh(item);
      }
      mesh.position.set(placed.position.x, placed.position.y, placed.position.z);
      mesh.rotation.y = THREE.MathUtils.degToRad(placed.rotationDeg);
      mesh.userData.instanceId = placed.instanceId;
      const beacon = buildStatusBeacon(placed.parametric ? parametricEnvelope(placed.parametric).y / 1000 : item.footprint.y);
      mesh.add(beacon);
      mesh.userData.beacon = beacon;
      group.add(mesh);
      itemMeshesRef.current.set(placed.instanceId, mesh);
    }

    const modelLoads = session.placed.flatMap(placed => {
      const item = getCatalogItem(placed.catalogId);
      if (!item?.assetId) return [];
      return [{
        placed,
        item,
        promise: loadCatalogModelGroup(item).then(model => {
          if (cancelled) {
            disposeObject(model);
            return;
          }
          const mesh = itemMeshesRef.current.get(placed.instanceId);
          if (!mesh || mesh.userData.catalogId !== item.id) {
            disposeObject(model);
            return;
          }
          const beacon = mesh.userData.beacon as THREE.Group | undefined;
          while (mesh.children.length > 0) {
            const child = mesh.children[0];
            mesh.remove(child);
            disposeObject(child);
          }
          model.traverse(object => {
            if (object instanceof THREE.Mesh) {
              object.castShadow = true;
              object.receiveShadow = true;
              object.userData.catalogId = item.id;
            }
          });
          mesh.add(model);
          if (beacon) mesh.add(beacon);
          mesh.userData.modelLoaded = true;
          applySelection();
        }).catch((error: unknown) => {
          if (cancelled) return;
          callbacksRef.current.onError(
            `Could not load 3D model "${item.name}" — placeholder retained. ${error instanceof Error ? error.message : String(error)}`,
          );
        }),
      }];
    });

    applySelection();
    return () => {
      cancelled = true;
      // Loads already in flight dispose themselves when they settle. Loads
      // that completed are owned by the item group and disposed above/on unmount.
      void Promise.allSettled(modelLoads.map(load => load.promise));
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session.placed]);

  // ── Selection highlight ────────────────────────────────────────────────────
  const applySelection = useCallback(() => {
    const selected = selectedIdRef.current;
    for (const [id, mesh] of itemMeshesRef.current) {
      const active = id === selected;
      mesh.traverse(obj => {
        if (obj instanceof THREE.Mesh) {
          const material = obj.material as THREE.MeshStandardMaterial;
          if (!material.emissive) return;
          if (active) {
            material.emissive.set('#00d4ff');
            material.emissiveIntensity = 0.32;
          } else if (obj.name !== 'beacon-lamp') {
            material.emissive.set('#000000');
            material.emissiveIntensity = 0;
          }
        }
      });
    }
  }, []);

  useEffect(() => {
    applySelection();
  }, [selectedId, applySelection]);

  // ── XR mode transitions ────────────────────────────────────────────────────
  useEffect(() => {
    const manager = xrManagerRef.current;
    if (!manager) return;
    if (xrMode === 'vr' || xrMode === 'ar') {
      void manager.start(xrMode).then(ok => {
        if (!ok && !presentingRef.current) onXRModeChange('desktop');
        else onStatus?.(`${xrMode.toUpperCase()} session active`);
      });
    } else if (manager.isPresenting) {
      void manager.end();
    }
  }, [xrMode, onXRModeChange, onStatus]);

  // ── Simulated HMD camera framing ──────────────────────────────────────────
  useEffect(() => {
    const camera = cameraRef.current;
    const controls = controlsRef.current;
    if (!camera || !controls) return;
    if (xrMode === 'simulated') {
      camera.position.set(0, 1.6, 7);
      controls.target.set(0, 1.3, 0);
    } else if (!presentingRef.current) {
      camera.position.set(9, 7.5, 11);
      controls.target.set(0, 1, 0);
    }
    controls.update();
  }, [xrMode]);

  const xrDisabled = (mode: XRMode): boolean => {
    if (mode === 'vr') return Boolean(xrSupport && !xrSupport.vr);
    if (mode === 'ar') return Boolean(xrSupport && !xrSupport.ar);
    return false;
  };

  return (
    <div className="relative w-full h-full overflow-hidden bg-[#0c0f14]">
      <div ref={containerRef} className="absolute inset-0" />

      {/* Top-left status */}
      <div className="absolute top-2 left-2 z-10 flex flex-col gap-1 pointer-events-none">
        <div className="px-2.5 py-1 rounded bg-forge-dark/85 border border-forge-border/40 backdrop-blur-md">
          <span className="text-[10px] font-mono tracking-wider text-forge-accent">
            VIRTUAL WORKSHOP
          </span>
          <span className="text-[10px] font-mono text-forge-text-muted ml-2">
            {session.placed.length} ITEM{session.placed.length === 1 ? '' : 'S'}
          </span>
        </div>
        <div className="px-2.5 py-0.5 rounded bg-forge-dark/70 border border-forge-border/30 w-fit">
          <span className="text-[9px] font-mono text-forge-text-muted">
            {presenting ? 'XR LIVE' : xrMode === 'simulated' ? 'EYE HEIGHT 1.6 m' : 'ORBIT CAM'} · {fps} FPS
          </span>
        </div>
      </div>

      {/* XR mode switcher */}
      <div className="absolute top-2 right-2 z-10 flex gap-1">
        {XR_BUTTONS.map(button => (
          <button
            key={button.mode}
            type="button"
            title={button.hint}
            disabled={xrDisabled(button.mode)}
            onClick={() => onXRModeChange(button.mode)}
            className={`px-2 py-1 rounded text-[9px] font-mono tracking-wider border transition-colors disabled:opacity-35 disabled:cursor-not-allowed ${
              xrMode === button.mode
                ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/50'
                : 'bg-forge-dark/80 text-forge-text-muted border-forge-border/40 hover:text-forge-text'
            }`}
          >
            {button.label}
          </button>
        ))}
      </div>

      {/* Bottom hints */}
      <div className="absolute bottom-2 left-2 z-10 pointer-events-none">
        <div className="px-2.5 py-1 rounded bg-forge-dark/70 border border-forge-border/30">
          <span className="text-[9px] font-mono text-forge-text-muted">
            CLICK select · DRAG move · scroll zoom
            {presenting ? ' · trigger select · thumbstick move' : ''}
          </span>
        </div>
      </div>

      {presenting && (
        <div className="absolute bottom-2 right-2 z-10 pointer-events-none">
          <div className="px-2.5 py-1 rounded bg-forge-green/15 border border-forge-green/40">
            <span className="text-[9px] font-mono text-forge-green">IMMERSIVE SESSION ACTIVE</span>
          </div>
        </div>
      )}
    </div>
  );
};
