import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { root, uiRequire, withUI } from '../../../experimental/core_engineering/ui/runtime.mjs';

const experimental = '/../experimental/core_engineering/ui/';
const point = x => ({ x, y: 0, z: 0 });
const box = (id, length) => ({
  id, type: 'box', name: id, lengthUnit: 'mm', position: point(0),
  size: { x: length, y: 20, z: 10 },
});

test('React store edits, revision history and recovery snapshot', async t => {
  const { JSDOM } = uiRequire('jsdom');
  const { window } = new JSDOM('<body></body>', { url: 'http://localhost' });
  Object.assign(globalThis, { window, document: window.document, localStorage: window.localStorage });
  const { act, renderHook } = uiRequire('@testing-library/react');
  await withUI(async load => {
    const { useProject, ProjectProvider } = await load('/src/store/ProjectContext.tsx');
    const { decodeProjectFile, restoreProjectFile, loadPersistedProject, persistProject } =
      await load('/src/offline/projectPersistence.ts');
    const { legacyPlacement } = await load(experimental + 'projection.ts');
    const { result, unmount } = renderHook(() => useProject(), { wrapper: ProjectProvider });
    t.after(() => { unmount(); window.close(); });
    const original = JSON.stringify({
      version: 1, savedAt: 0, bodyParts: [{ ...box('A', 1), lengthUnit: 'm' }, box('B', 80)],
    });
    const move = { unit: 'mm', frame: 'world', translation: point(150) };
    const edit = placement => {
      act(() => { result.current.openProjectFile(original); });
      act(() => { result.current.updateOccurrenceTransform('occ-A', placement); });
      return decodeProjectFile(result.current.exportProjectFile());
    };

    // UI-01. Exercise the actual store without pre-converting the edit.
    const repaired = edit(move);
    assert.deepEqual(repaired.partContract.occurrences[0].placement, legacyPlacement(move, 'm'));
    for (const bad of [{ ...move, unit: 'ft' }, { ...move, rotation: {} },
      { ...move, frame: 'local' }, { ...move, translation: point(NaN) }]) {
      assert.throws(() => result.current.updateOccurrenceTransform('occ-A', bad));
      assert.deepEqual(decodeProjectFile(result.current.exportProjectFile()).partContract, repaired.partContract);
    }
    assert.equal(repaired.bodyParts[0].position.x, 0.15);
    assert.deepEqual(repaired.partContract.occurrences.map(o => o.revision), [2, 1]);
    assert.throws(() => legacyPlacement(move), /explicit units/);
    assert.throws(() => legacyPlacement({ ...move, rotation: {} }, 'm'), /rotation/);
    assert.equal(persistProject(repaired).ok, true);
    const recovery = localStorage.getItem('szm_forge_project_v1');
    for (const bad of ['{', '{"version":2}', '{"version":1,"savedAt":0,"partContract":{"contractVersion":2}}']) {
      assert.throws(() => restoreProjectFile(bad), /preserved/);
      assert.equal(localStorage.getItem('szm_forge_project_v1'), recovery);
    }
    assert.equal(loadPersistedProject().data.bodyParts[0].position.x, 0.15);
    // UI-07. The provider now projects CAD occurrences without duplicating rows.
    const contract = JSON.parse(readFileSync(root + '../tests/fixtures/005-part-contract.v1.json'));
    act(() => { result.current.openProjectFile(JSON.stringify({version: 1, savedAt: 0, partContract: contract})); });
    assert.equal(result.current.partContract.occurrences.length, 2);
    assert.equal(result.current.occurrences.length, 2);
    assert.equal(result.current.bodyParts.length, 0);
    assert.deepEqual(result.current.occurrences.map(o => o.occurrenceId), ['occ-plate-left', 'occ-plate-right']);
    assert.equal(result.current.bomRows[0].quantity, 2);
    const right = result.current.inspect({ occurrenceId: 'occ-plate-right' });
    assert.ok(Math.abs(right.world.min.x - 0.110) < 1e-12 && Math.abs(right.world.max.x - 0.170) < 1e-12);
    assert.ok(Math.abs(right.local.massKg - 0.56664) < 1e-12);
    const savedCad = result.current.exportProjectFile();
    execFileSync(process.execPath, [fileURLToPath(new URL('./restart.mjs', import.meta.url))],
      { input: savedCad, timeout: 30000 });
    act(() => { result.current.openProjectFile(savedCad); });
    assert.equal(result.current.bodyParts.length, 0);
    assert.equal(result.current.occurrences.length, 2);
    const { cadBoxOccurrences } = await load(experimental + 'legacy.ts');
    const { computeWorldAabb } = await load('/src/store/ProjectContext.tsx');
    const projected = cadBoxOccurrences(result.current.partContract);
    assert.deepEqual(projected.map(o => o.occurrenceId), ['occ-plate-left', 'occ-plate-right']);
    const { min, max } = computeWorldAabb(projected[1]);
    assert.ok(Math.abs(min.x - 0.110) < 1e-12 && Math.abs(max.x - 0.170) < 1e-12);
    contract.occurrences[1].placement.rotation.axis.x = 1;
    assert.throws(() => cadBoxOccurrences(contract), /rotation axis/);
    act(() => { result.current.openProjectFile(JSON.stringify({version: 1, savedAt: 0, partContract: contract})); });
    assert.match(result.current.projectionError, /rotation axis/);
    assert.equal(result.current.occurrences.length, 0);
    assert.equal(decodeProjectFile(result.current.exportProjectFile()).partContract.occurrences.length, 2);

    const update = outputTeeth => {
      let ok;
      act(() => { ok = result.current.updateGearboxStudy({
        inputRpm: 1200, inputTorqueNm: 10, efficiency: 1, outputTeeth,
      }); });
      const { gearboxStudy } = decodeProjectFile(result.current.exportProjectFile());
      return { ok, ...gearboxStudy };
    };
    const first = update(48);
    assert.equal(first.revision, 1);
    assert.deepEqual(update(48), first);
    const last = update(64);
    assert.deepEqual(last, { ...first, revision: 2, outputTeeth: 64 });
    assert.deepEqual(update(80), { ...last, ok: false });
  });
});

