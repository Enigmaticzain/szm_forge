#!/usr/bin/env node
/**
 * apply-p09-fix.mjs — the P09 proposal, applied mechanically to a disposable
 * copy of the review input (PR #49, 90cefe8). It changes NOTHING by itself:
 * pass one file path, review the diff, then rerun the fixture.
 *
 *   node apply-p09-fix.mjs "new ui/src/components/BodyDesign/InteractivePartEditor.tsx"
 *
 * Scope: the boolean/snip helpers `_performCSG` and `_performSnip`.
 * Licence: original review work (MIT, same as the repository).
 */
import fs from 'node:fs';

const file = process.argv[2];
if (!file) {
  console.error('usage: node apply-p09-fix.mjs <InteractivePartEditor.tsx>');
  process.exit(2);
}
const original = fs.readFileSync(file, 'utf8');
let src = original;

// 1. One helper, used by both helpers, so a brush always carries its real
//    world matrix (the evaluator composes b.matrixWorld * a.matrixWorld^-1).
const helper = `/**
 * Arm a CSG brush with a mesh's real world matrix. three-bvh-csg composes
 * \`b.matrixWorld * a.matrixWorld^-1\`, so both operands must carry their world
 * matrix; setting \`matrix\` alone leaves \`matrixWorld\` at identity.
 */
const armBrush = (mesh: THREE.Mesh): Brush => {
  const brush = new Brush(mesh.geometry, mesh.material as THREE.Material);
  brush.matrixAutoUpdate = false;
  brush.matrix.copy(mesh.matrixWorld);
  brush.matrixWorld.copy(mesh.matrixWorld);
  brush.matrixWorldNeedsUpdate = false;
  return brush;
};

`;
if (src.includes('const displayToLocal = ')) {
  src = src.replace('const displayToLocal = ', helper + 'const displayToLocal = ');
} else {
  // #48 has no displayToLocal helper; anchor on the CSG effect instead.
  src = src.replace('  // Expose CSG and bend helpers for the parent panel.', helper + '  // Expose CSG and bend helpers for the parent panel.');
}

// 2. _performCSG: armed brushes.
src = src.replace(
  /      const brush1 = new Brush\(targetMesh\.geometry, targetMesh\.material as THREE\.Material\);\n      brush1\.matrix\.copy\(targetMesh\.matrixWorld\);\s*\n\s*const brush2 = new Brush\(toolMesh\.geometry, toolMesh\.material as THREE\.Material\);\n      brush2\.matrix\.copy\(toolMesh\.matrixWorld\);/,
  '      const brush1 = armBrush(targetMesh);\n      const brush2 = armBrush(toolMesh);',
);

// 3. _performSnip: armed target and slicing box.
src = src.replace(
  /      const brush1 = new Brush\(targetMesh\.geometry, targetMesh\.material as THREE\.Material\);\n      brush1\.matrix\.copy\(targetMesh\.matrixWorld\);\n\n      \/\/ Create a huge slicing box/,
  '      const brush1 = armBrush(targetMesh);\n\n      // Create a huge slicing box',
);
src = src.replace(
  /      const brush2 = new Brush\(boxMesh\.geometry, boxMesh\.material as THREE\.Material\);\n      brush2\.matrix\.copy\(boxMesh\.matrixWorld\);/,
  '      const brush2 = armBrush(boxMesh);',
);

// 4. Both helpers: stop re-applying the target's world inverse. The library
//    already returns geometry in brush1's (target-local) frame; only the unit
//    conversion belongs to the caller.
src = src.replace(
  /      const finalGeo = result\.geometry\.clone\(\);\s*\n\s*const inverseMatrix = new THREE\.Matrix4\(\)\.copy\(targetMesh\.matrixWorld\)\.invert\(\);\n      finalGeo\.applyMatrix4\(inverseMatrix\);\s*\n\s*return finalGeo;/g,
  "      // three-bvh-csg already returns geometry in brush1's (target-local)\n"
  + '      // frame. Re-applying the target world inverse moved the stored shape by\n'
  + '      // -placement, so the part rendered at the world origin (P09/007).\n'
  + '      return result.geometry.clone();',
);
src = src.replace(
  /      const finalGeo = displayToLocal\(result\.geometry\.clone\(\), targetMesh\);\n(      \/\/ Storage keeps authored numbers: undo the display scale of the target\.\n)?      return toAuthoredGeometry\(finalGeo, targetObj\);/g,
  (match, comment) => {
    const keep = comment ? '' : '';
    return "      // The result is already target-local; only the unit is re-authored.\n      return toAuthoredGeometry(result.geometry.clone(), targetObj);" + keep;
  },
);

// 5. Remove the now-unused re-frame helper so `noUnusedLocals` stays clean.
src = src.replace(
  '/** Apply a mesh\'s inverse world matrix so a display-frame result becomes local. */\n',
  '',
);
src = src.replace(
  'const displayToLocal = (geo: THREE.BufferGeometry, mesh: THREE.Mesh): THREE.BufferGeometry => {'
  + '\n  const inverseMatrix = new THREE.Matrix4().copy(mesh.matrixWorld).invert();'
  + '\n  geo.applyMatrix4(inverseMatrix);\n  return geo;\n};\n\n',
  '',
);

if (src === original) {
  console.error('No change applied — the input does not match the reviewed revision.');
  process.exit(1);
}
fs.writeFileSync(file, src);
console.log(`applied P09 proposal to ${file}`);
