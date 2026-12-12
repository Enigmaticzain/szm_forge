/**
 * sketchView.ts — pure viewport fitting for the 2D sketch workspace.
 *
 * Assignment 006 / F01: the DXF importer used to bake a "fit to a 360 × 240 mm
 * viewport" multiplier into sketch model coordinates, so a 10 mm and a 100 mm
 * square both arrived as 168 mm. The correction splits the two concerns:
 *
 *   - model coordinates are physical millimetres, untouched by display;
 *   - `fitSketchView` derives a camera viewBox (content pixels) that frames the
 *     model at any viewport size, and converts between millimetres and screen
 *     pixels.
 *
 * Everything here is a pure function of its inputs, so acceptance checks can
 * assert "10 mm and 100 mm squares stay distinct at two viewport sizes" without
 * a browser.
 */

/** Sketch content space: pixels per model millimetre at zoom 1. */
export const SKETCH_PX_PER_MM = 2;

/** Sketch content canvas (SVG user units). Zoom/pan happen through the viewBox. */
export const SKETCH_CANVAS_PX = { width: 720, height: 480 } as const;

/** Smallest field of view, in millimetres, used when a sketch is empty. */
const MIN_SPAN_MM = 100;

/** Sketch model-space bounds in millimetres. */
export interface ModelExtents {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

/** SVG viewBox in sketch content pixels. */
export interface SketchViewBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface SketchCanvasSize {
  /** CSS pixels the canvas occupies on screen. */
  width: number;
  height: number;
}

export interface SketchCamera extends SketchViewBox {
  /** Model millimetres visible horizontally / vertically. */
  spanXMm: number;
  spanYMm: number;
  /** On-screen pixels per modelled millimetre. */
  screenPxPerMm: number;
  /** Model point (mm) → on-screen pixel relative to the canvas top-left. */
  modelToScreen: (u: number, v: number) => [number, number];
  /** On-screen pixel (canvas-relative) → model point (mm). */
  screenToModel: (x: number, y: number) => [number, number];
  /** Model point (mm) → sketch content pixel (SVG user units). */
  modelToContent: (u: number, v: number) => [number, number];
}

/** Extents of a list of sketch points (mm). */
export function sketchExtents(points: [number, number][]): ModelExtents | null {
  if (!points.length) return null;
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const [x, y] of points) {
    if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  }
  if (!Number.isFinite(minX)) return null;
  return { minX, minY, maxX, maxY };
}

/**
 * Frame `extents` (mm) in a canvas of `canvas` CSS pixels.
 *
 * The returned viewBox keeps sketch content at `pxPerMm` content pixels per
 * millimetre; only the camera changes. A drawing therefore measures the same
 * number of millimetres at 800 × 600 and 1600 × 1200, while its on-screen size
 * follows the window.
 */
export function fitSketchView(
  extents: ModelExtents | null,
  canvas: SketchCanvasSize,
  options: { pxPerMm?: number; marginRatio?: number } = {},
): SketchCamera {
  const pxPerMm = options.pxPerMm && options.pxPerMm > 0 ? options.pxPerMm : SKETCH_PX_PER_MM;
  const margin = Math.min(Math.max(options.marginRatio ?? 0.08, 0), 0.45);
  const canvasW = Math.max(canvas.width || 1, 1);
  const canvasH = Math.max(canvas.height || 1, 1);
  const aspect = canvasW / canvasH;

  let cxMm = 0, cyMm = 0;
  let widthMm = MIN_SPAN_MM;
  let heightMm = MIN_SPAN_MM;
  if (extents) {
    cxMm = (extents.minX + extents.maxX) / 2;
    cyMm = (extents.minY + extents.maxY) / 2;
    widthMm = Math.max(extents.maxX - extents.minX, 1e-6);
    heightMm = Math.max(extents.maxY - extents.minY, 1e-6);
  }

  // Content-pixel size of the drawing plus margin, widened to the canvas aspect.
  const fitScale = 1 - 2 * margin;
  const neededW = (widthMm * pxPerMm) / fitScale;
  const neededH = (heightMm * pxPerMm) / fitScale;
  const spanContentPx = Math.max(neededW, neededH * aspect, 1);
  const viewW = spanContentPx;
  const viewH = spanContentPx / aspect;

  const centerContent = [cxMm * pxPerMm, -cyMm * pxPerMm];
  const view: SketchViewBox = {
    x: centerContent[0] - viewW / 2,
    y: centerContent[1] - viewH / 2,
    w: viewW,
    h: viewH,
  };

  const screenPxPerMm = (canvasW / viewW) * pxPerMm;
  const modelToScreen = (u: number, v: number): [number, number] => [
    ((u * pxPerMm) - view.x) * (canvasW / viewW),
    ((-v * pxPerMm) - view.y) * (canvasH / viewH),
  ];
  const screenToModel = (x: number, y: number): [number, number] => [
    (view.x + (x / canvasW) * viewW) / pxPerMm,
    -((view.y + (y / canvasH) * viewH) / pxPerMm),
  ];
  const modelToContent = (u: number, v: number): [number, number] => [u * pxPerMm, -v * pxPerMm];

  return {
    ...view,
    spanXMm: viewW / pxPerMm,
    spanYMm: viewH / pxPerMm,
    screenPxPerMm,
    modelToScreen,
    screenToModel,
    modelToContent,
  };
}

/**
 * Re-frame an existing pan/zoom viewBox so it covers `extents` (mm). Used when a
 * user presses "fit" or imports a drawing into an already-zoomed sketch.
 */
export function fitViewBoxToExtents(
  extents: ModelExtents | null,
  viewport: SketchCanvasSize,
  pxPerMm = SKETCH_PX_PER_MM,
  marginRatio = 0.08,
): SketchViewBox {
  const { x, y, w, h } = fitSketchView(extents, viewport, { pxPerMm, marginRatio });
  return { x, y, w, h };
}

/** Millimetre grid snap that never changes the unit of the value. */
export function snapMm(value: number, gridMm: number): number {
  if (!Number.isFinite(value) || !Number.isFinite(gridMm) || gridMm <= 0) return value;
  return Math.round(value / gridMm) * gridMm;
}
