/** Deterministic, editable Three.js geometry for standard mechanical components. */
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { Evaluator, Brush, SUBTRACTION } from 'three-bvh-csg';
import {
  getParametricDefinition,
  materialDensity,
  parametricEnvelope,
  validateParametricConfig,
  type ParametricConfig,
} from './parametricComponents';

function normalized(geometry: THREE.BufferGeometry): THREE.BufferGeometry {
  let result = geometry;
  if (result.index) {
    const nonIndexed = result.toNonIndexed();
    result.dispose();
    result = nonIndexed;
  }
  for (const name of Object.keys(result.attributes)) {
    if (name !== 'position' && name !== 'normal') result.deleteAttribute(name);
  }
  result.morphAttributes = {} as THREE.BufferGeometry['morphAttributes'];
  result.morphTargetsRelative = false;
  if (!result.getAttribute('normal')) result.computeVertexNormals();
  result.clearGroups();
  return result;
}

function combine(parts: THREE.BufferGeometry[], expected: { x: number; y: number; z: number }): THREE.BufferGeometry {
  if (parts.length === 0) throw new Error('No geometry was generated.');
  const prepared = parts.map(normalized);
  try {
    const merged = prepared.length === 1 ? prepared[0] : mergeGeometries(prepared, false);
    if (!merged) throw new Error('Generated component meshes could not be combined.');
    if (prepared.length > 1) prepared.forEach(part => part.dispose());
    merged.computeBoundingBox();
    const box = merged.boundingBox!;
    const center = box.getCenter(new THREE.Vector3());
    merged.translate(-center.x, -box.min.y, -center.z);
    merged.computeBoundingBox();
    // Guard against a malformed boolean/thread result without silently
    // substituting a primitive placeholder.
    const size = merged.boundingBox!.getSize(new THREE.Vector3());
    if (!Number.isFinite(size.x + size.y + size.z) || size.length() < 1e-6) {
      throw new Error('Generated component geometry is empty.');
    }
    if (size.x > expected.x * 1.2 + 1 || size.y > expected.y * 1.2 + 1 || size.z > expected.z * 1.2 + 1) {
      throw new Error('Generated component geometry exceeds its specified envelope.');
    }
    merged.computeBoundingSphere();
    // Custom geometry is already in millimetres. Viewports skip primitive
    // scaling for custom meshes; transform gestures supply explicit ratios.
    return merged;
  } catch (error) {
    prepared.forEach(part => part.dispose());
    throw error;
  }
}

function chamferedCylinder(radius: number, height: number, chamfer: number, segments = 48): THREE.BufferGeometry {
  const c = Math.min(chamfer, radius * 0.45, height * 0.45);
  const points = c > 0
    ? [
      new THREE.Vector2(0, 0), new THREE.Vector2(radius - c, 0),
      new THREE.Vector2(radius, c), new THREE.Vector2(radius, height - c),
      new THREE.Vector2(radius - c, height), new THREE.Vector2(0, height),
    ]
    : [new THREE.Vector2(0, 0), new THREE.Vector2(radius, 0), new THREE.Vector2(radius, height), new THREE.Vector2(0, height)];
  return new THREE.LatheGeometry(points, segments);
}

function ringLathe(outerRadius: number, innerRadius: number, height: number, chamfer: number): THREE.BufferGeometry {
  const c = Math.min(chamfer, (outerRadius - innerRadius) * 0.45, height * 0.45);
  const points = c > 0
    ? [
      new THREE.Vector2(innerRadius + c, 0), new THREE.Vector2(outerRadius - c, 0),
      new THREE.Vector2(outerRadius, c), new THREE.Vector2(outerRadius, height - c),
      new THREE.Vector2(outerRadius - c, height), new THREE.Vector2(innerRadius + c, height),
      new THREE.Vector2(innerRadius, height - c), new THREE.Vector2(innerRadius, c),
    ]
    : [
      new THREE.Vector2(innerRadius, 0), new THREE.Vector2(outerRadius, 0),
      new THREE.Vector2(outerRadius, height), new THREE.Vector2(innerRadius, height),
    ];
  return new THREE.LatheGeometry(points, 48);
}

