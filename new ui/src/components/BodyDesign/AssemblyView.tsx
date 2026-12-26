import React, { useEffect, useMemo, useState } from 'react';
import {
  MousePointer2, Move, Crosshair,
  Link, Combine, Wrench, Shield, CheckCircle2, Box, Cylinder,
  Plus, Settings, RotateCw, Play, Square, Undo2, AlertTriangle,
} from 'lucide-react';
import * as THREE from 'three';
import { SceneObject } from './InteractivePartEditor';
import { InteractiveAssemblyEditor, isTwoPlateJoint, previewTwoPlateJoint, type DrilledPlate, type ThreadHand, type TwoPlateJoint } from './InteractiveAssemblyEditor';
import { Joint } from './BodyDesignLayout';

type CadDocument = {
  id: string; revision: number; unit: string; feature_report?: { needs_repair: boolean };
  spec: {
    kind: 'plate';
    extrusion: { feature_id: string; suppressed: boolean; thickness: number; profile: { points: number[][]; closed: boolean; holes: unknown[] } };
    history: { extrusion_id: string; features: Array<
      | { kind: 'center_datum'; id: string; inputs: string[] }
      | { kind: 'hole'; id: string; inputs: string[]; diameter_mm: number; suppressed: boolean; extent: string }
    > };
  } | {
    kind: 'assembly';
    items: Array<{ id: string; pattern?: unknown; x?: number; y?: number; z?: number; rx?: number; ry?: number; rz?: number;
      spec: { kind: string; length: number; width: number; height: number } }>;
    mounting?: { definition_id: string; count: number; mode: 'linear' | 'polar'; diameter_mm: number;
      x: number; y: number; suppressed: number[]; pitch_mm: number; radius_mm: number };
  };
};

/** Only a single active cut can be represented by this mating fixture. */
export function readCadBore(doc: CadDocument): DrilledPlate | null {
  if (!doc.id || doc.unit !== 'mm' || doc.feature_report?.needs_repair) return null;
  const identity = { documentId: doc.id, revision: doc.revision, spinDeg: 0 };
  const { spec } = doc;
  if (spec.kind === 'plate') {
    const { extrusion, history } = spec;
    const hole = history.features.find(f => f.kind === 'hole');
    const datum = history.features.find(f => f.kind === 'center_datum');
    if (!hole || !datum || hole.suppressed || hole.extent !== 'through_all' || extrusion.suppressed
        || history.extrusion_id !== extrusion.feature_id || datum.inputs[0] !== history.extrusion_id
        || hole.inputs[0] !== history.extrusion_id || hole.inputs[1] !== datum.id
        || !extrusion.profile.closed || extrusion.profile.holes.length) return null;
    // cad_service/plate.py places this datum at the rectangular profile's midplanes.
    const xs = extrusion.profile.points.map(p => p[0]), ys = extrusion.profile.points.map(p => p[1]);
    return { ...identity, featureId: hole.id, datumId: datum.id,
      widthMm: Math.max(...xs) - Math.min(...xs), heightMm: Math.max(...ys) - Math.min(...ys),
      thicknessMm: extrusion.thickness, xMm: 0, yMm: 0, diameterMm: hole.diameter_mm };
  }
  if (spec.kind !== 'assembly' || !spec.mounting || spec.items.length !== 1) return null;
  const mount = spec.mounting;
  const [stock] = spec.items;
  if (!stock.id || stock.spec.kind !== 'box' || stock.pattern || !mount.definition_id
      || [stock.x, stock.y, stock.z, stock.rx, stock.ry, stock.rz].some(v => (v ?? 0) !== 0)
      || !Number.isInteger(mount.count) || mount.count < 1 || mount.count > 64
      || !['linear', 'polar'].includes(mount.mode) || mount.diameter_mm !== 8) return null;
  // Keep the original one-based slot even if earlier slots were suppressed.
  const active = Array.from({ length: mount.count }, (_, k) => k).filter(k => !mount.suppressed.includes(k + 1));
  if (active.length !== 1) return null;
  const [k] = active;
  const angle = 2 * Math.PI * k / mount.count;
  const polar = mount.mode === 'polar';
  return { ...identity, featureId: mount.definition_id + '#' + (k + 1), datumId: stock.id,
    widthMm: stock.spec.length, heightMm: stock.spec.width, thicknessMm: stock.spec.height,
    xMm: mount.x + (polar ? mount.radius_mm * Math.cos(angle) : k * mount.pitch_mm),
    yMm: mount.y + (polar ? mount.radius_mm * Math.sin(angle) : 0),
    diameterMm: mount.diameter_mm + 1 }; // same clearance rule as cad_service._mount_items
}

const boreKey = (bore: DrilledPlate) => JSON.stringify([bore.documentId, bore.datumId, bore.featureId]);

export function checkMateSources(mate: TwoPlateJoint, sources: DrilledPlate[] | null) {
  if (!mate.holes?.base || !mate.holes?.moving) return 'Legacy pose · no verified CAD bores';
  if (!sources) return 'CAD unavailable · showing last accepted pose';
  for (const bore of [mate.holes.base, mate.holes.moving]) {
    const actual = sources.find(item => boreKey(item) === boreKey(bore));
    if (!actual) return 'Broken mate · bore suppressed or missing. Last pose retained.';
    if (actual.revision !== bore.revision) return 'CAD revision changed · review new pose before committing.';
  }
  return null;
}

const fasteningMethods = [
  { id: 'bolt', label: 'M8 bolt + washer + nut', icon: <Wrench size={12} /> },
  { id: 'glue', label: 'Adhesive / Glue', icon: <Link size={12} /> },
  { id: 'weld_tig', label: 'TIG Weld', icon: <Combine size={12} /> },
  { id: 'weld_mig', label: 'MIG Weld', icon: <Combine size={12} /> },
  { id: 'hinge', label: 'Hinge Joint', icon: <Settings size={12} /> },
  { id: 'motor', label: 'Rotary Motor', icon: <RotateCw size={12} /> },
  { id: 'port-snap', label: 'Snap shaft port to bore', icon: <Crosshair size={12} /> },
];

interface Props {
  parts: SceneObject[];
  joints: Joint[];
  setJoints: React.Dispatch<React.SetStateAction<Joint[]>>;
}

const fmt = (value: number, digits = 3) => Number.isFinite(value) ? value.toFixed(digits) : '—';

/** Remove only the most recently committed supported plate mate. */
export function undoLastTwoPlateMate(joints: readonly Joint[]): Joint[] {
  let index = -1;
  for (let candidate = joints.length - 1; candidate >= 0; candidate -= 1) {
    if (isTwoPlateJoint(joints[candidate])) {
      index = candidate;
      break;
    }
  }
  return index < 0 ? [...joints] : joints.filter((_, jointIndex) => jointIndex !== index);
}


