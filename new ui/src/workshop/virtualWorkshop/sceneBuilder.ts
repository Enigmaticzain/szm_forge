/**
 * Three.js scene construction for the virtual workshop.
 *
 * Built-in equipment is procedural so the workshop can be instantiated offline,
 * including inside WebXR. Mesh-backed library items use these shapes as immediate
 * fallbacks; the viewport replaces them with the bundled STL/GLB when loaded.
 * Every item is drawn to its catalogue footprint so layout checks stay meaningful.
 */
import * as THREE from 'three';
import type { CatalogItem } from './types';

const FLOOR_SIZE = 40;

function std(color: string | number, options: Partial<THREE.MeshStandardMaterialParameters> = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness: 0.72, metalness: 0.18, ...options });
}

/** Workshop shell: floor, grid, walls, lighting and fixed furniture. */
export function buildWorkshopEnvironment(): THREE.Group {
  const group = new THREE.Group();
  group.name = 'workshop-environment';

  // Floor
  const floorGeo = new THREE.PlaneGeometry(FLOOR_SIZE, FLOOR_SIZE);
  const floorMat = std('#1b1e24', { roughness: 0.95, metalness: 0.02 });
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  floor.name = 'floor';
  group.add(floor);

  const grid = new THREE.GridHelper(FLOOR_SIZE, FLOOR_SIZE, 0x2a6f7a, 0x2a2f38);
  grid.position.y = 0.002;
  (grid.material as THREE.Material).transparent = true;
  (grid.material as THREE.Material).opacity = 0.55;
  group.add(grid);

  // Walls (back + left) so AR passthrough has a reference and VR has a room.
  const wallMat = std('#23272f', { roughness: 0.9, side: THREE.DoubleSide });
  const backWall = new THREE.Mesh(new THREE.PlaneGeometry(FLOOR_SIZE, 7), wallMat);
  backWall.position.set(0, 3.5, -FLOOR_SIZE / 2);
  group.add(backWall);

  const leftWall = new THREE.Mesh(new THREE.PlaneGeometry(FLOOR_SIZE, 7), wallMat);
  leftWall.rotation.y = Math.PI / 2;
  leftWall.position.set(-FLOOR_SIZE / 2, 3.5, 0);
  group.add(leftWall);

  // Machine-safety yellow lines on the floor.
  const lineMat = std('#e0c040', { emissive: '#3a2f00', roughness: 0.6 });
  for (const [w, d, x, z] of [
    [10, 0.08, 0, -5],
    [10, 0.08, 0, 5],
    [0.08, 10, -5, 0],
    [0.08, 10, 5, 0],
  ] as const) {
    const line = new THREE.Mesh(new THREE.BoxGeometry(w, 0.01, d), lineMat);
    line.position.set(x, 0.006, z);
    group.add(line);
  }

  // Ceiling light panels (emissive) + actual lights.
  const panelMat = std('#dfeaff', { emissive: '#9fb6d8', emissiveIntensity: 0.9 });
  for (let x = -8; x <= 8; x += 8) {
    for (let z = -8; z <= 8; z += 8) {
      const panel = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.06, 1.2), panelMat);
      panel.position.set(x, 6.6, z);
      group.add(panel);
    }
  }

  const ambient = new THREE.AmbientLight(0xb9c6d8, 0.55);
  group.add(ambient);

  const key = new THREE.DirectionalLight(0xffffff, 1.15);
  key.position.set(6, 9, 5);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.left = -14;
  key.shadow.camera.right = 14;
  key.shadow.camera.top = 14;
  key.shadow.camera.bottom = -14;
  group.add(key);

  const fill = new THREE.PointLight(0x66aaff, 18, 30, 2);
  fill.position.set(-6, 4, 6);
  group.add(fill);

  // A fixed workbench along the back wall.
  const benchMat = std('#6b4a2f', { roughness: 0.8 });
  const steelMat = std('#8b9099', { roughness: 0.4, metalness: 0.7 });
  const benchTop = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.12, 0.9), benchMat);
  benchTop.position.set(-6, 0.95, -8.5);
  benchTop.castShadow = true;
  group.add(benchTop);
  for (const [dx, dz] of [
    [-1.45, -0.38],
    [1.45, -0.38],
    [-1.45, 0.38],
    [1.45, 0.38],
  ] as const) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.9, 0.1), steelMat);
    leg.position.set(-6 + dx, 0.45, -8.5 + dz);
    group.add(leg);
  }

  // Wall-mounted tool board.
  const board = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.4, 0.06), std('#3a2f22'));
  board.position.set(6, 2.2, -FLOOR_SIZE / 2 + 0.06);
  group.add(board);
  for (let i = 0; i < 6; i += 1) {
    const tool = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.5, 0.06), steelMat);
    tool.position.set(5 + i * 0.4, 2.2, -FLOOR_SIZE / 2 + 0.11);
    group.add(tool);
  }

  return group;
}