function hexPoints(acrossFlats: number, reverse = false): THREE.Vector2[] {
  const radius = acrossFlats / Math.sqrt(3);
  const points = Array.from({ length: 6 }, (_, index) => {
    const angle = Math.PI / 6 + index * Math.PI / 3;
    return new THREE.Vector2(Math.cos(angle) * radius, Math.sin(angle) * radius);
  });
  return reverse ? points.reverse() : points;
}

function polygonShape(points: THREE.Vector2[]): THREE.Shape {
  const shape = new THREE.Shape();
  shape.moveTo(points[0].x, points[0].y);
  points.slice(1).forEach(point => shape.lineTo(point.x, point.y));
  shape.closePath();
  return shape;
}

function circularHole(radius: number, x = 0, y = 0): THREE.Path {
  const hole = new THREE.Path();
  hole.absarc(x, y, radius, 0, Math.PI * 2, true);
  return hole;
}

function extrude(shape: THREE.Shape, height: number, chamfer: number): THREE.BufferGeometry {
  const outline = shape.getPoints(40);
  const minX = Math.min(...outline.map(point => point.x));
  const maxX = Math.max(...outline.map(point => point.x));
  const minY = Math.min(...outline.map(point => point.y));
  const maxY = Math.max(...outline.map(point => point.y));
  const c = Math.min(chamfer, height * 0.24, (maxX - minX) * 0.24, (maxY - minY) * 0.24);
  const geometry = new THREE.ExtrudeGeometry(shape, {
    depth: Math.max(0.01, height - 2 * c), steps: 1, curveSegments: 40,
    bevelEnabled: c > 0, bevelSegments: 1, bevelSize: c, bevelThickness: c,
    // Keep the specified outline at the full-height wall; the cap is inset.
    bevelOffset: -c,
  });
  if (c > 0) geometry.translate(0, 0, c);
  geometry.rotateX(-Math.PI / 2);
  return geometry;
}

function hexPrism(acrossFlats: number, height: number, chamfer = 0): THREE.BufferGeometry {
  return extrude(polygonShape(hexPoints(acrossFlats)), height, chamfer);
}

function ringExtrude(
  outerRadius: number, innerRadius: number, height: number, chamfer: number,
  holes: { x: number; y: number; radius: number }[] = [],
): THREE.BufferGeometry {
  const shape = new THREE.Shape();
  shape.absarc(0, 0, outerRadius, 0, Math.PI * 2, false);
  shape.holes.push(circularHole(innerRadius));
  holes.forEach(hole => shape.holes.push(circularHole(hole.radius, hole.x, hole.y)));
  const maximumChamfer = Math.min(
    (outerRadius - innerRadius) * 0.45,
    innerRadius * 0.45,
    ...holes.map(hole => hole.radius * 0.45),
  );
  return extrude(shape, height, Math.min(chamfer, maximumChamfer));
}

function beveledBox(width: number, height: number, depth: number, chamfer: number): THREE.BufferGeometry {
  const shape = polygonShape([
    new THREE.Vector2(-width / 2, -depth / 2), new THREE.Vector2(width / 2, -depth / 2),
    new THREE.Vector2(width / 2, depth / 2), new THREE.Vector2(-width / 2, depth / 2),
  ]);
  const geometry = extrude(shape, height, chamfer);
  geometry.computeBoundingBox();
  geometry.translate(0, -geometry.boundingBox!.min.y, 0);
  return geometry;
}

function subtract(base: THREE.BufferGeometry, tool: THREE.BufferGeometry): THREE.BufferGeometry {
  const evaluator = new Evaluator();
  evaluator.attributes = ['position', 'normal'];
  evaluator.useGroups = false;
  const baseBrush = new Brush(base);
  const toolBrush = new Brush(tool);
  baseBrush.updateMatrixWorld();
  toolBrush.updateMatrixWorld();
  try {
    return evaluator.evaluate(baseBrush, toolBrush, SUBTRACTION).geometry.clone();
  } finally {
    base.dispose();
    tool.dispose();
  }
}

