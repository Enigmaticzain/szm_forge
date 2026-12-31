/**
 * True 3D viewport using Three.js (aligned with codes/three.js-dev + backend scene.json).
 */
import React, { useEffect, useRef, useCallback } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import type { StructuralMember } from '../workshop/structuralAssembly';
import { membersToViewportBoxes } from '../workshop/structuralAssembly';
import { SceneObject, createBendedGeometry } from './BodyDesign/InteractivePartEditor';
import {
  buildDisplayGeometry,
  sceneOrientation,
  updateHeatmapBounds,
  resolveLengthUnit,
  toDisplayVec,
  toDisplayPart,
} from '../offline/viewportUnits';
import { Joint } from './BodyDesign/BodyDesignLayout';
import type { FurnitureType } from '../workshop/furnitureEngine';
import {
  boxesForChair,
  boxesForLadder,
  boxesForTable,
} from '../utils/viewportFurniture3d';
import { stressRatioToHex } from '../utils/stressColor';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useTheme } from '../store/ThemeContext';
import { ViewportGuard } from './viewport/ViewportGuard';
import type { ViewportRenderMode } from '../types';

const heatmapVertexShader = `
  varying vec3 vWorldPosition;
  varying vec3 vNormal;
  void main() {
    vNormal = normalize(normalMatrix * normal);
    vec4 worldPosition = modelMatrix * vec4(position, 1.0);
    vWorldPosition = worldPosition.xyz;
    gl_Position = projectionMatrix * viewMatrix * worldPosition;
  }
`;

const heatmapFragmentShader = `
  uniform float uStressRatio;
  uniform float uTime;
  uniform float uBboxMin;
  uniform float uBboxMax;
  
  varying vec3 vWorldPosition;
  varying vec3 vNormal;
  
  vec3 getHeatmapColor(float t) {
      t = clamp(t, 0.0, 1.2);
      if (t < 0.25) return mix(vec3(0.0,0.0,0.5), vec3(0.12, 0.31, 0.78), t/0.25);
      if (t < 0.5)  return mix(vec3(0.12, 0.31, 0.78), vec3(0.0, 0.78, 1.0), (t-0.25)/0.25);
      if (t < 0.8)  return mix(vec3(0.0, 0.78, 1.0), vec3(1.0, 0.67, 0.2), (t-0.5)/0.3);
      return mix(vec3(1.0, 0.67, 0.2), vec3(1.0, 0.13, 0.0), min((t-0.8)/0.4, 1.0));
  }
  
  void main() {
      float h = (vWorldPosition.y - uBboxMin) / max(uBboxMax - uBboxMin, 0.01);
      h = clamp(h, 0.0, 1.0);
      
      float localStress = uStressRatio * (0.6 + 0.4 * h);
      
      float scanline = sin(vWorldPosition.y * 20.0 - uTime * 3.0) * 0.5 + 0.5;
      localStress += scanline * 0.15 * uStressRatio;
      
      vec3 color = getHeatmapColor(localStress);
      
      vec3 lightDir = normalize(vec3(0.5, 1.0, 0.5));
      float diff = max(dot(normalize(vNormal), lightDir), 0.0);
      float ambient = 0.4;
      
      gl_FragColor = vec4(color * (diff * 0.6 + ambient), 1.0);
  }
`;

