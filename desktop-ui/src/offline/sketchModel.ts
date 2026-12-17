/**
 * Constrained 2D sketch model (offline-first).
 *
 * Ported from the tested CAD branch sketch solver
 * (b823e123b423079952a4eb6fae13742354306248, cad_kernel/sketch.py +
 * cad_kernel/constraints.py) for assignment 013: constrain the plate sketch
 * in real units.
 *
 * The model is the single source of truth for sketch geometry: point
 * coordinates are solved from constraints, entities reference points by stable
 * IDs, and the solved points feed the existing extrusion path.
 *
 * Units: millimetres. No OCCT dependency.
 */

export type SketchPointId = string;
export type SketchEntityId = string;
export type SketchConstraintId = string;

export interface SketchPoint {
  id: SketchPointId;
  x: number;
  y: number;
  fixed?: boolean;
  construction?: boolean;
}

export interface SketchEntity {
  id: SketchEntityId;
  kind: 'line' | 'arc' | 'circle';
  /** line: [start,end]; circle: [center]; arc: [center,start,end] */
  points: SketchPointId[];
  construction?: boolean;
}

export interface SketchConstraint {
  id: SketchConstraintId;
  kind: string;
  /** point ids or entity ids depending on kind */
  refs: string[];
  value?: number;
  /** user-facing label (e.g. "width", "height", "origin") */
  label?: string;
}

export interface SketchModel {
  name: string;
  units: 'mm';
  points: Record<SketchPointId, SketchPoint>;
  entities: SketchEntity[];
  constraints: SketchConstraint[];
  /** solved parameter vector: "p1.x", "p1.y", "c1.r" */
  parameters: Record<string, number>;
  /** fixed anchors: pointId -> [x,y] */
  anchors: Record<SketchPointId, [number, number]>;
  counter: number;
}

export interface SketchSolveResult {
  status: 'fully_constrained' | 'under_constrained' | 'over_constrained';
  converged: boolean;
  iterations: number;
  max_residual: number;
  dof: number;
  residual_rank: number;
  diagnostics: string[];
  redundant_constraints: string[];
  conflicting_constraints: string[];
}

export interface SketchValidation {
  valid: boolean;
  issues: string[];
  open_endpoints: string[];
  closed: boolean;
  entity_count: number;
}

const TOLERANCE = 1e-9;
const MAX_ITERATIONS = 100;

export function emptySketch(name = 'Sketch'): SketchModel {
  return {
    name,
    units: 'mm',
    points: {},
    entities: [],
    constraints: [],
    parameters: {},
    anchors: {},
    counter: 0,
  };
}

function nextId(sketch: SketchModel, prefix: string): string {
  sketch.counter += 1;
  return `${prefix}${sketch.counter}`;
}

export function addPoint(
  sketch: SketchModel,
  x: number,
  y: number,
  opts: { fixed?: boolean; id?: string; construction?: boolean } = {},
): string {
  const id = opts.id ?? nextId(sketch, 'p');
  if (sketch.points[id]) throw new Error(`point id '${id}' already exists`);
  sketch.points[id] = { id, x, y, fixed: opts.fixed, construction: opts.construction };
  sketch.parameters[`${id}.x`] = x;
  sketch.parameters[`${id}.y`] = y;
  if (opts.fixed) sketch.anchors[id] = [x, y];
  return id;
}

export function addLine(
  sketch: SketchModel,
  start: string,
  end: string,
  opts: { construction?: boolean; id?: string } = {},
): string {
  const id = opts.id ?? nextId(sketch, 'l');
  sketch.entities.push({ id, kind: 'line', points: [start, end], construction: opts.construction });
  return id;
}

export function addCircle(
  sketch: SketchModel,
  center: string,
  radius: number,
  opts: { construction?: boolean; id?: string } = {},
): string {
  const id = opts.id ?? nextId(sketch, 'c');
  sketch.entities.push({ id, kind: 'circle', points: [center], construction: opts.construction });
  sketch.parameters[`${id}.r`] = radius;
  return id;
}

export function addConstraint(
  sketch: SketchModel,
  kind: string,
  refs: string[],
  opts: { value?: number; label?: string; id?: string } = {},
): string {
  const id = opts.id ?? nextId(sketch, 'k');
  sketch.constraints.push({ id, kind, refs: [...refs], value: opts.value, label: opts.label });
  return id;
}