class HelixCurve extends THREE.Curve<THREE.Vector3> {
  constructor(
    private radius: number,
    private startY: number,
    private length: number,
    private turns: number,
  ) { super(); }
  getPoint(t: number, target = new THREE.Vector3()): THREE.Vector3 {
    const angle = t * this.turns * Math.PI * 2;
    return target.set(Math.cos(angle) * this.radius, this.startY + t * this.length, Math.sin(angle) * this.radius);
  }
}

function threadRidge(diameter: number, startY: number, length: number, pitch: number, inward = false): THREE.BufferGeometry {
  const tube = Math.max(0.025, pitch * 0.14);
  const radius = diameter / 2 + (inward ? -tube * 0.35 : -tube * 0.1);
  const segments = Math.max(24, Math.ceil((length / pitch) * 14));
  return new THREE.TubeGeometry(new HelixCurve(radius, startY, length, length / pitch), segments, tube, 5, false);
}

function threadedShank(diameter: number, length: number, pitch: number, visible: boolean): THREE.BufferGeometry[] {
  const coreRadius = Math.max(0.2, diameter / 2 - pitch * 0.22);
  const tip = Math.min(Math.max(0.2, pitch * 1.5), length * 0.2);
  const body = chamferedCylinder(coreRadius, Math.max(0.1, length - tip), Math.min(0.2, pitch * 0.15), 40);
  const chamferTip = new THREE.CylinderGeometry(coreRadius * 0.72, coreRadius, tip, 40);
  chamferTip.translate(0, length - tip / 2, 0);
  const parts = [body, chamferTip];
  if (visible && length > pitch * 2) parts.push(threadRidge(diameter, 0, length - tip, pitch));
  return parts;
}

function socketCut(geometry: THREE.BufferGeometry, acrossFlats: number, topY: number, depth: number): THREE.BufferGeometry {
  const cutter = hexPrism(acrossFlats, depth + 0.4, 0);
  cutter.translate(0, topY - depth, 0);
  return subtract(geometry, cutter);
}

function createFastener(config: ParametricConfig): THREE.BufferGeometry[] {
  const v = config.values;
  const n = (key: string) => Number(v[key]);
  const d = n('diameter');
  const pitch = n('pitch');
  const visible = Boolean(v.threadVisible);
  switch (config.kind) {
    case 'hex-bolt': {
      const head = hexPrism(n('acrossFlats'), n('headHeight'), n('chamfer'));
      const shank = threadedShank(d, n('length') + 0.15, pitch, visible);
      shank.forEach(part => part.translate(0, n('headHeight') - 0.15, 0));
      return [head, ...shank];
    }
    case 'socket-head-screw': {
      let head = chamferedCylinder(n('headDiameter') / 2, n('headHeight'), n('chamfer'));
      head = socketCut(head, n('socketAcrossFlats'), n('headHeight'), n('socketDepth'));
      const shank = threadedShank(d, n('length') + 0.15, pitch, visible);
      shank.forEach(part => part.translate(0, n('headHeight') - 0.15, 0));
      return [head, ...shank];
    }
    case 'set-screw': {
      const shank = threadedShank(d, n('length'), pitch, visible);
      const combined = combineParts(shank);
      return [socketCut(combined, n('socketAcrossFlats'), n('length'), n('socketDepth'))];
    }
    case 'flat-head-screw': {
      const headHeight = Math.min(n('headHeight'), n('length') * 0.8);
      const head = new THREE.CylinderGeometry(
        Math.max(0.1, d / 2 - n('chamfer')),
        n('headDiameter') / 2,
        headHeight,
        48,
      );
      head.translate(0, headHeight / 2, 0);
      const socketHead = socketCut(head, n('socketAcrossFlats'), headHeight, n('socketDepth'));
      const shankLength = Math.max(0.5, n('length') - headHeight + 0.15);
      const shank = threadedShank(d, shankLength, pitch, visible);
      shank.forEach(part => part.translate(0, headHeight - 0.15, 0));
      return [socketHead, ...shank];
    }
    case 'hex-nut':
    case 'lock-nut': {
      const shape = polygonShape(hexPoints(n('acrossFlats')));
      shape.holes.push(circularHole(d / 2 - pitch * 0.08));
      const nut = extrude(shape, n('height'), n('chamfer'));
      const parts = [nut];
      const threadStart = Math.min(n('chamfer') + 0.1, n('height') * 0.2);
      const threadLength = n('height') - 2 * threadStart;
      if (visible && threadLength > 0.05) parts.push(threadRidge(d, threadStart, threadLength, pitch, true));
      if (config.kind === 'lock-nut' && v.nylonInsert) {
        const insertHeight = Math.min(2, n('height') * 0.4);
        const insertAf = n('acrossFlats') - Math.min(0.4, Math.max(0.05, (n('acrossFlats') - d) * 0.25));
        const insertShape = polygonShape(hexPoints(insertAf));
        insertShape.holes.push(circularHole(Math.max(0.2, d / 2 - 0.15)));
        const insert = extrude(insertShape, insertHeight, 0.05);
        insert.translate(0, n('height') - insertHeight, 0);
        parts.push(insert);
      }
      return parts;
    }
    case 'washer':
      return [ringExtrude(n('outerDiameter') / 2, n('innerDiameter') / 2, n('thickness'), n('chamfer'))];
    default:
      throw new Error(`Not a fastener: ${config.kind}`);
  }
}

