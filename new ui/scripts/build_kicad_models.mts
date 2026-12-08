/**
 * Build the offline KiCad electronics subset used by the component library.
 *
 * The selection is based on codepawl/kicad-3d-glb. Hugging Face asset downloads
 * are not required: the selected files are read from the same upstream KiCad
 * STEP library in a pinned GitHub mirror, then triangulated with the app's
 * existing OpenCascade WASM dependency.
 *
 * Usage (from the repository root):
 *   git clone --filter=blob:none --no-checkout \
 *     https://github.com/fernd4wg/kicad-packages3D .cache/kicad-packages3D
 *   node --experimental-strip-types "new ui/scripts/build_kicad_models.mts" \
 *     --source .cache/kicad-packages3D
 *
 * Output: new ui/public/models/workshop/kicad-*.glb, kicad-manifest.json and
 * the KiCad license/attribution files. Python's workshop bundle builder merges
 * the companion manifest into manifest.json.
 */
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import occtImport from 'occt-import-js';

interface Selection {
  slug: string;
  name: string;
  family: string;
  kind: string;
  designation: string;
  sourceFile: string;
  description: string;
}

interface SelectionFile {
  schemaVersion: number;
  dataset: { id: string; url: string; license: string; sourceRevision: string };
  repository: { name: string; url: string; revision: string; upstream: string };
  models: Selection[];
}

interface OcctMesh {
  name?: string;
  color?: [number, number, number];
  attributes: {
    position: { array: ArrayLike<number> };
    normal?: { array: ArrayLike<number> };
  };
  index: { array: ArrayLike<number> };
}

interface OcctResult {
  success: boolean;
  meshes: OcctMesh[];
  root?: { name?: string; meshes?: number[]; children?: unknown[] };
}

interface GlbPart {
  name: string;
  positions: Float32Array;
  normals: Float32Array;
  indices: Uint32Array;
  color: [number, number, number];
}

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, '..', '..');
const selectionPath = path.join(repoRoot, 'scripts', 'kicad_dataset_selection.json');
const outDir = path.join(repoRoot, 'new ui', 'public', 'models', 'workshop');
const selection = JSON.parse(fs.readFileSync(selectionPath, 'utf8')) as SelectionFile;
const args = process.argv.slice(2);
const sourceDir = path.resolve(args.includes('--source') ? args[args.indexOf('--source') + 1] : path.join(repoRoot, '.cache', 'kicad-packages3D'));

if (selection.schemaVersion !== 1) throw new Error(`Unsupported selection schema: ${selection.schemaVersion}`);
if (new Set(selection.models.map(model => model.slug)).size !== selection.models.length) {
  throw new Error('The KiCad selection contains duplicate slugs.');
}
if (new Set(selection.models.map(model => model.sourceFile)).size !== selection.models.length) {
  throw new Error('The KiCad selection contains duplicate source files.');
}

const sha256 = (bytes: Uint8Array | Buffer) => createHash('sha256').update(bytes).digest('hex');
const round = (value: number) => Math.round(value * 1e6) / 1e6;
const pad4 = (value: number) => (value + 3) & ~3;