export function removeConstraint(sketch: SketchModel, constraintId: string): void {
  const before = sketch.constraints.length;
  sketch.constraints = sketch.constraints.filter((c) => c.id !== constraintId);
  if (sketch.constraints.length === before) throw new Error(`unknown constraint '${constraintId}'`);
}

export function getPoint(sketch: SketchModel, pointId: string): [number, number] {
  const x = sketch.parameters[`${pointId}.x`];
  const y = sketch.parameters[`${pointId}.y`];
  if (x === undefined || y === undefined) {
    const p = sketch.points[pointId];
    if (!p) throw new Error(`unknown point '${pointId}'`);
    return [p.x, p.y];
  }
  return [x, y];
}

function getEntity(sketch: SketchModel, entityId: string): SketchEntity {
  const e = sketch.entities.find((ent) => ent.id === entityId);
  if (!e) throw new Error(`unknown sketch entity '${entityId}'`);
  return e;
}

function freeParameterNames(sketch: SketchModel): string[] {
  const names: string[] = [];
  for (const pointId of Object.keys(sketch.points)) {
    if (sketch.anchors[pointId]) continue;
    names.push(`${pointId}.x`, `${pointId}.y`);
  }
  for (const entity of sketch.entities) {
    if (entity.kind === 'circle' || entity.kind === 'arc') {
      names.push(`${entity.id}.r`);
    }
  }
  return names;
}

function pointOf(state: Record<string, number>, pointId: string): [number, number] {
  return [state[`${pointId}.x`], state[`${pointId}.y`]];
}

function directionOf(state: Record<string, number>, sketch: SketchModel, entityId: string): [number, number, number] {
  const entity = getEntity(sketch, entityId);
  const a = pointOf(state, entity.points[0]);
  const b = pointOf(state, entity.points[1]);
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  return [dx, dy, Math.hypot(dx, dy)];
}

function radiusOf(state: Record<string, number>, entity: SketchEntity): number {
  return state[`${entity.id}.r`];
}

type Equation = { constraintId: string; label: string; evaluate: (s: Record<string, number>) => number };

