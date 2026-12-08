/** Real STL/GLB loading shared by the component library and workshop. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { CatalogItem } from '../../workshop/virtualWorkshop/types';
import { COMPONENT_LIBRARY, type LibraryModel } from './componentLibrary';

const bufferCache = new Map<string, Promise<ArrayBuffer>>();

async function fetchModelBuffer(url: string): Promise<ArrayBuffer> {
  const cached = bufferCache.get(url);
  if (cached) return cached;
  const pending = fetch(url).then(async response => {
    if (!response.ok) throw new Error(`Could not load 3D asset (${response.status}): ${url}`);
    return response.arrayBuffer();
  });
  bufferCache.set(url, pending);
  try {
    return await pending;
  } catch (error) {
    bufferCache.delete(url);
    throw error;
  }
}

function placeOnFloor(geometry: THREE.BufferGeometry): THREE.BufferGeometry {
  geometry.computeBoundingBox();
  const box = geometry.boundingBox;
  if (!box || !Number.isFinite(box.min.x + box.min.y + box.min.z + box.max.x + box.max.y + box.max.z)) {
    throw new Error('The 3D asset has no finite bounds.');
  }
  const center = box.getCenter(new THREE.Vector3());
  geometry.translate(-center.x, -box.min.y, -center.z);
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return geometry;
}

/** STL sources are Z-up millimetres; the application viewport is Y-up. */
export function parseStlGeometry(buffer: ArrayBuffer): THREE.BufferGeometry {
  const geometry = new STLLoader().parse(buffer);
  geometry.rotateX(-Math.PI / 2);
  if (!geometry.getAttribute('normal')) geometry.computeVertexNormals();
  return placeOnFloor(geometry);
}

function disposableMaterials(root: THREE.Object3D) {
  root.traverse(object => {
    if (!(object instanceof THREE.Mesh)) return;
    const materials = Array.isArray(object.material) ? object.material : [object.material];
    materials.forEach(material => material.dispose());
  });
}

/** Merge a self-contained GLB into one CAD mesh, preserving its Y-up pose. */
export async function parseGlbGeometry(buffer: ArrayBuffer): Promise<THREE.BufferGeometry> {
  const gltf = await new GLTFLoader().parseAsync(buffer, '');
  const parts: THREE.BufferGeometry[] = [];
  try {
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse(object => {
      if (!(object instanceof THREE.Mesh)) return;
      let geometry = object.geometry.clone();
      geometry.applyMatrix4(object.matrixWorld);
      if (geometry.index) {
        const nonIndexed = geometry.toNonIndexed();
        geometry.dispose();
        geometry = nonIndexed;
      }
      // CAD meshes use one material. Drop skin/morph/UV attributes so meshes
      // with different source schemas can be merged deterministically.
      for (const name of Object.keys(geometry.attributes)) {
        if (name !== 'position' && name !== 'normal') geometry.deleteAttribute(name);
      }
      geometry.morphAttributes = {};
      geometry.morphTargetsRelative = false;
      if (!geometry.getAttribute('normal')) geometry.computeVertexNormals();
      parts.push(geometry);
    });
    if (parts.length === 0) throw new Error('The GLB contains no readable triangle meshes.');
    const merged = parts.length === 1 ? parts[0].clone() : mergeGeometries(parts, false);
    if (!merged) throw new Error('The GLB meshes could not be combined.');
    return placeOnFloor(merged);
  } finally {
    parts.forEach(part => part.dispose());
    gltf.scene.traverse(object => {
      if (object instanceof THREE.Mesh) object.geometry.dispose();
    });
    disposableMaterials(gltf.scene);
  }
}

export async function loadLibraryGeometry(model: LibraryModel): Promise<THREE.BufferGeometry> {
  const buffer = await fetchModelBuffer(model.url);
  return model.format === 'stl' ? parseStlGeometry(buffer) : parseGlbGeometry(buffer);
}

/** Convert source metres to the CAD scene's millimetre coordinate system. */
export function geometryInMillimetres(model: LibraryModel, geometry: THREE.BufferGeometry): THREE.BufferGeometry {
  if (model.units === 'm') geometry.scale(1000, 1000, 1000);
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return geometry;
}

/** Load a catalogue model and fit it inside its declared workshop footprint. */
export async function loadCatalogModelGroup(item: CatalogItem): Promise<THREE.Group> {
  const model = COMPONENT_LIBRARY.find(entry => entry.id === item.assetId);
  if (!model) throw new Error(`No library model is linked to ${item.id}.`);
  const geometry = await loadLibraryGeometry(model);
  geometry.computeBoundingBox();
  const size = geometry.boundingBox!.getSize(new THREE.Vector3());
  if (size.x <= 0 || size.y <= 0 || size.z <= 0) throw new Error(`Model ${model.id} has empty geometry.`);
  const { x: width, y: height, z: depth } = item.footprint;
  const scale = Math.min(width / size.x, height / size.y, depth / size.z);
  const material = new THREE.MeshStandardMaterial({ color: item.color, roughness: 0.55, metalness: 0.28 });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.scale.setScalar(scale);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  const group = new THREE.Group();
  group.name = `model:${item.id}`;
  group.add(mesh);
  return group;
}