// ===========================================================================
// Port snap (assignment 15.003)
//
// Snap a moving part's shaft port onto a base part's bore port: coincident
// origins, anti-parallel axes, aligned references. The transform mirrors
// the C++ placement command in AttachmentManager (PR #19 Snap.cpp frame
// alignment composed onto world port frames): shortest-arc axis rotation,
// signed twist about the target axis, then the translation that coincides
// the origins. The fit classification mirrors the 14.002 seat rules on the
// authored bore/journal limits (min clearance = bore min - journal max).
// A preview proposes; only a commit appends the joint, as one undoable
// transaction carrying both port references, the snap delta and the poses
// it replaced. A blocked fit leaves the joint list exactly as it was.
// ===========================================================================

export interface PortSnapVec3 { x: number; y: number; z: number }
export interface PortSnapQuat { x: number; y: number; z: number; w: number }

export interface DatumPort {
  portId: string;
  kind: 'shaft' | 'bore';
  /** Port origin in the part-local frame [mm]. */
  localOriginMm: PortSnapVec3;
  /** Directed port axis in the part-local frame (unit). */
  localAxis: PortSnapVec3;
  /** In-plane reference direction in the part-local frame (unit). */
  localRef: PortSnapVec3;
}

/**
 * Datum ports exposed by a primitive part. A cylinder's axis datum runs
 * through its centre along local Y (the CylinderGeometry convention the
 * part editor scales by `size`); the same datum can play the shaft role on
 * the moving part or the bore role on the base part. Other primitives
 * expose no cylindrical datum port and are refused by name.
 */
export function datumPortsForPart(part: SceneObject): DatumPort[] {
  if (part.type !== 'cylinder' || part.customGeometry || (part.bendAngle ?? 0) !== 0) return [];
  const frame = { localOriginMm: { x: 0, y: 0, z: 0 }, localAxis: { x: 0, y: 1, z: 0 }, localRef: { x: 1, y: 0, z: 0 } };
  return [
    { portId: 'shaft', kind: 'shaft', ...frame },
    { portId: 'bore', kind: 'bore', ...frame },
  ];
}

export interface PortSnapOccurrence {
  partId: string;
  port: DatumPort;
  /** World position of the part-local origin [mm]. */
  positionMm: PortSnapVec3;
  /** World orientation of the part-local frame. */
  quaternion: PortSnapQuat;
}

export interface PortSnapFitInput {
  boreMinMm: number;
  boreMaxMm: number;
  shaftMinMm: number;
  shaftMaxMm: number;
}

export interface PortSnapIssue { code: string; message: string }

export interface PortSnapPreview {
  canCommit: boolean;
  needsAcknowledgement: boolean;
  issues: PortSnapIssue[];
  fitCode: string;
  fitDetail: string;
  minClearanceUm: number | null;
  maxClearanceUm: number | null;
  deltaTranslationMm: number;
  deltaRotationDeg: number;
  residualOriginMm: number;
  residualAxisDeg: number;
  /** Moving axis . base axis after the snap (about -1 anti-parallel). */
  axisDotAfter: number;
  snappedPose: { positionMm: PortSnapVec3; quaternion: PortSnapQuat };
  previousPose: { positionMm: PortSnapVec3; quaternion: PortSnapQuat };
  snapDelta: { translationMm: PortSnapVec3; quaternion: PortSnapQuat };
  basePartId: string;
  basePortId: string;
  movingPartId: string;
  movingPortId: string;
}

const PORT_SNAP_ORIGIN_TOLERANCE_MM = 0.001; // 1 um, the acceptance bound
const PORT_SNAP_AXIS_TOLERANCE_RAD = 0.01 * Math.PI / 180; // 0.01 deg
/** Above this diametral clearance the pair is not a seat pair at all. */
const PORT_SNAP_MAX_CLEARANCE_UM = 1000;

const snapVec = (v: PortSnapVec3) => new THREE.Vector3(v.x, v.y, v.z);
const snapQuat = (q: PortSnapQuat) => new THREE.Quaternion(q.x, q.y, q.z, q.w);
const vecOut = (v: THREE.Vector3): PortSnapVec3 => ({ x: v.x, y: v.y, z: v.z });
const quatOut = (q: THREE.Quaternion): PortSnapQuat => ({ x: q.x, y: q.y, z: q.z, w: q.w });
const isUnitish = (v: PortSnapVec3) => Number.isFinite(v.x) && Number.isFinite(v.y) && Number.isFinite(v.z)
  && Math.hypot(v.x, v.y, v.z) > 1e-12;

export interface PortSnapFitVerdict {
  blocked: boolean;
  needsAcknowledgement: boolean;
  code: string;
  detail: string;
  minClearanceUm: number | null;
  maxClearanceUm: number | null;
}

/** Seat-fit classification on authored limits, mirroring Definitions.hpp. */
export function classifyPortSnapFit(fit: PortSnapFitInput): PortSnapFitVerdict {
  const values = [fit.boreMinMm, fit.boreMaxMm, fit.shaftMinMm, fit.shaftMaxMm];
  if (values.some(v => !Number.isFinite(v) || v <= 0) || fit.boreMinMm > fit.boreMaxMm || fit.shaftMinMm > fit.shaftMaxMm) {
    return { blocked: true, needsAcknowledgement: false, code: 'E_FIT_LIMITS_INVALID',
      detail: 'bore and journal limits must be positive with min <= max (mm).',
      minClearanceUm: null, maxClearanceUm: null };
  }
  const minClearanceUm = (fit.boreMinMm - fit.shaftMaxMm) * 1000;
  const maxClearanceUm = (fit.boreMaxMm - fit.shaftMinMm) * 1000;
  if (fit.shaftMinMm >= fit.boreMaxMm) {
    const pressUm = Math.round((fit.shaftMinMm - fit.boreMaxMm) * 1000);
    return { blocked: true, needsAcknowledgement: false, code: 'E_FIT_INTERFERENCE',
      detail: `interference fit: journal ${fit.shaftMinMm.toFixed(3)}-${fit.shaftMaxMm.toFixed(3)} mm in bore `
        + `${fit.boreMinMm.toFixed(3)}-${fit.boreMaxMm.toFixed(3)} mm presses by at least ${pressUm} um; `
        + 'the parts cannot be assembled by snapping.',
      minClearanceUm, maxClearanceUm };
  }
  if (maxClearanceUm > PORT_SNAP_MAX_CLEARANCE_UM) {
    return { blocked: true, needsAcknowledgement: false, code: 'E_FIT_SIZE_MISMATCH',
      detail: `diametral clearance up to ${np1(maxClearanceUm)} um: these diameters are not a shaft/bore seat pair.`,
      minClearanceUm, maxClearanceUm };
  }
  if (minClearanceUm < 0) {
    return { blocked: false, needsAcknowledgement: true, code: 'W_FIT_TRANSITION',
      detail: `transition fit ${np1(minClearanceUm)} to ${np1(maxClearanceUm)} um: sometimes clearance, sometimes press; confirm explicitly.`,
      minClearanceUm, maxClearanceUm };
  }
  if (minClearanceUm === 0) {
    return { blocked: false, needsAcknowledgement: true, code: 'W_FIT_ZERO_ENDPOINT',
      detail: 'minimum clearance is exactly zero: the tightest permissible sizes touch line-to-line; confirm explicitly.',
      minClearanceUm, maxClearanceUm };
  }
  return { blocked: false, needsAcknowledgement: false, code: 'N_FIT_CLEARANCE',
    detail: `guaranteed clearance ${np1(minClearanceUm)} to ${np1(maxClearanceUm)} um.`,
    minClearanceUm, maxClearanceUm };
}