function buildEquations(sketch: SketchModel): Equation[] {
  const equations: Equation[] = [];
  const add = (constraintId: string, label: string, evaluate: (s: Record<string, number>) => number) => {
    equations.push({ constraintId, label, evaluate });
  };

  for (const c of sketch.constraints) {
    const cid = c.id;
    const refs = c.refs;
    switch (c.kind) {
      case 'fix': {
        const pid = refs[0];
        const anchor = sketch.anchors[pid];
        const ax = anchor ? anchor[0] : 0;
        const ay = anchor ? anchor[1] : 0;
        add(cid, `${cid}:x`, (s) => pointOf(s, pid)[0] - ax);
        add(cid, `${cid}:y`, (s) => pointOf(s, pid)[1] - ay);
        break;
      }
      case 'coincident':
      case 'coincidence': {
        const [p, q] = refs;
        add(cid, `${cid}:x`, (s) => pointOf(s, p)[0] - pointOf(s, q)[0]);
        add(cid, `${cid}:y`, (s) => pointOf(s, p)[1] - pointOf(s, q)[1]);
        break;
      }
      case 'horizontal': {
        const line = getEntity(sketch, refs[0]);
        add(cid, cid, (s) => pointOf(s, line.points[1])[1] - pointOf(s, line.points[0])[1]);
        break;
      }
      case 'vertical': {
        const line = getEntity(sketch, refs[0]);
        add(cid, cid, (s) => pointOf(s, line.points[1])[0] - pointOf(s, line.points[0])[0]);
        break;
      }
      case 'distance': {
        const [p, q] = refs;
        const value = c.value ?? 0;
        add(cid, cid, (s) => {
          const a = pointOf(s, p);
          const b = pointOf(s, q);
          return Math.hypot(b[0] - a[0], b[1] - a[1]) - value;
        });
        break;
      }
      case 'point_on_line': {
        const [pointId, lineId] = refs;
        const line = getEntity(sketch, lineId);
        add(cid, cid, (s) => {
          const [ax, ay] = pointOf(s, line.points[0]);
          const [bx, by] = pointOf(s, line.points[1]);
          const [px, py] = pointOf(s, pointId);
          const dx = bx - ax;
          const dy = by - ay;
          const len = Math.hypot(dx, dy);
          if (len < 1e-12) return 0;
          return ((px - ax) * dy - (py - ay) * dx) / len;
        });
        break;
      }
      case 'parallel':
      case 'perpendicular': {
        const [first, second] = refs;
        const perpendicular = c.kind === 'perpendicular';
        add(cid, cid, (s) => {
          const [ax, ay, la] = directionOf(s, sketch, first);
          const [bx, by, lb] = directionOf(s, sketch, second);
          if (la < 1e-12 || lb < 1e-12) return 0;
          if (perpendicular) return (ax * bx + ay * by) / (la * lb);
          return (ax * by - ay * bx) / (la * lb);
        });
        break;
      }
      case 'equal': {
        const [first, second] = refs;
        add(cid, cid, (s) => directionOf(s, sketch, first)[2] - directionOf(s, sketch, second)[2]);
        break;
      }
      case 'radius': {
        const entity = getEntity(sketch, refs[0]);
        const value = c.value ?? 0;
        add(cid, cid, (s) => radiusOf(s, entity) - value);
        break;
      }
      case 'symmetric': {
        // Symmetry about a line (centerline): point p and q are symmetric about line.
        const [p, q, lineId] = refs;
        const line = getEntity(sketch, lineId);
        add(cid, `${cid}:mid`, (s) => {
          const [ax, ay] = pointOf(s, line.points[0]);
          const [bx, by] = pointOf(s, line.points[1]);
          const [px, py] = pointOf(s, p);
          const [qx, qy] = pointOf(s, q);
          const mx = (px + qx) / 2;
          const my = (py + qy) / 2;
          const dx = bx - ax;
          const dy = by - ay;
          const len = Math.hypot(dx, dy);
          if (len < 1e-12) return 0;
          return ((mx - ax) * dy - (my - ay) * dx) / len;
        });
        add(cid, `${cid}:perp`, (s) => {
          const [ax, ay, la] = directionOf(s, sketch, lineId);
          const [px, py] = pointOf(s, p);
          const [qx, qy] = pointOf(s, q);
          const len = Math.hypot(qx - px, qy - py);
          if (la < 1e-12 || len < 1e-12) return 0;
          return ((qx - px) * ax + (qy - py) * ay) / (len * la);
        });
        break;
      }
      case 'midpoint': {
        // Point p lies at the midpoint of line (centerline constraint helper).
        const [p, lineId] = refs;
        const line = getEntity(sketch, lineId);
        add(cid, `${cid}:x`, (s) => {
          const a = pointOf(s, line.points[0]);
          const b = pointOf(s, line.points[1]);
          return pointOf(s, p)[0] - (a[0] + b[0]) / 2;
        });
        add(cid, `${cid}:y`, (s) => {
          const a = pointOf(s, line.points[0]);
          const b = pointOf(s, line.points[1]);
          return pointOf(s, p)[1] - (a[1] + b[1]) / 2;
        });
        break;
      }
      default:
        // Unknown constraint: report as unsatisfied so caller sees it.
        add(cid, cid, () => 1e3);
        break;
    }
  }
  return equations;
}

function numericJacobian(
  fn: (v: number[]) => number[],
  values: number[],
  base: number[],
): number[][] {
  const m = base.length;
  const n = values.length;
  const jac: number[][] = Array.from({ length: m }, () => Array(n).fill(0));
  for (let i = 0; i < n; i++) {
    const step = 1e-7 * Math.max(1, Math.abs(values[i]));
    const perturbed = values.slice();
    perturbed[i] += step;
    const out = fn(perturbed);
    for (let r = 0; r < m; r++) {
      jac[r][i] = (out[r] - base[r]) / step;
    }
  }
  return jac;
}

function matVec(A: number[][], v: number[]): number[] {
  return A.map((row) => row.reduce((sum, a, i) => sum + a * v[i], 0));
}

function transpose(A: number[][]): number[][] {
  if (A.length === 0) return [];
  const m = A.length;
  const n = A[0].length;
  const out: number[][] = Array.from({ length: n }, () => Array(m).fill(0));
  for (let i = 0; i < m; i++) {
    for (let j = 0; j < n; j++) out[j][i] = A[i][j];
  }
  return out;
}

function matMul(A: number[][], B: number[][]): number[][] {
  const m = A.length;
  const n = B[0]?.length ?? 0;
  const k = B.length;
  const out: number[][] = Array.from({ length: m }, () => Array(n).fill(0));
  for (let i = 0; i < m; i++) {
    for (let j = 0; j < n; j++) {
      let s = 0;
      for (let p = 0; p < k; p++) s += A[i][p] * B[p][j];
      out[i][j] = s;
    }
  }
  return out;
}

