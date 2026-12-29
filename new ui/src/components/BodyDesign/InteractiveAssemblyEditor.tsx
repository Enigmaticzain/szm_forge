import { sceneOrientation } from '../../offline/viewportUnits';
import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { TransformControls } from 'three/examples/jsm/controls/TransformControls.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { SceneObject, createBendedGeometry } from './InteractivePartEditor';
import { authoredGeometryToDisplay, buildDisplayGeometry, fromDisplayVec, resolveLengthUnit, toDisplayVec } from '../../offline/viewportUnits';
import { Joint } from './BodyDesignLayout';
import { ViewportGuard } from '../viewport/ViewportGuard';

export type PlateAxis = 'x' | 'y' | 'z';
export type ThreadHand = 'right' | 'left';
export type AssemblyVec3 = { x: number; y: number; z: number };

/** Snapshot of one stable CAD bore in the authored plate's local XY plane. */
export interface DrilledPlate {
  documentId: string;
  revision: number;
  featureId: string;
  datumId: string;
  widthMm: number;
  heightMm: number;
  thicknessMm: number;
  xMm: number;
  yMm: number;
  diameterMm: number;
  spinDeg: number;
}

export interface TwoPlateJointOptions {
  holes?: { base: DrilledPlate; moving: DrilledPlate };
  nutHand?: ThreadHand;
  /** Flip the complete directed port set, keeping face and hole axes coherent. */
  reverseAssemblyAxis?: boolean;
  placementToleranceMm?: number;
}

export interface TwoPlateMateDirections {
  baseFaceNormal: AssemblyVec3;
  movingFaceNormal: AssemblyVec3;
  baseHoleAxis: AssemblyVec3;
  movingHoleAxis: AssemblyVec3;
}

export interface TwoPlateIssue {
  code: string;
  message: string;
}

export interface TwoPlateMateMetrics {
  faceGapBeforeMm: number;
  centerOffsetBeforeMm: number;
  faceGapAfterMm: number;
  centerOffsetAfterMm: number;
  faceNormalAngleAfterRad: number;
  holeAxisAngleAfterRad: number;
  constraintRows: number;
  estimatedRank: number;
  remainingDofBefore: number;
  remainingDofAfter: number;
  remainingDof: number;
}

export type TwoPlateOccurrenceRole = 'base-plate' | 'moving-plate' | 'bolt' | 'washer' | 'nut';

export interface TwoPlateOccurrence {
  occurrenceId: string;
  partId: string;
  role: TwoPlateOccurrenceRole;
  pose: {
    positionMm: AssemblyVec3;
    axis: AssemblyVec3;
  };
  dimensionsMm: Record<string, number>;
}

export interface TwoPlatePortFrame {
  id: 'mating-face' | 'hole-axis';
  /** Stable identity of the scene occurrence that owns this local datum. */
  occurrenceId: string;
  /** Datum origin in the owning occurrence's local frame, in millimetres. */
  localOriginMm: AssemblyVec3;
  axis: AssemblyVec3;
  referenceMm: AssemblyVec3;
}

/** Persistent project joint record. Its extra fields survive the v1 project codec. */
export interface TwoPlateJoint extends Joint {
  jointSchema: 'szm.two-plate-bolt/v1';
  committed: true;
  placementToleranceMm: number;
  holeDiameterMm: number;
  /** Absent only on legacy v1 joints, whose accepted pose remains viewable. */
  holes?: TwoPlateJointOptions['holes'];
  ports: {
    baseFace: TwoPlatePortFrame;
    movingFace: TwoPlatePortFrame;
    baseHole: TwoPlatePortFrame;
    movingHole: TwoPlatePortFrame;
  };
  hardware: {
    bolt: { designation: 'M8'; pitchMm: 1.25; hand: 'right'; lengthMm: 22; diameterMm: 8 };
    washer: { designation: 'M8'; outerDiameterMm: 16; innerDiameterMm: 8.4; thicknessMm: 1.6 };
    nut: { designation: 'M8'; pitchMm: 1.25; hand: ThreadHand; acrossFlatsMm: 13; heightMm: 6.5 };
  };
  mateDiagnosis: TwoPlateMateMetrics & { model: 'five-row revolute port mate; ideal port geometry' };
  authoredPositionsMm: { base: AssemblyVec3; moving: AssemblyVec3 };
  committedPositionsMm: { base: AssemblyVec3; moving: AssemblyVec3 };
  occurrences: TwoPlateOccurrence[];
  diagnostics: string[];
}

export interface TwoPlateJointPreview {
  canCommit: boolean;
  issues: TwoPlateIssue[];
  diagnostics: string[];
  metrics: TwoPlateMateMetrics | null;
  joint: TwoPlateJoint | null;
  movingPositionMm: AssemblyVec3 | null;
}

export const TWO_PLATE_HOLE_DIAMETER_MM = 9;
export const TWO_PLATE_PLACEMENT_TOLERANCE_MM = 0.05;
const AXES: readonly PlateAxis[] = ['x', 'y', 'z'];
const M8_NOMINAL_DIAMETER_MM = 8;

interface PlateDimensions {
  axis: PlateAxis;
  thicknessMm: number;
  inPlaneAxes: [PlateAxis, PlateAxis];
  widthMm: number;
  heightMm: number;
}

const finiteVec = (value: unknown): value is AssemblyVec3 => {
  if (!value || typeof value !== 'object') return false;
  const vector = value as Record<string, unknown>;
  return Number.isFinite(vector.x) && Number.isFinite(vector.y) && Number.isFinite(vector.z);
};
const cloneVec = (value: AssemblyVec3): AssemblyVec3 => ({ x: value.x, y: value.y, z: value.z });
const unitVector = (axis: PlateAxis, sign = 1): AssemblyVec3 => ({
  x: axis === 'x' ? sign : 0,
  y: axis === 'y' ? sign : 0,
  z: axis === 'z' ? sign : 0,
});
const vecDot = (a: AssemblyVec3, b: AssemblyVec3) => a.x * b.x + a.y * b.y + a.z * b.z;
const addAlong = (point: AssemblyVec3, axis: AssemblyVec3, distance: number): AssemblyVec3 => ({
  x: point.x + axis.x * distance,
  y: point.y + axis.y * distance,
  z: point.z + axis.z * distance,
});
const encodeIdPart = (id: string) => encodeURIComponent(id);

