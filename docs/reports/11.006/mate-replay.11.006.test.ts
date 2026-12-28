// @vitest-environment jsdom
// 11.006 replay (report-only): exercises the real two-plate mate path used by
// AssemblyView / InteractiveAssemblyEditor — previewTwoPlateJoint (preview +
// commit gate), undoLastTwoPlateMate (removal), checkMateSources, and the
// projectPersistence encode/decode/persist codec. No product code is changed.
// Run: (cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/BodyDesign/MateReplay11006.test.ts)
// Evidence is written to docs/reports/11.006/replay-evidence.json with a
// SHA-256 state hash before/after every mutation.
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { decodeProjectFile, encodeProjectFile, persistProject } from '../../offline/projectPersistence';
import type { SceneObject } from './InteractivePartEditor';
import type { Joint } from './BodyDesignLayout';
import { previewTwoPlateJoint, type DrilledPlate } from './InteractiveAssemblyEditor';
import { checkMateSources, undoLastTwoPlateMate } from './AssemblyView';

const plate = (id: string, position: SceneObject['position']): SceneObject => ({
  id, name: `Plate ${id}`, type: 'plate', lengthUnit: 'mm', position, size: { x: 100, y: 6, z: 60 }, bendAngle: 0,
});
const bore = (documentId: string, xMm = 0, revision = 3): DrilledPlate => ({
  documentId, featureId: 'mount#1', datumId: 'stock', revision,
  widthMm: 100, heightMm: 60, thicknessMm: 6, xMm, yMm: 0, diameterMm: 9, spinDeg: 0,
});
const genericJoint = (id: string): Joint => ({
  id, partAId: 'plate-A', partBId: 'plate-B', type: 'hinge', size: 8, position: { x: 0, y: 0, z: 0 },
});
const input = (bodyParts: SceneObject[], bodyJoints: Joint[]) => ({
  project: null, members: [], bodyParts, bodyJoints, parts: [], customMaterials: [],
});

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.keys(value as object).sort()
      .map(k => `${JSON.stringify(k)}:${canonical((value as Record<string, unknown>)[k])}`).join(',')}}`;
  }
  return JSON.stringify(value) ?? 'null';
}
// State hash covers semantic part fields + joints. The project codec's decode
// adds null-valued defaults (bendAxis/materialId) to in-memory parts; those
// codec defaults are not state, so they are projected out of every hash.
const stateHash = (parts: SceneObject[], joints: Joint[]) => createHash('sha256').update(canonical({
  parts: parts.map(part => ({
    id: part.id, name: part.name, type: part.type, lengthUnit: part.lengthUnit,
    position: part.position, size: part.size, bendAngle: part.bendAngle,
  })),
  joints,
})).digest('hex');

interface Step { step: string; action: string; hashBefore: string; hashAfter: string; detail: Record<string, unknown>; }
const steps: Step[] = [];
const evidencePath = path.resolve(process.cwd(), '../docs/reports/11.006/replay-evidence.json');
function record(step: string, action: string, before: string, after: string, detail: Record<string, unknown>) {
  steps.push({ step, action, hashBefore: before, hashAfter: after, detail });
  mkdirSync(path.dirname(evidencePath), { recursive: true });
  writeFileSync(evidencePath, JSON.stringify({ task: '11.006', steps }, null, 2) + '\n');
}
const add = (a: { x: number; y: number; z: number }, b: { x: number; y: number; z: number }) =>
  ({ x: a.x + b.x, y: a.y + b.y, z: a.z + b.z });
function endpointWorld(joint: ReturnType<typeof previewTwoPlateJoint>['joint'] & object) {
  const j = joint as { committedPositionsMm: { base: { x: number; y: number; z: number }; moving: { x: number; y: number; z: number } }; ports: Record<string, { localOriginMm: { x: number; y: number; z: number } }> };
  return {
    baseHoleWorldMm: add(j.committedPositionsMm.base, j.ports.baseHole.localOriginMm),
    movingHoleWorldMm: add(j.committedPositionsMm.moving, j.ports.movingHole.localOriginMm),
    baseFaceWorldMm: add(j.committedPositionsMm.base, j.ports.baseFace.localOriginMm),
    movingFaceWorldMm: add(j.committedPositionsMm.moving, j.ports.movingFace.localOriginMm),
  };
}

describe('11.006 mate replay: edit, cancel, invalid, removal, reopen', () => {
  it('replays the full mate lifecycle with state hashes at every mutation', () => {
    const basePart = plate('plate-A', { x: 0, y: 0, z: 0 });
    const movingPart = plate('plate-B', { x: 18, y: 24, z: -10 });
    const parts = [basePart, movingPart];
    const legacy = genericJoint('legacy-hinge');
    let joints: Joint[] = [];
    const centered = { base: bore('base'), moving: bore('moving') };

    // S0 initial
    const h0 = stateHash(parts, joints);
    expect(h0).toMatch(/^[a-f0-9]{64}$/);

    // 1) Valid preview, then CANCEL (discard pending preview, as AssemblyView does when pending is cleared unpublished)
    const p1 = previewTwoPlateJoint(parts, ['plate-A', 'plate-B'], joints, { holes: centered });
    expect(p1.canCommit).toBe(true);
    const hAfterPreview = stateHash(parts, joints);
    record('1-preview-then-cancel', 'previewTwoPlateJoint(centered) then discard (cancel)', h0, hAfterPreview, {
      canCommit: p1.canCommit, jointId: p1.joint?.id, metrics: p1.metrics,
      note: 'preview is pure: parts/joints unchanged, nothing committed',
    });
    expect(hAfterPreview).toBe(h0);
    expect(joints).toEqual([]);

    // 2) Commit centered mate J1 (AssemblyView appends pending joint after revalidation)
    const p2 = previewTwoPlateJoint(parts, ['plate-A', 'plate-B'], joints, { holes: centered });
    expect(p2.canCommit).toBe(true);
    const j1 = p2.joint!;
    joints = [...joints, j1];
    const h1 = stateHash(parts, joints);
    record('2-commit-centered', 'append committed J1; effective pose from committedPositionsMm', hAfterPreview, h1, {
      jointId: j1.id, occurrenceIds: j1.occurrences.map(o => o.occurrenceId),
      committedMovingMm: j1.committedPositionsMm.moving, endpoints: endpointWorld(j1),
      mateDiagnosis: j1.mateDiagnosis,
    });
    expect(h1).not.toBe(h0);
    expect(j1.committedPositionsMm.moving).toEqual({ x: 0, y: 6, z: 0 });
    expect(j1.occurrences.map(o => o.occurrenceId)).toEqual([
      `occ:${j1.id}:base-plate`, `occ:${j1.id}:moving-plate`, `occ:${j1.id}:bolt`, `occ:${j1.id}:washer`, `occ:${j1.id}:nut`,
    ]);
    const j1OccurrenceIds = j1.occurrences.map(o => o.occurrenceId);
    const j1EndpointIds = [j1.ports.baseFace, j1.ports.movingFace, j1.ports.baseHole, j1.ports.movingHole]
      .map(p => `${p.id}@${p.occurrenceId}`);

    // 3) Invalid edits against the committed state must not commit or corrupt it
    const wrongHand = previewTwoPlateJoint(parts, ['plate-A', 'plate-B'], [], { holes: centered, nutHand: 'left' });
    expect(wrongHand.canCommit).toBe(false); expect(wrongHand.joint).toBeNull();
    expect(wrongHand.issues.map(i => i.code)).toContain('E_THREAD_HAND_MISMATCH');
    const duplicate = previewTwoPlateJoint(parts, ['plate-A', 'plate-B'], joints, { holes: centered });
    expect(duplicate.canCommit).toBe(false);
    expect(duplicate.issues.map(i => i.code)).toContain('E_DUPLICATE_MATE');
    const orphanSelection = previewTwoPlateJoint(parts, ['plate-A', 'deleted-part'], joints, { holes: centered });
    expect(orphanSelection.canCommit).toBe(false);
    expect(orphanSelection.issues.some(i => i.code === 'E_MISSING_PART_REFERENCE' && i.message.includes('deleted-part'))).toBe(true);
    const orphanExisting = previewTwoPlateJoint([basePart], ['plate-A', 'plate-B'], joints, { holes: centered });
    expect(orphanExisting.canCommit).toBe(false);
    expect(orphanExisting.issues.some(i => i.code === 'E_MISSING_PART_REFERENCE' && i.message.includes('plate-B'))).toBe(true);
    const hAfterInvalid = stateHash(parts, joints);
    record('3-invalid-edits-rejected', 'wrong-hand, duplicate, orphan-selection and orphan-existing previews', h1, hAfterInvalid, {
      wrongHandCodes: wrongHand.issues.map(i => i.code), duplicateCodes: duplicate.issues.map(i => i.code),
      orphanSelectionCodes: orphanSelection.issues.map(i => i.code), orphanExistingCodes: orphanExisting.issues.map(i => i.code),
      note: 'all canCommit=false, joint=null; committed J1 and its pose retained',
    });
    expect(hAfterInvalid).toBe(h1);
    expect(joints).toEqual([j1]);

    // 3b) Persisted wrong-hand / orphan must be rejected on decode and on save, last good snapshot intact
    const goodRaw = encodeProjectFile(input(parts, [j1]));
    localStorage.clear(); localStorage.setItem('szm_forge_project_v1', goodRaw);
    const tamperedHand = JSON.parse(goodRaw); tamperedHand.bodyJoints[0].hardware.nut.hand = 'left';
    expect(() => decodeProjectFile(JSON.stringify(tamperedHand))).toThrow(/E_THREAD_HAND_MISMATCH/);
    const wrongHandJoint = { ...j1, hardware: { ...j1.hardware, nut: { ...j1.hardware.nut, hand: 'left' as const } } };
    const save = persistProject(input(parts, [wrongHandJoint]));
    expect(save.ok).toBe(false); expect(save.error).toMatch(/E_THREAD_HAND_MISMATCH/);
    expect(localStorage.getItem('szm_forge_project_v1')).toBe(goodRaw);
    const tamperedOrphan = JSON.parse(goodRaw);
    tamperedOrphan.bodyParts = tamperedOrphan.bodyParts.filter((p: { id: string }) => p.id !== 'plate-B');
    expect(() => decodeProjectFile(JSON.stringify(tamperedOrphan))).toThrow(/references missing part "plate-B"/);
    record('3b-persisted-invalid-rejected', 'decode/persist wrong-hand and orphan project payloads', h1, stateHash(parts, joints), {
      decodeWrongHand: 'E_THREAD_HAND_MISMATCH', saveOk: save.ok, saveError: save.error,
      storedSnapshotUnchanged: localStorage.getItem('szm_forge_project_v1') === goodRaw,
      decodeOrphan: 'references missing part "plate-B"',
    });
    expect(stateHash(parts, joints)).toBe(h1);

    // 4) Removal/undo: only the last two-plate mate is removed; generic joint intact; stale constraint gone
    const withLegacy: Joint[] = [legacy, j1];
    const afterUndo = undoLastTwoPlateMate(withLegacy);
    expect(afterUndo).toEqual([legacy]);
    expect(withLegacy).toHaveLength(2); // input not mutated
    expect(undoLastTwoPlateMate(afterUndo)).toEqual([legacy]); // no-op without a two-plate mate
    joints = afterUndo;
    const h2 = stateHash(parts, joints);
    record('4-removal-undo', 'undoLastTwoPlateMate([legacy,J1])', h1, h2, {
      removedJointId: j1.id, remainingJointIds: joints.map(j => j.id),
      effectiveMovingPoseSource: 'no committed override, so authored plate-B position applies',
      authoredMovingMm: movingPart.position,
      checkMateSourcesAfterRemoval: 'n/a (no two-plate mate remains)',
    });
    // after removal the same reference can be previewed again (no stale duplicate block)
    const rePreview = previewTwoPlateJoint(parts, ['plate-A', 'plate-B'], joints, { holes: centered });
    expect(rePreview.canCommit).toBe(true);

    // broken-mate reporting channel (10.005): suppressed bore keeps last pose visible, never recommits silently
    expect(checkMateSources(j1, [bore('base'), bore('moving')])).toBeNull();
    expect(checkMateSources(j1, [bore('base')])).toContain('Broken mate');
    expect(checkMateSources(j1, null)).toContain('CAD unavailable');

    // 5) Valid mate-reference EDIT: base bore feature offset +12 mm in X (10.005), CAD revision 3 -> 4
    const editedHoles = { base: bore('base', 12, 4), moving: bore('moving', 0) };
    const pEdit = previewTwoPlateJoint(parts, ['plate-A', 'plate-B'], joints, { holes: editedHoles });
    expect(pEdit.canCommit).toBe(true);
    const j2 = pEdit.joint!;
    expect(j2.id).toBe(j1.id); // stable joint endpoint identity
    expect(j2.occurrences.map(o => o.occurrenceId)).toEqual(j1OccurrenceIds); // stable occurrence IDs
    expect([j2.ports.baseFace, j2.ports.movingFace, j2.ports.baseHole, j2.ports.movingHole]
      .map(p => `${p.id}@${p.occurrenceId}`)).toEqual(j1EndpointIds);
    expect(j2.ports.baseHole.localOriginMm).toEqual({ x: 12, y: 0, z: 0 });
    expect(j2.committedPositionsMm.moving).toEqual({ x: 12, y: 6, z: 0 }); // pose moved +12 mm in X vs J1
    expect(j2.mateDiagnosis.centerOffsetAfterMm).toBeLessThan(0.01);
    expect(j2.mateDiagnosis.faceGapAfterMm).toBeLessThan(0.01);
    expect(j2.mateDiagnosis.remainingDof).toBe(1);

    // 5b) Cancel this edit preview, then commit it for real
    const hBeforeCommitEdit = stateHash(parts, joints);
    record('5a-edit-preview-cancelled', 'preview +12mm edit then discard (cancel control)', hBeforeCommitEdit, hBeforeCommitEdit, {
      canCommit: pEdit.canCommit, jointId: j2.id, note: 'cancelled: J2 not appended, state hash unchanged',
    });
    joints = [...joints, j2];
    const h3 = stateHash(parts, joints);
    record('5b-commit-edited-reference', 'commit J2 (+12 mm X bore, revision 4) after legacy hinge', hBeforeCommitEdit, h3, {
      jointId: j2.id, occurrenceIds: j2.occurrences.map(o => o.occurrenceId),
      committedMovingMm: j2.committedPositionsMm.moving, endpoints: endpointWorld(j2),
      poseDeltaVsJ1Mm: {
        x: j2.committedPositionsMm.moving.x - j1.committedPositionsMm.moving.x,
        y: j2.committedPositionsMm.moving.y - j1.committedPositionsMm.moving.y,
        z: j2.committedPositionsMm.moving.z - j1.committedPositionsMm.moving.z,
      },
      baseHoleLocalOriginMm: j2.ports.baseHole.localOriginMm, holes: j2.holes,
    });
    expect(h3).not.toBe(h1);

    // 6) Reopen: encode to disk (fixture), decode back — endpoint IDs and pose identical
    const raw = encodeProjectFile(input(parts, joints));
    const fixturePath = path.resolve(process.cwd(), '../docs/reports/11.006/reopened-project.v1.json');
    writeFileSync(fixturePath, raw.endsWith('\n') ? raw : raw + '\n');
    const reopened = decodeProjectFile(readFileSync(fixturePath, 'utf8'));
    const reopenedJoints = reopened.bodyJoints as Joint[];
    const hReopened = stateHash(reopened.bodyParts as unknown as SceneObject[], reopenedJoints);
    record('6-reopen-from-disk', 'encodeProjectFile -> reopened-project.v1.json -> decodeProjectFile', h3, hReopened, {
      reopenedJointIds: reopenedJoints.map(j => j.id),
      reopenedMateEqualsJ2: reopenedJoints.some(j => JSON.stringify(j) === JSON.stringify(j2)),
      reopenedOccurrenceIds: (reopenedJoints.find(j => j.id === j2.id) as typeof j2 | undefined)?.occurrences.map(o => o.occurrenceId),
      reopenedCommittedMovingMm: (reopenedJoints.find(j => j.id === j2.id) as typeof j2 | undefined)?.committedPositionsMm.moving,
      note: 'state hash projects codec null defaults (bendAxis/materialId) out of parts; equality asserted below',
    });
    expect(hReopened).toBe(h3);
    const restoredMate = reopenedJoints.find(j => j.id === j2.id) as unknown as typeof j2;
    expect(restoredMate).toEqual(j2);
    expect(restoredMate.occurrences.map(o => o.occurrenceId)).toEqual(j1OccurrenceIds);
    expect(restoredMate.committedPositionsMm.moving).toEqual({ x: 12, y: 6, z: 0 });

    // 7) Undo + recommit the edited reference: deterministic endpoint IDs and pose survive removal cycles
    const afterSecondUndo = undoLastTwoPlateMate(joints);
    expect(afterSecondUndo).toEqual([legacy]);
    const recommit = previewTwoPlateJoint(parts, ['plate-A', 'plate-B'], afterSecondUndo, { holes: editedHoles });
    expect(recommit.joint).toEqual(j2);
    const hRecommit = stateHash(parts, [...afterSecondUndo, recommit.joint!]);
    record('7-undo-recommit', 'undoLastTwoPlateMate then re-preview/recommit edited reference', h3, hRecommit, {
      recommitEqualsJ2: JSON.stringify(recommit.joint) === JSON.stringify(j2),
      note: 'hashAfter equals step 5b hashAfter' ,
    });
    expect(hRecommit).toBe(h3);

    // final evidence snapshot
    const finalSteps = steps;
    writeFileSync(evidencePath, JSON.stringify({
      task: '11.006',
      fixture: { parts, holesCentered: centered, holesEdited: editedHoles },
      initialHash: h0, finalHash: hRecommit, steps: finalSteps,
    }, null, 2) + '\n');
  });
});
