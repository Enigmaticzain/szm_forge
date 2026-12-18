/**
 * gltfMetrics — physical measurement, extension triage and asset-contract
 * helpers for the attributed glTF preview panel (SZM Forge 10.019).
 *
 * Everything in this module is pure: no DOM, no network, no renderer state.
 * The panel (`GltfPreview.tsx`) and its tests share these functions so the
 * measured numbers on screen come from the same code path that the proofs
 * assert against.
 *
 * Conventions (agent_plans/README.md § Asset contract):
 *  - glTF 2.0 is authored in metres; the scene boundary normalizes once and
 *    the panel displays engineering units (millimetres) converted here.
 *  - A record's `eligible` flags are read-only inputs. This module never
 *    flips them: preview alone cannot enable simulation.
 *  - Rejections are typed (`GltfPreviewError.code`) so the UI can show an
 *    honest badge/alert instead of inventing geometry.
 */
import * as THREE from 'three';

// ---------------------------------------------------------------------------
// Asset contract subset consumed by the preview
// ---------------------------------------------------------------------------

export type Permission = 'allowed' | 'denied' | 'unknown';

export interface AssetEligibility {
  preview: boolean;
  collision: boolean;
  dynamics: boolean;
  manufacture: boolean;
}

export interface AssetAttribution {
  /** Human-readable source name shown next to the link. */
  label: string;
  /** Where the asset came from (provider page, pinned revision, fixture path). */
  href: string;
}

/**
 * The fields the preview reads from a normalized asset record. A full
 * contract record (dependencies, occurrences, properties, …) is assignable
 * to this shape; extra fields are carried by the caller, not by this module.
 */
export interface AssetRecord {
  provider: string;
  package_id: string;
  revision: string;
  path: string;
  sha256: string;
  source: { metres_per_unit: number; up: 'X' | 'Y' | 'Z'; hand: 'left' | 'right' };
  attribution: AssetAttribution;
  rights: { view: Permission; redistribute: Permission };
  eligible: AssetEligibility;
  diagnostics?: string[];
}

export interface GltfJson {
  asset?: { version?: string; generator?: string };
  extensionsUsed?: string[];
  extensionsRequired?: string[];
  buffers?: Array<{ byteLength?: number; uri?: string }>;
  bufferViews?: Array<{ byteOffset?: number; byteLength?: number }>;
  images?: Array<{ uri?: string; bufferView?: number }>;
  [key: string]: unknown;
}

// ---------------------------------------------------------------------------
// Typed rejections
// ---------------------------------------------------------------------------

export type PreviewRejectionCode =
  | 'rights-denied'
  | 'preview-not-eligible'
  | 'unapproved-origin'
  | 'malformed-glb'
  | 'missing-required-extension'
  | 'external-resource'
  | 'texture-budget-exceeded'
  | 'renderer-unavailable'
  | 'load-failed';

export class GltfPreviewError extends Error {
  readonly code: PreviewRejectionCode;

  constructor(code: PreviewRejectionCode, message: string) {
    super(message);
    this.name = 'GltfPreviewError';
    this.code = code;
  }
}

// ---------------------------------------------------------------------------
// glTF container reading
// ---------------------------------------------------------------------------

const GLB_MAGIC = 0x46546c67; // 'glTF'
const GLB_CHUNK_JSON = 0x4e4f534a; // 'JSON'
const GLB_VERSION = 2;

/**
 * Read the glTF JSON document out of a GLB container or a plain .gltf JSON
 * byte string. Deliberately independent from GLTFLoader so required-extension
 * rejection happens *before* any geometry work (GLTFLoader only warns on
 * unknown required extensions — see GLTFLoader.js loadExtensions()).
 */