function getPlateDimensions(part: SceneObject): PlateDimensions | null {
  const dimensions = AXES.map(axis => ({ axis, value: part.size[axis] }))
    .sort((a, b) => a.value - b.value);
  const [thickness, next] = dimensions;
  // A plate must have one unambiguous thin axis; edge-on cubes are not datums.
  if (!Number.isFinite(thickness.value) || thickness.value <= 0
      || Math.abs(next.value - thickness.value) <= 1e-9) return null;
  const axis = thickness.axis;
  const inPlaneAxes = AXES.filter(candidate => candidate !== axis) as [PlateAxis, PlateAxis];
  return {
    axis,
    thicknessMm: thickness.value,
    inPlaneAxes,
    widthMm: part.size[inPlaneAxes[0]],
    heightMm: part.size[inPlaneAxes[1]],
  };
}

function makePort(
  id: TwoPlatePortFrame['id'],
  occurrenceId: string,
  localOriginMm: AssemblyVec3,
  axis: AssemblyVec3,
  referenceMm: AssemblyVec3,
): TwoPlatePortFrame {
  return {
    id,
    occurrenceId,
    localOriginMm: cloneVec(localOriginMm),
    axis: cloneVec(axis),
    referenceMm: cloneVec(referenceMm),
  };
}

function makeOccurrence(
  jointId: string,
  role: TwoPlateOccurrenceRole,
  partId: string,
  positionMm: AssemblyVec3,
  axis: AssemblyVec3,
  dimensionsMm: Record<string, number>,
): TwoPlateOccurrence {
  return {
    occurrenceId: `occ:${jointId}:${role}`,
    partId,
    role,
    pose: { positionMm: cloneVec(positionMm), axis: cloneVec(axis) },
    dimensionsMm: { ...dimensionsMm },
  };
}

function makePreviewFailure(issues: TwoPlateIssue[]): TwoPlateJointPreview {
  return { canCommit: false, issues, diagnostics: [], metrics: null, joint: null, movingPositionMm: null };
}

/** Validate directed ports before either a preview transform or a commit exists. */
export function validateTwoPlateMateDirections(
  directions: TwoPlateMateDirections,
  angularToleranceRad = 1e-6,
): TwoPlateIssue[] {
  const vectors = [
    directions.baseFaceNormal,
    directions.movingFaceNormal,
    directions.baseHoleAxis,
    directions.movingHoleAxis,
  ];
  if (!Number.isFinite(angularToleranceRad) || angularToleranceRad <= 0
      || vectors.some(vector => !finiteVec(vector)
        || Math.hypot(vector.x, vector.y, vector.z) <= 1e-12)) {
    return [{
      code: 'E_ZERO_MATE_DIRECTION',
      message: 'Every face normal and hole axis must be a finite, non-zero directed vector.',
    }];
  }
  const normalized = vectors.map(vector => {
    const length = Math.hypot(vector.x, vector.y, vector.z);
    return { x: vector.x / length, y: vector.y / length, z: vector.z / length };
  });
  const [baseFace, movingFace, baseHole, movingHole] = normalized;
  const alignedDot = Math.cos(angularToleranceRad);
  if (vecDot(baseFace, movingFace) > -alignedDot
      || vecDot(baseHole, movingHole) < alignedDot
      || vecDot(baseFace, baseHole) < alignedDot
      || vecDot(movingFace, movingHole) > -alignedDot) {
    return [{
      code: 'E_MATE_DIRECTION_INCONSISTENT',
      message: 'Seating normals must oppose one another; both hole axes must follow the same directed bolt axis, with the base face outward and the moving face outward in the opposite direction.',
    }];
  }
  return [];
}

function validBore(hole: DrilledPlate, plate: PlateDimensions, margin: number): boolean {
  return Boolean(hole.documentId && hole.featureId && hole.datumId)
    && Number.isSafeInteger(hole.revision) && hole.revision > 0
    && Number.isFinite(hole.spinDeg)
    && hole.diameterMm === TWO_PLATE_HOLE_DIAMETER_MM
    && Math.abs(hole.widthMm - plate.widthMm) <= margin
    && Math.abs(hole.heightMm - plate.heightMm) <= margin
    && Math.abs(hole.thicknessMm - plate.thicknessMm) <= margin
    && Math.abs(hole.xMm) + hole.diameterMm / 2 + margin < plate.widthMm / 2
    && Math.abs(hole.yMm) + hole.diameterMm / 2 + margin < plate.heightMm / 2;
}

// The joint codec stores occurrence-local offsets in axes parallel to world.
// Apply the same right-handed spin to the plate geometry and its port offsets.
function plateRotation(dimensions: PlateDimensions, spinDeg: number) {
  const a = unitVector(dimensions.axis);
  return new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(a.x, a.y, a.z), THREE.MathUtils.degToRad(spinDeg));
}

function boreOrigin(hole: DrilledPlate, plate: PlateDimensions): AssemblyVec3 {
  const origin = new THREE.Vector3();
  origin[plate.inPlaneAxes[0]] = hole.xMm;
  origin[plate.inPlaneAxes[1]] = hole.yMm;
  origin.applyQuaternion(plateRotation(plate, hole.spinDeg));
  return cloneVec(origin);
}