const np1 = (um: number) => um.toFixed(3);

/**
 * Preview snapping `moving` onto `base`. Pure: mutates nothing. World port
 * frames are composed from each occurrence pose once; the rigid delta is
 * applied on top of the moving occurrence's current pose.
 */
export function previewPortSnap(
  base: PortSnapOccurrence,
  moving: PortSnapOccurrence,
  fit: PortSnapFitInput,
  options: { parallelAxes?: boolean; alignReference?: boolean } = {},
): PortSnapPreview {
  const issues: PortSnapIssue[] = [];
  const verdict = classifyPortSnapFit(fit);
  const previousPose = {
    positionMm: { ...moving.positionMm }, quaternion: { ...moving.quaternion },
  };
  const failure = (extra: PortSnapIssue[]): PortSnapPreview => ({
    canCommit: false, needsAcknowledgement: false, issues: [...extra],
    fitCode: verdict.code, fitDetail: verdict.detail,
    minClearanceUm: verdict.minClearanceUm, maxClearanceUm: verdict.maxClearanceUm,
    deltaTranslationMm: 0, deltaRotationDeg: 0, residualOriginMm: Number.NaN,
    residualAxisDeg: Number.NaN, axisDotAfter: Number.NaN,
    snappedPose: previousPose, previousPose,
    snapDelta: { translationMm: { x: 0, y: 0, z: 0 }, quaternion: { x: 0, y: 0, z: 0, w: 1 } },
    basePartId: base.partId, basePortId: base.port.portId,
    movingPartId: moving.partId, movingPortId: moving.port.portId,
  });

  if (base.partId === moving.partId) {
    return failure([{ code: 'E_PORT_SNAP_REFERENCE', message: 'A part cannot snap onto its own port.' }]);
  }
  for (const [label, occ] of [['base', base], ['moving', moving]] as const) {
    if (!isUnitish(occ.port.localAxis) || !isUnitish(occ.port.localRef)
        || !Number.isFinite(occ.port.localOriginMm.x + occ.port.localOriginMm.y + occ.port.localOriginMm.z)
        || !Number.isFinite(occ.quaternion.x + occ.quaternion.y + occ.quaternion.z + occ.quaternion.w)) {
      return failure([{ code: 'E_PORT_SNAP_DEGENERATE_FRAME',
        message: `The ${label} port "${occ.port.portId}" needs a finite origin, axis and reference direction.` }]);
    }
  }

  const baseQ = snapQuat(base.quaternion).normalize();
  const movingQ = snapQuat(moving.quaternion).normalize();
  const baseOriginW = snapVec(base.positionMm).add(snapVec(base.port.localOriginMm).applyQuaternion(baseQ));
  const movingOriginW = snapVec(moving.positionMm).add(snapVec(moving.port.localOriginMm).applyQuaternion(movingQ));
  const baseAxisW = snapVec(base.port.localAxis).normalize().applyQuaternion(baseQ);
  const movingAxisW = snapVec(moving.port.localAxis).normalize().applyQuaternion(movingQ);
  const baseRefW = snapVec(base.port.localRef).normalize().applyQuaternion(baseQ);
  const movingRefW = snapVec(moving.port.localRef).normalize().applyQuaternion(movingQ);

  const target = options.parallelAxes ? baseAxisW.clone() : baseAxisW.clone().multiplyScalar(-1);
  const qArc = new THREE.Quaternion().setFromUnitVectors(movingAxisW, target);
  let qDelta = qArc.clone();
  let twistUnconstrained = false;
  if (options.alignReference ?? true) {
    const baseRefProj = baseRefW.clone().addScaledVector(baseAxisW, -baseRefW.dot(baseAxisW));
    const movingRefRotated = movingRefW.clone().applyQuaternion(qArc);
    const movingRefProj = movingRefRotated.clone().addScaledVector(target, -movingRefRotated.dot(target));
    if (baseRefProj.length() > 1e-9 && movingRefProj.length() > 1e-9) {
      baseRefProj.normalize(); movingRefProj.normalize();
      const cosine = baseRefProj.dot(movingRefProj);
      const sine = movingRefProj.clone().cross(baseRefProj).dot(target);
      const twist = Math.atan2(sine, cosine);
      qDelta = new THREE.Quaternion().setFromAxisAngle(target, twist).multiply(qArc);
    } else {
      twistUnconstrained = true;
    }
  }

  const deltaTranslation = baseOriginW.clone().sub(movingOriginW.clone().applyQuaternion(qDelta));
  const snappedQ = qDelta.clone().multiply(movingQ).normalize();
  const snappedPos = snapVec(moving.positionMm).applyQuaternion(qDelta).add(deltaTranslation);
  const snappedOriginW = snappedPos.clone().add(snapVec(moving.port.localOriginMm).applyQuaternion(snappedQ));
  const snappedAxisW = snapVec(moving.port.localAxis).normalize().applyQuaternion(snappedQ);
  const residualOriginMm = snappedOriginW.distanceTo(baseOriginW);
  const residualAxisRad = Math.acos(Math.max(-1, Math.min(1, snappedAxisW.dot(target))));
  const axisDotAfter = snappedAxisW.dot(baseAxisW);
  const deltaRotationRad = 2 * Math.acos(Math.min(1, Math.abs(qDelta.w)));

  const withinTolerance = residualOriginMm <= PORT_SNAP_ORIGIN_TOLERANCE_MM
    && residualAxisRad <= PORT_SNAP_AXIS_TOLERANCE_RAD;
  if (!withinTolerance) {
    issues.push({ code: 'E_PORT_SNAP_RESIDUAL',
      message: `Snap residual exceeds tolerance (origin ${residualOriginMm.toExponential(2)} mm, axis ${residualAxisRad} rad).` });
  }
  if (twistUnconstrained) {
    issues.push({ code: 'E_PORT_SNAP_TWIST_UNCONSTRAINED',
      message: 'Rotation about the port axis is not determined by the supplied reference directions.' });
  }
  if (verdict.blocked) {
    issues.push({ code: verdict.code, message: verdict.detail });
  }

  const canCommit = !verdict.blocked && !verdict.needsAcknowledgement && withinTolerance && !twistUnconstrained;
  const needsAcknowledgement = !verdict.blocked && verdict.needsAcknowledgement && withinTolerance && !twistUnconstrained;
  return {
    canCommit, needsAcknowledgement, issues,
    fitCode: verdict.code, fitDetail: verdict.detail,
    minClearanceUm: verdict.minClearanceUm, maxClearanceUm: verdict.maxClearanceUm,
    deltaTranslationMm: snappedPos.distanceTo(snapVec(moving.positionMm)),
    deltaRotationDeg: deltaRotationRad * 180 / Math.PI,
    residualOriginMm, residualAxisDeg: residualAxisRad * 180 / Math.PI, axisDotAfter,
    snappedPose: { positionMm: vecOut(snappedPos), quaternion: quatOut(snappedQ) },
    previousPose,
    snapDelta: { translationMm: vecOut(deltaTranslation), quaternion: quatOut(qDelta.clone().normalize()) },
    basePartId: base.partId, basePortId: base.port.portId,
    movingPartId: moving.partId, movingPortId: moving.port.portId,
  };
}