function combineParts(parts: THREE.BufferGeometry[]): THREE.BufferGeometry {
  const prepared = parts.map(normalized);
  const merged = prepared.length === 1 ? prepared[0] : mergeGeometries(prepared, false);
  if (!merged) throw new Error('Component geometry could not be combined.');
  if (prepared.length > 1) prepared.forEach(part => part.dispose());
  return merged;
}

function createMechanical(config: ParametricConfig): THREE.BufferGeometry[] {
  const v = config.values;
  const n = (key: string) => Number(v[key]);
  switch (config.kind) {
    case 'shaft': {
      const main = chamferedCylinder(n('diameter') / 2, n('length'), n('chamfer'));
      const step = chamferedCylinder(n('stepDiameter') / 2, n('stepLength'), n('chamfer'));
      step.translate(0, n('length') - n('stepLength'), 0);
      let shaft = combineParts([main, step]);
      if (v.keyway) {
        // Keep the keyway on the main-diameter journal, immediately before
        // the shoulder, rather than floating on the smaller step.
        const keywayLength = Math.min(n('stepLength'), n('length') * 0.45);
        const cutter = new THREE.BoxGeometry(n('keywayWidth'), keywayLength, n('keywayDepth') + 1);
        cutter.translate(0, n('length') - n('stepLength') - keywayLength / 2, n('diameter') / 2 - n('keywayDepth') / 2);
        shaft = subtract(shaft, cutter);
      }
      return [shaft];
    }
    case 'spacer':
      return [ringLathe(n('outerDiameter') / 2, n('innerDiameter') / 2, n('length'), n('chamfer'))];
    case 'flange': {
      const holes = Array.from({ length: Math.round(n('boltHoles')) }, (_, index) => {
        const angle = index * Math.PI * 2 / Math.round(n('boltHoles'));
        const radius = n('boltCircleDiameter') / 2;
        return { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius, radius: n('boltHoleDiameter') / 2 };
      });
      return [ringExtrude(n('outerDiameter') / 2, n('boreDiameter') / 2, n('thickness'), n('chamfer'), holes)];
    }
    case 'spur-gear': {
      const teeth = Math.round(n('teeth'));
      const pitchRadius = n('module') * teeth / 2;
      const rootRadius = pitchRadius - n('module') * 1.2;
      const outerRadius = pitchRadius + n('module');
      const pressureAngle = n('pressureAngle') * Math.PI / 180;
      const baseRadius = pitchRadius * Math.cos(pressureAngle);
      const involute = (radius: number) => {
        if (radius <= baseRadius) return 0;
        const ratio = radius / baseRadius;
        return Math.sqrt(ratio * ratio - 1) - Math.acos(1 / ratio);
      };
      const halfTooth = Math.PI / (2 * teeth);
      const flankAngle = (radius: number) => halfTooth + involute(pitchRadius) - involute(radius);
      const profile = [
        { radius: rootRadius, angle: -Math.max(flankAngle(baseRadius), halfTooth * 1.3) },
        { radius: Math.max(rootRadius, baseRadius), angle: -flankAngle(Math.max(rootRadius, baseRadius)) },
        { radius: pitchRadius, angle: -halfTooth },
        { radius: outerRadius, angle: -flankAngle(outerRadius) },
        { radius: outerRadius, angle: flankAngle(outerRadius) },
        { radius: pitchRadius, angle: halfTooth },
        { radius: Math.max(rootRadius, baseRadius), angle: flankAngle(Math.max(rootRadius, baseRadius)) },
        { radius: rootRadius, angle: Math.max(flankAngle(baseRadius), halfTooth * 1.3) },
      ];
      const points: THREE.Vector2[] = [];
      for (let tooth = 0; tooth < teeth; tooth += 1) {
        const base = tooth * Math.PI * 2 / teeth;
        profile.forEach(({ radius, angle }) => points.push(
          new THREE.Vector2(Math.cos(base + angle) * radius, Math.sin(base + angle) * radius),
        ));
      }
      const shape = polygonShape(points);
      shape.holes.push(circularHole(n('boreDiameter') / 2));
      return [extrude(shape, n('faceWidth'), n('chamfer'))];
    }
    case 'bearing': {
      const inner = n('innerDiameter') / 2;
      const outer = n('outerDiameter') / 2;
      const ballRadius = Math.min((outer - inner) * 0.28, n('width') * 0.42);
      const trackRadius = (inner + outer) / 2;
      const innerRing = ringLathe(inner + ballRadius * 1.25, inner, n('width'), 0.15);
      const outerRing = ringLathe(outer, outer - ballRadius * 1.25, n('width'), 0.15);
      const parts = [innerRing, outerRing];
      for (let index = 0; index < Math.round(n('ballCount')); index += 1) {
        const angle = index * Math.PI * 2 / Math.round(n('ballCount'));
        const ball = new THREE.SphereGeometry(ballRadius, 14, 10);
        ball.translate(Math.cos(angle) * trackRadius, n('width') / 2, Math.sin(angle) * trackRadius);
        parts.push(ball);
      }
      if (v.seal !== 'Open') {
        const sealHeight = Math.min(0.35, n('width') * 0.12);
        for (const y of [0, n('width') - sealHeight]) {
          const seal = ringLathe(outer - ballRadius * 0.2, inner + ballRadius * 0.2, sealHeight, Math.min(0.05, sealHeight / 4));
          seal.translate(0, y, 0);
          parts.push(seal);
        }
      }
      return parts;
    }
    case 'key':
      return [beveledBox(n('width'), n('length'), n('height'), n('chamfer'))];
    case 'dowel-pin':
      return [chamferedCylinder(n('diameter') / 2, n('length'), n('chamfer'))];
    default:
      throw new Error(`Not a mechanical component: ${config.kind}`);
  }
}