/** Solve two parallel, drilled 6 mm plates in mm. Each plate may spin in its plane. */
export function previewTwoPlateJoint(
  parts: readonly SceneObject[],
  selectedPartIds: readonly string[],
  existingJoints: readonly Joint[] = [],
  options: TwoPlateJointOptions = {},
): TwoPlateJointPreview {
  const issues: TwoPlateIssue[] = [];
  const toleranceMm = options.placementToleranceMm ?? TWO_PLATE_PLACEMENT_TOLERANCE_MM;
  const nutHand = options.nutHand ?? 'right';
  const reverseAssemblyAxis = options.reverseAssemblyAxis ?? false;
  const partById = new Map(parts.map(part => [part.id, part]));

  if (!Number.isFinite(toleranceMm) || toleranceMm <= 0) {
    issues.push({ code: 'E_PLACEMENT_TOLERANCE', message: 'Placement tolerance must be a positive finite number in millimetres.' });
  }
  for (const joint of existingJoints) {
    if (!partById.has(joint.partAId)) {
      issues.push({ code: 'E_MISSING_PART_REFERENCE', message: `Joint "${joint.id}" references missing part "${joint.partAId}".` });
    }
    if (!partById.has(joint.partBId)) {
      issues.push({ code: 'E_MISSING_PART_REFERENCE', message: `Joint "${joint.id}" references missing part "${joint.partBId}".` });
    }
  }
  if (selectedPartIds.length !== 2 || selectedPartIds[0] === selectedPartIds[1]) {
    issues.push({ code: 'E_SELECTION', message: 'Select two different plate occurrences to preview the mate.' });
  }
  const base = selectedPartIds.length > 0 ? partById.get(selectedPartIds[0]) : undefined;
  const moving = selectedPartIds.length > 1 ? partById.get(selectedPartIds[1]) : undefined;
  if (selectedPartIds.length === 2 && !base) {
    issues.push({ code: 'E_MISSING_PART_REFERENCE', message: `Base selection references missing part "${selectedPartIds[0]}".` });
  }
  if (selectedPartIds.length === 2 && !moving) {
    issues.push({ code: 'E_MISSING_PART_REFERENCE', message: `Moving selection references missing part "${selectedPartIds[1]}".` });
  }
  if (issues.length || !base || !moving) return makePreviewFailure(issues);

  if (base.type !== 'plate' || moving.type !== 'plate') {
    issues.push({ code: 'E_UNSUPPORTED_PART_TYPE', message: 'This mate requires two simple plate occurrences; generic boxes and other shapes are not accepted as plates.' });
  }
  if (base.lengthUnit === 'm' || moving.lengthUnit === 'm') {
    issues.push({ code: 'E_UNSUPPORTED_LENGTH_UNIT', message: 'The current plate mate requires millimetre coordinates; convert metre-valued imported parts before preview.' });
  }
  if (base.customGeometry || moving.customGeometry || (base.bendAngle ?? 0) !== 0 || (moving.bendAngle ?? 0) !== 0) {
    issues.push({ code: 'E_HOLE_DATUM_UNVERIFIED', message: 'A custom or bent mesh has no validated centered clearance-hole datum in the current project contract.' });
  }
  if (!finiteVec(base.position) || !finiteVec(moving.position)
      || !finiteVec(base.size) || !finiteVec(moving.size)) {
    issues.push({ code: 'E_NONFINITE_PLATE', message: 'Plate positions and dimensions must be finite.' });
  }
  const baseDimensions = getPlateDimensions(base);
  const movingDimensions = getPlateDimensions(moving);
  if (!baseDimensions || !movingDimensions) {
    issues.push({ code: 'E_AMBIGUOUS_PLATE_AXIS', message: 'Each plate needs one unique minimum-thickness axis to define its hole and seating-face ports.' });
  }
  if (baseDimensions && Math.abs(baseDimensions.thicknessMm - 6) > toleranceMm) {
    issues.push({ code: 'E_PLATE_THICKNESS', message: `Base plate thickness is ${baseDimensions.thicknessMm} mm; this joint requires 6 mm ± ${toleranceMm} mm.` });
  }
  if (movingDimensions && Math.abs(movingDimensions.thicknessMm - 6) > toleranceMm) {
    issues.push({ code: 'E_PLATE_THICKNESS', message: `Moving plate thickness is ${movingDimensions.thicknessMm} mm; this joint requires 6 mm ± ${toleranceMm} mm.` });
  }
  if (baseDimensions && movingDimensions && baseDimensions.axis !== movingDimensions.axis) {
    issues.push({ code: 'E_MATE_DIRECTION_INCONSISTENT', message: 'The plate thickness axes do not coincide; this editor has no occurrence rotation to align them.' });
  }
  if (baseDimensions && movingDimensions
      && (baseDimensions.widthMm <= TWO_PLATE_HOLE_DIAMETER_MM + toleranceMm * 2
        || baseDimensions.heightMm <= TWO_PLATE_HOLE_DIAMETER_MM + toleranceMm * 2
        || movingDimensions.widthMm <= TWO_PLATE_HOLE_DIAMETER_MM + toleranceMm * 2
        || movingDimensions.heightMm <= TWO_PLATE_HOLE_DIAMETER_MM + toleranceMm * 2)) {
    issues.push({ code: 'E_CLEARANCE_HOLE_EDGE', message: 'The 9 mm clearance opening would intersect a plate edge.' });
  }
  const holes = options.holes;
  if (!holes?.base || !holes?.moving) {
    issues.push({ code: 'E_MISSING_DRILL_REFERENCE', message: 'Select a saved, active CAD bore for each plate.' });
  } else if (baseDimensions && movingDimensions && (!validBore(holes.base, baseDimensions, toleranceMm)
      || !validBore(holes.moving, movingDimensions, toleranceMm))) {
    issues.push({ code: 'E_INCOMPATIBLE_BORE', message: 'Check the CAD revision, plate dimensions, Ø9 bore and edge clearance.' });
  }
  if (nutHand !== 'right' && nutHand !== 'left') {
    issues.push({ code: 'E_THREAD_HAND_UNVERIFIED', message: 'The selected nut handedness is not recognized.' });
  } else if (nutHand !== 'right') {
    issues.push({ code: 'E_THREAD_HAND_MISMATCH', message: 'Opposite-handed nut rejected: the M8×1.25 bolt and nut must both be right-hand.' });
  }
  const jointId = `joint:two-plate-bolt:v1:${encodeIdPart(base.id)}:${encodeIdPart(moving.id)}`;
  if (existingJoints.some(joint => joint.id === jointId
      || (joint.partAId === base.id && joint.partBId === moving.id && joint.type === 'two_plate_bolt'))) {
    issues.push({ code: 'E_DUPLICATE_MATE', message: 'These two plate occurrences already have a committed two-plate bolt mate.' });
  }
  if (issues.length || !baseDimensions || !movingDimensions || !holes) return makePreviewFailure(issues);

  const axis = unitVector(baseDimensions.axis, reverseAssemblyAxis ? -1 : 1);
  const movingFaceAxis = unitVector(baseDimensions.axis, reverseAssemblyAxis ? 1 : -1);
  const baseFaceAxis = axis;
  const faceAlignment = Math.acos(Math.max(-1, Math.min(1, vecDot(baseFaceAxis, movingFaceAxis) * -1)));
  if (faceAlignment > 1e-9) {
    return makePreviewFailure([{
      code: 'E_MATE_DIRECTION_INCONSISTENT',
      message: 'Mating-face directions are not anti-parallel; the joint cannot be committed.',
    }]);
  }

  const baseOrigin = boreOrigin(holes.base, baseDimensions);
  const movingOrigin = boreOrigin(holes.moving, movingDimensions);
  const reference = boreOrigin({ ...holes.base, xMm: 1, yMm: 0 }, baseDimensions);
  const movingReference = boreOrigin({ ...holes.moving, xMm: 1, yMm: 0 }, movingDimensions);
  const basePosition = cloneVec(base.position);
  const authoredMovingPosition = cloneVec(moving.position);
  const baseBore = addAlong(basePosition, baseOrigin, 1);
  const movingBoreBefore = addAlong(authoredMovingPosition, movingOrigin, 1);
  const baseTop = addAlong(baseBore, axis, baseDimensions.thicknessMm / 2);
  const targetBore = addAlong(baseTop, axis, movingDimensions.thicknessMm / 2);
  const movingPositionMm = addAlong(targetBore, movingOrigin, -1);
  const movingBore = addAlong(movingPositionMm, movingOrigin, 1);
  const movingBottomBefore = addAlong(movingBoreBefore, axis, -movingDimensions.thicknessMm / 2);
  const movingBottomAfter = addAlong(movingBore, axis, -movingDimensions.thicknessMm / 2);
  const faceGapBeforeMm = vecDot(
    { x: movingBottomBefore.x - baseTop.x, y: movingBottomBefore.y - baseTop.y, z: movingBottomBefore.z - baseTop.z },
    axis,
  );
  const faceGapAfterMm = vecDot(
    { x: movingBottomAfter.x - baseTop.x, y: movingBottomAfter.y - baseTop.y, z: movingBottomAfter.z - baseTop.z },
    axis,
  );
  const radialGap = (b: AssemblyVec3) => Math.hypot(...baseDimensions.inPlaneAxes.map(k => b[k] - baseBore[k]));
  const centerOffsetBeforeMm = radialGap(movingBoreBefore);
  const centerOffsetAfterMm = radialGap(movingBore);
  if (![centerOffsetBeforeMm, centerOffsetAfterMm, faceGapBeforeMm, faceGapAfterMm].every(Number.isFinite)
      || Math.abs(faceGapAfterMm) > toleranceMm || centerOffsetAfterMm > toleranceMm) {
    return makePreviewFailure([{ code: 'E_MATE_RESIDUAL', message: 'Bore axes or seating faces exceed placement tolerance.' }]);
  }
  const metrics: TwoPlateMateMetrics = {
    faceGapBeforeMm,
    centerOffsetBeforeMm,
    faceGapAfterMm,
    centerOffsetAfterMm,
    faceNormalAngleAfterRad: faceAlignment,
    holeAxisAngleAfterRad: 0,
    // Five independent revolute rows constrain the seating and radial ports;
    // spin about the single bolt axis remains free.
    constraintRows: 5,
    estimatedRank: 5,
    remainingDofBefore: 6,
    remainingDofAfter: 1,
    remainingDof: 1,
  };

  const jointPosition = baseTop;
  const jointBaseToken = jointId;
  const baseBottom = addAlong(baseBore, axis, -baseDimensions.thicknessMm / 2);
  const movingTop = addAlong(movingBore, axis, movingDimensions.thicknessMm / 2);
  const washerThicknessMm = 1.6;
  const nutHeightMm = 6.5;
  const boltHeadHeightMm = 5.3;
  // The selected catalog fastener is an M8 × 22 mm bolt. Keep its nominal
  // under-head length distinct from the grip stack and expose the resulting
  // projection through the nut rather than silently shortening the hardware.
  const boltLengthMm = 22;
  const gripStackMm = baseDimensions.thicknessMm + movingDimensions.thicknessMm
    + washerThicknessMm + nutHeightMm;
  if (boltLengthMm - gripStackMm < 1.25 - toleranceMm) {
    return makePreviewFailure([{
      code: 'E_BOLT_LENGTH_INCOMPATIBLE',
      message: 'The M8 × 22 mm bolt does not provide at least one pitch of thread projection beyond the washer/nut stack.',
    }]);
  }
  const washerCenter = addAlong(movingTop, axis, washerThicknessMm / 2);
  const nutCenter = addAlong(movingTop, axis, washerThicknessMm + nutHeightMm / 2);
  const boltRoot = baseBottom;

  const baseFaceLocal = addAlong(baseOrigin, axis, baseDimensions.thicknessMm / 2);
  const movingFaceLocal = addAlong(movingOrigin, axis, -movingDimensions.thicknessMm / 2);
  const ports = {
    baseFace: makePort('mating-face', `occ:${jointId}:base-plate`, baseFaceLocal, baseFaceAxis, reference),
    movingFace: makePort('mating-face', `occ:${jointId}:moving-plate`, movingFaceLocal, movingFaceAxis, movingReference),
    baseHole: makePort('hole-axis', `occ:${jointId}:base-plate`, baseOrigin, axis, reference),
    movingHole: makePort('hole-axis', `occ:${jointId}:moving-plate`, movingOrigin, axis, movingReference),
  };
  const directionIssues = validateTwoPlateMateDirections({
    baseFaceNormal: ports.baseFace.axis,
    movingFaceNormal: ports.movingFace.axis,
    baseHoleAxis: ports.baseHole.axis,
    movingHoleAxis: ports.movingHole.axis,
  });
  if (directionIssues.length) return makePreviewFailure(directionIssues);
  const occurrences: TwoPlateOccurrence[] = [
    makeOccurrence(jointBaseToken, 'base-plate', base.id, basePosition, axis, { thicknessMm: baseDimensions.thicknessMm }),
    makeOccurrence(jointBaseToken, 'moving-plate', moving.id, movingPositionMm, axis, { thicknessMm: movingDimensions.thicknessMm }),
    makeOccurrence(jointBaseToken, 'bolt', 'builtin:M8x1.25:right:hex-bolt-22', boltRoot, axis, {
      diameterMm: M8_NOMINAL_DIAMETER_MM, lengthMm: boltLengthMm,
      headAcrossFlatsMm: 13, headHeightMm: boltHeadHeightMm,
    }),
    makeOccurrence(jointBaseToken, 'washer', 'builtin:M8:plain-washer', washerCenter, axis, {
      outerDiameterMm: 16, innerDiameterMm: 8.4, thicknessMm: washerThicknessMm,
    }),
    makeOccurrence(jointBaseToken, 'nut', 'builtin:M8x1.25:right:hex-nut', nutCenter, axis, {
      acrossFlatsMm: 13, heightMm: nutHeightMm, threadDiameterMm: M8_NOMINAL_DIAMETER_MM,
    }),
  ];
  const boltProjectionMm = boltLengthMm - gripStackMm;
  const diagnostics = [
    'Nominal fit only: Ø9 mm hole vs Ø8 mm M8 shank gives 1 mm diametral clearance; ISO limit classes are not modeled.',
    `The M8 × 22 mm bolt leaves ${boltProjectionMm.toFixed(2)} mm beyond the nut; thread engagement and locking are not validated.`,
    'A single fastener leaves rotation about its axis free. Clamp preload, friction, strength and fatigue are not evaluated.',
  ];
  const joint: TwoPlateJoint = {
    id: jointId,
    partAId: base.id,
    partBId: moving.id,
    type: 'two_plate_bolt',
    position: jointPosition,
    size: M8_NOMINAL_DIAMETER_MM,
    jointSchema: 'szm.two-plate-bolt/v1',
    committed: true,
    placementToleranceMm: toleranceMm,
    holes: { base: { ...holes.base }, moving: { ...holes.moving } },
    holeDiameterMm: holes.base.diameterMm,
    ports,
    hardware: {
      bolt: { designation: 'M8', pitchMm: 1.25, hand: 'right', lengthMm: 22, diameterMm: M8_NOMINAL_DIAMETER_MM },
      washer: { designation: 'M8', outerDiameterMm: 16, innerDiameterMm: 8.4, thicknessMm: washerThicknessMm },
      nut: { designation: 'M8', pitchMm: 1.25, hand: nutHand, acrossFlatsMm: 13, heightMm: nutHeightMm },
    },
    mateDiagnosis: { ...metrics, model: 'five-row revolute port mate; ideal port geometry' },
    authoredPositionsMm: { base: basePosition, moving: authoredMovingPosition },
    committedPositionsMm: { base: basePosition, moving: movingPositionMm },
    occurrences,
    diagnostics,
  };
  return { canCommit: true, issues: [], diagnostics, metrics, joint, movingPositionMm };
}