function solveLinearSystem(A: number[][], b: number[]): number[] | null {
  // Gaussian elimination with partial pivoting; A is n x n.
  const n = b.length;
  const M = A.map((row, i) => [...row, b[i]]);
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let row = col + 1; row < n; row++) {
      if (Math.abs(M[row][col]) > Math.abs(M[pivot][col])) pivot = row;
    }
    if (Math.abs(M[pivot][col]) < 1e-14) return null;
    if (pivot !== col) [M[col], M[pivot]] = [M[pivot], M[col]];
    for (let row = col + 1; row < n; row++) {
      const factor = M[row][col] / M[col][col];
      for (let j = col; j <= n; j++) M[row][j] -= factor * M[col][j];
    }
  }
  const x = Array(n).fill(0);
  for (let i = n - 1; i >= 0; i--) {
    let s = M[i][n];
    for (let j = i + 1; j < n; j++) s -= M[i][j] * x[j];
    if (Math.abs(M[i][i]) < 1e-14) return null;
    x[i] = s / M[i][i];
  }
  return x;
}

function dot(a: number[], b: number[]): number {
  let s = 0;
  for (let i = 0; i < a.length; i++) s += a[i] * b[i];
  return s;
}

function maxAbs(v: number[]): number {
  let m = 0;
  for (const x of v) m = Math.max(m, Math.abs(x));
  return m;
}

function rankOfJacobian(jacobian: number[][], tol = 1e-8): number {
  // Simple row-reduction rank (sufficient for small sketch systems).
  if (jacobian.length === 0 || jacobian[0].length === 0) return 0;
  const m = jacobian.length;
  const n = jacobian[0].length;
  const A = jacobian.map((row) => row.slice());
  let rank = 0;
  let row = 0;
  for (let col = 0; col < n && row < m; col++) {
    let pivot = row;
    for (let r = row + 1; r < m; r++) {
      if (Math.abs(A[r][col]) > Math.abs(A[pivot][col])) pivot = r;
    }
    if (Math.abs(A[pivot][col]) <= tol) continue;
    [A[row], A[pivot]] = [A[pivot], A[row]];
    const pivotVal = A[row][col];
    for (let j = col; j < n; j++) A[row][j] /= pivotVal;
    for (let r = 0; r < m; r++) {
      if (r === row) continue;
      const factor = A[r][col];
      if (Math.abs(factor) <= tol) continue;
      for (let j = col; j < n; j++) A[r][j] -= factor * A[row][j];
    }
    rank++;
    row++;
  }
  return rank;
}

function blameConstraints(equations: Equation[], residual: number[], tolerance: number): string[] {
  const offenders: string[] = [];
  for (let i = 0; i < equations.length; i++) {
    const value = residual[i] ?? 0;
    if (Math.abs(value) > Math.max(tolerance * 10, 1e-7) && !offenders.includes(equations[i].constraintId)) {
      offenders.push(equations[i].constraintId);
    }
  }
  return offenders;
}

function redundantConstraints(equations: Equation[]): string[] {
  const seen = new Map<string, number>();
  const redundant: string[] = [];
  for (const eq of equations) {
    const count = (seen.get(eq.label) ?? 0) + 1;
    seen.set(eq.label, count);
    if (count > 1 && !redundant.includes(eq.constraintId)) redundant.push(eq.constraintId);
  }
  return redundant;
}