export function readGltfJson(bytes: ArrayBuffer): GltfJson {
  if (bytes.byteLength < 12) {
    throw new GltfPreviewError('malformed-glb', `input too small for a glTF container (${bytes.byteLength} bytes)`);
  }
  const view = new DataView(bytes);
  const magic = view.getUint32(0, true);
  if (magic !== GLB_MAGIC) {
    // Not a GLB: treat the bytes as plain glTF JSON.
    let text: string;
    try {
      text = new TextDecoder().decode(new Uint8Array(bytes));
    } catch {
      throw new GltfPreviewError('malformed-glb', 'input is neither a GLB container nor UTF-8 glTF JSON');
    }
    return parseGltfJsonText(text);
  }
  const version = view.getUint32(4, true);
  if (version !== GLB_VERSION) {
    throw new GltfPreviewError('malformed-glb', `unsupported GLB version ${version} (expected 2)`);
  }
  const total = view.getUint32(8, true);
  if (total > bytes.byteLength) {
    throw new GltfPreviewError('malformed-glb', `GLB header declares ${total} bytes but only ${bytes.byteLength} are present`);
  }
  let offset = 12;
  while (offset + 8 <= total) {
    const length = view.getUint32(offset, true);
    const type = view.getUint32(offset + 4, true);
    if (offset + 8 + length > total) {
      throw new GltfPreviewError('malformed-glb', 'GLB chunk overruns the declared container length');
    }
    if (type === GLB_CHUNK_JSON) {
      const text = new TextDecoder().decode(new Uint8Array(bytes, offset + 8, length));
      return parseGltfJsonText(text);
    }
    offset += 8 + length; // chunk lengths are already 4-byte aligned per spec
  }
  throw new GltfPreviewError('malformed-glb', 'GLB container has no JSON chunk');
}

function parseGltfJsonText(text: string): GltfJson {
  let json: unknown;
  try {
    json = JSON.parse(text);
  } catch {
    throw new GltfPreviewError('malformed-glb', 'glTF JSON chunk does not parse');
  }
  if (typeof json !== 'object' || json === null || !('asset' in json)) {
    throw new GltfPreviewError('malformed-glb', 'glTF JSON has no asset header');
  }
  return json as GltfJson;
}

// ---------------------------------------------------------------------------
// Extension triage
// ---------------------------------------------------------------------------

/**
 * Extensions this preview can honour with the loader as configured:
 * no DRACOLoader, no KTX2Loader, no MeshoptDecoder, no webp/avif decode
 * guarantee in the test harness. Anything else may still *render* when it is
 * only `extensionsUsed`, but it is reported on the unsupported-extension
 * badge; when it is `extensionsRequired` the preview refuses the asset.
 *
 * Source: GLTFLoader.js plugin registrations + loadExtensions() switch at
 * three@0.185.1 (see docs/reports/10.019/report.md for the ledger).
 */
export const SUPPORTED_GLTF_EXTENSIONS: readonly string[] = [
  'EXT_materials_bump',
  'EXT_mesh_gpu_instancing',
  'KHR_lights_punctual',
  'KHR_materials_anisotropy',
  'KHR_materials_clearcoat',
  'KHR_materials_dispersion',
  'KHR_materials_emissive_strength',
  'KHR_materials_ior',
  'KHR_materials_iridescence',
  'KHR_materials_sheen',
  'KHR_materials_specular',
  'KHR_materials_transmission',
  'KHR_materials_unlit',
  'KHR_materials_volume',
  'KHR_mesh_quantization',
  'KHR_texture_transform',
];

export interface GltfExtensionAnalysis {
  used: string[];
  required: string[];
  /** Used but not supported here — badge only, rendering may differ. */
  unsupportedUsed: string[];
  /** Required but not supported here — hard rejection. */
  missingRequired: string[];
}

export function analyzeGltfExtensions(json: GltfJson): GltfExtensionAnalysis {
  const used = Array.isArray(json.extensionsUsed) ? [...json.extensionsUsed] : [];
  const required = Array.isArray(json.extensionsRequired) ? [...json.extensionsRequired] : [];
  const supported = new Set(SUPPORTED_GLTF_EXTENSIONS);
  return {
    used,
    required,
    unsupportedUsed: used.filter(name => !supported.has(name)),
    missingRequired: required.filter(name => !supported.has(name)),
  };
}

// ---------------------------------------------------------------------------
// Fetch policy and texture budget
// ---------------------------------------------------------------------------

/** Default ceiling for embedded image bytes admitted by one preview. */
export const DEFAULT_MAX_TEXTURE_BYTES = 256 * 1024 * 1024;

/**
 * Refuse arbitrary remote fetches. Relative URLs resolve against the app
 * origin (no third-party host); absolute http(s) URLs must name an origin
 * the caller explicitly approved.
 */