/** Persistent project record of one committed port snap. */
export interface PortSnapJoint extends Joint {
  jointSchema: 'szm.port-snap/v1';
  committed: true;
  basePortId: string;
  movingPortId: string;
  previousPose: { positionMm: PortSnapVec3; quaternion: PortSnapQuat };
  snappedPose: { positionMm: PortSnapVec3; quaternion: PortSnapQuat };
  snapDelta: { translationMm: PortSnapVec3; quaternion: PortSnapQuat };
  fit: PortSnapFitInput & { code: string; detail: string; minClearanceUm: number | null; maxClearanceUm: number | null };
  deltaTranslationMm: number;
  deltaRotationDeg: number;
  residualOriginMm: number;
  residualAxisDeg: number;
  axisDotAfter: number;
}

export function isPortSnapJoint(joint: Joint): joint is PortSnapJoint {
  const candidate = joint as unknown as Record<string, unknown>;
  return candidate.jointSchema === 'szm.port-snap/v1' && candidate.committed === true;
}

/** Build the commit record for a preview, or null when it may not commit. */
export function makePortSnapJoint(
  preview: PortSnapPreview,
  fit: PortSnapFitInput,
  acknowledged: boolean,
): PortSnapJoint | null {
  if (!preview.canCommit && !(preview.needsAcknowledgement && acknowledged)) return null;
  return {
    id: `joint:port-snap:v1:${encodeURIComponent(preview.basePartId)}:${encodeURIComponent(preview.basePortId)}`
      + `:${encodeURIComponent(preview.movingPartId)}:${encodeURIComponent(preview.movingPortId)}`,
    partAId: preview.basePartId,
    partBId: preview.movingPartId,
    type: 'port-snap',
    position: preview.snappedPose.positionMm,
    size: Math.round(((fit.shaftMinMm + fit.shaftMaxMm) / 2) * 1000) / 1000,
    jointSchema: 'szm.port-snap/v1',
    committed: true,
    basePortId: preview.basePortId,
    movingPortId: preview.movingPortId,
    previousPose: preview.previousPose,
    snappedPose: preview.snappedPose,
    snapDelta: preview.snapDelta,
    fit: { ...fit, code: preview.fitCode, detail: preview.fitDetail,
      minClearanceUm: preview.minClearanceUm, maxClearanceUm: preview.maxClearanceUm },
    deltaTranslationMm: preview.deltaTranslationMm,
    deltaRotationDeg: preview.deltaRotationDeg,
    residualOriginMm: preview.residualOriginMm,
    residualAxisDeg: preview.residualAxisDeg,
    axisDotAfter: preview.axisDotAfter,
  };
}

/** Append a snap joint once (idempotent by joint id). Null input = no-op. */
export function commitPortSnapJoint(joints: readonly Joint[], joint: PortSnapJoint | null): Joint[] {
  if (!joint || joints.some(candidate => candidate.id === joint.id)) return [...joints];
  return [...joints, joint];
}

/** Remove only the most recently committed port snap; returns it for redo. */
export function popLastPortSnap(joints: readonly Joint[]): { joints: Joint[]; removed: PortSnapJoint | null } {
  for (let candidate = joints.length - 1; candidate >= 0; candidate -= 1) {
    if (isPortSnapJoint(joints[candidate])) {
      const removed = joints[candidate] as PortSnapJoint;
      return { joints: joints.filter((_, index) => index !== candidate), removed };
    }
  }
  return { joints: [...joints], removed: null };
}

/** Remove only the most recently committed port snap (two-plate mirror). */
export function undoLastPortSnap(joints: readonly Joint[]): Joint[] {
  return popLastPortSnap(joints).joints;
}

const IDENTITY_QUAT: PortSnapQuat = { x: 0, y: 0, z: 0, w: 1 };

/**
 * Apply (or, with `snapped=false`, undo) a committed snap pose to the part
 * list. The two-pose round-trip: applying the snapped pose then the
 * previous pose restores the authored position bit-for-bit.
 */
export function applyPortSnapPose(parts: readonly SceneObject[], joint: PortSnapJoint, snapped: boolean): SceneObject[] {
  const pose = snapped ? joint.snappedPose : joint.previousPose;
  return parts.map(part => part.id === joint.partBId
    ? { ...part, position: { ...pose.positionMm } }
    : part);
}