test('UI-02 and UI-03 require explicit density and independent BOM identities', () => withUI(async load => {
  const { resolveOccurrences, buildAssemblyReportRequest, computeBomRows, computeOccurrenceReport } =
    await load('/src/store/ProjectContext.tsx');
  const { boxReport } = await load(experimental + 'legacy.ts');
  const rows = [box('a', 100), box('b', 200)];
  const absent = () => undefined;
  const synthetic = () => ({ name: 'synthetic', density: 7850 });
  const unassigned = resolveOccurrences(rows, []);
  assert.equal(unassigned[0].materialId, null);
  assert.equal(computeOccurrenceReport(unassigned[0], unassigned, synthetic).local.massKg, null);
  assert.throws(() => buildAssemblyReportRequest(unassigned, synthetic), /Unassigned/);
  assert.throws(() => boxReport(rows, synthetic), /Unassigned/);
  const assigned = rows.map(row => ({ ...row, materialId: 'test' }));
  assert.throws(() => boxReport(assigned, absent), /Density/);
  const occurrences = resolveOccurrences(assigned, []);
  for (const lookup of [absent, ...[0, -1, NaN, Infinity].map(density => () => ({ name: 'bad', density }))]) {
    assert.throws(() => buildAssemblyReportRequest(occurrences, lookup), /Density/);
    assert.equal(computeBomRows(occurrences, lookup)[0].totalMassKg, null);
    assert.equal(computeOccurrenceReport(occurrences[0], occurrences, lookup).densityKgM3, null);
  }
  const observed = computeBomRows(occurrences, synthetic);
  assert.deepEqual(observed.map(row => row.totalMassKg), [0.157, 0.314]);
  assert.equal(observed.reduce((sum, row) => sum + row.totalMassKg, 0), 0.471);
  assert.deepEqual(observed.map(row => row.definitionId), ['def-a', 'def-b']);
  assert.deepEqual(buildAssemblyReportRequest(occurrences, synthetic).request.spec.items.map(item => item.spec.length), [100, 200]);
  const { bom, request } = boxReport(assigned, synthetic);
  assert.deepEqual(bom.map(r => r.definitionId), ['def-a', 'def-b']);
  assert.equal(bom.reduce((sum, r) => sum + r.totalMassKg, 0), 0.471);
  assert.deepEqual(request.spec.items.map(item => item.spec.length), [100, 200]);
}));