export function assertApprovedSourceUrl(
  url: string,
  approvedOrigins: readonly string[] = [],
  pageOrigin?: string,
): void {
  const isRelative = !/^[a-z][a-z0-9+.\-]*:/i.test(url);
  if (isRelative) return;
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    throw new GltfPreviewError('unapproved-origin', `source URL could not be parsed: ${url}`);
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    throw new GltfPreviewError('unapproved-origin', `source protocol "${parsed.protocol}" is not fetchable by the preview`);
  }
  const base = pageOrigin ?? (typeof location !== 'undefined' ? location.origin : undefined);
  for (const entry of approvedOrigins) {
    let origin: string;
    try {
      origin = new URL(entry, base).origin;
    } catch {
      continue;
    }
    if (parsed.origin === origin) return;
  }
  throw new GltfPreviewError(
    'unapproved-origin',
    `origin ${parsed.origin} is not in the approved list for this preview`,
  );
}

/**
 * External (non-data:) buffer/image URIs would trigger arbitrary fetches from
 * GLTFLoader itself, so the preview refuses them up front. glTF assets that
 * ship self-contained (GLB or data: URIs) pass.
 */
export function findExternalUris(json: GltfJson): string[] {
  const found: string[] = [];
  for (const key of ['buffers', 'images'] as const) {
    const list = json[key];
    if (!Array.isArray(list)) continue;
    for (const item of list) {
      if (item && typeof item.uri === 'string' && !item.uri.startsWith('data:')) {
        found.push(item.uri);
      }
    }
  }
  return found;
}

function estimateDataUriBytes(uri: string): number {
  const comma = uri.indexOf(',');
  if (comma < 0) return 0;
  const meta = uri.slice(0, comma);
  const data = uri.slice(comma + 1);
  if (meta.includes(';base64')) {
    const padding = data.endsWith('==') ? 2 : data.endsWith('=') ? 1 : 0;
    return Math.max(0, Math.floor((data.length * 3) / 4) - padding);
  }
  try {
    return new TextEncoder().encode(decodeURIComponent(data)).byteLength;
  } catch {
    return data.length;
  }
}

/**
 * Pre-decode texture memory estimate: the byte length of every image source
 * the document can reach (bufferViews for GLB-embedded images, decoded size
 * for data: URIs). A conservative upper bound — decode-time GPU residency is
 * checked against the same budget after load.
 */
export function estimateImageBytes(json: GltfJson): number {
  let total = 0;
  const images = Array.isArray(json.images) ? json.images : [];
  const views = Array.isArray(json.bufferViews) ? json.bufferViews : [];
  for (const image of images) {
    if (!image) continue;
    if (typeof image.bufferView === 'number') {
      total += views[image.bufferView]?.byteLength ?? 0;
    } else if (typeof image.uri === 'string' && image.uri.startsWith('data:')) {
      total += estimateDataUriBytes(image.uri);
    }
  }
  return total;
}

// ---------------------------------------------------------------------------
// Pre-load gate — every rejection happens before the loader runs
// ---------------------------------------------------------------------------

export interface PreviewGateResult {
  json: GltfJson;
  extensions: GltfExtensionAnalysis;
  imageBytes: number;
}

/** Run all byte-level checks. Throws `GltfPreviewError` on the first refusal. */
export function gateGltfBytes(bytes: ArrayBuffer, maxTextureBytes: number = DEFAULT_MAX_TEXTURE_BYTES): PreviewGateResult {
  const json = readGltfJson(bytes);
  const extensions = analyzeGltfExtensions(json);
  if (extensions.missingRequired.length > 0) {
    throw new GltfPreviewError(
      'missing-required-extension',
      `required glTF extension(s) not supported by this preview: ${extensions.missingRequired.join(', ')}`,
    );
  }
  const external = findExternalUris(json);
  if (external.length > 0) {
    throw new GltfPreviewError(
      'external-resource',
      `external resource URI(s) refused (no arbitrary fetches): ${external.join(', ')}`,
    );
  }
  const imageBytes = estimateImageBytes(json);
  if (imageBytes > maxTextureBytes) {
    throw new GltfPreviewError(
      'texture-budget-exceeded',
      `texture payload ${imageBytes} B exceeds the ${maxTextureBytes} B preview budget`,
    );
  }
  return { json, extensions, imageBytes };
}

/** Viewing right must be explicitly granted before any bytes are fetched. */
export function assertViewAllowed(record: AssetRecord): void {
  if (record.rights.view !== 'allowed') {
    throw new GltfPreviewError(
      'rights-denied',
      `viewing right for ${record.provider}/${record.package_id} is "${record.rights.view}"`,
    );
  }
}

// ---------------------------------------------------------------------------
// Eligibility — preview alone can never enable simulation
// ---------------------------------------------------------------------------

