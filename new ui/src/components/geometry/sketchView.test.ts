// @vitest-environment node
/**
 * Assignment 006 acceptance check 1: "10 mm and 100 mm squares remain distinct
 * at two viewport sizes". These assertions separate geometry (millimetres) from
 * display (camera), which is the whole point of the repair.
 */
import { describe, expect, it } from 'vitest';
import {
  SKETCH_PX_PER_MM,
  fitSketchView,
  fitViewBoxToExtents,
  sketchExtents,
  snapMm,
} from './sketchView';

const VIEWPORTS = [
  { name: 'small 400x300', width: 400, height: 300 },
  { name: 'large 1600x1200', width: 1600, height: 1200 },
  { name: 'wide 1920x600', width: 1920, height: 600 },
];

const square10: [number, number][] = [[0, 0], [10, 0], [10, 10], [0, 10]];
const square100: [number, number][] = [[0, 0], [100, 0], [100, 100], [0, 100]];

function measuredEdgeMm(points: [number, number][], viewport: { width: number; height: number }): number {
  const camera = fitSketchView(sketchExtents(points), viewport);
  const screen = points.map(([u, v]) => camera.modelToScreen(u, v));
  // measure through the camera the way a user would: on-screen pixels / pixels per mm
  const px = Math.hypot(screen[1][0] - screen[0][0], screen[1][1] - screen[0][1]);
  return px / camera.screenPxPerMm;
}

describe('fitSketchView', () => {
  it.each(VIEWPORTS)('keeps a 10 mm square at 10 mm on a $name viewport', (viewport) => {
    expect(measuredEdgeMm(square10, viewport)).toBeCloseTo(10, 6);
  });

  it.each(VIEWPORTS)('keeps a 100 mm square at 100 mm on a $name viewport', (viewport) => {
    expect(measuredEdgeMm(square100, viewport)).toBeCloseTo(100, 6);
  });

  it.each(VIEWPORTS)('keeps the two squares distinct at $name', (viewport) => {
    expect(measuredEdgeMm(square100, viewport) / measuredEdgeMm(square10, viewport)).toBeCloseTo(10, 6);
  });

  it('frames both drawings inside the canvas with the same margin', () => {
    for (const viewport of VIEWPORTS) {
      for (const points of [square10, square100]) {
        const camera = fitSketchView(sketchExtents(points), viewport);
        const corners = points.map(([u, v]) => camera.modelToScreen(u, v));
        for (const [x, y] of corners) {
          expect(x).toBeGreaterThanOrEqual(0);
          expect(x).toBeLessThanOrEqual(viewport.width);
          expect(y).toBeGreaterThanOrEqual(0);
          expect(y).toBeLessThanOrEqual(viewport.height);
        }
        // the drawing should actually fill most of the fitted dimension
        const xs = corners.map(([x]) => x);
        const ys = corners.map(([, y]) => y);
        const drawnW = Math.max(...xs) - Math.min(...xs);
        const drawnH = Math.max(...ys) - Math.min(...ys);
        expect(Math.max(drawnW, drawnH)).toBeGreaterThan(Math.min(viewport.width, viewport.height) * 0.6);
      }
    }
  });

  it('keeps aspect ratio: a circle stays round on a non-square viewport', () => {
    const circle: [number, number][] = [[-5, -5], [5, 5]];
    const camera = fitSketchView(sketchExtents(circle), { width: 1920, height: 600 });
    const a = camera.modelToScreen(-5, 0);
    const b = camera.modelToScreen(5, 0);
    const c = camera.modelToScreen(0, -5);
    const d = camera.modelToScreen(0, 5);
    expect(Math.hypot(b[0] - a[0], b[1] - a[1])).toBeCloseTo(Math.hypot(d[0] - c[0], d[1] - c[1]), 6);
    expect(camera.screenPxPerMm).toBeGreaterThan(0);
  });

  it('round-trips model → screen → model', () => {
    const camera = fitSketchView(sketchExtents(square100), { width: 800, height: 600 });
    for (const [u, v] of [[0, 0], [100, 100], [37.5, -12.25]] as [number, number][]) {
      const [sx, sy] = camera.modelToScreen(u, v);
      const [u2, v2] = camera.screenToModel(sx, sy);
      expect(u2).toBeCloseTo(u, 9);
      expect(v2).toBeCloseTo(v, 9);
    }
  });

  it('does not depend on an empty sketch having content to stay usable', () => {
    const camera = fitSketchView(null, { width: 800, height: 600 });
    expect(camera.spanXMm).toBeGreaterThan(0);
    expect(camera.spanYMm).toBeGreaterThan(0);
    expect(camera.screenPxPerMm).toBeGreaterThan(0);
  });

  it('uses 2 content pixels per millimetre by default and reports it', () => {
    const camera = fitSketchView(sketchExtents(square100), { width: 800, height: 600 });
    expect(SKETCH_PX_PER_MM).toBe(2);
    const content = camera.modelToContent(10, 0);
    expect(content).toEqual([20, -0]);
  });

  it('fitViewBoxToExtents never mutates the geometry it is given', () => {
    const points: [number, number][] = [[0, 0], [10, 0], [10, 10]];
    const copy = points.map(p => [...p] as [number, number]);
    const viewBox = fitViewBoxToExtents(sketchExtents(points), { width: 720, height: 480 });
    expect(points).toEqual(copy);
    expect(viewBox.w).toBeGreaterThan(0);
    expect(viewBox.h).toBeGreaterThan(0);
  });
});

describe('snapMm', () => {
  it('snaps values to a millimetre grid without changing the unit', () => {
    expect(snapMm(9.6, 1)).toBe(10);
    expect(snapMm(-4.2, 1)).toBe(-4);
    expect(snapMm(123.4, 0.5)).toBe(123.5);
    expect(snapMm(Number.NaN, 1)).toBeNaN();
  });
});