test('UI-04 real example STEP, mixed-unit motion, repeated saves, USD and remesh', () => withUI(async load => {
  const { buildMixedUnitExample } = await load('/src/offline/mixedUnitExample.ts');
  const { setPartPositionMm, measureDisplayDistanceMm, toDisplayPart } = await load('/src/offline/viewportUnits.ts');
  const { decodeProjectFile, encodeProjectFile } = await load('/src/offline/projectPersistence.ts');
  const { sceneToUsda } = await load('/src/offline/usdExport.ts');
  const { shapeFingerprint, reconcileContractWithBodyShapes, contractFromSceneShapes,
    resultKeyFor, isResultCurrent } = await load('/src/offline/partContract.ts');
  const { meshKey } = await load(experimental + 'legacy.ts');
  const { raw } = await buildMixedUnitExample({ fetchImpl: async url => ({
    ok: true, status: 200,
    arrayBuffer: async () => Uint8Array.from(readFileSync(root + 'public' + url)).buffer,
  }) });
  const original = decodeProjectFile(raw);
  const [manual, cube] = original.bodyParts;
  const spacing = part => measureDisplayDistanceMm(toDisplayPart(manual), toDisplayPart(part));
  const move = x => {
    let doc = { ...original, bodyParts: [manual, setPartPositionMm(cube, point(x))] };
    for (let n = 0; n < 4; n++) doc = decodeProjectFile(encodeProjectFile(doc));
    return doc.bodyParts[1];
  };
  assert.equal(spacing(cube), 200);
  assert.equal(move(150).position.x, 0.15); // absolute target
  const moved = move(cube.position.x * 1000 + 150); // displacement
  assert.equal(spacing(moved), 350);
  assert.equal(moved.id, cube.id);
  assert.ok(Math.abs(moved.size.x * 1000 - 10) < 1e-5);
  const { usda } = sceneToUsda([manual, moved], { units: 'mm' });
  assert.match(usda, /metersPerUnit = 0\.001/);
  assert.match(usda, /xformOp:translate = \(-100, 0, 0\)/);
  assert.match(usda, /xformOp:translate = \(250, 0, 0\)/);
  const prior = meshKey(cube);
  assert.equal(meshKey(moved), prior);
  const encodedRow = JSON.parse(raw).bodyParts[1];
  assert.equal(shapeFingerprint(encodedRow), shapeFingerprint(cube));
  assert.equal(shapeFingerprint(moved), shapeFingerprint(cube));
  const pos = moved.customGeometry.getAttribute('position');
  pos.setX(0, pos.getX(0) / 2);
  assert.notEqual(shapeFingerprint(moved), shapeFingerprint(cube));
  const contract = contractFromSceneShapes([cube]);
  const key = resultKeyFor(contract.definitions[0]);
  const reconciled = reconcileContractWithBodyShapes(contract, [moved]);
  assert.equal(isResultCurrent({ key }, reconciled.definitions), false);
  assert.equal(reconciled.definitions[0].shapeRevision, 2);
  assert.equal(reconcileContractWithBodyShapes(reconciled, [moved]), reconciled);
  assert.equal(isResultCurrent({ key }, contract.definitions), true);
  assert.notEqual(meshKey(moved), prior);
}));