/** Contract default: visual-only. Collision/dynamics/manufacture stay off. */
export function defaultEligibility(): AssetEligibility {
  return { preview: true, collision: false, dynamics: false, manufacture: false };
}

export function isVisualOnly(eligible: AssetEligibility): boolean {
  return !eligible.collision && !eligible.dynamics && !eligible.manufacture;
}

/** The one gate simulation code must consult — the preview never writes it. */
export function simulationEnabled(eligible: AssetEligibility): boolean {
  return eligible.dynamics === true;
}

// ---------------------------------------------------------------------------
// Physical measurement
// ---------------------------------------------------------------------------

export interface BoundsMeters {
  empty: boolean;
  min: THREE.Vector3;
  max: THREE.Vector3;
  size: THREE.Vector3;
  center: THREE.Vector3;
}

/**
 * World-axis bounds of a loaded scene, in metres.
 *
 * Reuses the pinned Three.js `Box3.expandByObject` path (via setFromObject):
 * it walks the graph and expands by each mesh's *world* transform, so a 0.1 m
 * node under a scale-2 parent measures 0.2 m. REUSE.md pins expandByObject
 * at codes/three.js-dev/src/math/Box3.js#L298 (MIT).
 */
export function measureBounds(root: THREE.Object3D): BoundsMeters {
  root.updateWorldMatrix(true, true);
  const box = new THREE.Box3().setFromObject(root);
  if (box.isEmpty()) {
    return {
      empty: true,
      min: new THREE.Vector3(),
      max: new THREE.Vector3(),
      size: new THREE.Vector3(),
      center: new THREE.Vector3(),
    };
  }
  const size = box.getSize(new THREE.Vector3());
  return {
    empty: false,
    min: box.min.clone(),
    max: box.max.clone(),
    size,
    center: box.getCenter(new THREE.Vector3()),
  };
}

/** Displayed engineering units: metres → millimetres, one decimal place. */
export function formatSizeMm(size: THREE.Vector3 | { x: number; y: number; z: number }, digits = 1): string {
  const f = (m: number) => (m * 1000).toFixed(digits);
  return `${f(size.x)} × ${f(size.y)} × ${f(size.z)} mm`;
}

// ---------------------------------------------------------------------------
// Resource accounting (the leak proof)
// ---------------------------------------------------------------------------

export interface SceneResourceCounts {
  meshes: number;
  geometries: number;
  materials: number;
  textures: number;
}

export function countSceneResources(root: THREE.Object3D): SceneResourceCounts {
  const geometries = new Set<THREE.BufferGeometry>();
  const materials = new Set<THREE.Material>();
  const textures = new Set<THREE.Texture>();
  let meshes = 0;
  root.traverse(obj => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh) return;
    meshes += 1;
    if (mesh.geometry) geometries.add(mesh.geometry);
    const list = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : [];
    for (const material of list) {
      materials.add(material);
      for (const value of Object.values(material as unknown as Record<string, unknown>)) {
        const maybe = value as { isTexture?: boolean } | null;
        if (maybe && typeof maybe === 'object' && maybe.isTexture === true) {
          textures.add(maybe as THREE.Texture);
        }
      }
    }
  });
  return { meshes, geometries: geometries.size, materials: materials.size, textures: textures.size };
}

/**
 * Release every GPU-visible resource the preview owns. Called on close and
 * on unmount; after it runs, the live geometry count for this preview is 0.
 */
export function disposeObject3D(root: THREE.Object3D): void {
  const disposedTextures = new Set<THREE.Texture>();
  const disposedMaterials = new Set<THREE.Material>();
  const disposedGeometries = new Set<THREE.BufferGeometry>();
  root.traverse(obj => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh) return;
    if (mesh.geometry && !disposedGeometries.has(mesh.geometry)) {
      disposedGeometries.add(mesh.geometry);
      mesh.geometry.dispose();
    }
    const list = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : [];
    for (const material of list) {
      if (disposedMaterials.has(material)) continue;
      disposedMaterials.add(material);
      for (const value of Object.values(material as unknown as Record<string, unknown>)) {
        const maybe = value as { isTexture?: boolean } | null;
        if (maybe && typeof maybe === 'object' && maybe.isTexture === true && !disposedTextures.has(maybe as THREE.Texture)) {
          disposedTextures.add(maybe as THREE.Texture);
          (maybe as THREE.Texture).dispose();
        }
      }
      material.dispose();
    }
  });
}