function readSource(sourceFile: string): Buffer {
  return execFileSync('git', ['-C', sourceDir, 'show', `${selection.repository.revision}:${sourceFile}`], {
    maxBuffer: 64 * 1024 * 1024,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
}

function collectPartNames(root: OcctResult['root']): Map<number, string> {
  const names = new Map<number, string>();
  const walk = (node: NonNullable<OcctResult['root']>) => {
    for (const index of node.meshes ?? []) {
      if (node.name && !names.has(index)) names.set(index, node.name);
    }
    for (const child of node.children ?? []) walk(child as NonNullable<OcctResult['root']>);
  };
  if (root) walk(root);
  return names;
}

/** KiCad STEP is Z-up millimetres; the app uses Y-up and declares mm assets. */
function convertResult(result: OcctResult, slug: string): { parts: GlbPart[]; bounds: { min: number[]; max: number[] }; triangles: number } {
  if (!result.success || !Array.isArray(result.meshes) || result.meshes.length === 0) {
    throw new Error(`${slug}: OpenCascade found no readable solids.`);
  }
  const names = collectPartNames(result.root);
  const minimum = [Infinity, Infinity, Infinity];
  const maximum = [-Infinity, -Infinity, -Infinity];
  const parts: GlbPart[] = result.meshes.map((mesh, meshIndex) => {
    const sourcePositions = mesh.attributes.position.array;
    if (!sourcePositions || sourcePositions.length === 0 || sourcePositions.length % 3 !== 0) {
      throw new Error(`${slug}: mesh ${meshIndex + 1} has invalid positions.`);
    }
    const positions = new Float32Array(sourcePositions.length);
    for (let offset = 0; offset < sourcePositions.length; offset += 3) {
      // Rotation +90° around X: (x, y, z) -> (x, z, -y).
      positions[offset] = sourcePositions[offset];
      positions[offset + 1] = sourcePositions[offset + 2];
      positions[offset + 2] = -sourcePositions[offset + 1];
      for (let axis = 0; axis < 3; axis++) {
        const value = positions[offset + axis];
        if (!Number.isFinite(value)) throw new Error(`${slug}: non-finite vertex in mesh ${meshIndex + 1}.`);
        minimum[axis] = Math.min(minimum[axis], value);
        maximum[axis] = Math.max(maximum[axis], value);
      }
    }
    const sourceNormals = mesh.attributes.normal?.array;
    const normals = new Float32Array(sourcePositions.length);
    if (sourceNormals && sourceNormals.length === sourcePositions.length) {
      for (let offset = 0; offset < sourceNormals.length; offset += 3) {
        normals[offset] = sourceNormals[offset];
        normals[offset + 1] = sourceNormals[offset + 2];
        normals[offset + 2] = -sourceNormals[offset + 1];
      }
    } else {
      // OpenCascade normally supplies normals. Zero is safer than inventing a
      // normal here; the glTF consumer can compute missing normals if needed.
    }
    const indices = Uint32Array.from(mesh.index.array);
    if (indices.length === 0 || indices.length % 3 !== 0) {
      throw new Error(`${slug}: mesh ${meshIndex + 1} has no triangle indices.`);
    }
    if (indices.some(index => index >= sourcePositions.length / 3)) {
      throw new Error(`${slug}: mesh ${meshIndex + 1} has an out-of-range index.`);
    }
    const color = mesh.color ?? [0.62, 0.66, 0.7];
    return {
      name: names.get(meshIndex) || mesh.name || `${slug} part ${meshIndex + 1}`,
      positions,
      normals,
      indices,
      color,
    };
  });

  const size = maximum.map((value, axis) => value - minimum[axis]);
  if (size.some(value => !Number.isFinite(value) || value <= 0)) throw new Error(`${slug}: empty geometry bounds.`);
  const centerX = (minimum[0] + maximum[0]) / 2;
  const centerZ = (minimum[2] + maximum[2]) / 2;
  for (const part of parts) {
    for (let offset = 0; offset < part.positions.length; offset += 3) {
      part.positions[offset] -= centerX;
      part.positions[offset + 1] -= minimum[1];
      part.positions[offset + 2] -= centerZ;
    }
  }
  const bounds = {
    min: [-size[0] / 2, 0, -size[2] / 2],
    max: [size[0] / 2, size[1], size[2] / 2],
  };
  const triangles = parts.reduce((total, part) => total + part.indices.length / 3, 0);
  if (triangles > 200000) throw new Error(`${slug}: ${triangles} triangles exceeds the 200k library limit.`);
  return { parts, bounds, triangles };
}

function linearColor(value: number): number {
  const clamped = Math.max(0, Math.min(1, value));
  return clamped <= 0.04045 ? clamped / 12.92 : ((clamped + 0.055) / 1.055) ** 2.4;
}

function writeGlb(filePath: string, slug: string, parts: GlbPart[], extras: Record<string, unknown>): void {
  const chunks: Buffer[] = [];
  const bufferViews: Record<string, unknown>[] = [];
  const accessors: Record<string, unknown>[] = [];
  const meshes: Record<string, unknown>[] = [];
  const materials: Record<string, unknown>[] = [];
  const nodes: Record<string, unknown>[] = [];
  let binaryLength = 0;

  const addView = (data: Buffer, target: number): number => {
    const padding = pad4(binaryLength) - binaryLength;
    if (padding) {
      chunks.push(Buffer.alloc(padding));
      binaryLength += padding;
    }
    const index = bufferViews.length;
    bufferViews.push({ buffer: 0, byteOffset: binaryLength, byteLength: data.length, target });
    chunks.push(data);
    binaryLength += data.length;
    return index;
  };

  const addAccessor = (data: Buffer, componentType: number, count: number, type: string, target: number, minmax?: number[][]): number => {
    const accessor: Record<string, unknown> = {
      bufferView: addView(data, target), componentType, count, type,
    };
    if (minmax) {
      accessor.min = minmax[0];
      accessor.max = minmax[1];
    }
    accessors.push(accessor);
    return accessors.length - 1;
  };

  parts.forEach((part, partIndex) => {
    const positions = Buffer.from(part.positions.buffer, part.positions.byteOffset, part.positions.byteLength);
    const min = [Infinity, Infinity, Infinity];
    const max = [-Infinity, -Infinity, -Infinity];
    for (let offset = 0; offset < part.positions.length; offset += 3) {
      for (let axis = 0; axis < 3; axis++) {
        min[axis] = Math.min(min[axis], part.positions[offset + axis]);
        max[axis] = Math.max(max[axis], part.positions[offset + axis]);
      }
    }
    const attributes: Record<string, number> = {
      POSITION: addAccessor(positions, 5126, part.positions.length / 3, 'VEC3', 34962, [min, max]),
    };
    if (part.normals.some(value => value !== 0)) {
      attributes.NORMAL = addAccessor(
        Buffer.from(part.normals.buffer, part.normals.byteOffset, part.normals.byteLength),
        5126, part.normals.length / 3, 'VEC3', 34962,
      );
    }
    const indices = addAccessor(
      Buffer.from(part.indices.buffer, part.indices.byteOffset, part.indices.byteLength),
      5125, part.indices.length, 'SCALAR', 34963,
    );
    const materialIndex = materials.length;
    materials.push({
      name: `${slug}-material-${partIndex + 1}`,
      pbrMetallicRoughness: {
        baseColorFactor: [...part.color.map(linearColor), 1],
        metallicFactor: 0.35,
        roughnessFactor: 0.45,
      },
    });
    meshes.push({
      name: part.name,
      primitives: [{ attributes, indices, material: materialIndex, mode: 4 }],
    });
    nodes.push({ name: part.name, mesh: partIndex });
  });

  const binaryPadding = pad4(binaryLength) - binaryLength;
  if (binaryPadding) {
    chunks.push(Buffer.alloc(binaryPadding));
    binaryLength += binaryPadding;
  }
  const document = {
    asset: {
      version: '2.0',
      generator: 'SZM Forge KiCad STEP converter (scripts/build_kicad_models.mts + occt-import-js)',
      extras,
    },
    scene: 0,
    scenes: [{ name: slug, nodes: nodes.map((_, index) => index) }],
    nodes,
    meshes,
    materials,
    accessors,
    bufferViews,
    buffers: [{ byteLength: binaryLength }],
  };
  let json = Buffer.from(JSON.stringify(document), 'utf8');
  const jsonPadding = pad4(json.length) - json.length;
  if (jsonPadding) json = Buffer.concat([json, Buffer.alloc(jsonPadding, 0x20)]);
  const binary = Buffer.concat(chunks);
  const total = 12 + 8 + json.length + 8 + binary.length;
  const header = Buffer.alloc(12);
  header.write('glTF', 0, 'ascii');
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(total, 8);
  const jsonHeader = Buffer.alloc(8);
  jsonHeader.writeUInt32LE(json.length, 0);
  jsonHeader.write('JSON', 4, 'ascii');
  const binaryHeader = Buffer.alloc(8);
  binaryHeader.writeUInt32LE(binary.length, 0);
  binaryHeader.write('BIN\0', 4, 'ascii');
  fs.writeFileSync(filePath, Buffer.concat([header, jsonHeader, json, binaryHeader, binary]));
}

fs.mkdirSync(path.join(outDir, 'licenses'), { recursive: true });
const occt = await occtImport() as { ReadStepFile: (content: Uint8Array, params: unknown) => OcctResult };
const models: Record<string, unknown>[] = [];
let totalBytes = 0;
let totalTriangles = 0;

for (const [index, item] of selection.models.entries()) {
  const sourceBytes = readSource(item.sourceFile);
  if (!sourceBytes.subarray(0, 256).toString('latin1').includes('ISO-10303-21')) {
    throw new Error(`${item.slug}: ${item.sourceFile} is not a STEP file.`);
  }
  const sourceHash = sha256(sourceBytes);
  const result = occt.ReadStepFile(new Uint8Array(sourceBytes), { linearUnit: 'millimeter' });
  const { parts, bounds, triangles } = convertResult(result, item.slug);
  const filename = `kicad-${item.slug}.glb`;
  const outputPath = path.join(outDir, filename);
  const dimensions = bounds.max.map((value, axis) => value - bounds.min[axis]);
  const provenance = {
    visualOnly: true,
    units: 'mm',
    upAxis: 'Y',
    sourceFile: item.sourceFile,
    sourceSha256: sourceHash,
    sourceRepository: selection.repository,
    dataset: selection.dataset,
    conversion: 'OpenCascade STEP triangulation; Z-up mm rotated to Y-up mm, centered in X/Z and grounded at y=0.',
  };
  writeGlb(outputPath, `kicad-${item.slug}`, parts, provenance);
  const outputBytes = fs.readFileSync(outputPath);
  if (outputBytes.length > 10 * 1024 * 1024) throw new Error(`${item.slug}: GLB exceeds the 10 MiB library limit.`);
  totalBytes += outputBytes.length;
  totalTriangles += triangles;
  models.push({
    id: `asset-kicad-${item.slug}`,
    name: item.name,
    category: 'electronics',
    family: item.family,
    format: 'glb',
    url: `/models/workshop/${filename}`,
    units: 'mm',
    upAxis: 'Y',
    dimensions: { x: round(dimensions[0]), y: round(dimensions[1]), z: round(dimensions[2]) },
    bounds: { min: bounds.min.map(round), max: bounds.max.map(round) },
    designation: item.designation,
    tags: [item.kind, 'kicad', 'codepawl/kicad-3d-glb'],
    description: `${item.description} Real-scale KiCad model selected from the CodePawl KiCad GLB dataset.`,
    source: {
      path: `KiCad/kicad-packages3D/${item.sourceFile}`,
      sha256: sourceHash,
      license: selection.dataset.license,
      licenseFile: 'licenses/kicad-LICENSE.md',
      attributionFile: 'licenses/kicad-DATASET-NOTICE.md',
      repository: {
        name: selection.repository.name,
        url: selection.repository.url,
        revision: selection.repository.revision,
        path: item.sourceFile,
      },
      dataset: {
        id: selection.dataset.id,
        url: selection.dataset.url,
        sourceRevision: selection.dataset.sourceRevision,
        sourceFile: item.sourceFile,
      },
    },
    notes: 'Real-scale visual reference only. Mass, electrical behavior, tolerances and thermal performance are not supplied or validated. CC-BY-SA-4.0; see the retained KiCad license and dataset notice.',
    visualOnly: true,
    sha256: sha256(outputBytes),
  });
  console.log(`[${index + 1}/${selection.models.length}] ${item.slug}: ${triangles} triangles, ${dimensions.map(value => value.toFixed(2)).join(' × ')} mm, ${(outputBytes.length / 1024).toFixed(0)} KiB`);
}

const companion = {
  schemaVersion: 1,
  generatedBy: 'scripts/build_kicad_models.mts',
  sourceRevision: selection.repository.revision,
  dataset: selection.dataset,
  repository: selection.repository,
  models,
};
fs.writeFileSync(path.join(outDir, 'kicad-manifest.json'), JSON.stringify(companion, null, 2) + '\n');
fs.writeFileSync(
  path.join(outDir, 'licenses', 'kicad-LICENSE.md'),
  execFileSync('git', ['-C', sourceDir, 'show', `${selection.repository.revision}:LICENSE.md`], { encoding: 'utf8' }),
);
fs.writeFileSync(path.join(outDir, 'licenses', 'kicad-DATASET-NOTICE.md'), `# KiCad electronics dataset attribution

The electronics selection in this library is based on
[${selection.dataset.id}](${selection.dataset.url}), which identifies its source
as KiCad's \`kicad-packages3D\` library at revision
\`${selection.dataset.sourceRevision}\`.

- Original model authors: **KiCad librarians and contributors**.
- Dataset curation and GLB conversion: **CodePawl**.
- License: **Creative Commons Attribution-ShareAlike 4.0 International
  (CC-BY-SA-4.0)**, <https://creativecommons.org/licenses/by-sa/4.0/>.
- The complete KiCad library license and redistribution exception are retained
  in \`kicad-LICENSE.md\` beside this notice.

The GLB files shipped here are **not copied from the Hugging Face dataset**.
They were rebuilt locally from the corresponding KiCad STEP sources in the
pinned GitHub mirror \`${selection.repository.name}\` at revision
\`${selection.repository.revision}\`, using OpenCascade through
\`occt-import-js\`. Conversion rotates KiCad's Z-up millimetres to Y-up
millimetres, centers X/Z and grounds Y. Each GLB and its manifest entry retain
the source SHA-256, output SHA-256, source path, license and dataset provenance.

This electronics collection remains licensed under CC-BY-SA-4.0. The KiCad
license exception for electronic designs is reproduced in \`kicad-LICENSE.md\`;
it does not remove the attribution and share-alike requirements for
redistribution of this model collection itself.
`);

const currentFiles = new Set(models.map(model => path.basename(String((model as { url: string }).url))));
for (const filename of fs.readdirSync(outDir)) {
  if (filename.startsWith('kicad-') && filename.endsWith('.glb') && !currentFiles.has(filename)) {
    fs.unlinkSync(path.join(outDir, filename));
  }
}

console.log(`Built ${models.length} KiCad models (${(totalBytes / 1024 / 1024).toFixed(2)} MiB, ${totalTriangles} triangles).`);
console.log(`Manifest: ${path.relative(repoRoot, path.join(outDir, 'kicad-manifest.json'))}`);
