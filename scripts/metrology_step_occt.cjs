#!/usr/bin/env node
// Independent STEP reader/triangulation via the existing UI OCCT WASM dependency.
// npm ci --prefix 'desktop-ui' --ignore-scripts; node scripts/metrology_step_occt.cjs FILE
// No generated file is executed. This never imports the fixture generator.
const fs = require('node:fs');
const path = require('node:path');
const occt = require(path.resolve(__dirname, '../desktop-ui/node_modules/occt-import-js'));

async function main() {
  if (process.argv.length !== 3) throw new Error('Usage: node scripts/metrology_step_occt.cjs FILE.step');
  const bytes = new Uint8Array(fs.readFileSync(process.argv[2]));
  const kernel = await occt();
  const result = kernel.ReadStepFile(bytes, { linearUnit: 'millimeter' });
  if (!result.success || !result.meshes.length) throw new Error('STEP contains no readable triangulated solids');
  const low = [Infinity, Infinity, Infinity];
  const high = [-Infinity, -Infinity, -Infinity];
  let signedVolume = 0;
  for (const mesh of result.meshes) {
    const pos = mesh.attributes.position.array;
    const indices = mesh.index.array;
    if (!indices.length || indices.length % 3) throw new Error('Invalid triangulation indices');
    for (let i = 0; i < pos.length; i += 3) {
      for (let j = 0; j < 3; j++) {
        low[j] = Math.min(low[j], pos[i + j]);
        high[j] = Math.max(high[j], pos[i + j]);
      }
    }
    // Signed divergence-theorem volume of outward-oriented triangles.
    // Never take abs of each triangle; inconsistent winding must remain visible.
    for (let i = 0; i < indices.length; i += 3) {
      const a = indices[i] * 3, b = indices[i + 1] * 3, c = indices[i + 2] * 3;
      signedVolume += (pos[a] * (pos[b+1]*pos[c+2] - pos[b+2]*pos[c+1])
        + pos[a+1] * (pos[b+2]*pos[c] - pos[b]*pos[c+2])
        + pos[a+2] * (pos[b]*pos[c+1] - pos[b+1]*pos[c])) / 6;
    }
  }
  console.log(JSON.stringify({ bounds_mm: [low, high], volume_mm3: signedVolume,
    solid_count: result.meshes.length }));
}
main().catch(e => { console.error(e.message); process.exitCode = 2; });
