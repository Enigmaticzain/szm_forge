import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  Circle, Minus, MousePointer2, Play, Square, Layers,
  Ruler, AlignHorizontalJustifyCenter, AlignVerticalJustifyCenter,
  Spline, Scissors, CircleDot, Move, RotateCw, Crosshair,
  AlertTriangle, CheckCircle2, Link2,
} from 'lucide-react';
import {
  extrudeSketch, solveSketch, SketchDto, SketchEntityDto,
} from '../../services/forgeApi';
import { createSketchExtrusion, createSketchRevolution } from '../../offline/geometry';
import {
  SKETCH_PX_PER_MM, SKETCH_CANVAS_PX, fitViewBoxToExtents, sketchExtents, type SketchViewBox,
} from './sketchView';
import { sketchBoundsMm } from '../../offline/sketchPhysical';
import {
  addConstraintAndSolve,
  cloneSketch,
  createPlateSketch,
  editDimension,
  formatSolveStatus,
  getDimensionConstraints,
  measureSketchProfile,
  sketchToExtrudableEntities,
  solveSketchModel,
  type SketchModel,
  type SketchSolveResult as ModelSolveResult,
} from '../../offline/sketchModel';
import type { SceneObject } from '../BodyDesign/InteractivePartEditor';
import { useProject } from '../../store/ProjectContext';
import { useSessionEvents } from '../../store/SessionEventContext';

type SketchTool =
  | 'select'
  | 'line'
  | 'rectangle'
  | 'circle'
  | 'arc'
  | 'polyline'
  | 'dimension'
  | 'trim'
  | 'pan';

// Sketch model units are MILLIMETRES. The SVG canvas is a fixed content space
// (SKETCH_CANVAS_PX at SKETCH_PX_PER_MM content pixels per millimetre); zoom and
// pan only move the viewBox. Nothing here rescales model coordinates — see
// assignment 006 / F01.
const BASE_W = SKETCH_CANVAS_PX.width;
const BASE_H = SKETCH_CANVAS_PX.height;
const PX_PER_MM = SKETCH_PX_PER_MM;
const GRID = 20; // millimetres

function snap(v: number) {
  return Math.round(v / GRID) * GRID;
}

function dist(a: [number, number], b: [number, number]) {
  const dx = a[0] - b[0];
  const dy = a[1] - b[1];
  return Math.sqrt(dx * dx + dy * dy);
}

/** Format a millimetre length for display without losing small values. */
function formatMm(value: number): string {
  const abs = Math.abs(value);
  if (abs >= 100) return value.toFixed(1);
  if (abs >= 10) return value.toFixed(2).replace(/\.?0+$/, '');
  return value.toFixed(3).replace(/\.?0+$/, '');
}

/** Persistent record of the last DXF import's unit decision and physical size. */
interface ImportRecord {
  name: string;
  unitNote: string;
  sourceUnit: string | null;
  assumed: boolean;
  sizeNote: string;
  segmentCount: number;
  warnings: string[];
}

function pointToSegDist(p: [number, number], a: [number, number], b: [number, number]) {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const len2 = dx * dx + dy * dy || 1;
  let t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2;
  t = Math.max(0, Math.min(1, t));
  return dist(p, [a[0] + t * dx, a[1] + t * dy]);
}

let nextId = 1;

interface EditableDimension {
  constraintId: string;
  label: string;
  value: number;
  refs: string[];
}