/** Build a machine / tool / material mesh whose base sits on y = 0. */
export function buildItemMesh(item: CatalogItem): THREE.Group {
  const group = new THREE.Group();
  group.name = `item:${item.id}`;
  const { x: w, y: h, z: d } = item.footprint;
  const body = std(item.color, { roughness: 0.6, metalness: 0.25 });

  switch (item.shape) {
    case 'cylinder': {
      const radius = Math.max(w, d) / 2;
      const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, h, 28), body);
      mesh.position.y = h / 2;
      group.add(mesh);
      break;
    }
    case 'rack': {
      const frame = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), body);
      frame.position.y = h / 2;
      group.add(frame);
      // Stock bars poking out of the rack.
      const barMat = std('#c8ccd4', { metalness: 0.8, roughness: 0.3 });
      for (let i = 0; i < 4; i += 1) {
        const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, w * 1.25, 12), barMat);
        bar.rotation.z = Math.PI / 2;
        bar.position.set(0, 0.35 + i * (h - 0.5) / 3, 0);
        group.add(bar);
      }
      break;
    }
    case 'bench': {
      const top = new THREE.Mesh(new THREE.BoxGeometry(w, 0.12, d), body);
      top.position.y = h - 0.06;
      group.add(top);
      for (const [dx, dz] of [
        [-w / 2 + 0.1, -d / 2 + 0.1],
        [w / 2 - 0.1, -d / 2 + 0.1],
        [-w / 2 + 0.1, d / 2 - 0.1],
        [w / 2 - 0.1, d / 2 - 0.1],
      ] as const) {
        const leg = new THREE.Mesh(new THREE.BoxGeometry(0.1, h - 0.12, 0.1), body);
        leg.position.set(dx, (h - 0.12) / 2, dz);
        group.add(leg);
      }
      break;
    }
    case 'robot': {
      const base = new THREE.Mesh(new THREE.CylinderGeometry(w * 0.32, w * 0.36, 0.25, 24), body);
      base.position.y = 0.125;
      group.add(base);
      const column = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.2, h * 0.5, 20), body);
      column.position.y = 0.25 + h * 0.25;
      group.add(column);
      const arm = new THREE.Mesh(new THREE.BoxGeometry(0.22, h * 0.5, 0.22), std('#d8a24a'));
      arm.position.set(0.3, 0.25 + h * 0.45, 0);
      arm.rotation.z = -0.5;
      group.add(arm);
      const wrist = new THREE.Mesh(new THREE.SphereGeometry(0.14, 16, 12), std('#c0c4cc'));
      wrist.position.set(0.62, 0.25 + h * 0.62, 0);
      group.add(wrist);
      break;
    }
    case 'cabinet': {
      const box = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), body);
      box.position.y = h / 2;
      group.add(box);
      const door = new THREE.Mesh(
        new THREE.BoxGeometry(w * 0.86, h * 0.8, 0.03),
        std('#2f333b', { roughness: 0.5, metalness: 0.4 }),
      );
      door.position.set(0, h / 2, d / 2 + 0.01);
      group.add(door);
      break;
    }
    case 'box':
    default: {
      const box = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), body);
      box.position.y = h / 2;
      box.castShadow = true;
      group.add(box);
      // A darker plinth gives every machine a visual "base".
      const plinth = new THREE.Mesh(
        new THREE.BoxGeometry(w * 1.02, Math.min(0.12, h * 0.2), d * 1.02),
        std('#22262d', { roughness: 0.8 }),
      );
      plinth.position.y = Math.min(0.06, h * 0.1);
      group.add(plinth);
      break;
    }
  }

  group.userData.catalogId = item.id;
  group.traverse(obj => {
    if (obj instanceof THREE.Mesh) {
      obj.castShadow = true;
      obj.receiveShadow = true;
      obj.userData.catalogId = item.id;
    }
  });
  return group;
}

/**
 * Status tower light added to every placed item so machine state is readable
 * at a glance from across the workshop (and inside a headset).
 * The lamp mesh is exposed as `group.userData.lamp`.
 */
export function buildStatusBeacon(mountHeight: number): THREE.Group {
  const group = new THREE.Group();
  group.name = 'status-beacon';

  const pole = new THREE.Mesh(
    new THREE.CylinderGeometry(0.02, 0.02, 0.5, 8),
    std('#9aa0a8', { metalness: 0.7, roughness: 0.35 }),
  );
  pole.position.y = 0.25;
  group.add(pole);

  const lamp = new THREE.Mesh(
    new THREE.SphereGeometry(0.09, 16, 12),
    new THREE.MeshStandardMaterial({
      color: '#555f6b',
      emissive: '#22303a',
      emissiveIntensity: 0.8,
      roughness: 0.4,
    }),
  );
  lamp.position.y = 0.55;
  lamp.name = 'beacon-lamp';
  group.add(lamp);

  group.position.y = mountHeight;
  group.userData.lamp = lamp;
  return group;
}

export const STATE_COLORS: Record<string, { color: string; emissive: string }> = {
  idle: { color: '#5b6672', emissive: '#1b2530' },
  running: { color: '#37d67a', emissive: '#0d5c2c' },
  fault: { color: '#ff4d4d', emissive: '#7a1010' },
  maintenance: { color: '#ffb020', emissive: '#7a5200' },
};

/** Recursively dispose geometries/materials of a scene subtree. */
export function disposeObject(root: THREE.Object3D): void {
  root.traverse(obj => {
    if (obj instanceof THREE.Mesh) {
      obj.geometry.dispose();
      const material = obj.material;
      if (Array.isArray(material)) material.forEach(m => m.dispose());
      else material.dispose();
    }
  });
}

export const WORKSHOP_FLOOR_SIZE = FLOOR_SIZE;