export function isTwoPlateJoint(joint: Joint): joint is TwoPlateJoint {
  const candidate = joint as unknown as Record<string, unknown>;
  return candidate.jointSchema === 'szm.two-plate-bolt/v1'
    && candidate.committed === true
    && Array.isArray(candidate.occurrences)
    && finiteVec(candidate.committedPositionsMm
      && (candidate.committedPositionsMm as Record<string, unknown>).moving);
}

export function createPerforatedPlateGeometry(part: SceneObject, bore: DrilledPlate): THREE.BufferGeometry {
  const dimensions = getPlateDimensions(part);
  if (!dimensions || part.type !== 'plate' || part.lengthUnit === 'm'
      || part.customGeometry || (part.bendAngle ?? 0) !== 0
      || !validBore(bore, dimensions, TWO_PLATE_PLACEMENT_TOLERANCE_MM)) {
    throw new Error('Plate and authored through-hole are incompatible.');
  }
  const shape = new THREE.Shape();
  const halfWidth = dimensions.widthMm / 2;
  const halfHeight = dimensions.heightMm / 2;
  shape.moveTo(-halfWidth, -halfHeight);
  shape.lineTo(halfWidth, -halfHeight);
  shape.lineTo(halfWidth, halfHeight);
  shape.lineTo(-halfWidth, halfHeight);
  shape.closePath();
  const hole = new THREE.Path();
  hole.absarc(bore.xMm, bore.yMm, bore.diameterMm / 2, 0, Math.PI * 2, true);
  shape.holes.push(hole);

  const geometry = new THREE.ExtrudeGeometry(shape, {
    depth: dimensions.thicknessMm,
    bevelEnabled: false,
    curveSegments: 48,
  });
  geometry.translate(0, 0, -dimensions.thicknessMm / 2);
  const localXFrame = unitVector(dimensions.inPlaneAxes[0]);
  const localYFrame = unitVector(dimensions.inPlaneAxes[1]);
  const localX = new THREE.Vector3(localXFrame.x, localXFrame.y, localXFrame.z);
  const localY = new THREE.Vector3(localYFrame.x, localYFrame.y, localYFrame.z);
  const localZ = localX.clone().cross(localY).normalize();
  geometry.applyMatrix4(new THREE.Matrix4().makeBasis(localX, localY, localZ));
  geometry.computeVertexNormals();
  geometry.userData.isPreScaled = true;
  geometry.applyQuaternion(plateRotation(dimensions, bore.spinDeg));
  geometry.computeBoundingBox();
  geometry.userData.featureId = bore.featureId;
  return geometry;
}