export const SketchEditor: React.FC = () => {
  const {
    bodyParts,
    setBodyParts,
    pendingSketchImport,
    consumeSketchImport,
    sketch: persistedSketch,
    setSketch: persistSketch,
  } = useProject();
  const { addEvent } = useSessionEvents();

  const [tool, setTool] = useState<SketchTool>('line');
  // Freehand entities (legacy mode).
  const [freeEntities, setFreeEntities] = useState<SketchEntityDto[]>([]);
  // Constrained sketch model (assignment 013).
  const [sketchModel, setSketchModel] = useState<SketchModel | null>(() => {
    if (!persistedSketch) return null;
    try {
      // Rehydrate as a SketchModel (same shape).
      const m = JSON.parse(JSON.stringify(persistedSketch)) as SketchModel;
      // Ensure solved state is reflected in parameters/points.
      if (m.constraints && m.constraints.length > 0) {
        solveSketchModel(m);
      }
      return m;
    } catch {
      return null;
    }
  });
  const [draft, setDraft] = useState<{
    start: [number, number];
    mid?: [number, number];
    end: [number, number];
    points?: [number, number][];
    stage?: number;
  } | null>(null);
  const [solveResult, setSolveResult] = useState<ModelSolveResult | null>(null);
  const [extrudeDist, setExtrudeDist] = useState(10);
  const [extrudeResult, setExtrudeResult] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [viewBox, setViewBox] = useState<SketchViewBox>({ x: 0, y: 0, w: BASE_W, h: BASE_H });
  const [spaceDown, setSpaceDown] = useState(false);
  const [dimensionText, setDimensionText] = useState<string | null>(null);
  const [importRecord, setImportRecord] = useState<ImportRecord | null>(null);
  // Freehand visual dimensions (legacy).
  const [freeDimensions, setFreeDimensions] = useState<Array<{

    id: number;
    p1: [number, number];
    p2: [number, number];
    length: number;
  }>>([]);
  const [editingDimId, setEditingDimId] = useState<string | null>(null);
  const [editingDimValue, setEditingDimValue] = useState<string>('');
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [conflictMessage, setConflictMessage] = useState<string | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const panRef = useRef<{ sx: number; sy: number; vx: number; vy: number } | null>(null);

  /**
   * Frame the sketch camera on the given model points (millimetres). Only the
   * viewBox changes — the geometry keeps its physical coordinates.
   */
  const frameSketch = useCallback((points: [number, number][]) => {
    setViewBox(fitViewBoxToExtents(sketchExtents(points), { width: BASE_W, height: BASE_H }));
  }, []);

  // Track the current model for project-open synchronization without treating
  // our own persistence write as an external restore.
  const sketchModelRef = useRef(sketchModel);
  sketchModelRef.current = sketchModel;
  const lastPersistedSketchRef = useRef(persistedSketch);

  useEffect(() => {
    if (!sketchModel) return;
    persistSketch(JSON.parse(JSON.stringify(sketchModel)));
  }, [sketchModel, persistSketch]);

  // ProjectContext replaces persistedSketch on open/new project. Rehydrate or
  // clear the editor only when that persisted value changes, not on our own
  // local edits (which are written back as a cloned object).
  useEffect(() => {
    if (persistedSketch === lastPersistedSketchRef.current) return;
    lastPersistedSketchRef.current = persistedSketch;
    if (JSON.stringify(persistedSketch) === JSON.stringify(sketchModelRef.current)) return;
    if (!persistedSketch) {
      setSketchModel(null);
      setSolveResult(null);
      setConflictMessage(null);
      return;
    }
    try {
      const model = JSON.parse(JSON.stringify(persistedSketch)) as SketchModel;
      const result = solveSketchModel(model);
      setSketchModel(model);
      setSolveResult(result);
      setConflictMessage(result.converged ? null : 'Resolve conflicting sketch constraints before creating a solid.');
    } catch {
      setSketchModel(null);
      setSolveResult(null);
      setConflictMessage('Saved sketch could not be restored; the project data is unchanged.');
    }
  }, [persistedSketch]);

  // DXF import handoff: a profile pushed by the file importer materialises
  // here as real, editable line segments (single-shot consume). The segments
  // are already millimetres at the authored drawing position — the camera is
  // fitted to them, never the other way round.
  useEffect(() => {
    if (!pendingSketchImport) return;
    const payload = consumeSketchImport();
    if (!payload) return;
    const segs = payload.segments.map((s) => ({
      id: nextId++,
      type: 'line' as const,
      p1: s.p1,
      p2: s.p2,
    }));
    // DXF import remains an unconstrained freehand profile; retain physical
    // unit and extent evidence while clearing any prior constrained plate.
    setSketchModel(null);
    persistSketch(null);
    setFreeEntities(segs);
    setFreeDimensions([]);
    setSolveResult(null);
    setConflictMessage(null);
    frameSketch(segs.flatMap(seg => [seg.p1, seg.p2]));
    const bounds = sketchBoundsMm(segs);
    const sizeNote = bounds
      ? `${formatMm(bounds.width)} × ${formatMm(bounds.height)} mm`
      : 'unknown size';
    setImportRecord({
      name: payload.name,
      unitNote: payload.unitNote ?? 'Units: not recorded',
      sourceUnit: payload.sourceUnit ?? null,
      assumed: /assumed/i.test(payload.unitNote ?? ''),
      sizeNote,
      segmentCount: segs.length,
      warnings: payload.warnings,
    });
    setDimensionText(
      `Imported ${payload.name}: ${segs.length} segments · ${sizeNote}` +
      (payload.unitNote ? ` · ${payload.unitNote}` : '') +
      (payload.warnings.length ? ` — ${payload.warnings.join('; ')}` : ''),
    );
  }, [pendingSketchImport, consumeSketchImport, frameSketch, persistSketch]);

  const screenToSvg = useCallback((clientX: number, clientY: number): [number, number] => {
    const svg = svgRef.current;
    if (!svg) return [0, 0];
    const pt = svg.createSVGPoint();
    pt.x = clientX;
    pt.y = clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm) return [0, 0];
    const local = pt.matrixTransform(ctm.inverse());
    return [local.x, local.y];
  }, []);

  const svgToSketch = useCallback((sx: number, sy: number): [number, number] => {
    const cx = BASE_W / 2;
    const cy = BASE_H / 2;
    return [(sx - cx) / PX_PER_MM, -(sy - cy) / PX_PER_MM];
  }, []);

  const sketchToSvg = useCallback((u: number, v: number): [number, number] => {
    const cx = BASE_W / 2;
    const cy = BASE_H / 2;
    return [cx + u * PX_PER_MM, cy - v * PX_PER_MM];
  }, []);

  const activeEntities: SketchEntityDto[] = useMemo(() => {
    if (sketchModel) {
      return sketchToExtrudableEntities(sketchModel) as SketchEntityDto[];
    }
    return freeEntities;
  }, [sketchModel, freeEntities]);

  const modelDimensions = useMemo<EditableDimension[]>(() => {
    if (!sketchModel) return [];
    return getDimensionConstraints(sketchModel).map((c) => ({
      constraintId: c.id,
      label: c.label ?? c.kind,
      value: c.value ?? 0,
      refs: c.refs,
    }));
  }, [sketchModel]);

  const profile = useMemo(() => (sketchModel ? measureSketchProfile(sketchModel) : null), [sketchModel]);

  const buildSketch = useCallback((): SketchDto => {
    if (sketchModel) {
      // Provide a flat entity view for the extrusion path, plus the full model.
      const flat = sketchToExtrudableEntities(sketchModel);
      return {
        units: 'mm',
        plane: { origin: [0, 0, 0], normal: [0, 0, 1] },
        entities: flat as SketchEntityDto[],
        constraints: sketchModel.constraints as unknown as Array<Record<string, unknown>>,
        dimensions: sketchModel.constraints
          .filter((c) => c.kind === 'distance' && c.value !== undefined)
          .map((c) => ({ type: 'distance', refs: c.refs, value: c.value, id: c.id, label: c.label })),
        // Carry the full model for the real solver path.
        // @ts-expect-error — extended payload for constrained solver
        model: sketchModel,
      };
    }
    return {
      units: 'mm',
      plane: { origin: [0, 0, 0], normal: [0, 0, 1] },
      entities: freeEntities,
      constraints: [],
      dimensions: freeDimensions.map(d => ({
        type: 'distance',
        p1: d.p1,
        p2: d.p2,
        value: d.length,
      })),
    };
  }, [sketchModel, freeEntities, freeDimensions]);

  const pointerToSketch = (e: React.MouseEvent | MouseEvent): [number, number] => {
    const [sx, sy] = screenToSvg(e.clientX, e.clientY);
    const [u, v] = svgToSketch(sx, sy);
    return [snap(u * PX_PER_MM) / PX_PER_MM, snap(v * PX_PER_MM) / PX_PER_MM];
  };

  const handleCreatePlate = () => {
    const model = createPlateSketch(100, 60);
    const result = solveSketchModel(model);
    setSketchModel(model);
    setFreeEntities([]);
    setFreeDimensions([]);
    setSolveResult(result);
    setConflictMessage(null);
    setStatusMessage('Created constrained plate 100 × 60 mm (origin + centerlines + width/height).');
    setExtrudeResult(null);
    setEditingDimId(null);
    addEvent('generate', 'Sketch: created constrained plate 100×60 mm', 'success');
  };

  const handleSolve = async () => {
    if (sketchModel) {
      setBusy(true);
      try {
        // Solve locally (authoritative, offline-first). The Python solver is the
        // reference implementation; this uses the same algorithm/constraints.
        const model = cloneSketch(sketchModel);
        const result = solveSketchModel(model);
        setSketchModel(model);
        setSolveResult(result);
        if (result.status === 'over_constrained') {
          setConflictMessage(`Over-constrained: ${result.conflicting_constraints.join(', ') || 'conflict detected'}`);
        } else {
          setConflictMessage(null);
        }
        setStatusMessage(formatSolveStatus(result));
      } finally {
        setBusy(false);
      }
      return;
    }
    // Legacy freehand solve.
    setBusy(true);
    const result = await solveSketch(buildSketch());
    if (result?.entities) setFreeEntities(result.entities as SketchEntityDto[]);
    setSolveResult({
      status: result?.solved ? 'fully_constrained' : 'under_constrained',
      converged: !!result?.solved,
      iterations: 0,
      max_residual: 0,
      dof: result?.dof ?? 0,
      residual_rank: 0,
      diagnostics: [],
      redundant_constraints: [],
      conflicting_constraints: [],
    });
    setBusy(false);
  };

  const handleEditDimension = (constraintId: string, nextValue: number) => {
    if (!sketchModel) return;
    if (!Number.isFinite(nextValue) || nextValue <= 0) {
      setConflictMessage('Dimension value must be a positive number (mm).');
      return;
    }
    const model = cloneSketch(sketchModel);
    const { result, rolledBack } = editDimension(model, constraintId, nextValue);
    setSketchModel(model);
    setSolveResult(result);
    setEditingDimId(null);
    if (rolledBack) {
      const conflict = result.conflicting_constraints.join(', ') || constraintId;
      setConflictMessage(
        `Rejected ${constraintId}=${nextValue} mm: conflicting dimension(s) [${conflict}]. Original valid sketch kept.`,
      );
      addEvent('generate', `Sketch: rejected conflicting dimension ${constraintId}=${nextValue}mm`, 'warning');
    } else {
      setConflictMessage(null);
      const p = measureSketchProfile(model);
      setStatusMessage(
        `Updated ${constraintId} → ${nextValue} mm. ` +
        `Profile: ${p.width?.toFixed(1) ?? '?'} × ${p.height?.toFixed(1) ?? '?'} mm. ${formatSolveStatus(result)}.`,
      );
      addEvent('generate', `Sketch: updated ${constraintId} to ${nextValue}mm`, 'success');
    }
  };

  const handleAddConflictingWidth = () => {
    // Explicit "conflict" demo action used for acceptance/verification.
    if (!sketchModel) return;
    // Try to add a second incompatible width on the top edge (p3-p4).
    // If the plate has named points p3/p4, use them; otherwise use the last two points.
    const refs = sketchModel.points['p3'] && sketchModel.points['p4'] ? ['p3', 'p4'] : null;
    if (!refs) {
      setConflictMessage('No top edge (p3,p4) found for conflict demo.');
      return;
    }
    const incompatible = 150; // mm, conflicts with 100/120 width
    const model = cloneSketch(sketchModel);
    const { constraintId, result, rolledBack } = addConstraintAndSolve(
      model,
      'distance',
      refs,
      { value: incompatible, label: 'width-conflict', id: 'dim_width_conflict' },
    );
    setSketchModel(model);
    setSolveResult(result);
    if (rolledBack) {
      setConflictMessage(
        `Conflicting dimension ${constraintId}=${incompatible} mm was identified [${result.conflicting_constraints.join(', ')}]. Original valid sketch remains usable.`,
      );
      addEvent('generate', `Sketch: conflicting dimension ${constraintId} identified; original sketch preserved`, 'warning');
    } else {
      setConflictMessage(null);
    }
  };

  const handleClearSketch = () => {
    setSketchModel(null);
    setFreeEntities([]);
    setFreeDimensions([]);
    setSolveResult(null);
    setConflictMessage(null);
    setStatusMessage('Sketch cleared.');
    setExtrudeResult(null);
    setEditingDimId(null);
    persistSketch(null);
  };

  const handleWheel = (e: React.WheelEvent<SVGSVGElement>) => {
    e.preventDefault();
    const factor = e.deltaY > 0 ? 1.12 : 1 / 1.12;
    const [mx, my] = screenToSvg(e.clientX, e.clientY);
    setViewBox(vb => {
      const nw = Math.min(BASE_W * 8, Math.max(BASE_W * 0.2, vb.w * factor));
      const nh = (nw / vb.w) * vb.h;
      const rx = (mx - vb.x) / vb.w;
      const ry = (my - vb.y) / vb.h;
      return {
        x: mx - rx * nw,
        y: my - ry * nh,
        w: nw,
        h: nh,
      };
    });
  };

  const beginPan = (e: React.MouseEvent) => {
    panRef.current = { sx: e.clientX, sy: e.clientY, vx: viewBox.x, vy: viewBox.y };
  };

  const handleMouseDown = (e: React.MouseEvent<SVGSVGElement>) => {
    const panTool = tool === 'pan' || spaceDown || e.button === 1 || e.button === 2;
    if (panTool) {
      e.preventDefault();
      beginPan(e);
    }
  };

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (panRef.current) {
      const svg = svgRef.current;
      if (!svg) return;
      const rect = svg.getBoundingClientRect();
      const scaleX = viewBox.w / rect.width;
      const scaleY = viewBox.h / rect.height;
      const dx = (e.clientX - panRef.current.sx) * scaleX;
      const dy = (e.clientY - panRef.current.sy) * scaleY;
      setViewBox(vb => ({
        ...vb,
        x: panRef.current!.vx - dx,
        y: panRef.current!.vy - dy,
      }));
      return;
    }

    if (!draft) return;
    const pt = pointerToSketch(e);
    setDraft(d => (d ? { ...d, end: pt } : null));
    if (tool === 'dimension' || tool === 'line' || tool === 'polyline') {
      const start = draft.start;
      setDimensionText(`${dist(start, pt).toFixed(1)} mm`);
    }
  };

  const handleMouseUp = () => {
    panRef.current = null;
  };

  const handleCanvasClick = (e: React.MouseEvent<SVGSVGElement>) => {
    if (panRef.current || e.button !== 0 || spaceDown || tool === 'pan') return;
    const pt = pointerToSketch(e);

    if (tool === 'trim') {
      // Trim works on freehand entities. On constrained model, trim is not supported (would break constraints).
      if (sketchModel) {
        setStatusMessage('Trim is disabled for constrained sketches (would break constraints).');
        return;
      }
      let bestId: number | null = null;
      let bestDist = 4; // mm
      for (const ent of freeEntities) {
        if (ent.type === 'line' && ent.p2) {
          const d = pointToSegDist(pt, ent.p1, ent.p2);
          if (d < bestDist) {
            bestDist = d;
            bestId = ent.id;
          }
        } else if (ent.type === 'circle' && ent.p2) {
          const r = dist(ent.p1, ent.p2);
          const d = Math.abs(dist(pt, ent.p1) - r);
          if (d < bestDist) {
            bestDist = d;
            bestId = ent.id;
          }
        } else if (ent.type === 'arc' && ent.p2 && ent.p3) {
          const r = dist(ent.p1, ent.p2);
          const d = Math.abs(dist(pt, ent.p1) - r);
          if (d < bestDist) {
            bestDist = d;
            bestId = ent.id;
          }
        }
      }
      if (bestId != null) {
        setFreeEntities(prev => prev.filter(ent => ent.id !== bestId));
        setDimensionText('Segment trimmed');
      }
      return;
    }

    if (tool === 'dimension') {
      // In constrained mode, clicking near a dimension constraint opens its editor.
      if (sketchModel) {
        // Find nearest dimension constraint by measuring distance from click to the constraint's segment.
        const dims = getDimensionConstraints(sketchModel);
        let best: { id: string; d: number } | null = null;
        for (const c of dims) {
          if (c.refs.length >= 2) {
            const p1 = sketchModel.points[c.refs[0]];
            const p2 = sketchModel.points[c.refs[1]];
            if (p1 && p2) {
              const d = pointToSegDist(pt, [p1.x, p1.y], [p2.x, p2.y]);
              if (!best || d < best.d) best = { id: c.id, d };
            }
          }
        }
        if (best && best.d < 15) {
          const c = dims.find(x => x.id === best!.id);
          if (c) {
            setEditingDimId(c.id);
            setEditingDimValue(String(c.value ?? ''));
            setStatusMessage(`Editing ${c.label ?? c.id} (${c.id}) — enter new value in mm.`);
            return;
          }
        }
        setStatusMessage('Click near a dimension (width/height) to edit it.');
        return;
      }
      // Freehand visual dimension.
      if (!draft) {
        setDraft({ start: pt, end: pt });
      } else {
        const length = dist(draft.start, pt);
        setFreeDimensions(prev => [
          ...prev,
          { id: nextId++, p1: draft.start, p2: pt, length },
        ]);
        setDimensionText(`${length.toFixed(1)} mm`);
        setDraft(null);
      }
      return;
    }

    // Drawing tools create freehand entities (and leave constrained mode intact? No - drawing into a constrained model would be confusing).
    // If a constrained model is active, freehand drawing is allowed but we keep it separate:
    // we switch to freehand mode when the user draws. To avoid accidental loss, require explicit clear.
    if (sketchModel && (tool === 'line' || tool === 'polyline' || tool === 'rectangle' || tool === 'circle' || tool === 'arc')) {
      // Start a fresh freehand sketch (detach from constrained model) — but preserve by asking via status.
      // Better: auto-detach but keep model in persistence until replaced.
      setStatusMessage('Freehand drawing started — constrained plate cleared. Use "Plate 100×60" to recreate it.');
      setSketchModel(null);
      persistSketch(null);
      setSolveResult(null);
      setConflictMessage(null);
    }

    if (tool === 'line') {
      if (!draft) {
        setDraft({ start: pt, end: pt });
      } else {
        setFreeEntities(prev => [...prev, { id: nextId++, type: 'line', p1: draft.start, p2: pt }]);
        setDimensionText(`${dist(draft.start, pt).toFixed(1)} mm`);
        setDraft(null);
      }
      return;
    }

    if (tool === 'polyline') {
      if (!draft) {
        setDraft({ start: pt, end: pt, points: [pt] });
      } else {
        const points = [...(draft.points ?? [draft.start]), pt];
        if (e.detail === 2 || (points.length > 1 && dist(pt, points[0]) < 2)) {
          const segs: SketchEntityDto[] = [];
          for (let i = 0; i < points.length - 1; i++) {
            segs.push({ id: nextId++, type: 'line', p1: points[i], p2: points[i + 1] });
          }
          if (dist(pt, points[0]) < 2 && points.length > 2) {
            segs.push({ id: nextId++, type: 'line', p1: points[points.length - 1], p2: points[0] });
          }
          setFreeEntities(prev => [...prev, ...segs]);
          setDraft(null);
          setDimensionText(`Polyline ${segs.length} segs`);
        } else {
          setDraft({ start: pt, end: pt, points });
        }
      }
      return;
    }

    if (tool === 'rectangle') {
      if (!draft) {
        setDraft({ start: pt, end: pt });
      } else {
        const [x1, y1] = draft.start;
        const [x2, y2] = pt;
        const lines: SketchEntityDto[] = [
          { id: nextId++, type: 'line', p1: [x1, y1], p2: [x2, y1] },
          { id: nextId++, type: 'line', p1: [x2, y1], p2: [x2, y2] },
          { id: nextId++, type: 'line', p1: [x2, y2], p2: [x1, y2] },
          { id: nextId++, type: 'line', p1: [x1, y2], p2: [x1, y1] },
        ];
        setFreeEntities(prev => [...prev, ...lines]);
        setDraft(null);
      }
      return;
    }

    if (tool === 'circle') {
      if (!draft) {
        setDraft({ start: pt, end: pt });
      } else {
        const r = dist(draft.start, pt);
        if (r > 0.5) {
          setFreeEntities(prev => [...prev, {
            id: nextId++,
            type: 'circle',
            p1: draft.start,
            p2: [draft.start[0] + r, draft.start[1]],
          }]);
          setDimensionText(`⌀ ${(r * 2).toFixed(1)} mm`);
        }
        setDraft(null);
      }
      return;
    }

    if (tool === 'arc') {
      if (!draft) {
        setDraft({ start: pt, end: pt, stage: 0 });
      } else if ((draft.stage ?? 0) === 0) {
        setDraft({ start: draft.start, mid: pt, end: pt, stage: 1 });
      } else {
        const center = draft.start;
        const p2 = draft.mid ?? draft.end;
        setFreeEntities(prev => [...prev, {
          id: nextId++,
          type: 'arc',
          p1: center,
          p2,
          p3: pt,
        }]);
        setDimensionText(`R ${dist(center, p2).toFixed(1)} mm`);
        setDraft(null);
      }
    }
  };

  const addConstraint = (type: string) => {
    // Legacy freehand constraint button (kept for UI continuity).
    if (sketchModel) {
      // For constrained model, offer to add a centerline constraint note.
      if (type === 'horizontal' || type === 'vertical') {
        setStatusMessage(`Constrained model: ${type} constraints are already explicit on rectangle edges (see constraints list).`);
      } else {
        setStatusMessage(`Constrained model: use dimension edit or the plate preset for stable constraints.`);
      }
      return;
    }
    if (freeEntities.length < 1) return;
    // no-op placeholder in legacy mode (solver was fake anyway)
    setSolveResult(null);
    setStatusMessage(`Legacy sketch: ${type} constraint noted (use Plate 100×60 for real constraints).`);
  };

  const runExtrude = async () => {
    const sketch = buildSketch();
    const extrusion = createSketchExtrusion(sketch, extrudeDist);
    if (!extrusion) {
      setExtrudeResult({ error: sketchModel
        ? 'Check the sketch constraints and closed profile before extruding.'
        : 'Draw a closed line profile or a circle before extruding.' });
      return;
    }

    setBusy(true);
    try {
      const result = await extrudeSketch(sketch, extrudeDist / 1000);
      if (!result || result.ok === false) {
        extrusion.geometry.dispose();
        setExtrudeResult({
          error: typeof result?.error === 'string' ? result.error : 'The extrusion could not be created.',
        });
        return;
      }
      const measuredVolume = result.volume_m3;
      if (typeof measuredVolume !== 'number' || !Number.isFinite(measuredVolume) || measuredVolume <= 0) {
        extrusion.geometry.dispose();
        setExtrudeResult({ error: 'The selected extrusion engine returned no valid volume.' });
        return;
      }

      // Scene units are metres (STEP imports scale mm→m at import) — bake the
      // same conversion here so a 100mm profile is 0.1 scene units, not 100.
      extrusion.geometry.scale(0.001, 0.001, 0.001);
      extrusion.geometry.computeBoundingBox();
      const bounds = extrusion.geometry.boundingBox;
      if (!bounds) {
        extrusion.geometry.dispose();
        setExtrudeResult({ error: 'The extrusion did not produce usable geometry.' });
        return;
      }

      const size = new THREE.Vector3();
      bounds.getSize(size);
      const name = `Sketch Extrusion ${bodyParts.length + 1}`;
      const part: SceneObject = {
        id: `sketch_extrusion_${Date.now()}`,
        lengthUnit: 'm',
        name,
        type: 'custom',
        position: { x: 0, y: 0, z: 0 },
        size: { x: size.x, y: size.y, z: size.z },
        customGeometry: extrusion.geometry,
      };
      setBodyParts(previous => [...previous, part]);
      setExtrudeResult({
        ...result,
        volume_m3: measuredVolume,
        createdPart: name,
      });
      addEvent('generate', `Extruded sketch → ${name}`, 'success');
    } catch (error) {
      extrusion.geometry.dispose();
      setExtrudeResult({
        error: error instanceof Error ? error.message : 'The extrusion could not be created.',
      });
    } finally {
      setBusy(false);
    }
  };

  const runRevolve = () => {
    const sketch = buildSketch();
    const rev = createSketchRevolution(sketch, 64);
    if (!rev) {
      setExtrudeResult({
        error: 'Revolve needs a closed line profile (draw right of the vertical axis through origin).',
      });
      return;
    }
    rev.geometry.scale(0.001, 0.001, 0.001); // mm sketch → m scene (matches STEP imports)
    rev.geometry.computeBoundingBox();
    const bounds = rev.geometry.boundingBox;
    if (!bounds) {
      rev.geometry.dispose();
      setExtrudeResult({ error: 'The revolution did not produce usable geometry.' });
      return;
    }
    const size = new THREE.Vector3();
    bounds.getSize(size);
    const name = `Sketch Revolution ${bodyParts.length + 1}`;
    const part: SceneObject = {
      id: `sketch_revolution_${Date.now()}`,
      lengthUnit: 'm',
      name,
      type: 'custom',
      position: { x: 0, y: 0, z: 0 },
      size: { x: size.x, y: size.y, z: size.z },
      customGeometry: rev.geometry,
      bendAngle: 0,
    };
    setBodyParts(previous => [...previous, part]);
    setExtrudeResult({
      ok: true,
      volume_m3: rev.volumeM3,
      createdPart: name,
      error: rev.warnings.length ? rev.warnings.join('; ') : undefined,
    });
    addEvent(
      'generate',
      `Revolve → ${name} (${64} radial segments)${rev.warnings.length ? ', warnings emitted' : ''}`,
      rev.warnings.length ? 'warning' : 'success',
    );
  };

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setDraft(null);
        setDimensionText(null);
        setEditingDimId(null);
      }
      if (e.code === 'Space') {
        e.preventDefault();
        setSpaceDown(true);
      }
      if (e.key === 'Enter' && tool === 'polyline' && draft?.points && draft.points.length > 1) {
        const points = draft.points;
        const segs: SketchEntityDto[] = [];
        for (let i = 0; i < points.length - 1; i++) {
          segs.push({ id: nextId++, type: 'line', p1: points[i], p2: points[i + 1] });
        }
        setFreeEntities(prev => [...prev, ...segs]);
        setDraft(null);
      }
    };
    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === 'Space') setSpaceDown(false);
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
    };
  }, [tool, draft]);

  const arcPath = (center: [number, number], pStart: [number, number], pEnd: [number, number]) => {
    const r = dist(center, pStart);
    const [sx, sy] = sketchToSvg(pStart[0], pStart[1]);
    const [ex, ey] = sketchToSvg(pEnd[0], pEnd[1]);
    const a0 = Math.atan2(pStart[1] - center[1], pStart[0] - center[0]);
    const a1 = Math.atan2(pEnd[1] - center[1], pEnd[0] - center[0]);
    let delta = a1 - a0;
    while (delta <= -Math.PI) delta += Math.PI * 2;
    while (delta > Math.PI) delta -= Math.PI * 2;
    const large = Math.abs(delta) > Math.PI ? 1 : 0;
    const sweep = delta < 0 ? 1 : 0; // SVG y is flipped via sketch mapping
    return `M ${sx} ${sy} A ${r * PX_PER_MM} ${r * PX_PER_MM} 0 ${large} ${sweep} ${ex} ${ey}`;
  };

  const renderEntity = (ent: SketchEntityDto) => {
    if (ent.type === 'line' && ent.p2) {
      const [x1, y1] = sketchToSvg(ent.p1[0], ent.p1[1]);
      const [x2, y2] = sketchToSvg(ent.p2[0], ent.p2[1]);
      return (
        <line key={ent.id} x1={x1} y1={y1} x2={x2} y2={y2}
          stroke="#00d4ff" strokeWidth={2} vectorEffect="non-scaling-stroke" />
      );
    }
    if (ent.type === 'circle' && ent.p2) {
      const [cx, cy] = sketchToSvg(ent.p1[0], ent.p1[1]);
      const r = dist(ent.p1, ent.p2) * PX_PER_MM;
      return (
        <circle key={ent.id} cx={cx} cy={cy} r={r} fill="none" stroke="#9d4edd"
          strokeWidth={2} vectorEffect="non-scaling-stroke" />
      );
    }
    if (ent.type === 'arc' && ent.p2 && ent.p3) {
      return (
        <path key={ent.id} d={arcPath(ent.p1, ent.p2, ent.p3)} fill="none"
          stroke="#f59e0b" strokeWidth={2} vectorEffect="non-scaling-stroke" />
      );
    }
    return null;
  };

  const renderModelConstruction = () => {
    if (!sketchModel) return null;
    return sketchModel.entities
      .filter((e) => e.construction)
      .map((e) => {
        if (e.kind !== 'line') return null;
        const a = sketchModel.points[e.points[0]];
        const b = sketchModel.points[e.points[1]];
        if (!a || !b) return null;
        // Draw centerline as an infinite-ish visual (clipped to view) in orange dash.
        const [x1, y1] = sketchToSvg(a.x, a.y);
        const [x2, y2] = sketchToSvg(b.x, b.y);
        return (
          <line key={`cl-${e.id}`} x1={x1} y1={y1} x2={x2} y2={y2}
            stroke="#f97316" strokeWidth={1} strokeDasharray="10 4 2 4"
            vectorEffect="non-scaling-stroke" opacity={0.7} />
        );
      });
  };

  const renderModelPoints = () => {
    if (!sketchModel) return null;
    return Object.values(sketchModel.points)
      .filter((p) => !p.construction)
      .map((p) => {
        const [x, y] = sketchToSvg(p.x, p.y);
        const isAnchor = !!sketchModel.anchors[p.id] || p.fixed;
        return (
          <g key={`pt-${p.id}`}>
            <circle cx={x} cy={y} r={3.5}
              fill={isAnchor ? '#22c55e' : '#e2e8f0'}
              stroke={isAnchor ? '#16a34a' : '#94a3b8'}
              strokeWidth={1} vectorEffect="non-scaling-stroke" />
            <text x={x + 5} y={y - 5} fill={isAnchor ? '#22c55e' : '#94a3b8'}
              fontSize={8} className="font-mono">{p.id}</text>
          </g>
        );
      });
  };

  const renderModelDimensions = () => {
    if (!sketchModel) return null;
    return modelDimensions.map((d) => {
      const a = sketchModel.points[d.refs[0]];
      const b = sketchModel.points[d.refs[1]];
      if (!a || !b) return null;
      const [x1, y1] = sketchToSvg(a.x, a.y);
      const [x2, y2] = sketchToSvg(b.x, b.y);
      const mx = (x1 + x2) / 2;
      const my = (y1 + y2) / 2;
      // Offset label slightly outward from the rectangle.
      const isWidth = d.label === 'width';
      const ox = isWidth ? 0 : 18;
      const oy = isWidth ? 18 : 0;
      const isConflicting = (solveResult?.conflicting_constraints ?? []).includes(d.constraintId);
      const color = isConflicting ? '#ef4444' : '#22c55e';
      const active = editingDimId === d.constraintId;
      return (
        <g key={`mdim-${d.constraintId}`}
          onClick={(ev) => { ev.stopPropagation(); setEditingDimId(d.constraintId); setEditingDimValue(String(d.value)); }}
          style={{ cursor: 'pointer' }}>
          <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={color} strokeWidth={1}
            strokeDasharray="4 2" vectorEffect="non-scaling-stroke" />
          <rect x={mx + ox - 28} y={my + oy - 12} width={56} height={16} rx={3}
            fill={active ? '#14532d' : '#0b1a12'} stroke={color} strokeWidth={0.8} opacity={0.95} />
          <text x={mx + ox} y={my + oy} fill={color} fontSize={9} textAnchor="middle"
            className="font-mono" dominantBaseline="middle">
            {d.label}: {d.value.toFixed(1)}
          </text>
        </g>
      );
    });
  };

  const tools: Array<[SketchTool, React.ComponentType<{ size?: number }>, string]> = [
    ['select', MousePointer2, 'Select'],
    ['line', Minus, 'Line'],
    ['polyline', Spline, 'Poly'],
    ['rectangle', Square, 'Rect'],
    ['circle', Circle, 'Circle'],
    ['arc', CircleDot, 'Arc'],
    ['dimension', Ruler, 'Dim'],
    ['trim', Scissors, 'Trim'],
    ['pan', Move, 'Pan'],
  ];

  const dofLabel = solveResult?.dof ?? (sketchModel ? '—' : '—');
  const statusLabel = sketchModel ? formatSolveStatus(solveResult) : (solveResult?.converged ? 'yes' : '—');

  return (
    <div className="h-full flex bg-forge-black">
      <div className="w-[240px] border-r border-forge-border bg-forge-dark/90 p-3 flex flex-col gap-3 flex-shrink-0 overflow-y-auto">
        <div className="text-[9px] font-bold tracking-widest text-forge-accent">SKETCH TOOLS</div>
        <div className="grid grid-cols-2 gap-1.5">
          {tools.map(([id, Icon, label]) => (
            <button
              key={id}
              onClick={() => { setTool(id); setDraft(null); }}
              className={`flex flex-col items-center gap-0.5 p-2 rounded border text-[8px] font-mono transition-colors
                ${tool === id
                  ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/50'
                  : 'bg-forge-surface/30 text-forge-text-muted border-forge-border/50 hover:text-forge-text'}`}
            >
              <Icon size={14} />
              {label}
            </button>
          ))}
        </div>

        <div className="text-[9px] font-bold tracking-widest text-forge-text-muted mt-1">CONSTRAINED PLATE</div>
        <button
          onClick={handleCreatePlate}
          className="flex items-center justify-center gap-1.5 py-2 rounded bg-forge-green/15 text-forge-green border border-forge-green/40 text-[9px] font-bold font-mono hover:bg-forge-green/25"
          title="Create a 100×60 mm plate sketch with origin, centerline, width and height constraints"
        >
          <Crosshair size={12} /> PLATE 100 × 60 mm
        </button>
        <div className="text-[7px] text-forge-text-muted leading-relaxed">
          Creates a rectangle with origin (fixed), horizontal/vertical centerlines (symmetric),
          width and height dimensions. Edit dimensions to resize.
        </div>

                {sketchModel && (
          <div className="flex flex-col gap-1.5">
            <div className="text-[9px] font-bold tracking-widest text-forge-text-muted mt-1">DIMENSIONS (mm)</div>
            {modelDimensions.map((d) => {
              const isConflicting = (solveResult?.conflicting_constraints ?? []).includes(d.constraintId);
              const isEditing = editingDimId === d.constraintId;
              return (
                <div key={d.constraintId} className={`rounded border px-2 py-1.5 ${isConflicting ? 'border-red-500/60 bg-red-500/10' : 'border-forge-border/50 bg-forge-surface/20'}`}>
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-[8px] font-mono text-forge-text truncate">
                        <span className={isConflicting ? 'text-red-400' : 'text-forge-accent'}>{d.label}</span>
                        <span className="text-forge-text-muted"> · {d.constraintId}</span>
                      </div>
                      <div className="text-[7px] text-forge-text-muted font-mono">
                        refs: [{d.refs.join(', ')}]
                      </div>
                    </div>
                    {!isEditing ? (
                      <button
                        className="text-[9px] font-mono px-1.5 py-0.5 rounded border border-forge-border/60 hover:border-forge-accent/60 text-forge-text"
                        onClick={() => { setEditingDimId(d.constraintId); setEditingDimValue(String(d.value)); }}
                        title="Edit dimension"
                      >
                        {d.value.toFixed(1)}
                      </button>
                    ) : null}
                  </div>
                  {isEditing && (
                    <div className="mt-1.5 flex items-center gap-1">
                      <input
                        type="number"
                        step="0.1"
                        min="0.1"
                        value={editingDimValue}
                        onChange={(e) => setEditingDimValue(e.target.value)}
                        className="flex-1 min-w-0 bg-forge-black border border-forge-border rounded px-1.5 py-0.5 text-[9px] font-mono text-forge-text"
                        aria-label={`${d.label} value (mm)`}
                      />
                      <button
                        className="px-1.5 py-0.5 rounded bg-forge-accent/20 text-forge-accent border border-forge-accent/40 text-[8px] font-mono"
                        onClick={() => handleEditDimension(d.constraintId, parseFloat(editingDimValue))}
                      >
                        Set
                      </button>
                      <button
                        className="px-1.5 py-0.5 rounded border border-forge-border/50 text-[8px] font-mono text-forge-text-muted"
                        onClick={() => setEditingDimId(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  )}
                </div>
              );
            })}

            <div className="text-[9px] font-bold tracking-widest text-forge-text-muted mt-2">CONSTRAINTS</div>
            <div className="max-h-40 overflow-y-auto flex flex-col gap-1 pr-0.5">
              {/* Origin (fixed anchors) */}
              {Object.entries(sketchModel.anchors).map(([pid, xy]) => (
                <div key={`anchor-${pid}`} className="text-[7px] font-mono px-1.5 py-1 rounded border border-forge-border/40 bg-forge-surface/10 text-forge-text-muted">
                  <span className="text-forge-green">origin/fix</span> · {pid} @ ({xy[0].toFixed(1)}, {xy[1].toFixed(1)}) mm
                </div>
              ))}
              {sketchModel.constraints.map((c) => {
                const isConflicting = (solveResult?.conflicting_constraints ?? []).includes(c.id);
                const isRedundant = (solveResult?.redundant_constraints ?? []).includes(c.id);
                return (
                  <div key={c.id}
                    className={`text-[7px] font-mono px-1.5 py-1 rounded border ${
                      isConflicting ? 'border-red-500/60 bg-red-500/10 text-red-300'
                      : isRedundant ? 'border-yellow-500/40 bg-yellow-500/5 text-yellow-300'
                      : 'border-forge-border/40 bg-forge-surface/10 text-forge-text-muted'
                    }`}>
                    <span className={isConflicting ? 'text-red-400' : c.kind === 'symmetric' ? 'text-orange-300' : 'text-forge-accent'}>
                      {c.label ?? c.kind}
                    </span>
                    <span className="text-forge-text-muted"> · {c.id} · {c.kind}</span>
                    {c.value !== undefined && <span> = {c.value.toFixed(1)} mm</span>}
                    <div className="text-[6px] opacity-70">refs: [{c.refs.join(', ')}]</div>
                  </div>
                );
              })}
            </div>

            <button
              onClick={handleAddConflictingWidth}
              className="flex items-center justify-center gap-1.5 py-1.5 rounded bg-red-500/10 text-red-300 border border-red-500/30 text-[8px] font-mono hover:bg-red-500/20"
              title="Add a second incompatible width dimension (demonstrates conflict detection)"
            >
              <AlertTriangle size={10} /> Add conflicting width (demo)
            </button>
          </div>
        )}

        {!sketchModel && (
          <>
            <div className="text-[9px] font-bold tracking-widest text-forge-text-muted mt-2">CONSTRAINTS (legacy)</div>
            <div className="flex flex-col gap-1">
              <button onClick={() => addConstraint('horizontal')}
                className="flex items-center gap-1.5 px-2 py-1 rounded text-[8px] font-mono bg-forge-surface/30 border border-forge-border/50 hover:border-forge-accent/40">
                <AlignHorizontalJustifyCenter size={10} /> Horizontal
              </button>
              <button onClick={() => addConstraint('vertical')}
                className="flex items-center gap-1.5 px-2 py-1 rounded text-[8px] font-mono bg-forge-surface/30 border border-forge-border/50 hover:border-forge-accent/40">
                <AlignVerticalJustifyCenter size={10} /> Vertical
              </button>
              <button onClick={() => addConstraint('coincident')}
                className="flex items-center gap-1.5 px-2 py-1 rounded text-[8px] font-mono bg-forge-surface/30 border border-forge-border/50 hover:border-forge-accent/40">
                <Link2 size={10} /> Coincident
              </button>
            </div>
          </>
        )}

        <div className="mt-auto flex flex-col gap-2 pt-2">
          <button
            onClick={() => {
              const points = activeEntities.flatMap(ent => {
                const pts: [number, number][] = [ent.p1];
                if (ent.p2) pts.push(ent.p2);
                if (ent.p3) pts.push(ent.p3);
                return pts;
              });
              frameSketch(points);
            }}
            disabled={activeEntities.length === 0}
            title="Fit the view to the physical sketch extents (geometry is never rescaled)"
            className="flex items-center justify-center gap-1.5 py-1.5 rounded bg-forge-surface/40 text-forge-text-muted border border-forge-border/50 text-[8px] font-mono disabled:opacity-40"
          >
            <Ruler size={10} /> FIT VIEW
          </button>
          <button onClick={handleSolve} disabled={busy || (activeEntities.length === 0 && !sketchModel)}
            className="flex items-center justify-center gap-1.5 py-2 rounded bg-forge-accent/20 text-forge-accent border border-forge-accent/50 text-[9px] font-bold font-mono disabled:opacity-40">
            <Play size={12} /> SOLVE SKETCH
          </button>
          <button onClick={handleClearSketch}
            className="flex items-center justify-center gap-1.5 py-1.5 rounded bg-forge-surface/20 text-forge-text-muted border border-forge-border/50 text-[8px] font-mono hover:text-forge-text">
            Clear sketch
          </button>
          <div className="flex items-center gap-2">
            <label className="text-[8px] font-mono text-forge-text-muted">Extrude mm</label>
            <input type="number" aria-label="Extrusion depth (mm)" value={extrudeDist} onChange={e => setExtrudeDist(+e.target.value)}
              className="flex-1 bg-forge-black border border-forge-border rounded px-1.5 py-0.5 text-[9px] font-mono text-forge-text" />
          </div>
          <button onClick={runExtrude} disabled={busy || (activeEntities.length === 0 && !sketchModel)}
            title="Prism the closed profile straight up by the given distance (works offline)"
            className="flex items-center justify-center gap-1.5 py-2 rounded bg-forge-purple/20 text-forge-purple border border-forge-purple/50 text-[9px] font-bold font-mono disabled:opacity-40">
            <Layers size={12} /> EXTRUDE
          </button>
          <button onClick={runRevolve} disabled={busy || (activeEntities.length === 0 && !sketchModel)}
            title="Spin the largest closed profile around the vertical axis (lathe-style, offline engine)"
            className="flex items-center justify-center gap-1.5 py-2 rounded bg-forge-teal/20 text-forge-teal border border-forge-teal/50 text-[9px] font-bold font-mono disabled:opacity-40">
            <RotateCw size={12} /> REVOLVE
          </button>
        </div>
      </div>

      <div className="flex-1 flex flex-col min-w-0">
        <div className="min-h-8 border-b border-forge-border bg-forge-dark/60 px-3 py-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[8px] font-mono text-forge-text-muted">
          <span>Entities: {activeEntities.length}</span>
          <span data-testid="sketch-units">Units: mm</span>
          {importRecord && (
            <span
              data-testid="sketch-import-record"
              className={importRecord.assumed ? 'text-forge-amber' : 'text-forge-text-muted'}
              title={`${importRecord.unitNote}${importRecord.warnings.length ? ` · ${importRecord.warnings.join('; ')}` : ''}`}
            >
              {importRecord.name}: {importRecord.sizeNote}
              {importRecord.assumed ? ' (unit assumed)' : ''}
            </span>
          )}
          <span>DOF: <span className={solveResult?.dof === 0 ? 'text-forge-green' : 'text-yellow-400'}>{dofLabel}</span></span>
          <span>Status: <span className={
            solveResult?.status === 'fully_constrained' ? 'text-forge-green'
            : solveResult?.status === 'over_constrained' ? 'text-red-400'
            : 'text-yellow-400'
          }>{statusLabel}</span></span>
          {profile && (
            <span data-testid="sketch-profile" className="text-forge-cyan">
              Profile: {profile.width?.toFixed(1) ?? '?'} × {profile.height?.toFixed(1) ?? '?'} mm
            </span>
          )}
          {dimensionText && <span className="text-forge-accent">Dim: {dimensionText}</span>}
          {extrudeResult?.volume_m3 != null && (
            <span className="text-forge-green">Volume: {(extrudeResult.volume_m3 as number * 1e9).toFixed(1)} mm³</span>
          )}
          {typeof extrudeResult?.createdPart === 'string' && (
            <span className="text-forge-green">Created: {extrudeResult.createdPart}</span>
          )}
          <span className="ml-auto">Wheel zoom · MMB/RMB/Space+drag pan · Dim tool: click dimension to edit</span>
        </div>

        {(conflictMessage || statusMessage) && (
          <div className={`px-3 py-1.5 text-[8px] font-mono border-b border-forge-border flex items-start gap-2 ${
            conflictMessage ? 'bg-red-500/10 text-red-300' : 'bg-forge-green/5 text-forge-green'
          }`}>
            {conflictMessage ? <AlertTriangle size={12} className="mt-0.5 flex-shrink-0" /> : <CheckCircle2 size={12} className="mt-0.5 flex-shrink-0" />}
            <span>{conflictMessage ?? statusMessage}</span>
          </div>
        )}
        {typeof extrudeResult?.error === 'string' && (
          <div role="alert" className="px-3 py-1.5 text-[8px] font-mono border-b border-forge-border bg-red-500/10 text-red-300">
            {extrudeResult.error}
          </div>
        )}

        <div className="flex-1 overflow-hidden p-2 bg-[#0a0e14]">
          <svg
            ref={svgRef}
            viewBox={`${viewBox.x} ${viewBox.y} ${viewBox.w} ${viewBox.h}`}
            className={`w-full h-full border border-forge-border/50 rounded bg-forge-black ${
              tool === 'pan' || spaceDown ? 'cursor-grab' : 'cursor-crosshair'
            }`}
            onClick={handleCanvasClick}
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
            onWheel={handleWheel}
            onContextMenu={e => e.preventDefault()}
          >
            {Array.from({ length: Math.ceil(BASE_W / (GRID * PX_PER_MM)) + 1 }).map((_, i) => (
              <line key={`v${i}`} x1={i * GRID * PX_PER_MM} y1={0} x2={i * GRID * PX_PER_MM} y2={BASE_H}
                stroke="#1a2332" strokeWidth={0.5} />
            ))}
            {Array.from({ length: Math.ceil(BASE_H / (GRID * PX_PER_MM)) + 1 }).map((_, i) => (
              <line key={`h${i}`} x1={0} y1={i * GRID * PX_PER_MM} x2={BASE_W} y2={i * GRID * PX_PER_MM}
                stroke="#1a2332" strokeWidth={0.5} />
            ))}
            <line x1={0} y1={BASE_H / 2} x2={BASE_W} y2={BASE_H / 2} stroke="#334155" strokeWidth={1} />
            <line x1={BASE_W / 2} y1={0} x2={BASE_W / 2} y2={BASE_H} stroke="#334155" strokeWidth={1} />

            {/* Construction geometry (centerlines) */}
            {renderModelConstruction()}

            {/* Entities */}
            {activeEntities.map(renderEntity)}

            {/* Constrained sketch points */}
            {renderModelPoints()}

            {/* Constrained dimensions */}
            {renderModelDimensions()}

            {/* Freehand visual dimensions (legacy) */}
            {!sketchModel && freeDimensions.map(d => {
              const [x1, y1] = sketchToSvg(d.p1[0], d.p1[1]);
              const [x2, y2] = sketchToSvg(d.p2[0], d.p2[1]);
              const mx = (x1 + x2) / 2;
              const my = (y1 + y2) / 2;
              return (
                <g key={`dim-${d.id}`}>
                  <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#22c55e" strokeWidth={1}
                    strokeDasharray="3 2" vectorEffect="non-scaling-stroke" />
                  <text x={mx} y={my - 4} fill="#22c55e" fontSize={10} textAnchor="middle"
                    className="font-mono">{d.length.toFixed(1)}</text>
                </g>
              );
            })}

            {draft && (tool === 'line' || tool === 'dimension') && (
              <line
                x1={sketchToSvg(draft.start[0], draft.start[1])[0]}
                y1={sketchToSvg(draft.start[0], draft.start[1])[1]}
                x2={sketchToSvg(draft.end[0], draft.end[1])[0]}
                y2={sketchToSvg(draft.end[0], draft.end[1])[1]}
                stroke="#00d4ff" strokeWidth={1} strokeDasharray="4 4" opacity={0.6}
                vectorEffect="non-scaling-stroke"
              />
            )}
            {draft && tool === 'polyline' && draft.points && (
              <>
                {draft.points.map((p, i) => {
                  if (i === 0) return null;
                  const a = draft.points![i - 1];
                  const [x1, y1] = sketchToSvg(a[0], a[1]);
                  const [x2, y2] = sketchToSvg(p[0], p[1]);
                  return <line key={`pp${i}`} x1={x1} y1={y1} x2={x2} y2={y2}
                    stroke="#00d4ff" strokeWidth={1} opacity={0.7} vectorEffect="non-scaling-stroke" />;
                })}
                <line
                  x1={sketchToSvg(draft.start[0], draft.start[1])[0]}
                  y1={sketchToSvg(draft.start[0], draft.start[1])[1]}
                  x2={sketchToSvg(draft.end[0], draft.end[1])[0]}
                  y2={sketchToSvg(draft.end[0], draft.end[1])[1]}
                  stroke="#00d4ff" strokeWidth={1} strokeDasharray="4 4" opacity={0.6}
                  vectorEffect="non-scaling-stroke"
                />
              </>
            )}
            {draft && tool === 'rectangle' && (
              <rect
                x={Math.min(sketchToSvg(draft.start[0], draft.start[1])[0], sketchToSvg(draft.end[0], draft.end[1])[0])}
                y={Math.min(sketchToSvg(draft.start[0], draft.start[1])[1], sketchToSvg(draft.end[0], draft.end[1])[1])}
                width={Math.abs(sketchToSvg(draft.end[0], draft.end[1])[0] - sketchToSvg(draft.start[0], draft.start[1])[0])}
                height={Math.abs(sketchToSvg(draft.end[0], draft.end[1])[1] - sketchToSvg(draft.start[0], draft.start[1])[1])}
                fill="none" stroke="#00d4ff" strokeWidth={1} strokeDasharray="4 4" opacity={0.6}
                vectorEffect="non-scaling-stroke"
              />
            )}
            {draft && tool === 'circle' && (() => {
              const [cx, cy] = sketchToSvg(draft.start[0], draft.start[1]);
              const r = dist(draft.start, draft.end) * PX_PER_MM;
              return <circle cx={cx} cy={cy} r={r} fill="none" stroke="#9d4edd" strokeWidth={1}
                strokeDasharray="4 4" opacity={0.6} vectorEffect="non-scaling-stroke" />;
            })()}
            {draft && tool === 'arc' && (() => {
              if ((draft.stage ?? 0) === 0) {
                const [cx, cy] = sketchToSvg(draft.start[0], draft.start[1]);
                const r = dist(draft.start, draft.end) * PX_PER_MM;
                return <circle cx={cx} cy={cy} r={r} fill="none" stroke="#f59e0b" strokeWidth={1}
                  strokeDasharray="4 4" opacity={0.6} vectorEffect="non-scaling-stroke" />;
              }
              const mid = draft.mid ?? draft.end;
              return (
                <path d={arcPath(draft.start, mid, draft.end)} fill="none" stroke="#f59e0b"
                  strokeWidth={1} strokeDasharray="4 4" opacity={0.6} vectorEffect="non-scaling-stroke" />
              );
            })()}
          </svg>
        </div>
      </div>
    </div>
  );
};
