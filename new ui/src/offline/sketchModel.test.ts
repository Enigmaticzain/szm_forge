import { describe, expect, it } from 'vitest';
import { solveSketchOffline } from './geometry';
import {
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

  it('does not invent a solved freehand profile or DOF', () => {
    const result = solveSketchOffline({ entities: [] });
    expect(result).toMatchObject({ solved: false, status: 'unavailable' });
    expect(result.dof).toBeUndefined();
  });

  it('solves the canonical model carried by the editor DTO', () => {
    const model = createPlateSketch(80, 40);
    const result = solveSketchOffline({ entities: [], model });
    expect(result).toMatchObject({ solved: true, dof: 0, status: 'fully_constrained' });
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