export function createParametricGeometry(config: ParametricConfig): THREE.BufferGeometry {
  const errors = validateParametricConfig(config);
  if (errors.length) throw new Error(errors.join(' '));
  const parts = getParametricDefinition(config.kind).category === 'fasteners'
    ? createFastener(config)
    : createMechanical(config);
  return combine(parts, parametricEnvelope(config));
}

/** Signed triangle-mesh volume in mm³, used only for an explicit estimate. */
export function geometryVolumeMm3(geometry: THREE.BufferGeometry): number {
  const position = geometry.getAttribute('position');
  const index = geometry.index;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  let volume = 0;
  const count = index ? index.count : position.count;
  for (let i = 0; i < count; i += 3) {
    const ia = index ? index.getX(i) : i;
    const ib = index ? index.getX(i + 1) : i + 1;
    const ic = index ? index.getX(i + 2) : i + 2;
    a.fromBufferAttribute(position, ia);
    b.fromBufferAttribute(position, ib);
    c.fromBufferAttribute(position, ic);
    volume += a.dot(b.cross(c)) / 6;
  }
  return Math.abs(volume);
}

export function parametricMassKg(config: ParametricConfig, geometry: THREE.BufferGeometry): number {
  return geometryVolumeMm3(geometry) * materialDensity(String(config.values.materialGrade)) / 1e9;
}