interface Props {
  parts: SceneObject[];
  activeFastener: string;
  joints: Joint[];
  selectedForJoint: string[];
  setSelectedForJoint: React.Dispatch<React.SetStateAction<string[]>>;
  proposedJointSize: number;
  onProposedPositionChange: (pos: AssemblyVec3 | null) => void;
  isSimulating: boolean;
  /** Optional precomputed preview from the commit-owning parent view. */
  twoPlatePreview?: TwoPlateJointPreview;
}

function disposeObjectTree(object: THREE.Object3D) {
  object.traverse(child => {
    if (child instanceof THREE.Mesh || child instanceof THREE.Line || child instanceof THREE.LineSegments) {
      child.geometry.dispose();
      const material = child.material;
      if (Array.isArray(material)) material.forEach(item => item.dispose());
      else material.dispose();
    }
  });
}

function createHexPrism(acrossFlatsMm: number, heightMm: number, holeDiameterMm = 0): THREE.ExtrudeGeometry {
  const outerRadius = acrossFlatsMm / Math.sqrt(3);
  const shape = new THREE.Shape();
  for (let index = 0; index < 6; index += 1) {
    const angle = Math.PI / 6 + index * Math.PI / 3;
    const x = outerRadius * Math.cos(angle);
    const y = outerRadius * Math.sin(angle);
    if (index === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  shape.closePath();
  if (holeDiameterMm > 0) {
    const hole = new THREE.Path();
    hole.absarc(0, 0, holeDiameterMm / 2, 0, Math.PI * 2, true);
    shape.holes.push(hole);
  }
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: heightMm, bevelEnabled: false, curveSegments: 32 });
  geometry.translate(0, 0, -heightMm / 2);
  return geometry;
}

function createWasherGeometry(outerDiameterMm: number, innerDiameterMm: number, thicknessMm: number): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  shape.absarc(0, 0, outerDiameterMm / 2, 0, Math.PI * 2, false);
  const hole = new THREE.Path();
  hole.absarc(0, 0, innerDiameterMm / 2, 0, Math.PI * 2, true);
  shape.holes.push(hole);
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: thicknessMm, bevelEnabled: false, curveSegments: 48 });
  geometry.translate(0, 0, -thicknessMm / 2);
  return geometry;
}