const thermalFragmentShader = `
  uniform float uStressRatio; // acts as temperature
  uniform float uTime;
  uniform float uBboxMin;
  uniform float uBboxMax;
  
  varying vec3 vWorldPosition;
  varying vec3 vNormal;
  
  vec3 getThermalColor(float t) {
      t = clamp(t, 0.0, 1.0);
      if (t < 0.3) return mix(vec3(0.0, 0.0, 0.0), vec3(0.8, 0.0, 0.0), t/0.3); // Black to Red
      if (t < 0.7) return mix(vec3(0.8, 0.0, 0.0), vec3(1.0, 0.8, 0.0), (t-0.3)/0.4); // Red to Yellow
      return mix(vec3(1.0, 0.8, 0.0), vec3(1.0, 1.0, 1.0), (t-0.7)/0.3); // Yellow to White
  }
  
  void main() {
      float h = (vWorldPosition.y - uBboxMin) / max(uBboxMax - uBboxMin, 0.01);
      h = clamp(h, 0.0, 1.0);
      
      float localTemp = uStressRatio * (0.7 + 0.3 * h);
      float pulse = sin(vWorldPosition.y * 10.0 - uTime * 2.0) * 0.5 + 0.5;
      localTemp += pulse * 0.1 * uStressRatio;
      
      vec3 color = getThermalColor(localTemp);
      
      vec3 lightDir = normalize(vec3(0.5, 1.0, 0.5));
      float diff = max(dot(normalize(vNormal), lightDir), 0.0);
      float ambient = 0.5;
      
      gl_FragColor = vec4(color * (diff * 0.5 + ambient), 1.0);
  }
`;

const electricalFragmentShader = `
  uniform float uStressRatio;
  uniform float uTime;
  
  varying vec3 vWorldPosition;
  varying vec3 vNormal;
  
  void main() {
      float pulse = sin(vWorldPosition.y * 30.0 - uTime * 10.0) * 0.5 + 0.5;
      float intensity = 0.3 + 0.7 * pulse * uStressRatio;
      
      vec3 baseColor = vec3(0.0, 0.8, 1.0); // Cyan neon
      vec3 color = baseColor * intensity;
      
      vec3 lightDir = normalize(vec3(0.5, 1.0, 0.5));
      float diff = max(dot(normalize(vNormal), lightDir), 0.0);
      
      gl_FragColor = vec4(color + vec3(diff * 0.2), 1.0);
  }
`;

export type ViewportViewMode = 'perspective' | 'isometric';

interface Props {
  renderMode: ViewportRenderMode;
  viewMode?: ViewportViewMode;
  furnitureType?: FurnitureType;
  assemblyMembers?: StructuralMember[];
  bodyParts?: SceneObject[];
  bodyJoints?: Joint[];
  partStress?: Record<string, number>;
  loadKg?: number;
}

