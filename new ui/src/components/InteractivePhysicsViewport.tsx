import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { useProject } from '../store/ProjectContext';
import { createBendedGeometry } from './BodyDesign/InteractivePartEditor';
import { buildDisplayGeometry, toDisplayPart } from '../offline/viewportUnits';
import { ViewportGuard } from './viewport/ViewportGuard';

interface Props {
  isPlaying: boolean;
  gravity: number;
  resetTrigger: number;
}

interface PhysicsBody {
  mesh: THREE.Mesh;
  velocity: THREE.Vector3;
  mass: number;
  restitution: number; // Bounciness
  radius: number;
}

export const InteractivePhysicsViewport: React.FC<Props> = ({ isPlaying, gravity, resetTrigger }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const frameRef = useRef<number>(0);
  const bodiesRef = useRef<PhysicsBody[]>([]);
  const isPlayingRef = useRef(isPlaying);
  const gravityRef = useRef(gravity);
  const { bodyParts, customMaterials } = useProject();
  const [physicsUnavailable, setPhysicsUnavailable] = useState(false);

  useEffect(() => {
    isPlayingRef.current = isPlaying;
  }, [isPlaying]);

  useEffect(() => {
    gravityRef.current = gravity;
  }, [gravity]);

  const initScene = () => {
    const el = containerRef.current;
    if (!el || !sceneRef.current) return;

    const scene = sceneRef.current;
    bodiesRef.current.forEach(body => {
      scene.remove(body.mesh);
      body.mesh.geometry.dispose();
      (body.mesh.material as THREE.Material).dispose();
    });
    bodiesRef.current = [];
    setPhysicsUnavailable(false);

    const floorGeo = new THREE.BoxGeometry(20, 0.5, 20);
    const floorMat = new THREE.MeshStandardMaterial({ color: 0x1e1e2a, metalness: 0.2, roughness: 0.8 });
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.position.y = -0.25;
    scene.add(floor);

    let unavailable = !bodyParts || bodyParts.length === 0;
    if (bodyParts && bodyParts.length > 0) {
      bodyParts.forEach(part => {
        const assignedMat = customMaterials.find(material => material.id === part.materialId);
        const color = assignedMat ? assignedMat.color : '#00d4ff';
        const hasMaterialPhysics = Boolean(assignedMat)
          && Number.isFinite(assignedMat!.density) && assignedMat!.density > 0
          && Number.isFinite(assignedMat!.restitution);
        if (!hasMaterialPhysics) unavailable = true;

        const geo = buildDisplayGeometry(part, createBendedGeometry);
        const mat = new THREE.MeshStandardMaterial({ color, metalness: 0.4, roughness: 0.4 });
        const mesh = new THREE.Mesh(geo, mat);
        const display = toDisplayPart(part);
        mesh.position.set(display.position.x, Math.max(display.position.y, 0) + 5, display.position.z);
        scene.add(mesh);

        if (hasMaterialPhysics && assignedMat) {
          bodiesRef.current.push({
            mesh,
            velocity: new THREE.Vector3(0, 0, 0),
            // This viewport is an illustrative Euler/bounce preview, not FEA.
            mass: assignedMat.density * 0.001,
            restitution: assignedMat.restitution,
            radius: Math.max(display.size.x, display.size.y, display.size.z) / 2,
          });
        }
      });
    }
    setPhysicsUnavailable(unavailable);
  };

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0a0a0f);
    sceneRef.current = scene;

    const camera = new THREE.PerspectiveCamera(50, el.clientWidth / Math.max(el.clientHeight, 1), 0.1, 1000);
    camera.position.set(0, 5, 15);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(el.clientWidth, el.clientHeight);
    renderer.shadowMap.enabled = true;
    el.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.target.set(0, 2, 0);
    controlsRef.current = controls;

    scene.add(new THREE.AmbientLight(0x404060, 1.2));
    const dir = new THREE.DirectionalLight(0xffffff, 1.5);
    dir.position.set(5, 10, 5);
    dir.castShadow = true;
    scene.add(dir);

    const grid = new THREE.GridHelper(20, 20, 0x2a2a3a, 0x1a1a2a);
    grid.position.y = 0.01;
    scene.add(grid);

    initScene();

    let lastTime = performance.now();

    const animate = (time: number) => {
      frameRef.current = requestAnimationFrame(animate);
      
      const dt = Math.min((time - lastTime) / 1000, 0.1); // Cap dt
      lastTime = time;

      if (isPlayingRef.current) {
        // Simple Physics Integration (Euler / Semi-implicit Euler)
        bodiesRef.current.forEach(body => {
          // Apply gravity
          body.velocity.y += gravityRef.current * dt;
          
          // Update position
          body.mesh.position.addScaledVector(body.velocity, dt);

          // Floor collision detection
          if (body.mesh.position.y - body.radius < 0) {
            body.mesh.position.y = body.radius; // Penetration resolution
            body.velocity.y = Math.abs(body.velocity.y) * body.restitution; // Bounce
            
            // Friction
            body.velocity.x *= 0.98;
            body.velocity.z *= 0.98;
          }
        });
      }

      controls.update();
      renderer.render(scene, camera);
    };
    
    frameRef.current = requestAnimationFrame(animate);

    const onResize = () => {
      const w = el.clientWidth;
      const h = el.clientHeight;
      camera.aspect = w / Math.max(h, 1);
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    const ro = new ResizeObserver(onResize);
    ro.observe(el);

    return () => {
      cancelAnimationFrame(frameRef.current);
      ro.disconnect();
      controls.dispose();
      renderer.dispose();
      if (el && renderer.domElement.parentNode === el) {
        el.removeChild(renderer.domElement);
      }
    };
  }, []);

  useEffect(() => {
    initScene();
  }, [resetTrigger, bodyParts, customMaterials]);

  return (
    <ViewportGuard featureName="Physics viewport">
      <div className="relative w-full h-full min-h-[300px]">
        <div ref={containerRef} className="w-full h-full min-h-[300px]" />
        <div className="absolute bottom-2 left-2 max-w-md rounded bg-black/70 px-2 py-1 text-[10px] text-white/80" role="status">
          {physicsUnavailable
            ? 'Physics preview unavailable: no complete user-part material data. No test bodies or default material properties were substituted.'
            : 'Illustrative Euler gravity/bounce preview only; this is not a validated structural or dynamics solver result.'}
        </div>
      </div>
    </ViewportGuard>
  );
};