export function solveSketchModel(
  sketch: SketchModel,
  opts: { tolerance?: number; maxIterations?: number; rollbackOnConflict?: boolean } = {},
): SketchSolveResult {
  const tolerance = opts.tolerance ?? TOLERANCE;
  const maxIterations = opts.maxIterations ?? MAX_ITERATIONS;
  const rollbackOnConflict = opts.rollbackOnConflict ?? true;

  const snapshot = { ...sketch.parameters };
  const equations = buildEquations(sketch);
  const names = freeParameterNames(sketch);
  if (names.length === 0) {
    return {
      status: 'fully_constrained',
      converged: true,
      iterations: 0,
      max_residual: 0,
      dof: 0,
      residual_rank: 0,
      diagnostics: [],
      redundant_constraints: [],
      conflicting_constraints: [],
    };
  }

  let values = names.map((n) => sketch.parameters[n] ?? 0);
  const residualVector = (v: number[]): number[] => {
    const state: Record<string, number> = { ...sketch.parameters };
    names.forEach((name, i) => { state[name] = v[i]; });
    return equations.map((eq) => eq.evaluate(state));
  };

  let iterations = 0;
  let finalResidual: number[] = equations.length ? residualVector(values) : [];
  if (equations.length > 0) {
    const damping = 1e-6;
    for (iterations = 1; iterations <= maxIterations; iterations++) {
      const residual = residualVector(values);
      if (maxAbs(residual) <= tolerance) {
        finalResidual = residual;
        break;
      }
      const jacobian = numericJacobian(residualVector, values, residual);
      const jt = transpose(jacobian);
      const jtj = matMul(jt, jacobian);
      const jtr = matVec(jt, residual);
      // (JtJ + damping*I) * step = -JtR
      for (let i = 0; i < jtj.length; i++) jtj[i][i] += damping;
      const negJtr = jtr.map((x) => -x);
      let step = solveLinearSystem(jtj, negJtr);
      if (!step) {
        // Least-squares fallback: use gradient descent direction
        step = negJtr.map((x) => x * 1e-3);
      }
      // Backtracking line search
      let scale = 1;
      const base = dot(residual, residual);
      let accepted = false;
      for (let k = 0; k < 20; k++) {
        const candidate = values.map((v, i) => v + scale * step![i]);
        const newResidual = residualVector(candidate);
        if (dot(newResidual, newResidual) < base || scale < 1e-3) {
          values = candidate;
          finalResidual = newResidual;
          accepted = true;
          break;
        }
        scale *= 0.5;
      }
      if (!accepted) {
        values = values.map((v, i) => v + 1e-3 * step![i]);
        finalResidual = residualVector(values);
      }
      if (maxAbs(finalResidual) <= tolerance) break;
    }
  }

  const maxResidual = finalResidual.length ? maxAbs(finalResidual) : 0;
  const jacobian = equations.length > 0
    ? numericJacobian(residualVector, values, finalResidual)
    : [];
  const rank = equations.length > 0 ? rankOfJacobian(jacobian, 1e-8) : 0;
  const converged = maxResidual <= tolerance;
  const dof = Math.max(0, names.length - rank);
  const diagnostics: string[] = [];
  let conflicting: string[] = [];
  let redundant: string[] = [];

  if (!converged) {
    conflicting = blameConstraints(equations, finalResidual, tolerance);
    diagnostics.push(
      `constraint system did not converge (max residual ${maxResidual.toExponential(3)}); conflicting constraints: ${conflicting.join(', ') || 'unknown'}`,
    );
  }
  if (equations.length > 0 && rank < equations.length) {
    redundant = redundantConstraints(equations);
  }

  let status: SketchSolveResult['status'];
  if (converged && dof === 0) status = 'fully_constrained';
  else if (converged && dof > 0) {
    status = 'under_constrained';
    diagnostics.push(`${dof} degree(s) of freedom remain; sketch can still move`);
  } else {
    status = 'over_constrained';
  }

  // Apply solved parameters to the sketch (or rollback on conflict to keep it usable).
  if (status === 'over_constrained' && rollbackOnConflict) {
    // Restore previous known-good parameters so the original sketch remains usable.
    sketch.parameters = { ...snapshot };
    // Also restore point coordinates from restored parameters.
    syncPointsFromParameters(sketch);
  } else {
    const nextParams = { ...sketch.parameters };
    names.forEach((name, i) => { nextParams[name] = values[i]; });
    sketch.parameters = nextParams;
    syncPointsFromParameters(sketch);
  }

  return {
    status,
    converged,
    iterations,
    max_residual: maxResidual,
    dof,
    residual_rank: rank,
    diagnostics,
    redundant_constraints: redundant,
    conflicting_constraints: conflicting,
  };
}

export function syncPointsFromParameters(sketch: SketchModel): void {
  for (const [id, point] of Object.entries(sketch.points)) {
    const x = sketch.parameters[`${id}.x`];
    const y = sketch.parameters[`${id}.y`];
    if (typeof x === 'number') point.x = x;
    if (typeof y === 'number') point.y = y;
  }
}

