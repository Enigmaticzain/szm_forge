import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { FlaskConical, Play } from 'lucide-react';
import { useProject } from '../../store/ProjectContext';
import { ViewportGuard } from '../viewport/ViewportGuard';

/**
 * An illustrative Three.js preview only. It deliberately has no friction,
 * efficiency, wear, mass, ranking, or solver result: those require a validated
 * mechanism model and material evidence.
 */
export const ChainSprocketLab: React.FC = () => {
  const { customMaterials } = useProject();
  const [driverTeeth, setDriverTeeth] = useState(15);
  const [drivenTeeth, setDrivenTeeth] = useState(45);
  const [rpm, setRpm] = useState(1000);
  const [torque, setTorque] = useState(50);
  const [activeMaterialId, setActiveMaterialId] = useState<string | null>(null);
  const [isSimulating, setIsSimulating] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const animationRef = useRef<number>(0);
  const mechanismGroupRef = useRef<THREE.Group>(new THREE.Group());
  const driverRef = useRef<THREE.Group | null>(null);
  const drivenRef = useRef<THREE.Group | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const scene = new THREE.Scene();
    sceneRef.current = scene;
    const camera = new THREE.PerspectiveCamera(50, el.clientWidth / Math.max(el.clientHeight, 1), 0.1, 1000);
    camera.position.set(0, 0, 150);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(window.devicePixelRatio);
    renderer.setSize(el.clientWidth, el.clientHeight);
    el.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controlsRef.current = controls;
    scene.add(new THREE.AmbientLight(0xffffff, 0.6));
    const dirLight = new THREE.DirectionalLight(0xffffff, 0.8);
    dirLight.position.set(50, 50, 50);
    scene.add(dirLight);
    scene.add(mechanismGroupRef.current);

    const onResize = () => {
      camera.aspect = el.clientWidth / Math.max(el.clientHeight, 1);
      camera.updateProjectionMatrix();
      renderer.setSize(el.clientWidth, el.clientHeight);
    };
    window.addEventListener('resize', onResize);

    return () => {
      window.removeEventListener('resize', onResize);
      cancelAnimationFrame(animationRef.current);
      controls.dispose();
      renderer.dispose();
      if (renderer.domElement.parentElement === el) el.removeChild(renderer.domElement);
      sceneRef.current = null;
      rendererRef.current = null;
      cameraRef.current = null;
      controlsRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = mechanismGroupRef.current;
    while (group.children.length > 0) group.remove(group.children[0]);

    const matInfo = customMaterials.find(material => material.id === activeMaterialId);
    const material = new THREE.MeshStandardMaterial({
      color: matInfo?.color ?? '#888888',
      metalness: 0.6,
      roughness: 0.4,
    });

    const createSprocket = (teeth: number, radius: number) => {
      const sprocket = new THREE.Group();
      const bodyGeometry = new THREE.CylinderGeometry(radius - 2, radius - 2, 4, 32);
      bodyGeometry.rotateX(Math.PI / 2);
      sprocket.add(new THREE.Mesh(bodyGeometry, material));
      for (let index = 0; index < teeth; index += 1) {
        const angle = (index / teeth) * Math.PI * 2;
        const tooth = new THREE.Mesh(new THREE.BoxGeometry(3, 4, 3), material);
        tooth.position.set(Math.cos(angle) * radius, Math.sin(angle) * radius, 0);
        tooth.rotation.z = angle;
        sprocket.add(tooth);
      }
      return sprocket;
    };

    const driverRadius = driverTeeth * 0.8;
    const drivenRadius = drivenTeeth * 0.8;
    const distance = driverRadius + drivenRadius + 20;
    const driver = createSprocket(driverTeeth, driverRadius);
    driver.position.set(-distance / 2, 0, 0);
    group.add(driver);
    driverRef.current = driver;
    const driven = createSprocket(drivenTeeth, drivenRadius);
    driven.position.set(distance / 2, 0, 0);
    group.add(driven);
    drivenRef.current = driven;

    // Geometry only: these spans are not a validated chain-link model.
    const chain = new THREE.Group();
    const chainMaterial = new THREE.MeshStandardMaterial({ color: 0x333333, metalness: 0.8 });
    const topLink = new THREE.Mesh(new THREE.BoxGeometry(distance, 2, 6), chainMaterial);
    topLink.position.set(0, driverRadius + (drivenRadius - driverRadius) / 2, 0);
    topLink.rotation.z = Math.atan2(drivenRadius - driverRadius, distance);
    chain.add(topLink);
    const bottomLink = new THREE.Mesh(new THREE.BoxGeometry(distance, 2, 6), chainMaterial);
    bottomLink.position.set(0, -(driverRadius + (drivenRadius - driverRadius) / 2), 0);
    bottomLink.rotation.z = -Math.atan2(drivenRadius - driverRadius, distance);
    chain.add(bottomLink);
    group.add(chain);

    return () => {
      group.traverse(object => {
        if (object instanceof THREE.Mesh) {
          object.geometry.dispose();
          if (Array.isArray(object.material)) object.material.forEach(item => item.dispose());
          else object.material.dispose();
        }
      });
    };
  }, [driverTeeth, drivenTeeth, activeMaterialId, customMaterials]);

  useEffect(() => {
    const clock = new THREE.Clock();
    const animate = () => {
      animationRef.current = requestAnimationFrame(animate);
      const delta = clock.getDelta();
      if (isSimulating && driverRef.current && drivenRef.current) {
        const speed = (rpm / 60) * Math.PI * 2 * delta;
        driverRef.current.rotation.z -= speed;
        drivenRef.current.rotation.z -= speed * (driverTeeth / drivenTeeth);
      }
      controlsRef.current?.update();
      if (sceneRef.current && cameraRef.current && rendererRef.current) {
        rendererRef.current.render(sceneRef.current, cameraRef.current);
      }
    };
    animate();
    return () => cancelAnimationFrame(animationRef.current);
  }, [isSimulating, driverTeeth, drivenTeeth, rpm]);

  return (
    <ViewportGuard featureName="Chain & sprocket lab">
      <div className="h-full w-full flex bg-forge-black relative">
        <aside className="w-[300px] border-r border-forge-border bg-forge-dark/80 flex flex-col flex-shrink-0 z-10 p-4 overflow-y-auto">
          <h3 className="text-[10px] font-bold tracking-widest text-forge-text-dim mb-3 flex items-center gap-2">
            <FlaskConical size={12} className="text-forge-accent" />
            ILLUSTRATIVE PREVIEW
          </h3>
          <p className="text-[9px] leading-relaxed text-forge-text-muted mb-4">
            These are geometry and motion controls only. No friction, efficiency, wear, mass, ranking, or engineering result is calculated.
          </p>

          <label className="block mb-4 text-[9px] font-mono text-forge-text-muted">
            PREVIEW MATERIAL
            <select
              aria-label="Preview material"
              value={activeMaterialId ?? ''}
              onChange={event => setActiveMaterialId(event.target.value || null)}
              className="mt-1 w-full bg-forge-dark border border-forge-border rounded px-2 py-1 text-forge-text"
            >
              <option value="">Unassigned / neutral preview</option>
              {customMaterials.map(material => <option key={material.id} value={material.id}>{material.name}</option>)}
            </select>
          </label>

          <div className="space-y-4 mb-6">
            {[
              { label: 'DRIVER TEETH', value: driverTeeth, set: setDriverTeeth, min: 10, max: 40, step: 1 },
              { label: 'DRIVEN TEETH', value: drivenTeeth, set: setDrivenTeeth, min: 10, max: 80, step: 1 },
              { label: 'RPM', value: rpm, set: setRpm, min: 100, max: 5000, step: 100 },
              { label: 'TORQUE (N·m) · INPUT ONLY', value: torque, set: setTorque, min: 10, max: 1000, step: 10 },
            ].map(control => (
              <div key={control.label}>
                <div className="flex justify-between mb-1">
                  <span className="text-[9px] font-mono text-forge-text-muted">{control.label}</span>
                  <span className="text-[9px] font-mono text-forge-accent">{control.value}</span>
                </div>
                <input
                  aria-label={control.label}
                  type="range"
                  min={control.min}
                  max={control.max}
                  step={control.step}
                  value={control.value}
                  onChange={event => control.set(Number(event.target.value))}
                  className="w-full"
                />
              </div>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setIsSimulating(value => !value)}
            className={`w-full py-2 border rounded flex items-center justify-center gap-2 transition-colors mb-4 ${
              isSimulating ? 'bg-forge-red/20 text-forge-red border-forge-red/40' : 'bg-forge-green/20 text-forge-green border-forge-green/40'
            }`}
          >
            <Play size={14} />
            <span className="text-[10px] font-bold">{isSimulating ? 'STOP MOTION PREVIEW' : 'START MOTION PREVIEW'}</span>
          </button>
          <p className="text-[8px] leading-relaxed text-forge-text-muted">
            Torque is retained as an authored input for future validated analysis; it is not used to invent a result here.
          </p>
        </aside>

        <main className="flex-1 flex flex-col relative overflow-hidden">
          <div ref={containerRef} className="absolute inset-0 z-10" />
          <div className="absolute top-4 left-4 right-4 z-20 pointer-events-none rounded border border-forge-border bg-forge-panel/90 p-2 text-[9px] leading-relaxed text-forge-text-muted">
            3D geometry and motion preview only — not a validated mechanism or solver result.
          </div>
        </main>
      </div>
    </ViewportGuard>
  );
};
