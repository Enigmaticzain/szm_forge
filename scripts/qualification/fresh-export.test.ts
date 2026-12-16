// @vitest-environment node
// Test-only export from the actual STEP importer and actual USD writer.
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, it } from 'vitest';
import { parseStepBytes } from './stepImport';
import { sceneToUsda } from './usdExport';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';

it('exports fresh 100 mm / 10 mm controls into both stage units for independent OpenUSD reading', async () => {
  const output = process.env.SZM_QUALIFICATION_OUT;
  if (!output) throw new Error('Missing evidence output directory');
  const bytes = readFileSync(join(__dirname, '../../node_modules/occt-import-js/test/testfiles/cube-10x10mm/Cube 10x10.stp'));
  const imported = await parseStepBytes(new Uint8Array(bytes), 'Cube 10x10');
  expect(imported.parts).toHaveLength(1);
  const geometry = imported.parts[0].geometry;
  geometry.computeBoundingBox();
  const b = geometry.boundingBox!;
  const parts: SceneObject[] = [
    {id:'manual',name:'Box 1',type:'box',lengthUnit:'mm',position:{x:80,y:0,z:-80},size:{x:100,y:100,z:100}},
    {id:'imported',name:'Cube 10x10',type:'custom',lengthUnit:'m',position:{x:-0.08,y:-0.005,z:0.08},size:{x:b.max.x-b.min.x,y:b.max.y-b.min.y,z:b.max.z-b.min.z},customGeometry:geometry},
  ];
  for (const units of ['m','mm'] as const) {
    const result = sceneToUsda(parts, {units});
    expect(result.warnings).toEqual([]);
    expect(result.partCount).toBe(2);
    writeFileSync(join(output, 'fresh-'+units+'.usda'),result.usda);
  }
});
