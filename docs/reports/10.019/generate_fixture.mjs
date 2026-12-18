#!/usr/bin/env node
// 10.019 — owned fixture generator (no third-party payload, no dependencies).
//
// Builds `new ui/src/components/assets/fixtures/owned_box0p1_scale2.glb`:
// a glTF 2.0 GLB containing one 100 mm (0.1 m) cube mesh under a child node,
// whose parent root node carries scale [2, 2, 2]. The world-space bounding
// box of the loaded scene must therefore measure 200 mm across every axis.
//
// Run from the repository root:
//   node docs/reports/10.019/generate_fixture.mjs
//
// The bytes are deterministic (fixed key order, fixed geometry), so the
// SHA-256 printed at the end is stable across regenerations.

import { createHash } from 'node:crypto';
import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const repoRoot = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const outPath = join(repoRoot, 'new ui', 'src', 'components', 'assets', 'fixtures', 'owned_box0p1_scale2.glb');

const H = 0.05; // half edge of the 0.1 m cube, in metres (glTF unit)

// --- 100 mm cube: 24 vertices (per-face normals), 36 indices -------------
const faces = [
  { n: [1, 0, 0], u: [0, 1, 0], v: [0, 0, 1] }, // +X
  { n: [-1, 0, 0], u: [0, 0, 1], v: [0, 1, 0] }, // -X
  { n: [0, 1, 0], u: [0, 0, 1], v: [1, 0, 0] }, // +Y
  { n: [0, -1, 0], u: [1, 0, 0], v: [0, 0, 1] }, // -Y
  { n: [0, 0, 1], u: [1, 0, 0], v: [0, 1, 0] }, // +Z
  { n: [0, 0, -1], u: [0, 1, 0], v: [1, 0, 0] }, // -Z
];

const positions = [];
const normals = [];
const indices = [];
for (const { n, u, v } of faces) {
  const base = positions.length / 3;
  for (const [a, b] of [[-H, -H], [H, -H], [H, H], [-H, H]]) {
    positions.push(a * u[0] + b * v[0], a * u[1] + b * v[1], a * u[2] + b * v[2]);
    normals.push(n[0], n[1], n[2]);
  }
  indices.push(base, base + 1, base + 2, base, base + 2, base + 3);
}

const posBytes = new Float32Array(positions).buffer;
const nrmBytes = new Float32Array(normals).buffer;
const idxBytes = new Uint16Array(indices).buffer;
const bin = Buffer.concat([Buffer.from(posBytes), Buffer.from(nrmBytes), Buffer.from(idxBytes)]);
if (bin.byteLength !== 648) throw new Error(`unexpected bin size ${bin.byteLength}`);

// --- glTF 2.0 JSON (stable key order) ------------------------------------
const gltf = {
  asset: { version: '2.0', generator: 'szm-forge 10.019 owned fixture generator' },
  scene: 0,
  scenes: [{ nodes: [0] }],
  nodes: [
    { name: 'scale2-root', children: [1], scale: [2, 2, 2] },
    { name: 'box-0p1m', mesh: 0 },
  ],
  meshes: [
    {
      name: 'box-0p1m-mesh',
      primitives: [{ attributes: { POSITION: 0, NORMAL: 1 }, indices: 2, material: 0 }],
    },
  ],
  materials: [
    {
      name: 'owned-default',
      pbrMetallicRoughness: {
        baseColorFactor: [0.8, 0.8, 0.85, 1],
        metallicFactor: 0.1,
        roughnessFactor: 0.6,
      },
    },
  ],
  buffers: [{ byteLength: bin.byteLength }],
  bufferViews: [
    { buffer: 0, byteOffset: 0, byteLength: 288, target: 34962 },
    { buffer: 0, byteOffset: 288, byteLength: 288, target: 34962 },
    { buffer: 0, byteOffset: 576, byteLength: 72, target: 34963 },
  ],
  accessors: [
    {
      bufferView: 0,
      componentType: 5126,
      count: 24,
      type: 'VEC3',
      min: [-H, -H, -H],
      max: [H, H, H],
    },
    { bufferView: 1, componentType: 5126, count: 24, type: 'VEC3' },
    { bufferView: 2, componentType: 5123, count: 36, type: 'SCALAR' },
  ],
};

// --- GLB container --------------------------------------------------------
const jsonChunkBody = Buffer.from(JSON.stringify(gltf), 'utf8');
const jsonPad = (4 - (jsonChunkBody.byteLength % 4)) % 4;
const jsonChunk = Buffer.concat([jsonChunkBody, Buffer.alloc(jsonPad, 0x20)]); // pad with spaces
const binPad = (4 - (bin.byteLength % 4)) % 4;
const binChunk = Buffer.concat([bin, Buffer.alloc(binPad, 0x00)]);

const header = Buffer.alloc(12);
header.writeUInt32LE(0x46546c67, 0); // 'glTF'
header.writeUInt32LE(2, 4);
header.writeUInt32LE(12 + 8 + jsonChunk.byteLength + 8 + binChunk.byteLength, 8);

const chunk = (type, body) => {
  const prefix = Buffer.alloc(8);
  prefix.writeUInt32LE(body.byteLength, 0);
  prefix.writeUInt32LE(type, 4);
  return Buffer.concat([prefix, body]);
};

const glb = Buffer.concat([
  header,
  chunk(0x4e4f534a, jsonChunk), // JSON
  chunk(0x004e4942, binChunk), // BIN
]);

mkdirSync(dirname(outPath), { recursive: true });
writeFileSync(outPath, glb);
const sha = createHash('sha256').update(glb).digest('hex');
console.log(`wrote ${outPath}`);
console.log(`bytes ${glb.byteLength}`);
console.log(`sha256 ${sha}`);