export function syncParametersFromPoints(sketch: SketchModel): void {
  for (const [id, point] of Object.entries(sketch.points)) {
    sketch.parameters[`${id}.x`] = point.x;
    sketch.parameters[`${id}.y`] = point.y;
  }
}

/**
 * Build the assignment-013 "plate" sketch: a 100 × 60 mm rectangle centered on
 * the origin, fully constrained by width, height, origin and centerline
 * constraints. Stable element IDs are deterministic so fixtures and the UI can
 * reference them.
 */
export function createPlateSketch(widthMm = 100, heightMm = 60): SketchModel {
  const sketch = emptySketch('plate-100x60');
  // Origin (fixed construction point)
  addPoint(sketch, 0, 0, { fixed: true, id: 'origin', construction: true });
  // Centerline construction points (fixed far away so the line direction is stable)
  addPoint(sketch, -1000, 0, { fixed: true, id: 'hL', construction: true });
  addPoint(sketch, 1000, 0, { fixed: true, id: 'hR', construction: true });
  addPoint(sketch, 0, -1000, { fixed: true, id: 'vB', construction: true });
  addPoint(sketch, 0, 1000, { fixed: true, id: 'vT', construction: true });
  // Centerlines (construction entities)
  addLine(sketch, 'hL', 'hR', { construction: true, id: 'hCL' });
  addLine(sketch, 'vB', 'vT', { construction: true, id: 'vCL' });

  // Rectangle corners
  const hw = widthMm / 2;
  const hh = heightMm / 2;
  addPoint(sketch, -hw, -hh, { id: 'p1' });
  addPoint(sketch, hw, -hh, { id: 'p2' });
  addPoint(sketch, hw, hh, { id: 'p3' });
  addPoint(sketch, -hw, hh, { id: 'p4' });

  // Rectangle edges
  addLine(sketch, 'p1', 'p2', { id: 'bottom' });
  addLine(sketch, 'p2', 'p3', { id: 'right' });
  addLine(sketch, 'p3', 'p4', { id: 'top' });
  addLine(sketch, 'p4', 'p1', { id: 'left' });

  // Centerline (symmetry) constraints — make the rectangle centered on origin.
  addConstraint(sketch, 'symmetric', ['p1', 'p2', 'vCL'], { id: 'sym_v_bottom', label: 'centerline-v-bottom' });
  addConstraint(sketch, 'symmetric', ['p4', 'p3', 'vCL'], { id: 'sym_v_top', label: 'centerline-v-top' });
  addConstraint(sketch, 'symmetric', ['p1', 'p4', 'hCL'], { id: 'sym_h_left', label: 'centerline-h-left' });
  addConstraint(sketch, 'symmetric', ['p2', 'p3', 'hCL'], { id: 'sym_h_right', label: 'centerline-h-right' });

  // Dimensions
  addConstraint(sketch, 'distance', ['p1', 'p2'], { value: widthMm, id: 'dim_width', label: 'width' });
  addConstraint(sketch, 'distance', ['p2', 'p3'], { value: heightMm, id: 'dim_height', label: 'height' });

  return sketch;
}

export function cloneSketch(sketch: SketchModel): SketchModel {
  return JSON.parse(JSON.stringify(sketch)) as SketchModel;
}

/**
 * Edit a dimension constraint value and re-solve. On conflict, the sketch is
 * rolled back to its previous valid state (the conflicting value is NOT kept)
 * and the conflict is reported — so the original valid sketch remains usable.
 */
export function editDimension(
  sketch: SketchModel,
  constraintId: string,
  newValue: number,
): { result: SketchSolveResult; rolledBack: boolean } {
  const before = cloneSketch(sketch);
  const constraint = sketch.constraints.find((c) => c.id === constraintId);
  if (!constraint) throw new Error(`unknown constraint '${constraintId}'`);
  if (constraint.kind !== 'distance' && constraint.kind !== 'radius') {
    throw new Error(`constraint '${constraintId}' is not a dimension (kind=${constraint.kind})`);
  }
  constraint.value = newValue;
  const result = solveSketchModel(sketch, { rollbackOnConflict: true });
  const rolledBack = result.status === 'over_constrained';
  if (rolledBack) {
    // Restore full state (constraints included, so the bad value is not kept).
    const restored = before;
    sketch.points = restored.points;
    sketch.entities = restored.entities;
    sketch.constraints = restored.constraints;
    sketch.parameters = restored.parameters;
    sketch.anchors = restored.anchors;
    sketch.counter = restored.counter;
    sketch.name = restored.name;
  }
  return { result, rolledBack };
}

