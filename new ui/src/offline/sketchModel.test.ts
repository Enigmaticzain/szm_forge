import { describe, expect, it } from 'vitest';
import { createSketchExtrusion, createSketchRevolution, solveSketchOffline } from './geometry';
import {
  addConstraint,
  addLine,
  addPoint,
  emptySketch,
  sketchToExtrudableEntities,
  addConstraintAndSolve,
  createPlateSketch,
  editDimension,
  measureSketchProfile,
  solveSketchModel,
} from './sketchModel';

describe('constrained plate sketch (assignment 013)', () => {
  it('creates a fully constrained 100x60mm plate with origin and centerlines', () => {
    const sketch = createPlateSketch(100, 60);
    const result = solveSketchModel(sketch, { rollbackOnConflict: false });
    expect(result.status).toBe('fully_constrained');
    expect(result.converged).toBe(true);
    expect(result.dof).toBe(0);

    const profile = measureSketchProfile(sketch);
    expect(profile.width).toBeCloseTo(100, 6);
    expect(profile.height).toBeCloseTo(60, 6);

    // Required constraints are present with stable IDs.
    const ids = sketch.constraints.map((c) => c.id);
    expect(ids).toContain('dim_width');
    expect(ids).toContain('dim_height');
    expect(ids).toContain('sym_v_bottom');
    expect(ids).toContain('sym_v_top');
    expect(ids).toContain('sym_h_left');
    expect(ids).toContain('sym_h_right');

    // Origin is fixed.
    expect(sketch.anchors.origin).toEqual([0, 0]);

    // Centerlines are construction.
    const centerlines = sketch.entities.filter((e) => e.construction);
    expect(centerlines.length).toBe(2);
  });

  it('editing width from 100 to 120 keeps height 60 and updates profile', () => {
    const sketch = createPlateSketch(100, 60);
    solveSketchModel(sketch, { rollbackOnConflict: false });

    const { result, rolledBack } = editDimension(sketch, 'dim_width', 120);
    expect(rolledBack).toBe(false);
    expect(result.status).toBe('fully_constrained');
    expect(result.dof).toBe(0);

    const profile = measureSketchProfile(sketch);
    expect(profile.width).toBeCloseTo(120, 6);
    expect(profile.height).toBeCloseTo(60, 6);
  });

  it('reopening (JSON round trip) reproduces both dimensions', () => {
    const sketch = createPlateSketch(100, 60);
    solveSketchModel(sketch, { rollbackOnConflict: false });
    editDimension(sketch, 'dim_width', 120);

    const raw = JSON.stringify(sketch);
    const reopened = JSON.parse(raw);
    const result = solveSketchModel(reopened, { rollbackOnConflict: false });

    expect(result.status).toBe('fully_constrained');
    const profile = measureSketchProfile(reopened);
    expect(profile.width).toBeCloseTo(120, 6);
    expect(profile.height).toBeCloseTo(60, 6);

    const widthC = reopened.constraints.find((c: { id: string }) => c.id === 'dim_width');
    const heightC = reopened.constraints.find((c: { id: string }) => c.id === 'dim_height');
    expect(widthC.value).toBe(120);
    expect(heightC.value).toBe(60);
  });

  it('second incompatible width is identified and original valid sketch remains usable', () => {
    const sketch = createPlateSketch(100, 60);
    solveSketchModel(sketch, { rollbackOnConflict: false });

    const { result, rolledBack } = addConstraintAndSolve(sketch, 'distance', ['p3', 'p4'], {
      value: 150,
      label: 'width-conflict',
      id: 'dim_width_conflict',
    });

    expect(rolledBack).toBe(true);
    expect(result.status).toBe('over_constrained');
    expect(result.conflicting_constraints.length).toBeGreaterThan(0);

    // Original valid sketch remains usable (rolled back to 100x60).
    const profile = measureSketchProfile(sketch);
    expect(profile.width).toBeCloseTo(100, 6);
    expect(profile.height).toBeCloseTo(60, 6);

    // The conflicting constraint was not kept.
    expect(sketch.constraints.find((c) => c.id === 'dim_width_conflict')).toBeUndefined();

    // It still solves cleanly.
    const resolved = solveSketchModel(sketch, { rollbackOnConflict: false });
    expect(resolved.status).toBe('fully_constrained');
  });
});

describe('sketch consistency and production consumers', () => {
  it('distinguishes duplicate equations from contradictory dimensions', () => {
    const model = emptySketch('bar');
    const a = addPoint(model, 0, 0, { fixed: true });
    const b = addPoint(model, 10, 0);
    addConstraint(model, 'horizontal', [addLine(model, a, b)]);
    expect(solveSketchModel(model).dof).toBe(1);
    addConstraint(model, 'distance', [a, b], { value: 10 });
    const duplicate = addConstraint(model, 'distance', [b, a], { value: 10 });
    const solved = solveSketchModel(model);
    expect(solved.redundant_constraints).toEqual([duplicate]);
    expect(solved.dof).toBe(0);
    const conflict = addConstraint(model, 'distance', [a, b], { value: 12 });
    const snapshot = JSON.stringify(model);
    const failed = solveSketchOffline({ entities: [], model });
    expect(failed.solved).toBe(false);
    expect(failed.conflicting_constraints).toContain(conflict);
    expect(failed.redundant_constraints).not.toContain(conflict);
    expect(JSON.stringify(model)).toEqual(snapshot);
  });

  it('never commits a rejected dimension or reused constraint identity', () => {
    const model = createPlateSketch();
    const snapshot = JSON.stringify(model);
    expect(() => editDimension(model, 'dim_width', -2)).toThrow(/dimension/);
    expect(() => addConstraintAndSolve(model, 'distance', ['p3', 'p4'], {
      value: 120, id: 'dim_width',
    })).toThrow(/unique/);
    expect(JSON.stringify(model)).toEqual(snapshot);
  });

  it('tests the residual even with no remaining free coordinates', () => {
    const model = emptySketch('fixed');
    const a = addPoint(model, 0, 0, { fixed: true });
    const b = addPoint(model, 10, 0, { fixed: true });
    const conflict = addConstraint(model, 'distance', [a, b], { value: 12 });
    const failed = solveSketchModel(model);
    expect(failed.converged).toBe(false);
    expect(failed.conflicting_constraints).toEqual([conflict]);
  });

  it('never extrudes or revolves cached lines over an inconsistent authoritative model', () => {
    const model = createPlateSketch();
    const sketch = { entities: sketchToExtrudableEntities(model), model };
    addConstraint(model, 'distance', ['p3', 'p4'], { value: 120 });
    const snapshot = JSON.stringify(sketch);
    expect(createSketchExtrusion(sketch, 6)).toBeNull();
    expect(createSketchRevolution(sketch, 64)).toBeNull();
    expect(JSON.stringify(sketch)).toEqual(snapshot);
    model.constraints.pop();
    sketch.entities = [];
    const solved = createSketchExtrusion(sketch, 6);
    expect(solved?.volumeM3).toBeCloseTo(36_000 / 1e9, 12);
    solved?.geometry.dispose();
  });
});