test('Historical V1 bolted plates retain joints and refuse bad endpoints', () => withUI(async load => {
  const { decodeProjectFile, encodeProjectFile } = await load('/src/offline/projectPersistence.ts');
  const path = root + 'tests/fixtures/assembly/5.002/two_plate_valid.v1.json';
  const doc = decodeProjectFile(readFileSync(path, 'utf8'));
  assert.equal(doc.bodyJoints.length, 1);
  assert.deepEqual(decodeProjectFile(encodeProjectFile(doc)).bodyJoints, doc.bodyJoints);
  const { plateInMillimetres } = await load(experimental + 'legacy.ts');
  const [a, b] = doc.bodyParts;
  assert.throws(() => plateInMillimetres(a), /tagged/);
  const tagged = doc.bodyParts.map(row => ({ ...row, lengthUnit: 'm' }));
  const encode = bodyParts => encodeProjectFile({ ...doc, bodyParts });
  // UI-06. The same number in metres is a thousand times too thick.
  assert.throws(() => encode(tagged), /E_PLATE_THICKNESS/);
  assert.throws(() => encode(tagged.map(plateInMillimetres)), /E_PLATE_THICKNESS/);
  const metres = tagged.map((row, i) => ({
    ...row, size: { x: 0.1, y: 0.006, z: 0.06 },
    position: i ? { x: 0.012, y: 0.020, z: -0.008 } : point(0),
  }));
  for (const parts of [metres, [a, metres[1]], [metres[0], b]]) {
    const reopened = decodeProjectFile(encode(parts));
    assert.deepEqual(reopened.bodyJoints, doc.bodyJoints);
    assert.deepEqual(reopened.bodyParts.map(p => [p.lengthUnit, p.position, p.size]),
                     parts.map(p => [p.lengthUnit, p.position, p.size]));
  }
  assert.throws(() => encode([a, { ...metres[1], position: b.position }]), /E_COMMITTED_POSE/);
  const repaired = decodeProjectFile(encode(metres.map(plateInMillimetres)));
  assert.deepEqual(repaired.bodyJoints, doc.bodyJoints);
  assert.deepEqual(repaired.bodyParts[1].position, b.position);
  for (const parts of [[a], [a, { ...b, id: 'replacement' }], [a, b, { ...b }]]) {
    assert.throws(() => encodeProjectFile({ ...doc, bodyParts: parts }), /missing part|duplicate ID/);
  }
}));

test('One external mesh and production compound study have different geometry and direction', () => withUI(async load => {
  const { demonstrate, inspectPair, accepts } = await load(experimental + 'gearbox.ts');
  const { before, fixedMounts, after, oldCurrent } = demonstrate().singleMesh;
  assert.deepEqual(inspectPair(before), {
    pitchMatches: true, requiredMm: 80, actualMm: 80, pitchRadiiMm: [20, 60], signedRpm: -400,
  });
  assert.deepEqual(fixedMounts, {
    pitchMatches: false, requiredMm: 100, actualMm: 80, pitchRadiiMm: [20, 80], signedRpm: null,
  });
  assert.equal(inspectPair(after).signedRpm, -300);
  assert.equal(oldCurrent, false);
  assert.deepEqual(after.results[0], before.results[0]);
  assert.deepEqual(after.definitions[0], before.definitions[0]);
  assert.deepEqual(after.occurrences[0], before.occurrences[0]);
  const result = after.results[1];
  assert.equal(accepts(after, result), true);
  assert.equal(accepts(after, { ...result, values: { ...result.values, signedRpm: -400 } }), false);
  after.definitions[0].shapeRevision++;
  assert.equal(accepts(after, result), false);
  after.definitions[0].spec.moduleMm = 3;
  assert.throws(() => inspectPair(after), /module/);
  after.occurrences.pop();
  assert.throws(() => inspectPair(after), /shaft/);
  const { compound } = demonstrate();
  assert.deepEqual(compound.signedRpm, { baseline: 200, candidate: 150, delta: -50, percentChange: -25 });
  assert.deepEqual(compound.stage2CenterMm, { baseline: 128, candidate: 160, delta: 32, percentChange: 25 });
}));