/**
 * Add a constraint and solve. On conflict, roll back to keep the sketch usable.
 */
export function addConstraintAndSolve(
  sketch: SketchModel,
  kind: string,
  refs: string[],
  opts: { value?: number; label?: string; id?: string } = {},
): { constraintId: string; result: SketchSolveResult; rolledBack: boolean } {
  const before = cloneSketch(sketch);
  const constraintId = addConstraint(sketch, kind, refs, opts);
  const result = solveSketchModel(sketch, { rollbackOnConflict: true });
  const rolledBack = result.status === 'over_constrained';
  if (rolledBack) {
    const restored = before;
    sketch.points = restored.points;
    sketch.entities = restored.entities;
    sketch.constraints = restored.constraints;
    sketch.parameters = restored.parameters;
    sketch.anchors = restored.anchors;
    sketch.counter = restored.counter;
    sketch.name = restored.name;
  }
  return { constraintId, result, rolledBack };
}

export function getDimensionConstraints(sketch: SketchModel): SketchConstraint[] {
  return sketch.constraints.filter((c) => c.kind === 'distance' || c.kind === 'radius');
}

export function getConstraintLabel(c: SketchConstraint): string {
  if (c.label) return c.label;
  if (c.kind === 'distance') return `distance(${c.refs.join(',')})`;
  return c.kind;
}

/** Convert solved sketch to flat line entities for the existing extrusion path. */
export function sketchToExtrudableEntities(sketch: SketchModel): Array<{
  id: number;
  type: 'line' | 'circle' | 'arc';
  p1: [number, number];
  p2?: [number, number];
  p3?: [number, number];
}> {
  const out: Array<{
    id: number;
    type: 'line' | 'circle' | 'arc';
    p1: [number, number];
    p2?: [number, number];
    p3?: [number, number];
  }> = [];
  let n = 1;
  for (const entity of sketch.entities) {
    if (entity.construction) continue;
    if (entity.kind === 'line') {
      const a = getPoint(sketch, entity.points[0]);
      const b = getPoint(sketch, entity.points[1]);
      out.push({ id: n++, type: 'line', p1: a, p2: b });
    } else if (entity.kind === 'circle') {
      const center = getPoint(sketch, entity.points[0]);
      const r = sketch.parameters[`${entity.id}.r`] ?? 0;
      out.push({ id: n++, type: 'circle', p1: center, p2: [center[0] + r, center[1]] });
    } else if (entity.kind === 'arc') {
      const center = getPoint(sketch, entity.points[0]);
      const start = getPoint(sketch, entity.points[1]);
      const end = getPoint(sketch, entity.points[2]);
      out.push({ id: n++, type: 'arc', p1: center, p2: start, p3: end });
    }
  }
  return out;
}

/** Measured profile summary (for UI display). */
export function measureSketchProfile(sketch: SketchModel): {
  width?: number;
  height?: number;
  closed: boolean;
  segmentCount: number;
} {
  // Prefer labeled dimension constraints for stable reported values.
  const widthC = sketch.constraints.find((c) => c.label === 'width' && c.kind === 'distance');
  const heightC = sketch.constraints.find((c) => c.label === 'height' && c.kind === 'distance');
  let width = widthC?.value;
  let height = heightC?.value;
  // Fallback: measure from corner points if present.
  if (width === undefined && sketch.points['p1'] && sketch.points['p2']) {
    const a = getPoint(sketch, 'p1');
    const b = getPoint(sketch, 'p2');
    width = Math.abs(b[0] - a[0]);
  }
  if (height === undefined && sketch.points['p2'] && sketch.points['p3']) {
    const a = getPoint(sketch, 'p2');
    const b = getPoint(sketch, 'p3');
    height = Math.abs(b[1] - a[1]);
  }
  const segs = sketch.entities.filter((e) => !e.construction && e.kind === 'line');
  return { width, height, closed: segs.length >= 3, segmentCount: segs.length };
}

export function formatSolveStatus(result: SketchSolveResult | null): string {
  if (!result) return '—';
  if (result.status === 'fully_constrained') return 'fully constrained';
  if (result.status === 'under_constrained') return `under-constrained (${result.dof} DOF)`;
  return `over-constrained (${result.conflicting_constraints.length} conflict${result.conflicting_constraints.length === 1 ? '' : 's'})`;
}