function makeAxisGroup(positionMm: AssemblyVec3, axisValue: AssemblyVec3): THREE.Group {
  const group = new THREE.Group();
  const center = toDisplayVec(positionMm, 'mm');
  group.position.set(center.x, center.y, center.z);
  group.scale.setScalar(toDisplayVec({ x: 1, y: 0, z: 0 }, 'mm').x);
  group.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), new THREE.Vector3(axisValue.x, axisValue.y, axisValue.z).normalize());
  return group;
}

function buildHardwareOccurrence(occurrence: TwoPlateOccurrence, opacity: number): THREE.Group {
  const group = makeAxisGroup(occurrence.pose.positionMm, occurrence.pose.axis);
  const gold = new THREE.MeshStandardMaterial({ color: 0xd7aa38, metalness: 0.78, roughness: 0.25, transparent: opacity < 1, opacity });
  const silver = new THREE.MeshStandardMaterial({ color: 0xaeb8c3, metalness: 0.82, roughness: 0.2, transparent: opacity < 1, opacity });
  const steel = new THREE.MeshStandardMaterial({ color: 0x8795a5, metalness: 0.85, roughness: 0.22, transparent: opacity < 1, opacity });
  if (occurrence.role === 'bolt') {
    const dimensions = occurrence.dimensionsMm;
    const shaftLengthMm = dimensions.lengthMm;
    const headHeightMm = dimensions.headHeightMm;
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, shaftLengthMm, 32), gold);
    shaft.rotation.x = Math.PI / 2;
    shaft.position.z = shaftLengthMm / 2;
    group.add(shaft);
    const head = new THREE.Mesh(createHexPrism(dimensions.headAcrossFlatsMm, headHeightMm), gold);
    head.position.z = -headHeightMm / 2;
    group.add(head);
  } else if (occurrence.role === 'washer') {
    const dimensions = occurrence.dimensionsMm;
    group.add(new THREE.Mesh(
      createWasherGeometry(dimensions.outerDiameterMm, dimensions.innerDiameterMm, dimensions.thicknessMm),
      silver,
    ));
  } else if (occurrence.role === 'nut') {
    const dimensions = occurrence.dimensionsMm;
    group.add(new THREE.Mesh(
      createHexPrism(dimensions.acrossFlatsMm, dimensions.heightMm, 6.8),
      steel,
    ));
  }
  return group;
}