export const ViewportThree: React.FC<Props> = ({
  renderMode,
  viewMode = 'perspective',
  furnitureType,
  assemblyMembers,
  bodyParts,
  bodyJoints,
  partStress = {},
  loadKg = 0,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | THREE.OrthographicCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const animateRef = useRef<(() => void) | null>(null);
  const reducedMotionRef = useRef(false);
  const viewModeRef = useRef<ViewportViewMode>(viewMode);
  const viewportZoomRef = useRef(1);
  const ambientLightRef = useRef<THREE.AmbientLight | null>(null);
  const directionalLightRef = useRef<THREE.DirectionalLight | null>(null);
  const meshesRef = useRef<THREE.Object3D[]>([]);
  const activeShadersRef = useRef<THREE.ShaderMaterial[]>([]);
  const frameRef = useRef<number>(0);
  const gridRef = useRef<THREE.GridHelper | null>(null);
  const buildVersionRef = useRef(0);
  const mountedRef = useRef(true);
  const { viewportZoom, showViewportGrid } = useForgeStore();
  const { colorMode, reducedMotion } = useTheme();
  reducedMotionRef.current = reducedMotion;
  viewportZoomRef.current = viewportZoom;

  const clearMeshes = useCallback((scene: THREE.Scene) => {
    for (const m of meshesRef.current) {
      scene.remove(m);
      if (m instanceof THREE.Mesh) {
        m.geometry.dispose();
        const mat = m.material;
        if (Array.isArray(mat)) mat.forEach(x => x.dispose());
        else mat.dispose();
      }
    }
    meshesRef.current = [];
    activeShadersRef.current = [];
  }, []);

  const getMaterialForRenderMode = (
    mode: ViewportRenderMode,
    color: number | string,
    ratio: number | null,
    bMin = -0.1,
    bMax = 0.1
  ): THREE.Material => {
    if (mode === 'wireframe') {
      return new THREE.MeshBasicMaterial({ color, wireframe: true });
    } else if (mode === 'shaded') {
      return new THREE.MeshStandardMaterial({ color, roughness: 0.4, metalness: 0.2 });
    } else if (mode === 'xray') {
      return new THREE.MeshStandardMaterial({ 
        color, 
        transparent: true, 
        opacity: 0.2, 
        depthWrite: false,
        side: THREE.DoubleSide
      });
    } else if (mode === 'raytraced') {
      return new THREE.MeshPhysicalMaterial({
        color,
        roughness: 0.1,
        metalness: 0.8,
        clearcoat: 1.0,
        clearcoatRoughness: 0.1,
        envMapIntensity: 1.5,
      });
    } else if (ratio === null) {
      // Analysis modes must not turn missing solver data into a heat map.
      return new THREE.MeshStandardMaterial({ color, roughness: 0.5, metalness: 0.15 });
    } else {
      let fragShader = heatmapFragmentShader;
      if (mode === 'thermal') fragShader = thermalFragmentShader;
      else if (mode === 'electrical') fragShader = electricalFragmentShader;
      
      const shader = new THREE.ShaderMaterial({
        vertexShader: heatmapVertexShader,
        fragmentShader: fragShader,
        uniforms: {
          uStressRatio: { value: ratio },
          uTime: { value: 0 },
          uBboxMin: { value: bMin },
          uBboxMax: { value: bMax }
        }
      });
      activeShadersRef.current.push(shader);
      return shader;
    }
  };

  const rebuildModel = useCallback(
    async (scene: THREE.Scene) => {
      const buildVersion = ++buildVersionRef.current;
      clearMeshes(scene);

      try {
        let boxes = assemblyMembers?.length
          ? membersToViewportBoxes(assemblyMembers, partStress)
          : [];

        if (!boxes.length && furnitureType && (!bodyParts || bodyParts.length === 0)) {
          // Legacy furniture boxes have no stable member IDs. Keep their
          // geometry, but never guess a stress value from a display name.
          if (furnitureType === 'table') boxes = boxesForTable({});
          else if (furnitureType === 'chair') boxes = boxesForChair({});
          else boxes = boxesForLadder({});
        }

        for (const b of boxes) {
          if (!mountedRef.current || buildVersion !== buildVersionRef.current) return;
          const geo = new THREE.BoxGeometry(b.w, b.h, b.d);
          
          const ratio = b.stressRatio;
          const color = ratio === null ? 0x8a969c : stressRatioToHex(ratio);
          let mat = getMaterialForRenderMode(
            renderMode,
            color,
            ratio,
            b.cy,
            b.cy + b.h
          );
          
          const mesh = new THREE.Mesh(geo, mat);
          mesh.position.set(b.cx, b.cy + b.h / 2, b.cz);
          mesh.name = b.label ?? 'box';
          scene.add(mesh);
          meshesRef.current.push(mesh);
        }

        if (loadKg > 0 && boxes.length) {
          if (!mountedRef.current || buildVersion !== buildVersionRef.current) return;
          const topY = Math.max(...boxes.map(b => b.cy + b.h));
          const arrow = new THREE.ArrowHelper(
            new THREE.Vector3(0, -1, 0),
            new THREE.Vector3(0, topY + 0.35, 0),
            0.4,
            0xffcc00
          );
          scene.add(arrow);
          meshesRef.current.push(arrow);
        }

        if (bodyParts && bodyParts.length > 0) {
          for (const obj of bodyParts) {
            if (!mountedRef.current || buildVersion !== buildVersionRef.current) return;
            // Same boundary as the part editor: authored numbers render in the
            // common display frame (metres), whichever unit the part was made in.
            const geo = buildDisplayGeometry(obj, createBendedGeometry);
            // Body geometry has no structural-solver association in the
            // current app. Do not borrow a member result by a colliding ID.
            const stressValue = partStress[`body:${obj.id}`];
            const partRatio = typeof stressValue === 'number' && Number.isFinite(stressValue) ? stressValue : null;
            const display = toDisplayPart(obj);

            const color = partRatio === null ? 0x8a969c : stressRatioToHex(partRatio);
            const mat = getMaterialForRenderMode(renderMode, color, partRatio);

            const mesh = new THREE.Mesh(geo, mat);
            mesh.position.set(display.position.x, display.position.y, display.position.z);
            mesh.quaternion.copy(sceneOrientation(obj.rotation));
            updateHeatmapBounds(mesh);

            scene.add(mesh);
            meshesRef.current.push(mesh);
          }
        }

        if (bodyJoints && bodyJoints.length > 0) {
          for (const joint of bodyJoints) {
            if (!mountedRef.current || buildVersion !== buildVersionRef.current) return;
            let color = 0xffffff;
            if (joint.type === 'bolt') color = 0xffcc00;
            else if (joint.type === 'glue') color = 0xff00ff;
            else if (joint.type.includes('weld')) color = 0x00d4ff;

            // Joints are authored in millimetres (the assembly panel says so).
            const jointUnit = resolveLengthUnit({ lengthUnit: 'mm' }).unit;
            const sphereGeo = new THREE.SphereGeometry(toDisplayVec({ x: joint.size, y: joint.size, z: joint.size }, jointUnit).x, 16, 16);
            const sphereMat = new THREE.MeshStandardMaterial({ color, metalness: 0.8, roughness: 0.2 });
            const sphere = new THREE.Mesh(sphereGeo, sphereMat);
            const jointPos = toDisplayVec(joint.position, jointUnit);
            sphere.position.set(jointPos.x, jointPos.y, jointPos.z);

            scene.add(sphere);
            meshesRef.current.push(sphere);
          }
        }
      } catch (error) {
        console.warn('ViewportThree failed to rebuild scene', error);
      }
    },
    [
      assemblyMembers,
      bodyParts,
      bodyJoints,
      partStress,
      furnitureType,
      renderMode,
      loadKg,
      clearMeshes,
    ]
  );

  /** Frame the actual model bounds, not the much larger reference grid. */
  const fitCameraToScene = useCallback(() => {
    const camera = cameraRef.current;
    const controls = controlsRef.current;
    if (!camera || !controls || meshesRef.current.length === 0) return;
    const bounds = new THREE.Box3();
    meshesRef.current.forEach(object => bounds.expandByObject(object));
    if (bounds.isEmpty()) return;
    const size = bounds.getSize(new THREE.Vector3());
    const center = bounds.getCenter(new THREE.Vector3());
    const maxSize = Math.max(size.x, size.y, size.z, 0.01);
    if (gridRef.current) gridRef.current.position.y = bounds.min.y - maxSize * 0.01;
    const container = containerRef.current;
    const aspect = Math.max(container?.clientWidth ?? 1, 1) / Math.max(container?.clientHeight ?? 1, 1);
    const zoom = viewportZoomRef.current;
    const direction = viewModeRef.current === 'isometric'
      ? new THREE.Vector3(1, 1, 1).normalize()
      : new THREE.Vector3(1, 0.8, 1).normalize();

    controls.target.copy(center);
    if (camera instanceof THREE.OrthographicCamera) {
      const halfHeight = Math.max(maxSize * 0.8, maxSize * 0.8 / aspect);
      camera.left = -halfHeight * aspect;
      camera.right = halfHeight * aspect;
      camera.top = halfHeight;
      camera.bottom = -halfHeight;
      camera.zoom = zoom;
      camera.position.copy(center).add(direction.multiplyScalar(Math.max(maxSize * 3, 0.5)));
    } else if (camera instanceof THREE.PerspectiveCamera) {
      const fitHeight = maxSize / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
      const distance = Math.max(fitHeight, fitHeight / aspect) * 1.5;
      camera.userData.fitDistance = distance;
      camera.position.copy(center).add(direction.multiplyScalar(distance / zoom));
    }
    camera.updateProjectionMatrix();
    controls.update();
  }, []);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || rendererRef.current) return;

    mountedRef.current = true;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x151a1d);
    sceneRef.current = scene;

    const camera = new THREE.PerspectiveCamera(50, el.clientWidth / Math.max(el.clientHeight, 1), 0.01, 200);
    camera.position.set(2.2, 1.6, 2.4);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.setSize(el.clientWidth, el.clientHeight);
    el.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = !reducedMotionRef.current;
    controls.target.set(0, 0.5, 0);
    controlsRef.current = controls;

    const ambient = new THREE.AmbientLight(0x404060, 0.9);
    ambientLightRef.current = ambient;
    scene.add(ambient);
    const dir = new THREE.DirectionalLight(0x00d4ff, 1.1);
    directionalLightRef.current = dir;
    dir.position.set(3, 5, 2);
    scene.add(dir);

    const grid = new THREE.GridHelper(4, 20, 0x1e1e2a, 0x16161f);
    grid.visible = showViewportGrid;
    scene.add(grid);
    gridRef.current = grid;

    const animate = () => {
      if (!mountedRef.current) return;
      const activeCamera = cameraRef.current;
      const activeControls = controlsRef.current;
      if (!activeCamera || !activeControls) return;

      const t = performance.now() * 0.001;
      activeShadersRef.current.forEach(shader => {
        if (shader.uniforms?.uTime) shader.uniforms.uTime.value = t;
      });
      activeControls.update();
      renderer.render(scene, activeCamera);
      frameRef.current = reducedMotionRef.current ? 0 : requestAnimationFrame(animate);
    };
    animateRef.current = animate;
    animate();

    const onResize = () => {
      const w = el.clientWidth;
      const h = Math.max(el.clientHeight, 1);
      const activeCamera = cameraRef.current;
      if (activeCamera instanceof THREE.PerspectiveCamera) {
        activeCamera.aspect = w / h;
      } else if (activeCamera instanceof THREE.OrthographicCamera) {
        const halfHeight = 1.4;
        activeCamera.left = -halfHeight * (w / h);
        activeCamera.right = halfHeight * (w / h);
        activeCamera.top = halfHeight;
        activeCamera.bottom = -halfHeight;
      }
      activeCamera?.updateProjectionMatrix();
      renderer.setSize(w, h);
      if (reducedMotionRef.current && sceneRef.current && activeCamera) renderer.render(scene, activeCamera);
    };
    const ro = new ResizeObserver(onResize);
    ro.observe(el);

    return () => {
      mountedRef.current = false;
      cancelAnimationFrame(frameRef.current);
      animateRef.current = null;
      ro.disconnect();
      controls.dispose();
      clearMeshes(scene);
      if (gridRef.current) scene.remove(gridRef.current);
      renderer.dispose();
      rendererRef.current = null;
      sceneRef.current = null;
      cameraRef.current = null;
      controlsRef.current = null;
      ambientLightRef.current = null;
      directionalLightRef.current = null;
      gridRef.current = null;
      meshesRef.current = [];
      if (el.contains(renderer.domElement)) el.removeChild(renderer.domElement);
    };
  }, []);

  useEffect(() => {
    const scene = sceneRef.current;
    if (!scene) return;
    void rebuildModel(scene).then(() => {
      fitCameraToScene();
      if (reducedMotionRef.current && rendererRef.current && cameraRef.current) {
        rendererRef.current.render(scene, cameraRef.current);
      }
    });
  }, [rebuildModel, fitCameraToScene]);

  useEffect(() => {
    if (viewModeRef.current === viewMode) return;
    viewModeRef.current = viewMode;
    const el = containerRef.current;
    const renderer = rendererRef.current;
    const scene = sceneRef.current;
    if (!el || !renderer || !scene) return;

    const width = Math.max(el.clientWidth, 1);
    const height = Math.max(el.clientHeight, 1);
    const aspect = width / height;
    const nextCamera = viewMode === 'isometric'
      ? new THREE.OrthographicCamera(-1.4 * aspect, 1.4 * aspect, 1.4, -1.4, 0.01, 200)
      : new THREE.PerspectiveCamera(50, aspect, 0.01, 200);
    if (nextCamera instanceof THREE.PerspectiveCamera) nextCamera.position.set(2.2, 1.6, 2.4);
    else nextCamera.position.set(2.4, 2.4, 2.4);
    nextCamera.lookAt(0, 0.5, 0);

    controlsRef.current?.dispose();
    const nextControls = new OrbitControls(nextCamera, renderer.domElement);
    nextControls.enableDamping = !reducedMotionRef.current;
    nextControls.target.set(0, 0.5, 0);
    nextControls.update();
    cameraRef.current = nextCamera;
    controlsRef.current = nextControls;
    fitCameraToScene();
    if (reducedMotionRef.current) renderer.render(scene, nextCamera);
  }, [viewMode, fitCameraToScene]);

  useEffect(() => {
    let frame = 0;
    const applyPalette = () => {
      const scene = sceneRef.current;
      if (!scene) return;
      const tokens = getComputedStyle(document.documentElement);
      const background = tokens.getPropertyValue('--szm-viewport').trim();
      if (background) scene.background = new THREE.Color(background);
      const light = colorMode === 'light';
      if (ambientLightRef.current) {
        ambientLightRef.current.color.set(light ? 0xffffff : 0x404060);
        ambientLightRef.current.intensity = light ? 1.25 : 0.9;
      }
      if (directionalLightRef.current) {
        directionalLightRef.current.color.set(light ? 0xffffff : 0x00d4ff);
        directionalLightRef.current.intensity = light ? 1.35 : 1.1;
      }
      const grid = gridRef.current;
      const colors = grid?.geometry.getAttribute('color');
      if (grid && colors) {
        const color = new THREE.Color(light ? '#a8b2aa' : '#343c41');
        for (let index = 0; index < colors.count; index += 1) colors.setXYZ(index, color.r, color.g, color.b);
        colors.needsUpdate = true;
      }
      if (reducedMotionRef.current && rendererRef.current && cameraRef.current) {
        rendererRef.current.render(scene, cameraRef.current);
      }
    };
    applyPalette();
    frame = requestAnimationFrame(applyPalette);
    return () => cancelAnimationFrame(frame);
  }, [colorMode]);

  useEffect(() => {
    reducedMotionRef.current = reducedMotion;
    if (controlsRef.current) controlsRef.current.enableDamping = !reducedMotion;
    if (reducedMotion) {
      cancelAnimationFrame(frameRef.current);
      frameRef.current = 0;
      const scene = sceneRef.current;
      const camera = cameraRef.current;
      if (scene && camera && rendererRef.current) {
        controlsRef.current?.update();
        rendererRef.current.render(scene, camera);
      }
    } else if (!frameRef.current && animateRef.current) {
      frameRef.current = requestAnimationFrame(animateRef.current);
    }
  }, [reducedMotion]);

  useEffect(() => {
    if (gridRef.current) gridRef.current.visible = showViewportGrid;
    if (reducedMotionRef.current && sceneRef.current && cameraRef.current && rendererRef.current) {
      rendererRef.current.render(sceneRef.current, cameraRef.current);
    }
  }, [showViewportGrid]);

  useEffect(() => {
    const cam = cameraRef.current;
    if (!cam) return;
    if (cam instanceof THREE.OrthographicCamera) {
      cam.zoom = viewportZoom;
    } else {
      const fitDistance = typeof cam.userData.fitDistance === 'number' ? cam.userData.fitDistance : 2.8;
      cam.position.sub(controlsRef.current?.target ?? new THREE.Vector3()).normalize().multiplyScalar(fitDistance / viewportZoom).add(controlsRef.current?.target ?? new THREE.Vector3());
    }
    cam.updateProjectionMatrix();
    if (reducedMotionRef.current && sceneRef.current && rendererRef.current) {
      rendererRef.current.render(sceneRef.current, cam);
    }
  }, [viewportZoom, viewMode]);

  return (
    <ViewportGuard featureName="Main 3D viewport" hint="The rest of the app stays usable.">
    <div ref={containerRef} className="relative h-full min-h-[200px] w-full bg-[var(--szm-viewport)]" />
    </ViewportGuard>
  );
};