export const AssemblyView: React.FC<Props> = ({ parts, joints, setJoints }) => {
  const [activeFastener, setActiveFastener] = useState('bolt');
  const [selectedForJoint, setSelectedForJoint] = useState<string[]>([]);
  const [proposedPosition, setProposedPosition] = useState<{ x: number; y: number; z: number } | null>(null);
  const [isSimulating, setIsSimulating] = useState(false);
  const [nutHand, setNutHand] = useState<ThreadHand>('right');
  const [reverseAssemblyAxis, setReverseAssemblyAxis] = useState(false);
  const [genericJointSize, setGenericJointSize] = useState(8);
  const [snapBasePortId, setSnapBasePortId] = useState('bore');
  const [snapMovingPortId, setSnapMovingPortId] = useState('shaft');
  const [snapFit, setSnapFit] = useState<PortSnapFitInput>({ boreMinMm: 20, boreMaxMm: 20, shaftMinMm: 20, shaftMaxMm: 20 });
  const [snapAcknowledged, setSnapAcknowledged] = useState(false);
  const [portSnapRedo, setPortSnapRedo] = useState<PortSnapJoint[]>([]);

  const [sources, setSources] = useState<DrilledPlate[] | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [links, setLinks] = useState<Record<string, { key: string; spinDeg: number }>>({});
  const [pending, setPending] = useState<TwoPlateJoint | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 8000);
    let active = true;
    fetch('/api/cad/documents', { signal: controller.signal, cache: 'no-store' })
      .then(async response => {
        if (!response.ok) throw new Error('CAD unavailable');
        const data: { documents: CadDocument[] } = await response.json();
        const bores = data.documents.map(readCadBore).filter((hole): hole is DrilledPlate => hole !== null);
        if (active) setSources(bores);
      })
      .catch(() => { if (active) setSources(null); })
      .finally(() => { window.clearTimeout(timeout); if (active) setLoading(false); });
    return () => { active = false; controller.abort(); window.clearTimeout(timeout); };
  }, [refresh]);

  const holes = useMemo(() => {
    const [base, moving] = selectedForJoint.map(id => {
      const link = links[id];
      const source = sources?.find(item => boreKey(item) === link?.key);
      return source && { ...source, spinDeg: link.spinDeg };
    });
    return base && moving ? { base, moving } : undefined;
  }, [links, sources, selectedForJoint]);
  const twoPlatePreview = useMemo(
    () => previewTwoPlateJoint(parts, selectedForJoint, joints, { nutHand, reverseAssemblyAxis, holes }),
    [parts, selectedForJoint, joints, nutHand, reverseAssemblyAxis, holes],
  );
  // Port snap preview (15.003): datum ports of the two selected parts plus
  // the authored bore/journal limits. Editor parts carry no rotation, so
  // occurrences enter with identity orientation; the snapped pose (and its
  // rotation) is stored on the committed joint record.
  const portSnapState = useMemo(() => {
    if (selectedForJoint.length !== 2) return null;
    const basePart = parts.find(part => part.id === selectedForJoint[0]);
    const movingPart = parts.find(part => part.id === selectedForJoint[1]);
    if (!basePart || !movingPart) return null;
    const basePorts = datumPortsForPart(basePart);
    const movingPorts = datumPortsForPart(movingPart);
    const basePort = basePorts.find(port => port.portId === snapBasePortId) ?? basePorts[0];
    const movingPort = movingPorts.find(port => port.portId === snapMovingPortId) ?? movingPorts[0];
    if (!basePort || !movingPort) {
      return { preview: null, blockedReason: 'E_NO_DATUM_PORT: neither selected part exposes a cylindrical datum port; select two cylinder parts.', basePorts, movingPorts, basePart, movingPart };
    }
    if (basePart.lengthUnit === 'm' || movingPart.lengthUnit === 'm') {
      return { preview: null, blockedReason: 'E_UNSUPPORTED_LENGTH_UNIT: port snap requires millimetre coordinates; convert metre-valued imported parts before snapping.', basePorts, movingPorts, basePart, movingPart };
    }
    const preview = previewPortSnap(
      { partId: basePart.id, port: basePort, positionMm: { ...basePart.position }, quaternion: { ...IDENTITY_QUAT } },
      { partId: movingPart.id, port: movingPort, positionMm: { ...movingPart.position }, quaternion: { ...IDENTITY_QUAT } },
      snapFit,
    );
    return { preview, blockedReason: null as string | null, basePorts, movingPorts, basePart, movingPart };
  }, [parts, selectedForJoint, snapBasePortId, snapMovingPortId, snapFit]);

  // Seed the authored limits from the selected cylinders' diameters.
  useEffect(() => {
    if (activeFastener !== 'port-snap' || selectedForJoint.length !== 2) return;
    const basePart = parts.find(part => part.id === selectedForJoint[0]);
    const movingPart = parts.find(part => part.id === selectedForJoint[1]);
    if (!basePart || !movingPart) return;
    const bore = basePart.size.x;
    const shaft = movingPart.size.x;
    if (Number.isFinite(bore) && Number.isFinite(shaft) && bore > 0 && shaft > 0) {
      setSnapFit({ boreMinMm: bore, boreMaxMm: bore, shaftMinMm: shaft, shaftMaxMm: shaft });
    }
    setSnapBasePortId('bore');
    setSnapMovingPortId('shaft');
    setSnapAcknowledged(false);
  }, [activeFastener, selectedForJoint]); // eslint-disable-line react-hooks/exhaustive-deps

  const lastTwoPlateMate = [...joints].reverse().find(isTwoPlateJoint);
  const refreshCad = () => {
    setLoading(true);
    setRefresh(value => value + 1);
  };

  // Re-read the actual sources on commit. A changed selection, direction,
  // revision or missing/suppressed bore invalidates the entire transaction.
  useEffect(() => {
    if (!pending || loading) return;
    setPending(null);
    if (activeFastener !== 'bolt' || !twoPlatePreview.canCommit
        || JSON.stringify(twoPlatePreview.joint) !== JSON.stringify(pending)) return;
    setJoints(previous => previous.some(joint => joint.id === pending.id)
      ? previous : [...previous, pending]);
    setSelectedForJoint([]);
    setProposedPosition(null);
    setReverseAssemblyAxis(false);
  }, [pending, loading, activeFastener, twoPlatePreview, setJoints]);

  const handleCreateJoint = () => {
    if (selectedForJoint.length !== 2) return;
    if (activeFastener === 'port-snap') {
      const joint = portSnapState?.preview
        ? makePortSnapJoint(portSnapState.preview, snapFit, snapAcknowledged)
        : null;
      if (!joint) return;
      setJoints(previous => commitPortSnapJoint(previous, joint));
      setPortSnapRedo([]);
      setSelectedForJoint([]);
      setSnapAcknowledged(false);
      return;
    }
    if (activeFastener === 'bolt') {
      if (loading || !twoPlatePreview.canCommit || !twoPlatePreview.joint) return;
      setPending(twoPlatePreview.joint);
      refreshCad();
      return;
    }

    if (!proposedPosition) return;
    const newJoint: Joint = {
      id: `joint:${activeFastener}:${encodeURIComponent(selectedForJoint[0])}:${encodeURIComponent(selectedForJoint[1])}`,
      partAId: selectedForJoint[0],
      partBId: selectedForJoint[1],
      type: activeFastener,
      size: genericJointSize,
      position: proposedPosition,
    };
    setJoints(previous => previous.some(joint => joint.id === newJoint.id)
      ? previous : [...previous, newJoint]);
    setSelectedForJoint([]);
    setProposedPosition(null);
  };

  const handleUndoMate = () => {
    if (!lastTwoPlateMate) return;
    setJoints(previous => undoLastTwoPlateMate(previous));
    if (lastTwoPlateMate.holes?.base && lastTwoPlateMate.holes.moving) {
      const { base, moving } = lastTwoPlateMate.holes;
      setLinks(previous => ({
        ...previous,
        [lastTwoPlateMate.partAId]: { key: boreKey(base), spinDeg: base.spinDeg },
        [lastTwoPlateMate.partBId]: { key: boreKey(moving), spinDeg: moving.spinDeg },
      }));
      setReverseAssemblyAxis(Object.values(lastTwoPlateMate.ports.baseHole.axis).some(v => v < 0));
    }
    setSelectedForJoint([]);
  };

  const lastPortSnap = [...joints].reverse().find(isPortSnapJoint);

  const handleUndoPortSnap = () => {
    const { joints: next, removed } = popLastPortSnap(joints);
    if (!removed) return;
    setJoints(next);
    setPortSnapRedo(previous => [removed, ...previous].slice(0, 64));
  };

  const handleRedoPortSnap = () => {
    const [joint, ...rest] = portSnapRedo;
    if (!joint) return;
    setJoints(previous => commitPortSnapJoint(previous, joint));
    setPortSnapRedo(rest);
  };

  const selectedPairReady = selectedForJoint.length === 2;
  const selectedMethod = fasteningMethods.find(method => method.id === activeFastener);

  return (
    <div className="h-full w-full flex bg-forge-black relative">
      <div className="w-[260px] border-r border-forge-border bg-forge-dark/80 flex flex-col flex-shrink-0 z-10 p-3 overflow-y-auto">
        <h3 className="text-[10px] font-bold tracking-widest text-forge-text-dim mb-4 px-2">ASSEMBLY & FASTENING</h3>

        <div className="px-2 mb-4">
          <button
            onClick={() => setIsSimulating(value => !value)}
            className={`w-full flex items-center justify-center gap-2 py-2 rounded border transition-colors ${isSimulating
              ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/40'
              : 'bg-forge-surface text-forge-text-muted hover:bg-forge-surface/50 hover:text-forge-text border-forge-border'}`}
          >
            {isSimulating ? <Square size={12} fill="currentColor" /> : <Play size={12} fill="currentColor" />}
            <span className="text-[10px] font-bold tracking-wider">{isSimulating ? 'STOP SIMULATION' : 'PLAY SIMULATION'}</span>
          </button>
        </div>

        <div className="space-y-4 mb-5">
          <div>
            <div className="text-[8px] font-mono text-forge-text-muted px-2 mb-2">TRANSFORM</div>
            <div className="flex bg-forge-surface/30 rounded p-1 gap-1">
              <button aria-label="Select parts" className="flex-1 py-1.5 rounded bg-forge-surface flex justify-center text-forge-accent border border-forge-border"><MousePointer2 size={12} /></button>
              <button aria-label="Move" className="flex-1 py-1.5 rounded hover:bg-forge-surface flex justify-center text-forge-text-muted"><Move size={12} /></button>
              <button aria-label="Mate ports" className="flex-1 py-1.5 rounded hover:bg-forge-surface flex justify-center text-forge-text-muted"><Crosshair size={12} /></button>
            </div>
          </div>

          <div>
            <div className="text-[8px] font-mono text-forge-text-muted px-2 mb-2">ATTACHMENT METHODS</div>
            <div className="space-y-1">
              {fasteningMethods.map(method => (
                <button
                  key={method.id}
                  onClick={() => setActiveFastener(method.id)}
                  className={`w-full flex items-center gap-2 px-3 py-2 rounded text-[10px] font-mono transition-colors ${activeFastener === method.id
                    ? 'bg-forge-accent/20 text-forge-accent border border-forge-accent/40'
                    : 'hover:bg-forge-surface/50 text-forge-text-dim border border-transparent'}`}
                >
                  {method.icon}
                  <span>{method.label}</span>
                  {activeFastener === method.id && <CheckCircle2 size={10} className="ml-auto text-forge-accent" />}
                </button>
              ))}
            </div>
          </div>

          {activeFastener === 'bolt' && <div className="space-y-1 text-[10px] text-forge-text-muted">
            <button type="button" onClick={refreshCad} disabled={loading} className="text-forge-accent">
              {loading ? 'Checking CAD bores…' : 'Refresh CAD bores'}
            </button>
            {!loading && !sources && <p role="alert">CAD service unavailable. Saved poses remain visible.</p>}
            {!loading && sources?.length === 0 && <p>Save a drilled plate or a single active M8 mounting hole in CAD first.</p>}
          </div>}
          {selectedPairReady && activeFastener === 'bolt' && (
            <section className="bg-forge-surface/20 border border-forge-border p-2 rounded space-y-3" aria-label="Two-plate mate preview">
              <div className="text-[8px] font-mono text-forge-text-muted">M8 × 1.25 / Ø9 mm CAD BORES</div>
              {selectedForJoint.map((id, index) => {
                const link = links[id] ?? { key: '', spinDeg: 0 };
                const label = index === 0 ? 'Grounded' : 'Moving';
                return <div key={id} className="text-[10px] space-y-1">
                  <label>{label} · {parts.find(part => part.id === id)?.name}
                    <select aria-label={label + ' CAD bore'} value={link.key}
                      className="w-full bg-forge-dark border border-forge-border rounded p-1"
                      onChange={e => setLinks({ ...links, [id]: { ...link, key: e.target.value } })}>
                      <option value="">Choose an active bore</option>
                      {sources?.map(item => <option key={boreKey(item)} value={boreKey(item)}>
                        {item.documentId.slice(0, 8)} · r{item.revision} · {item.featureId} · Ø{item.diameterMm} · {fmt(item.xMm, 2)}, {fmt(item.yMm, 2)} mm
                      </option>)}
                    </select>
                  </label>
                  <label className="flex items-center justify-between">In-plane spin (°)
                    <input aria-label={label + ' plate spin in degrees'} type="number" step="any" value={link.spinDeg}
                      className="w-16 bg-forge-dark border border-forge-border rounded p-1"
                      onChange={e => setLinks({ ...links, [id]: { ...link, spinDeg: Number(e.target.value) } })} />
                  </label>
                </div>;
              })}
              <label className="flex items-center justify-between gap-2 text-[9px] font-mono text-forge-text-muted">
                <span>Nut hand</span>
                <select
                  aria-label="Nut handedness"
                  value={nutHand}
                  onChange={event => setNutHand(event.target.value as ThreadHand)}
                  className="bg-forge-dark border border-forge-border rounded px-2 py-1 text-[9px] text-forge-text"
                >
                  <option value="right">Right-hand</option>
                  <option value="left">Left-hand</option>
                </select>
              </label>
              <label className="flex items-center gap-2 text-[9px] font-mono text-forge-text-muted">
                <input
                  aria-label="Reverse assembly axis"
                  type="checkbox"
                  checked={reverseAssemblyAxis}
                  onChange={event => setReverseAssemblyAxis(event.target.checked)}
                />
                Reverse complete assembly axis
              </label>

              <div aria-live="polite" role="status" className={`rounded border p-2 text-[9px] font-mono ${twoPlatePreview.canCommit
                ? 'border-forge-green/40 bg-forge-green/5 text-forge-text'
                : 'border-forge-red/40 bg-forge-red/5 text-forge-text'}`}>
                <div className="flex items-center gap-1 font-bold mb-1">
                  {twoPlatePreview.canCommit ? <Shield size={11} className="text-forge-green" /> : <AlertTriangle size={11} className="text-forge-red" />}
                  {twoPlatePreview.canCommit ? 'PREVIEW — NOT COMMITTED' : 'MATE BLOCKED'}
                </div>
                {twoPlatePreview.canCommit && twoPlatePreview.metrics ? (
                  <div className="space-y-1">
                    <div>Face gap: {fmt(twoPlatePreview.metrics.faceGapBeforeMm)} → {fmt(twoPlatePreview.metrics.faceGapAfterMm)} mm</div>
                    <div>Hole-axis offset: {fmt(twoPlatePreview.metrics.centerOffsetBeforeMm)} → {fmt(twoPlatePreview.metrics.centerOffsetAfterMm)} mm</div>
                    <div>Seating normals: anti-parallel; hole axes: aligned</div>
                    <div>Grounded base DOF: {twoPlatePreview.metrics.remainingDofBefore} → {twoPlatePreview.metrics.remainingDofAfter} (1 free spin about bolt axis; {twoPlatePreview.metrics.constraintRows} rows / rank {twoPlatePreview.metrics.estimatedRank})</div>
                    <div className="text-forge-text-muted">M8 RH thread / M8 RH nut compatible; nominal fit only.</div>
                    {twoPlatePreview.diagnostics.map(diagnostic => <div key={diagnostic} className="text-forge-text-muted">• {diagnostic}</div>)}
                  </div>
                ) : (
                  <ul className="space-y-1">
                    {twoPlatePreview.issues.map(issue => <li key={`${issue.code}:${issue.message}`}>• {issue.code}: {issue.message}</li>)}
                  </ul>
                )}
              </div>
              <button
                onClick={handleCreateJoint}
                disabled={loading || !twoPlatePreview.canCommit}
                className="w-full flex items-center justify-center gap-2 py-2 rounded bg-forge-accent/20 text-forge-accent hover:bg-forge-accent/30 border border-forge-accent/40 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Plus size={12} />
                <span className="text-[9px] font-mono font-bold">COMMIT TWO-PLATE MATE</span>
              </button>
            </section>
          )}

          {selectedPairReady && activeFastener === 'port-snap' && portSnapState && (
            <section className="bg-forge-surface/20 border border-forge-border p-2 rounded space-y-3" aria-label="Port snap preview">
              <div className="text-[8px] font-mono text-forge-text-muted">SNAP SHAFT PORT TO BORE PORT</div>
              {(['Base (bore)', 'Moving (shaft)'] as const).map((label, side) => {
                const options = side === 0 ? portSnapState.basePorts : portSnapState.movingPorts;
                const selectedId = side === 0 ? snapBasePortId : snapMovingPortId;
                const setSelected = side === 0 ? setSnapBasePortId : setSnapMovingPortId;
                return (
                  <div key={label} className="text-[10px] space-y-1">
                    <div className="text-forge-text-muted">{label} · {(side === 0 ? portSnapState.basePart : portSnapState.movingPart).name}</div>
                    <div className="flex flex-wrap gap-1">
                      {options.length === 0 && <span className="text-[9px] font-mono text-forge-red">no datum port</span>}
                      {options.map(port => (
                        <button
                          key={port.portId}
                          type="button"
                          aria-pressed={selectedId === port.portId}
                          onClick={() => { setSelected(port.portId); setSnapAcknowledged(false); }}
                          className={`px-2 py-1 rounded border text-[9px] font-mono ${selectedId === port.portId
                            ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/60'
                            : 'border-forge-border text-forge-text-muted hover:text-forge-text'}`}
                        >
                          {port.portId} ({port.kind})
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
              <div className="grid grid-cols-2 gap-2 text-[9px] font-mono text-forge-text-muted">
                {([
                  ['Bore min (mm)', 'boreMinMm'], ['Bore max (mm)', 'boreMaxMm'],
                  ['Journal min (mm)', 'shaftMinMm'], ['Journal max (mm)', 'shaftMaxMm'],
                ] as const).map(([label, key]) => (
                  <label key={key}>{label}
                    <input
                      aria-label={label}
                      type="number"
                      step="any"
                      value={snapFit[key]}
                      onChange={event => setSnapFit(previous => ({ ...previous, [key]: Number.parseFloat(event.target.value) }))}
                      className="w-full bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text text-right"
                    />
                  </label>
                ))}
              </div>
              {portSnapState.blockedReason ? (
                <div role="alert" className="rounded border border-forge-red/40 bg-forge-red/5 p-2 text-[9px] font-mono text-forge-text">
                  <div className="flex items-center gap-1 font-bold mb-1"><AlertTriangle size={11} className="text-forge-red" />SNAP BLOCKED</div>
                  {portSnapState.blockedReason}
                </div>
              ) : portSnapState.preview && (
                <>
                  <div aria-live="polite" role="status" className={`rounded border p-2 text-[9px] font-mono ${portSnapState.preview.canCommit
                    ? 'border-forge-green/40 bg-forge-green/5 text-forge-text'
                    : portSnapState.preview.needsAcknowledgement
                      ? 'border-forge-accent/40 bg-forge-accent/5 text-forge-text'
                      : 'border-forge-red/40 bg-forge-red/5 text-forge-text'}`}>
                    <div className="flex items-center gap-1 font-bold mb-1">
                      {portSnapState.preview.canCommit || portSnapState.preview.needsAcknowledgement
                        ? <Shield size={11} className="text-forge-green" /> : <AlertTriangle size={11} className="text-forge-red" />}
                      {portSnapState.preview.canCommit ? 'PREVIEW — NOT COMMITTED'
                        : portSnapState.preview.needsAcknowledgement ? 'PREVIEW — CONFIRMATION REQUIRED' : 'SNAP BLOCKED'}
                    </div>
                    <div className="space-y-1">
                      <div>{portSnapState.preview.movingPortId} → {portSnapState.preview.basePortId}: {portSnapState.preview.fitCode}</div>
                      <div>{portSnapState.preview.fitDetail}</div>
                      <div>Δ translation: {fmt(portSnapState.preview.deltaTranslationMm)} mm · Δ rotation: {fmt(portSnapState.preview.deltaRotationDeg, 3)}°</div>
                      <div>Residual origin: {fmt(portSnapState.preview.residualOriginMm, 6)} mm · axis: {fmt(portSnapState.preview.residualAxisDeg, 5)}°</div>
                      <div>Axes after snap: anti-parallel (dot {fmt(portSnapState.preview.axisDotAfter, 6)})</div>
                      {portSnapState.preview.issues.map(issue => (
                        <div key={`${issue.code}:${issue.message}`} className="text-forge-text-muted">• {issue.code}: {issue.message}</div>
                      ))}
                    </div>
                  </div>
                  {portSnapState.preview.needsAcknowledgement && (
                    <label className="flex items-center gap-2 text-[9px] font-mono text-forge-text-muted">
                      <input
                        aria-label="Accept marginal fit"
                        type="checkbox"
                        checked={snapAcknowledged}
                        onChange={event => setSnapAcknowledged(event.target.checked)}
                      />
                      Accept the {portSnapState.preview.fitCode} fit explicitly
                    </label>
                  )}
                  <button
                    onClick={handleCreateJoint}
                    disabled={!portSnapState.preview.canCommit && !(portSnapState.preview.needsAcknowledgement && snapAcknowledged)}
                    className="w-full flex items-center justify-center gap-2 py-2 rounded bg-forge-accent/20 text-forge-accent hover:bg-forge-accent/30 border border-forge-accent/40 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <Plus size={12} />
                    <span className="text-[9px] font-mono font-bold">COMMIT PORT SNAP</span>
                  </button>
                </>
              )}
            </section>
          )}

          {selectedPairReady && activeFastener !== 'bolt' && activeFastener !== 'port-snap' && (
            <div className="bg-forge-surface/20 border border-forge-border p-2 rounded">
              <div className="text-[8px] font-mono text-forge-text-muted mb-2">PROPOSED JOINT</div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-[9px] font-mono text-forge-text-muted">SIZE (MM)</span>
                <input
                  type="number" min="1" max="50" value={genericJointSize}
                  onChange={event => setGenericJointSize(Math.max(1, Number.parseInt(event.target.value, 10) || 8))}
                  className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text text-right"
                />
              </div>
              <button
                onClick={handleCreateJoint}
                disabled={!proposedPosition}
                className="w-full flex items-center justify-center gap-2 py-1.5 rounded bg-forge-accent/20 text-forge-accent hover:bg-forge-accent/30 border border-forge-accent/40 disabled:opacity-40"
              >
                <Plus size={12} />
                <span className="text-[9px] font-mono font-bold">APPLY {selectedMethod?.label.toUpperCase()}</span>
              </button>
            </div>
          )}

          <div className="flex-1 overflow-hidden flex flex-col">
            <div className="text-[8px] font-mono text-forge-text-muted px-2 mb-2 mt-2">DESIGNED PARTS</div>
            <div className="space-y-2 overflow-y-auto pr-2 pb-2 max-h-[150px]">
              {parts.length === 0 ? (
                <div className="text-[9px] text-forge-text-muted italic px-2">No parts designed yet.</div>
              ) : parts.map(part => (
                <div key={part.id} className="px-3 py-2 border border-forge-border/60 bg-forge-surface/30 rounded flex items-center gap-2">
                  {part.type === 'box' || part.type === 'plate' ? <Box size={12} className="text-forge-text-muted" /> : <Cylinder size={12} className="text-forge-text-muted" />}
                  <span className="text-[10px] font-mono text-forge-text-dim truncate">{part.name}</span>
                </div>
              ))}
            </div>

            <div className="text-[8px] font-mono text-forge-text-muted px-2 mb-2 mt-3">APPLIED JOINTS</div>
            <div className="space-y-2 overflow-y-auto pr-2 pb-2 flex-1">
              {joints.length === 0 ? (
                <div className="text-[9px] text-forge-text-muted italic px-2">No joints committed.</div>
              ) : joints.map(joint => {
                const method = fasteningMethods.find(item => item.id === joint.type);
                const twoPlate = isTwoPlateJoint(joint);
                const portSnap = isPortSnapJoint(joint);
                return (
                  <div key={joint.id} className="px-3 py-2 border border-forge-border/40 bg-forge-surface/10 rounded flex flex-col gap-1">
                    <div className="flex items-center gap-2">
                      {twoPlate ? <Wrench size={12} className="text-forge-accent" /> : portSnap ? <Crosshair size={12} className="text-forge-accent" /> : method?.icon}
                      <span className="text-[10px] font-mono text-forge-text">{twoPlate ? 'M8 two-plate bolt set' : portSnap ? 'Shaft port snapped to bore' : method?.label ?? joint.type}</span>
                      <span className="text-[8px] font-mono text-forge-text-muted ml-auto">{twoPlate ? '5 occurrences' : portSnap ? joint.fit.code : `${joint.size} mm`}</span>
                    </div>
                    {twoPlate && <div role="status" className="text-[9px] text-forge-text-muted">
                      {checkMateSources(joint, sources) ?? [joint.holes?.base.featureId, joint.holes?.moving.featureId].join(' ↔ ')}
                    </div>}
                    {twoPlate && <div className="text-[8px] font-mono text-forge-text-muted">{joint.occurrences.map(occurrence => occurrence.occurrenceId).join(' · ')}</div>}
                    {portSnap && <div role="status" className="text-[9px] text-forge-text-muted">
                      {joint.movingPortId} → {joint.basePortId} · Δ {fmt(joint.deltaTranslationMm)} mm / {fmt(joint.deltaRotationDeg, 3)}° · {joint.fit.detail}
                    </div>}
                  </div>
                );
              })}
            </div>
          </div>

          {lastTwoPlateMate && (
            <button
              onClick={handleUndoMate}
              className="w-full flex items-center justify-center gap-2 py-2 rounded border border-forge-border text-forge-text-muted hover:text-forge-text hover:bg-forge-surface"
            >
              <Undo2 size={12} />
              <span className="text-[9px] font-mono font-bold">UNDO LAST TWO-PLATE MATE</span>
            </button>
          )}
          {lastPortSnap && (
            <button
              onClick={handleUndoPortSnap}
              className="w-full flex items-center justify-center gap-2 py-2 rounded border border-forge-border text-forge-text-muted hover:text-forge-text hover:bg-forge-surface"
            >
              <Undo2 size={12} />
              <span className="text-[9px] font-mono font-bold">UNDO LAST PORT SNAP</span>
            </button>
          )}
          {portSnapRedo.length > 0 && (
            <button
              onClick={handleRedoPortSnap}
              className="w-full flex items-center justify-center gap-2 py-2 rounded border border-forge-border text-forge-text-muted hover:text-forge-text hover:bg-forge-surface"
            >
              <RotateCw size={12} />
              <span className="text-[9px] font-mono font-bold">REDO PORT SNAP ({portSnapRedo.length})</span>
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 flex flex-col relative overflow-hidden">
        <div className="absolute inset-0 z-10">
          <InteractiveAssemblyEditor
            parts={parts}
            activeFastener={activeFastener}
            joints={joints}
            selectedForJoint={selectedForJoint}
            setSelectedForJoint={setSelectedForJoint}
            proposedJointSize={genericJointSize}
            onProposedPositionChange={setProposedPosition}
            isSimulating={isSimulating}
            twoPlatePreview={twoPlatePreview}
          />
        </div>
        <div className="absolute inset-0 z-0 opacity-10 pointer-events-none" style={{
          backgroundImage: 'radial-gradient(circle at center, rgba(255,255,255,0.2) 1px, transparent 1px)',
          backgroundSize: '20px 20px',
          backgroundPosition: 'center center',
        }} />
        <div className="absolute top-4 right-4 bg-forge-panel border border-forge-border rounded p-3 z-20 shadow-lg min-w-[200px]">
          <div className="flex items-center gap-2 mb-2">
            <Shield size={12} className="text-forge-green" />
            <span className="text-[10px] font-bold tracking-widest text-forge-text-dim">ASSEMBLY STATUS</span>
          </div>
          <div className="flex justify-between items-center mb-1"><span className="text-[9px] font-mono text-forge-text-muted">Part occurrences</span><span className="text-[10px] font-mono font-bold text-forge-text">{parts.length}</span></div>
          <div className="flex justify-between items-center mb-1"><span className="text-[9px] font-mono text-forge-text-muted">Committed joints</span><span className="text-[10px] font-mono font-bold text-forge-text">{joints.length}</span></div>
        </div>
        <div className="absolute bottom-4 left-4 min-h-[32px] bg-forge-panel border border-forge-border rounded flex items-center px-4 py-2 justify-between z-20 shadow-lg">
          <div className="flex items-center gap-4">
            <span className="text-[9px] font-mono text-forge-text-muted">
              {activeFastener === 'bolt'
                ? selectedPairReady ? 'PREVIEW MATE; COMMIT ONLY AFTER ALL PORT CHECKS PASS' : 'SELECT BASE PLATE, THEN MOVING PLATE'
                : activeFastener === 'port-snap'
                  ? selectedPairReady ? 'PREVIEW PORT SNAP; COMMIT ONLY AFTER THE FIT CHECKS PASS' : 'SELECT BEARING, THEN SHAFT'
                  : selectedPairReady ? 'DRAG THE JOINT MARKER, THEN APPLY' : 'SELECT 2 PARTS TO CREATE JOINT'}
            </span>
            <span className="text-[9px] font-mono text-forge-accent">METHOD: {selectedMethod?.label.toUpperCase()}</span>
          </div>
        </div>
      </div>
    </div>
  );
};