export const InteractiveAssemblyEditor: React.FC<Props> = ({
  parts,
  activeFastener,
  joints,
  selectedForJoint,
  setSelectedForJoint,
  proposedJointSize,
  onProposedPositionChange,
  isSimulating,
  twoPlatePreview,
}) => {
  const resolvedTwoPlatePreview = useMemo(
    () => twoPlatePreview ?? previewTwoPlateJoint(parts, selectedForJoint, joints),
    [twoPlatePreview, parts, selectedForJoint, joints],
  );
  const containerRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const raycasterRef = useRef<THREE.Raycaster>(new THREE.Raycaster());
  const mouseRef = useRef<THREE.Vector2>(new THREE.Vector2());
  const frameRef = useRef<number>(0);
  const meshMapRef = useRef<Map<string, THREE.Mesh>>(new Map());
  const jointsGroupRef = useRef<THREE.Group>(new THREE.Group());
  const proposedJointMeshRef = useRef<THREE.Mesh | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const transformControlRef = useRef<TransformControls | null>(null);
  const isSimulatingRef = useRef(isSimulating);
  const jointsRef = useRef(joints);
  const partsRef = useRef(parts);
  const proposedChangeRef = useRef(onProposedPositionChange);

  useEffect(() => { isSimulatingRef.current = isSimulating; }, [isSimulating]);
  useEffect(() => { jointsRef.current = joints; }, [joints]);
  useEffect(() => { partsRef.current = parts; }, [parts]);
  useEffect(() => { proposedChangeRef.current = onProposedPositionChange; }, [onProposedPositionChange]);

  useEffect(() => {
    if (!containerRef.current) return;
    const el = containerRef.current;
    const scene = new THREE.Scene();
    scene.background = null;
    sceneRef.current = scene;

    // Display frame is metres (same boundary as the part editor).
    const camera = new THREE.PerspectiveCamera(50, el.clientWidth / Math.max(el.clientHeight, 1), 0.001, 100);
    camera.position.set(0.5, 0.35, 0.5);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(el.clientWidth, el.clientHeight);
    el.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.target.set(0, 0, 0);
    controlsRef.current = controls;
    scene.add(new THREE.AmbientLight(0xffffff, 0.6));
    const dirLight = new THREE.DirectionalLight(0x00ff88, 1.0);
    dirLight.position.set(200, 300, 200);
    scene.add(dirLight);
    const dirLight2 = new THREE.DirectionalLight(0x00d4ff, 0.8);
    dirLight2.position.set(-200, 100, -200);
    scene.add(dirLight2);
    scene.add(jointsGroupRef.current);

    const transformControl = new TransformControls(camera, renderer.domElement);
    transformControl.addEventListener('dragging-changed', (event) => {
      controls.enabled = !event.value;
    });
    transformControl.addEventListener('change', () => {
      if (proposedJointMeshRef.current) {
        // Gizmo works in display metres; the joint record is authored in mm.
        const p = proposedJointMeshRef.current.position;
        const mm = fromDisplayVec({ x: p.x, y: p.y, z: p.z }, 'mm');
        proposedChangeRef.current({ x: mm.x, y: mm.y, z: mm.z });
      }
    });
    scene.add(transformControl.getHelper());
    transformControlRef.current = transformControl;

    const onPointerDown = (event: MouseEvent) => {
      if (transformControl.dragging) return;
      const rect = el.getBoundingClientRect();
      const x = ((event.clientX - rect.left) / Math.max(el.clientWidth, 1)) * 2 - 1;
      const y = -((event.clientY - rect.top) / Math.max(el.clientHeight, 1)) * 2 + 1;
      mouseRef.current.set(x, y);
      raycasterRef.current.setFromCamera(mouseRef.current, camera);
      const intersects = raycasterRef.current.intersectObjects(Array.from(meshMapRef.current.values()), false);
      if (intersects.length > 0) {
        const clickedMesh = intersects[0].object as THREE.Mesh;
        let clickedId: string | null = null;
        meshMapRef.current.forEach((mesh, id) => { if (mesh === clickedMesh) clickedId = id; });
        if (clickedId) {
          const validId = clickedId;
          setSelectedForJoint(previous => {
            if (previous.includes(validId)) return previous.filter(id => id !== validId);
            if (previous.length >= 2) return [previous[1], validId];
            return [...previous, validId];
          });
        }
      } else {
        setSelectedForJoint([]);
        proposedChangeRef.current(null);
      }
    };
    el.addEventListener('pointerdown', onPointerDown);

    const clock = new THREE.Clock();
    const animate = () => {
      frameRef.current = requestAnimationFrame(animate);
      const time = clock.getElapsedTime();
      if (isSimulatingRef.current) {
        jointsRef.current.forEach(joint => {
          if (joint.type === 'motor' || joint.type === 'hinge') {
            const meshB = meshMapRef.current.get(joint.partBId);
            const partB = partsRef.current.find(p => p.id === joint.partBId);
            
            if (meshB && partB) {
              const partPos = toDisplayVec(partB.position, resolveLengthUnit(partB).unit);
              const initialPos = new THREE.Vector3(partPos.x, partPos.y, partPos.z);
              // Joints are authored in millimetres.
              const jointMm = toDisplayVec(joint.position, 'mm');
              const jointPos = new THREE.Vector3(jointMm.x, jointMm.y, jointMm.z);
              const offset = initialPos.clone().sub(jointPos);
              
              if (joint.type === 'motor') {
                offset.applyAxisAngle(new THREE.Vector3(0, 1, 0), time * 2.0);
                meshB.position.copy(jointPos).add(offset);
                meshB.rotation.y = time * 2.0;
              } else if (joint.type === 'hinge') {
                const angle = Math.sin(time * 3.0) * 0.5;
                offset.applyAxisAngle(new THREE.Vector3(0, 0, 1), angle);
                meshB.position.copy(jointPos).add(offset);
                meshB.rotation.z = angle;
              }
            }
          }
        });
      } else {
        jointsRef.current.forEach(joint => {
          if (joint.type === 'motor' || joint.type === 'hinge') {
            const meshB = meshMapRef.current.get(joint.partBId);
            const partB = partsRef.current.find(p => p.id === joint.partBId);
            if (meshB && partB) {
                const rest = toDisplayVec(partB.position, resolveLengthUnit(partB).unit);
                meshB.position.set(rest.x, rest.y, rest.z);
                meshB.quaternion.copy(sceneOrientation(partB.rotation));
            }
          }
        });
      }
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    const onResize = () => {
      const width = el.clientWidth;
      const height = el.clientHeight;
      camera.aspect = width / Math.max(height, 1);
      camera.updateProjectionMatrix();
      renderer.setSize(width, height);
    };
    const resizeObserver = new ResizeObserver(onResize);
    resizeObserver.observe(el);

    return () => {
      el.removeEventListener('pointerdown', onPointerDown);
      cancelAnimationFrame(frameRef.current);
      resizeObserver.disconnect();
      transformControl.dispose();
      controls.dispose();
      meshMapRef.current.forEach(mesh => {
        scene.remove(mesh);
        disposeObjectTree(mesh);
      });
      meshMapRef.current.clear();
      disposeObjectTree(jointsGroupRef.current);
      scene.remove(jointsGroupRef.current);
      renderer.dispose();
      if (el.contains(renderer.domElement)) el.removeChild(renderer.domElement);
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const scene = sceneRef.current;
    if (!scene) return;
    const currentIds = new Set(parts.map(part => part.id));
    const removeIds: string[] = [];
    meshMapRef.current.forEach((mesh, id) => {
      if (!currentIds.has(id)) {
        scene.remove(mesh);
        disposeObjectTree(mesh);
        removeIds.push(id);
      }
    });
    removeIds.forEach(id => meshMapRef.current.delete(id));

    const bores = new Map<string, DrilledPlate>();
    const positionOverrides = new Map<string, AssemblyVec3>();
    const previewJoint = activeFastener === 'bolt' && resolvedTwoPlatePreview.canCommit
      ? resolvedTwoPlatePreview.joint : null;
    const mates = joints.filter(isTwoPlateJoint);
    if (previewJoint) mates.push(previewJoint);
    mates.forEach(joint => {
      if (joint.holes?.base && joint.holes?.moving) {
        bores.set(joint.partAId, joint.holes.base);
        bores.set(joint.partBId, joint.holes.moving);
      }
      positionOverrides.set(joint.partAId, joint.committedPositionsMm.base);
      positionOverrides.set(joint.partBId, joint.committedPositionsMm.moving);
    });

    parts.forEach(part => {
      const existing = meshMapRef.current.get(part.id);
      const bore = bores.get(part.id);
      const dims = getPlateDimensions(part);
      const canCutPreviewHole = bore && dims && validBore(bore, dims, TWO_PLATE_PLACEMENT_TOLERANCE_MM)
        && part.type === 'plate' && part.lengthUnit !== 'm' && !part.customGeometry && (part.bendAngle ?? 0) === 0;
      const boreKey = canCutPreviewHole ? JSON.stringify(bore) : null;
      const geometryIsPreScaled = Boolean(existing?.geometry.userData.isPreScaled);
      const sizeChanged = existing && (existing.userData.sizeX !== part.size.x
        || existing.userData.sizeY !== part.size.y || existing.userData.sizeZ !== part.size.z);
      const requiresRebuild = !existing
        || existing.userData.bendAngle !== part.bendAngle
        || existing.userData.type !== part.type
        || existing.userData.customGeometry !== part.customGeometry
        || existing.userData.boreKey !== boreKey
        || (sizeChanged && (canCutPreviewHole || (part.bendAngle ?? 0) > 0))
        || (geometryIsPreScaled && sizeChanged);

      let mesh: THREE.Mesh;
      if (requiresRebuild) {
        if (existing) {
          scene.remove(existing);
          disposeObjectTree(existing);
        }

        const geometry = canCutPreviewHole
          ? authoredGeometryToDisplay(createPerforatedPlateGeometry(part, bore), part)
          : buildDisplayGeometry(part, createBendedGeometry);
        if (canCutPreviewHole) geometry.userData.displayScaled = true;
        const material = new THREE.MeshStandardMaterial({ color: 0x4a4a5e, metalness: 0.5, roughness: 0.6 });
        mesh = new THREE.Mesh(geometry, material);
        mesh.userData = {
          bendAngle: part.bendAngle,
          type: part.type,
          customGeometry: part.customGeometry,
          sizeX: part.size.x,
          sizeY: part.size.y,
          sizeZ: part.size.z,
          boreKey,
        };
        const edges = new THREE.EdgesGeometry(geometry);
        const line = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({
          color: 0x1a1a24, opacity: 0.5, transparent: true,
        }));
        mesh.add(line);
        scene.add(mesh);
        meshMapRef.current.set(part.id, mesh);
      } else {
        mesh = existing;
      }


      // Placement converts through the shared boundary; unit scale is baked
      // into the geometry so the mesh always renders at scale 1. Committed
      // two-plate previews override the authored position (authored millimetres).
      const authoredPosition = positionOverrides.get(part.id) ?? part.position;
      const displayPos = toDisplayVec(authoredPosition, positionOverrides.has(part.id) ? 'mm' : resolveLengthUnit(part).unit);
      mesh.position.set(displayPos.x, displayPos.y, displayPos.z);
      mesh.quaternion.copy(sceneOrientation(part.rotation));
      mesh.scale.set(1, 1, 1);

      // Highlight selected objects
      if (mesh.material instanceof THREE.MeshStandardMaterial) {
        mesh.material.color.setHex(selectedForJoint.includes(part.id) ? 0x00ff88 : 0x4a4a5e);
        mesh.material.emissive.setHex(selectedForJoint.includes(part.id) ? 0x004422 : 0x000000);
        const ghosted = Boolean(previewJoint && part.id === previewJoint.partBId);
        mesh.material.transparent = ghosted;
        mesh.material.opacity = ghosted ? 0.72 : 1;
      }
    });
  }, [parts, joints, selectedForJoint, activeFastener, resolvedTwoPlatePreview]);

  useEffect(() => {
    const group = jointsGroupRef.current;
    while (group.children.length > 0) {
      const child = group.children[0];
      group.remove(child);
      disposeObjectTree(child);
    }
    transformControlRef.current?.detach();
    proposedJointMeshRef.current = null;

    // 1. Render all persistent joints
    joints.forEach(joint => {
      if (isTwoPlateJoint(joint)) {
        // 5.002: the complete bolted set renders as hardware, not a marker.
        joint.occurrences.forEach(occurrence => {
          if (occurrence.role === 'bolt' || occurrence.role === 'washer' || occurrence.role === 'nut') {
            group.add(buildHardwareOccurrence(occurrence, 1));
          }
        });
        return;
      }
      let color = 0xffffff;
      if (joint.type === 'bolt') color = 0xffcc00;
      else if (joint.type === 'glue') color = 0xff00ff;
      else if (joint.type.includes('weld')) color = 0x00d4ff;
      else if (joint.type === 'motor') color = 0xff3300;
      else if (joint.type === 'hinge') color = 0x00ff00;

      // Joints are authored in millimetres; draw them in the display frame.
      const jointSize = toDisplayVec({ x: joint.size, y: joint.size, z: joint.size }, 'mm').x;
      const jointPos = toDisplayVec(joint.position, 'mm');
      const sphereGeo = new THREE.SphereGeometry(jointSize, 16, 16);
      const sphereMat = new THREE.MeshStandardMaterial({ color, metalness: 0.8, roughness: 0.2 });
      const sphere = new THREE.Mesh(sphereGeo, sphereMat);
      sphere.position.set(jointPos.x, jointPos.y, jointPos.z);
      group.add(sphere);
    });

    // 2. Proposed joint
    if (activeFastener === 'bolt' && resolvedTwoPlatePreview.canCommit && resolvedTwoPlatePreview.joint) {
      resolvedTwoPlatePreview.joint.occurrences.forEach(occurrence => {
        if (occurrence.role === 'bolt' || occurrence.role === 'washer' || occurrence.role === 'nut') {
          group.add(buildHardwareOccurrence(occurrence, 0.42));
        }
      });
      // The legacy generic-attachment action must not commit an untyped bolt;
      // only the parent two-plate transaction can commit the complete set.
      onProposedPositionChange(null);
    } else if (selectedForJoint.length === 2 && activeFastener !== 'bolt') {
      const meshA = meshMapRef.current.get(selectedForJoint[0]);
      const meshB = meshMapRef.current.get(selectedForJoint[1]);

      if (meshA && meshB) {
        const posA = meshA.position;
        const posB = meshB.position;

        // Draw a line connecting their centers (visual aid)
        const points = [];
        points.push(new THREE.Vector3(posA.x, posA.y, posA.z));
        points.push(new THREE.Vector3(posB.x, posB.y, posB.z));

        let color = 0xffffff;
        if (activeFastener === 'bolt') color = 0xffcc00;
        else if (activeFastener === 'glue') color = 0xff00ff;
        else if (activeFastener.includes('weld')) color = 0x00d4ff;
        else if (activeFastener === 'motor') color = 0xff3300;
        else if (activeFastener === 'hinge') color = 0x00ff00;

        const lineGeo = new THREE.BufferGeometry().setFromPoints(points);
        const lineMat = new THREE.LineBasicMaterial({ color, linewidth: 2, transparent: true, opacity: 0.3 });
        const line = new THREE.Line(lineGeo, lineMat);
        group.add(line);

        // Add a sphere in the middle to represent the PROPOSED joint
        const midPoint = new THREE.Vector3().addVectors(posA, posB).multiplyScalar(0.5);
        const sphereGeo = new THREE.SphereGeometry(toDisplayVec({ x: proposedJointSize, y: proposedJointSize, z: proposedJointSize }, 'mm').x, 16, 16);
        const sphereMat = new THREE.MeshStandardMaterial({ color, metalness: 0.8, roughness: 0.2 });
        const sphere = new THREE.Mesh(sphereGeo, sphereMat);
        sphere.position.copy(midPoint);
        group.add(sphere);

        proposedJointMeshRef.current = sphere;

        if (transformControlRef.current) {
          transformControlRef.current.attach(sphere);
        }

        // Set initial proposed position (display metres -> authored millimetres)
        const midMm = fromDisplayVec({ x: midPoint.x, y: midPoint.y, z: midPoint.z }, 'mm');
        onProposedPositionChange({ x: midMm.x, y: midMm.y, z: midMm.z });
      }
    } else {
      onProposedPositionChange(null);
    }
  }, [joints, selectedForJoint, activeFastener, proposedJointSize, parts, resolvedTwoPlatePreview, onProposedPositionChange]);

  return (
    <ViewportGuard featureName="Assembly editor" hint="Part lists and tabs keep working.">
      <div ref={containerRef} className="w-full h-full cursor-crosshair" />
    </ViewportGuard>
  );
};
