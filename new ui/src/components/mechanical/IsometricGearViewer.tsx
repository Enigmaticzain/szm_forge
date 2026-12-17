/**
 * IsometricGearViewer — Interactive compound gear-train visualisation.
 *
 * An SVG-based isometric assembly viewer that renders inside the
 * MechanicalWorkspace. Based on the Anatomy skill's rendering patterns:
 * - Isometric projection (45° azimuth, 30° elevation)
 * - Four-tone shading with accent highlight
 * - True 3D volume on gears and shafts via cylindrical side facets
 * - Multi-tier compound mounting eliminating co-planar gear collisions
 * - Animated gear rotation driven by kinematics with external mesh direction reversal
 * - Half-pitch meshing phase alignment so teeth mesh into gaps
 * - Click-to-select with property readout
 * - Explode / collapse assembly view with axis alignment guides
 * - Keyboard & pointer interaction with input-guarding
 * - Accessible ARIA labels and prefers-reduced-motion support
 *
 * The gear train is the compound 5-gear, 3-shaft, 6:1 reduction from
 * the reference demo, adapted to SZM Forge's UI conventions.
 */
import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import {
  DEFAULT_GEAR_TRAIN,
  computeReduction,
  gearAngle,
  gearPositions,
  shaftAngles,
  shaftRPMs,
  type GearDef,
  type GearTrainModel,
} from './gearTrainModel';
import {
  createCamera,
  cylinderFacets,
  depthOf,
  gearPath,
  isoCirclePath,
  PALETTE,
  project,
  shaftPaths,
} from './isoEngine';
import { Play, Pause, RotateCcw, Maximize2, Minimize2, Info } from 'lucide-react';

// ── Constants ──────────────────────────────────────────────────

const SVG_W = 800;
const SVG_H = 500;
const DEFAULT_INPUT_RPM = 120;
const MAX_PREVIEW_RPM = 120;
const PREVIEW_FRAME_INTERVAL_MS = 1000 / 24;
const GEAR_THICKNESS = 11;      // model units
const SHAFT_RADIUS = 6;
const BED_HEIGHT = 10;
const TIER_HEIGHT = 18;         // vertical spacing between gear tiers

/** Resolve the vertical mounting tier of a gear (0 = lowest stage). */
export function getGearTier(gear: GearDef): number {
  return gear.tier ?? (gear.shaft === 0 ? 0 : gear.shaft === 1 && gear.radius === 32 ? 1 : gear.shaft === 2 && gear.radius === 32 ? 2 : gear.shaft === 2 ? 1 : 0);
}

/** Calculate vertical base Z for a gear based on its tier and explode state */
export function getGearZ(gear: GearDef, exploded: boolean): number {
  const tier = getGearTier(gear);
  const baseZ = BED_HEIGHT + 6 + tier * TIER_HEIGHT;
  return exploded ? baseZ + tier * 32 : baseZ;
}

/**
 * Painter's order for gears viewed from above (positive elevation).
 * Tiers occupy disjoint horizontal Z bands, so no lower-tier gear can occlude
 * a higher-tier gear (e.g. G4 on tier 1 overhangs G2 on tier 0 in XY).
 * Sort by tier ascending first, then by projected center depth descending.
 */
export function sortGearDrawOrder(
  model: GearTrainModel,
  positions: Array<{ x: number; y: number }>,
  centerOffsetX: number,
  cam: ReturnType<typeof createCamera>,
  exploded: boolean,
): number[] {
  return model.gears
    .map((gear, index) => {
      const zBase = getGearZ(gear, exploded);
      return {
        index,
        tier: getGearTier(gear),
        depth: depthOf(positions[index].x + centerOffsetX, positions[index].y, zBase + GEAR_THICKNESS / 2, cam),
      };
    })
    .sort((a, b) => (a.tier - b.tier) || (b.depth - a.depth))
    .map(entry => entry.index);
}

/**
 * Render rotation angle for a gear so external meshes align tooth-into-gap at
 * the contact point along +X / -X. `gearPath` places roots at `k * 2*pi/N` and
 * tooth tips at `(k + 0.5) * 2*pi/N`. For even-tooth driven gears, angle `pi`
 * sits on a root so `gearAngle`'s `+pi/N` shift brings a tooth tip into the
 * driver's root. For odd-tooth driven gears, `pi` already sits on a tooth tip
 * (`N/2` is half-integer), so the unshifted shaft angle meshes tooth-into-gap.
 */
export function meshedGearAngle(model: GearTrainModel, gearIndex: number, angles: number[]): number {
  const gear = model.gears[gearIndex];
  const isDriven = model.meshes.some(mesh => mesh.to === gearIndex);
  if (isDriven && gear.teeth % 2 === 1) {
    return angles[gear.shaft];
  }
  return gearAngle(model, gearIndex, angles);
}

function formatRatio(value: number): string {
  return Number(value.toFixed(3)).toString();
}

function formatSignedRpm(value: number): string {
  const clean = value === 0 ? 0 : value;
  const fixed = Math.abs(clean).toFixed(1);
  if (clean > 0) return `+${fixed}`;
  if (clean < 0) return `-${fixed}`;
  return '0.0';
}

// ── Component ──────────────────────────────────────────────────

interface Props {
  model?: GearTrainModel;
  inputRpm?: number | null;
  startPaused?: boolean;
  /** Optional pinned baseline rendered as a dashed reference alongside `model`. */
  baselineModel?: GearTrainModel | null;
  /** When true, forces playback paused and shows an explicit invalid-preview banner. */
  previewInvalid?: boolean;
  /** Optional explanation shown when `previewInvalid` is true. */
  previewError?: string | null;
  /** Optional controlled playback state so parent controls stay synchronized. */
  playing?: boolean;
  onPlayingChange?: (playing: boolean) => void;
  /** Increment to reset the shared input shaft phase to 0 from the parent. */
  resetSignal?: number;
}

export const IsometricGearViewer: React.FC<Props> = ({
  model = DEFAULT_GEAR_TRAIN,
  inputRpm = DEFAULT_INPUT_RPM,
  startPaused = false,
  baselineModel = null,
  previewInvalid = false,
  previewError = null,
  playing: controlledPlaying,
  onPlayingChange,
  resetSignal = 0,
}) => {
  const uid = useId().replace(/:/g, '');
  const bedHaloId = `bed-halo-${uid}`;
  const glowId = `glow-${uid}`;

  // Respect prefers-reduced-motion initially and on changes
  const [internalPlaying, setInternalPlaying] = useState<boolean>(() => {
    if (startPaused || previewInvalid) return false;
    if (typeof window !== 'undefined' && window.matchMedia) {
      return !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    }
    return true;
  });

  const isControlled = controlledPlaying !== undefined;
  const playing = previewInvalid ? false : (isControlled ? controlledPlaying : internalPlaying);
  const playingRef = useRef(playing);
  playingRef.current = playing;
  const onPlayingChangeRef = useRef(onPlayingChange);
  onPlayingChangeRef.current = onPlayingChange;

  const setPlaying = useCallback((next: boolean | ((prev: boolean) => boolean)) => {
    const resolved = typeof next === 'function' ? next(playingRef.current) : next;
    const clamped = previewInvalid ? false : resolved;
    if (!isControlled) setInternalPlaying(clamped);
    onPlayingChangeRef.current?.(clamped);
  }, [isControlled, previewInvalid]);

  const [speed, setSpeed] = useState(1);
  const [exploded, setExploded] = useState(false);
  const [selectedGear, setSelectedGear] = useState<number | null>(null);
  const [inputAngle, setInputAngle] = useState(0);
  const rafRef = useRef<number>(0);
  const lastTimeRef = useRef<number>(0);
  const svgRef = useRef<SVGSVGElement>(null);
  const lastResetSignalRef = useRef(resetSignal);

  useEffect(() => {
    if (previewInvalid) {
      if (!isControlled) setInternalPlaying(false);
      if (controlledPlaying) onPlayingChangeRef.current?.(false);
    }
  }, [previewInvalid, isControlled, controlledPlaying]);

  useEffect(() => {
    if (resetSignal !== lastResetSignalRef.current) {
      lastResetSignalRef.current = resetSignal;
      setInputAngle(0);
      lastTimeRef.current = 0;
    }
  }, [resetSignal]);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (mq.matches && playingRef.current) setPlaying(false);

    const handler = (e: MediaQueryListEvent) => {
      if (e.matches) setPlaying(false);
    };
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, [setPlaying]);

  // Camera (Anatomy dimetric / isometric convention)
  const cam = useMemo(() => createCamera({
    width: SVG_W,
    height: SVG_H,
    scale: 1.4,
    azimuth: 45,
    elevation: 30,
  }), []);

  const activeModel = previewInvalid && baselineModel ? baselineModel : model;
  const comparing = baselineModel !== null && !previewInvalid;
  const reduction = useMemo(() => computeReduction(activeModel), [activeModel]);
  const baselineReduction = useMemo(
    () => (baselineModel ? computeReduction(baselineModel) : null),
    [baselineModel],
  );

  // Gear positions (2D layout, then projected)
  const positions = useMemo(() => gearPositions(activeModel), [activeModel]);
  const baselinePositions = useMemo(
    () => (baselineModel ? gearPositions(baselineModel) : null),
    [baselineModel],
  );

  // Anchor centering to the pinned baseline during comparison so unchanged shafts
  // (G1, G2/G3) remain stationary while previewing different G4 tooth counts.
  const centerOffsetX = useMemo(() => {
    const anchor = baselinePositions ?? positions;
    const xs = anchor.map(p => p.x);
    return -(Math.min(...xs) + Math.max(...xs)) / 2;
  }, [baselinePositions, positions]);

  const bedPositions = useMemo(
    () => (comparing && baselinePositions ? [...baselinePositions, ...positions] : positions),
    [comparing, baselinePositions, positions],
  );

  // Shaft angles, direction signs (Chrono convention), & unsigned RPMs
  const angles = useMemo(() => shaftAngles(activeModel, inputAngle), [activeModel, inputAngle]);
  const baselineAngles = useMemo(
    () => (comparing && baselineModel ? shaftAngles(baselineModel, inputAngle) : null),
    [comparing, baselineModel, inputAngle],
  );
  const unitSigns = useMemo(
    () => shaftAngles(activeModel, 1).map((a): 1 | -1 => (a < 0 ? -1 : 1)),
    [activeModel],
  );
  const rpms = useMemo(() => inputRpm === null ? null : shaftRPMs(activeModel, inputRpm), [activeModel, inputRpm]);
  const baselineRpms = useMemo(
    () => (comparing && baselineModel && inputRpm !== null ? shaftRPMs(baselineModel, inputRpm) : null),
    [comparing, baselineModel, inputRpm],
  );

  const comparisonChanged = useMemo(() => {
    if (!comparing || !baselineModel || !baselinePositions) return false;
    return baselineModel.gears.some((bGear, index) => {
      const cGear = activeModel.gears[index];
      const cPos = positions[index];
      return !cGear || !cPos || cGear.teeth !== bGear.teeth || cPos.x !== baselinePositions[index].x;
    });
  }, [comparing, baselineModel, baselinePositions, activeModel, positions]);

  // Animation loop
  useEffect(() => {
    if (!playing || !inputRpm || previewInvalid) return;
    lastTimeRef.current = 0;
    const omega = (Math.min(inputRpm, MAX_PREVIEW_RPM) / 60) * 2 * Math.PI * speed;
    const tick = (now: number) => {
      if (lastTimeRef.current === 0) lastTimeRef.current = now;
      const elapsed = now - lastTimeRef.current;
      if (elapsed >= PREVIEW_FRAME_INTERVAL_MS) {
        lastTimeRef.current = now;
        setInputAngle(prev => prev + omega * Math.min(elapsed, 100) / 1000);
      }
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafRef.current);
  }, [playing, speed, inputRpm, previewInvalid]);

  // Keyboard navigation (with form input guard)
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const target = e.target;
      if (e.defaultPrevented || (target instanceof Element
        && target.closest('input, textarea, select, button, [role="button"], [contenteditable]'))) {
        return;
      }

      if (e.key === ' ') {
        e.preventDefault();
        if (!previewInvalid) setPlaying(p => !p);
      }
      if (e.key === 'ArrowRight') setSpeed(s => Math.min(s + 0.5, 5));
      if (e.key === 'ArrowLeft') setSpeed(s => Math.max(s - 0.5, 0.1));
      if (e.key === 'r' || e.key === 'R') { setInputAngle(0); lastTimeRef.current = 0; }
      if (e.key === 'e' || e.key === 'E') setExploded(v => !v);
      if (e.key === 'Escape') setSelectedGear(null);
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [previewInvalid, setPlaying]);

  // Shaft info and heights for realistic mechanical mounting
  const uniqueShaftData = useMemo(() => {
    const shaftMap = new Map<number, { shaft: number; x: number; y: number; maxZ: number }>();
    activeModel.gears.forEach((gear, idx) => {
      const pos = positions[idx];
      const gearTop = getGearZ(gear, exploded) + GEAR_THICKNESS;
      const existing = shaftMap.get(gear.shaft);
      if (!existing) {
        shaftMap.set(gear.shaft, {
          shaft: gear.shaft,
          x: pos.x + centerOffsetX,
          y: pos.y,
          maxZ: gearTop + 6,
        });
      } else {
        if (gearTop + 6 > existing.maxZ) {
          existing.maxZ = gearTop + 6;
        }
      }
    });
    return Array.from(shaftMap.values()).sort((a, b) => {
      return depthOf(b.x, b.y, b.maxZ / 2, cam) - depthOf(a.x, a.y, a.maxZ / 2, cam);
    });
  }, [activeModel, positions, centerOffsetX, cam, exploded]);

  // Sort gears by tier ascending first, then 3D center depth descending (far first)
  const sortedIndices = useMemo(
    () => sortGearDrawOrder(activeModel, positions, centerOffsetX, cam, exploded),
    [activeModel, positions, centerOffsetX, cam, exploded],
  );

  const handleGearClick = useCallback((idx: number) => {
    setSelectedGear(prev => prev === idx ? null : idx);
  }, []);

  const selectedInfo = selectedGear !== null ? activeModel.gears[selectedGear] : null;
  const selectedRPM = selectedGear !== null && selectedInfo ? rpms?.[selectedInfo.shaft] : undefined;
  const selectedSign = selectedGear !== null && selectedInfo ? unitSigns[selectedInfo.shaft] : 1;

  return (
    <div className="w-full h-full flex flex-col bg-forge-dark/50 relative overflow-hidden">
      {/* Top bar */}
      <div
        className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 border-b border-forge-border/30 bg-forge-dark/80 z-10 shrink-0"
        style={{ padding: '6px 12px' }}
      >
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-[10px] font-bold tracking-widest text-forge-accent font-mono">
            COMPOUND GEAR TRAIN · {formatRatio(reduction)}:1 REDUCTION
          </span>
          <span className="text-[9px] text-forge-text-muted font-mono">
            {activeModel.gears.length} gears · {uniqueShaftData.length} shafts · {activeModel.directionNote}
          </span>
          {previewInvalid && (
            <span
              className="rounded border border-forge-red/50 bg-forge-red/15 text-[9px] font-mono font-semibold text-forge-red"
              style={{ padding: '2px 6px' }}
            >
              PREVIEW INVALID · PAUSED
            </span>
          )}
          {comparing && baselineReduction !== null && (
            <span
              className={`rounded border text-[9px] font-mono font-semibold ${
                comparisonChanged
                  ? 'border-sky-400/50 bg-sky-400/15 text-sky-300'
                  : 'border-forge-border bg-forge-black/50 text-forge-text-muted'
              }`}
              style={{ padding: '2px 6px' }}
            >
              {comparisonChanged
                ? `BASE ${formatRatio(baselineReduction)}:1 · PREVIEW (UNSAVED)`
                : `BASE ${formatRatio(baselineReduction)}:1 · MATCHES BASELINE`}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setExploded(v => !v)}
            className={`p-1.5 rounded border transition-colors ${
              exploded
                ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/40'
                : 'text-forge-text-muted border-forge-border hover:text-forge-text'
            }`}
            style={{ padding: '4px' }}
            title={exploded ? 'Collapse assembly (E)' : 'Explode assembly (E)'}
            aria-pressed={exploded}
          >
            {exploded ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
          </button>
          <button
            type="button"
            onClick={() => { setInputAngle(0); lastTimeRef.current = 0; }}
            className="p-1.5 rounded border border-forge-border text-forge-text-muted hover:text-forge-text transition-colors"
            style={{ padding: '4px' }}
            title="Reset rotation (R)"
          >
            <RotateCcw size={14} />
          </button>
          <button
            type="button"
            disabled={previewInvalid}
            onClick={() => setPlaying(p => !p)}
            className={`p-1.5 rounded border transition-colors ${
              previewInvalid
                ? 'cursor-not-allowed opacity-40 text-forge-text-muted border-forge-border'
                : playing
                ? 'bg-forge-green/20 text-forge-green border-forge-green/40'
                : 'text-forge-text-muted border-forge-border hover:text-forge-text'
            }`}
            style={{ padding: '4px' }}
            title={previewInvalid ? 'Playback paused while preview tooth count is invalid' : playing ? 'Pause (Space)' : 'Play (Space)'}
            aria-pressed={playing}
          >
            {playing ? <Pause size={14} /> : <Play size={14} />}
          </button>
        </div>
      </div>

      {/* SVG viewport */}
      <div className="flex-1 min-h-0 relative overflow-hidden">
        {previewInvalid && (
          <div
            role="status"
            className="absolute top-3 left-1/2 -translate-x-1/2 z-20 rounded border border-forge-red/60 bg-forge-dark/95 text-[11px] font-mono text-forge-red shadow-lg whitespace-nowrap"
            style={{ padding: '6px 12px' }}
          >
            Preview paused — {previewError ?? 'enter a valid output tooth count.'} Baseline unchanged.
          </div>
        )}
        <svg
          ref={svgRef}
          viewBox={`0 0 ${SVG_W} ${SVG_H}`}
          className="w-full h-full"
          style={{ background: '#141416' }}
          role="img"
          aria-label="Interactive compound gear train — isometric assembly view"
        >
          <defs>
            <radialGradient id={bedHaloId} cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#000000" stopOpacity="0.5" />
              <stop offset="60%" stopColor="#000000" stopOpacity="0.2" />
              <stop offset="100%" stopColor="#000000" stopOpacity="0" />
            </radialGradient>
            <filter id={glowId}>
              <feGaussianBlur stdDeviation="2" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Machine bed (base plate with feet, ticks & machined bearing mounts) */}
          <MachineBase
            cam={cam}
            positions={positions}
            bedPositions={bedPositions}
            centerOffsetX={centerOffsetX}
            bedHaloId={bedHaloId}
          />

          {/* Exploded alignment centerlines along shaft axes */}
          {exploded && uniqueShaftData.map((shaft, sIdx) => {
            const [b0x, b0y] = project(shaft.x, 0, BED_HEIGHT, cam);
            const [b1x, b1y] = project(shaft.x, 0, shaft.maxZ, cam);
            return (
              <line
                key={`shaft-axis-${sIdx}`}
                x1={b0x.toFixed(1)}
                y1={b0y.toFixed(1)}
                x2={b1x.toFixed(1)}
                y2={b1y.toFixed(1)}
                stroke={PALETTE.accent}
                strokeWidth="1"
                strokeDasharray="4 3"
                opacity="0.45"
              />
            );
          })}

          {/* Shaft cylinders */}
          {uniqueShaftData.map((shaft, sIdx) => {
            const isShaftSelected = selectedGear !== null && activeModel.gears[selectedGear]?.shaft === shaft.shaft;
            return (
              <ShaftElement
                key={`shaft-${sIdx}`}
                cx={shaft.x}
                cy={shaft.y}
                z0={BED_HEIGHT}
                z1={shaft.maxZ}
                cam={cam}
                highlighted={isShaftSelected}
              />
            );
          })}

          {/* Gears in tier-first painter's order */}
          {sortedIndices.map(idx => {
            const gear = activeModel.gears[idx];
            const pos = positions[idx];
            const gx = pos.x + centerOffsetX;
            const gy = pos.y;
            const angle = meshedGearAngle(activeModel, idx, angles);
            const shaftAngle = angles[gear.shaft];
            const zBase = getGearZ(gear, exploded);
            const isSelected = selectedGear === idx;
            const isCompared = Boolean(
              comparing && baselineModel && baselineModel.gears[idx] && baselineModel.gears[idx].teeth !== gear.teeth,
            );

            return (
              <g
                key={idx}
                style={{ cursor: 'pointer' }}
                onClick={() => handleGearClick(idx)}
                role="button"
                aria-label={`Gear ${gear.label}: ${gear.teeth} teeth, radius ${gear.radius}`}
                tabIndex={0}
                onKeyDown={e => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    handleGearClick(idx);
                  }
                }}
              >
                {/* 3D Gear disc with four-tone shaded cylindrical side facets */}
                <GearDisc
                  gear={gear}
                  gx={gx}
                  gy={gy}
                  angle={angle}
                  shaftAngle={shaftAngle}
                  showPhaseMarker={comparing}
                  compared={isCompared}
                  zBase={zBase}
                  cam={cam}
                  selected={isSelected}
                />
              </g>
            );
          })}

          {/* Pinned baseline ghost overlay for displaced/resized gears during comparison */}
          {comparing && comparisonChanged && baselineModel && baselinePositions && baselineAngles && (
            <BaselineGhostOverlay
              baselineModel={baselineModel}
              baselinePositions={baselinePositions}
              baselineAngles={baselineAngles}
              activeModel={activeModel}
              activePositions={positions}
              centerOffsetX={centerOffsetX}
              exploded={exploded}
              cam={cam}
            />
          )}

          {/* Shaft direction badges when comparing (Chrono sign convention) */}
          {comparing && uniqueShaftData.map(shaft => {
            const sign = unitSigns[shaft.shaft] ?? 1;
            const [tx, ty] = project(shaft.x, shaft.y, shaft.maxZ + 22, cam);
            const label = `S${shaft.shaft + 1} ${sign < 0 ? '- REV' : '+ FWD'}`;
            const color = sign < 0 ? '#fbbf24' : '#34d399';
            const pillW = 54;
            const pillH = 14;
            return (
              <g key={`dir-badge-${shaft.shaft}`} style={{ pointerEvents: 'none' }}>
                <rect
                  x={(tx - pillW / 2).toFixed(1)}
                  y={(ty - pillH + 3).toFixed(1)}
                  width={pillW}
                  height={pillH}
                  rx="3"
                  fill="rgba(14, 14, 18, 0.88)"
                  stroke={color}
                  strokeWidth="0.7"
                  strokeOpacity="0.7"
                />
                <text
                  x={tx.toFixed(1)}
                  y={ty.toFixed(1)}
                  textAnchor="middle"
                  fontSize="8.5"
                  fontFamily="monospace"
                  fontWeight="bold"
                  fill={color}
                >
                  {label}
                </text>
              </g>
            );
          })}

          {/* Selection highlight ring */}
          {selectedGear !== null && selectedInfo && (() => {
            const selZ = getGearZ(selectedInfo, exploded) + GEAR_THICKNESS / 2;
            const [scx, scy] = project(positions[selectedGear].x + centerOffsetX, 0, selZ, cam);
            return (
              <circle
                cx={scx}
                cy={scy}
                r={selectedInfo.radius * cam.scale + 10}
                fill="none"
                stroke={PALETTE.accent}
                strokeWidth="1.5"
                strokeDasharray="4 3"
                opacity="0.7"
                filter={`url(#${glowId})`}
              />
            );
          })()}

          {/* Card: fig label & live readout */}
          <CardOverlay
            playing={playing}
            rpms={rpms}
            reduction={reduction}
            baselineReduction={comparing ? baselineReduction : null}
            comparisonChanged={comparisonChanged}
            previewInvalid={previewInvalid}
          />
        </svg>

        {/* Property panel overlay */}
        {selectedInfo && (
          <div className="absolute top-4 right-4 w-56 bg-forge-dark/95 border border-forge-border/50 rounded-lg shadow-xl p-3 z-20 backdrop-blur-sm">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[10px] font-bold tracking-widest text-forge-accent font-mono">
                {selectedInfo.label}
              </span>
              <button
                onClick={() => setSelectedGear(null)}
                className="text-forge-text-muted hover:text-forge-red text-xs"
                aria-label="Close properties"
              >
                ✕
              </button>
            </div>
            <div className="space-y-1.5 text-[10px] font-mono">
              <div className="flex justify-between">
                <span className="text-forge-text-muted">Teeth</span>
                <span className="text-forge-text">{selectedInfo.teeth}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-forge-text-muted">Pitch Radius</span>
                <span className="text-forge-text">{selectedInfo.radius} mm</span>
              </div>
              <div className="flex justify-between">
                <span className="text-forge-text-muted">Shaft</span>
                <span className="text-forge-text">#{selectedInfo.shaft + 1}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-forge-text-muted">Tier</span>
                <span className="text-forge-text">Tier #{((selectedInfo.tier ?? 0) + 1)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-forge-text-muted">Speed</span>
                <span className="text-forge-green">{selectedRPM === undefined ? 'Unavailable' : `${selectedRPM.toFixed(1)} RPM`}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-forge-text-muted">Direction</span>
                <span className={selectedSign < 0 ? 'text-amber-300' : 'text-forge-green'}>
                  {selectedSign < 0 ? 'Reversed (-)' : 'Same as input (+)'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-forge-text-muted">Module</span>
                <span className="text-forge-text">
                  {(2 * selectedInfo.radius / selectedInfo.teeth).toFixed(2)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-forge-text-muted">Circ. Pitch</span>
                <span className="text-forge-text">
                  {(Math.PI * 2 * selectedInfo.radius / selectedInfo.teeth).toFixed(2)} mm
                </span>
              </div>
              {selectedInfo.highlight && (
                <div className="mt-1.5 pt-1.5 border-t border-forge-border/30">
                  <span className="text-forge-accent text-[9px]">★ Compound junction gear</span>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Bottom readout bar */}
      <div
        className="flex flex-wrap items-center justify-between gap-2 px-4 py-1.5 border-t border-forge-border/30 bg-forge-dark/80 z-10 shrink-0"
        style={{ padding: '5px 12px' }}
      >
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-1.5">
            <Info size={10} className="text-forge-text-muted" />
            <span className="text-[9px] font-mono text-forge-text-muted">
              Click gear to inspect · Space to pause · ←→ speed · E explode · R reset
            </span>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <span className="text-[9px] font-mono text-forge-text-muted">
            PLAYBACK: {speed.toFixed(1)}×
          </span>
          {previewInvalid ? (
            <span className="text-[9px] font-mono text-forge-red">
              Preview paused — invalid output tooth count
            </span>
          ) : comparing ? (
            rpms ? (
              <>
                <span className="text-[9px] font-mono text-forge-green">
                  {`INPUT: ${formatSignedRpm(unitSigns[0] * rpms[0])} RPM`}
                </span>
                {rpms.length >= 3 && (
                  <span className="text-[9px] font-mono text-amber-300">
                    {`MID: ${formatSignedRpm(unitSigns[1] * rpms[1])} RPM${unitSigns[1] < 0 ? ' (REV)' : ''}`}
                  </span>
                )}
                <span className="text-[9px] font-mono text-sky-300">
                  {baselineRpms && comparisonChanged
                    ? `OUTPUT: ${formatSignedRpm(unitSigns[rpms.length - 1] * rpms[rpms.length - 1])} RPM (BASE ${formatSignedRpm(unitSigns[baselineRpms.length - 1] * baselineRpms[baselineRpms.length - 1])})`
                    : `OUTPUT: ${formatSignedRpm(unitSigns[rpms.length - 1] * rpms[rpms.length - 1])} RPM`}
                </span>
              </>
            ) : (
              <span className="text-[9px] font-mono text-forge-green">Operating speed unavailable</span>
            )
          ) : (
            <>
              <span className="text-[9px] font-mono text-forge-green">
                {rpms ? `INPUT: ${rpms[0].toFixed(1)} RPM` : 'Operating speed unavailable'}
              </span>
              <span className="text-[9px] font-mono text-forge-accent">
                {rpms && `OUTPUT: ${rpms[rpms.length - 1].toFixed(1)} RPM`}
              </span>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

// ── Sub-components ─────────────────────────────────────────────

/** Machine bed / base plate with Anatomy craft recipe */
const MachineBase: React.FC<{
  cam: ReturnType<typeof createCamera>;
  positions: Array<{ x: number; y: number }>;
  bedPositions: Array<{ x: number; y: number }>;
  centerOffsetX: number;
  bedHaloId: string;
}> = React.memo(({ cam, positions, bedPositions, centerOffsetX, bedHaloId }) => {
  const xs = bedPositions.map(p => p.x + centerOffsetX);
  const minX = Math.min(...xs) - 45;
  const maxX = Math.max(...xs) + 45;
  const bedD = 80;

  // Bed top face (at BED_HEIGHT)
  const topCorners = [
    [minX, -bedD / 2, BED_HEIGHT],
    [maxX, -bedD / 2, BED_HEIGHT],
    [maxX, bedD / 2, BED_HEIGHT],
    [minX, bedD / 2, BED_HEIGHT],
  ] as const;

  const topPath = topCorners
    .map(([x, y, z], i) => {
      const [sx, sy] = project(x, y, z, cam);
      return `${i === 0 ? 'M' : 'L'} ${sx.toFixed(1)},${sy.toFixed(1)}`;
    })
    .join(' ') + ' Z';

  // Front face
  const frontCorners = [
    [minX, bedD / 2, BED_HEIGHT],
    [maxX, bedD / 2, BED_HEIGHT],
    [maxX, bedD / 2, 0],
    [minX, bedD / 2, 0],
  ] as const;

  const frontPath = frontCorners
    .map(([x, y, z], i) => {
      const [sx, sy] = project(x, y, z, cam);
      return `${i === 0 ? 'M' : 'L'} ${sx.toFixed(1)},${sy.toFixed(1)}`;
    })
    .join(' ') + ' Z';

  // Right face
  const rightCorners = [
    [maxX, -bedD / 2, BED_HEIGHT],
    [maxX, bedD / 2, BED_HEIGHT],
    [maxX, bedD / 2, 0],
    [maxX, -bedD / 2, 0],
  ] as const;

  const rightPath = rightCorners
    .map(([x, y, z], i) => {
      const [sx, sy] = project(x, y, z, cam);
      return `${i === 0 ? 'M' : 'L'} ${sx.toFixed(1)},${sy.toFixed(1)}`;
    })
    .join(' ') + ' Z';

  // Inset groove on top
  const grooveInset = 5;
  const grooveCorners = [
    [minX + grooveInset, -bedD / 2 + grooveInset, BED_HEIGHT + 0.1],
    [maxX - grooveInset, -bedD / 2 + grooveInset, BED_HEIGHT + 0.1],
    [maxX - grooveInset, bedD / 2 - grooveInset, BED_HEIGHT + 0.1],
    [minX + grooveInset, bedD / 2 - grooveInset, BED_HEIGHT + 0.1],
  ] as const;

  const groovePath = grooveCorners
    .map(([x, y, z], i) => {
      const [sx, sy] = project(x, y, z, cam);
      return `${i === 0 ? 'M' : 'L'} ${sx.toFixed(1)},${sy.toFixed(1)}`;
    })
    .join(' ') + ' Z';

  // Drop shadow halo underneath plate
  const [haloLeft, haloTop] = project(minX - 10, bedD / 2 + 10, -2, cam);
  const [haloRight, haloBottom] = project(maxX + 10, -bedD / 2 - 10, -2, cam);

  // Calibration tick marks along the front top edge
  const ticks: React.ReactElement[] = [];
  const tickStep = 15;
  for (let x = minX + 15; x <= maxX - 15; x += tickStep) {
    const isMajor = Math.round((x - minX) / tickStep) % 2 === 0;
    const tickLen = isMajor ? 4 : 2.5;
    const [t0x, t0y] = project(x, bedD / 2, BED_HEIGHT + 0.2, cam);
    const [t1x, t1y] = project(x, bedD / 2 - tickLen, BED_HEIGHT + 0.2, cam);
    ticks.push(
      <line
        key={`tick-${x}`}
        x1={t0x.toFixed(1)}
        y1={t0y.toFixed(1)}
        x2={t1x.toFixed(1)}
        y2={t1y.toFixed(1)}
        stroke={isMajor ? '#9ca3af' : '#6b7280'}
        strokeWidth={isMajor ? '0.8' : '0.5'}
      />
    );
  }

  // Unique shaft X coordinates
  const uniqueShaftXs = Array.from(new Set(positions.map(p => p.x + centerOffsetX)));

  return (
    <g aria-label="Machine bed">
      {/* Soft ground shadow underneath */}
      <ellipse
        cx={(haloLeft + haloRight) / 2}
        cy={(haloTop + haloBottom) / 2 + 15}
        rx={Math.abs(haloRight - haloLeft) * 0.55}
        ry={25}
        fill={`url(#${bedHaloId})`}
      />

      {/* Base plate faces with four-tone tones */}
      <path d={rightPath} fill="#23262b" stroke="#181a1d" strokeWidth="0.6" />
      <path d={frontPath} fill="#2f333a" stroke="#1c1e22" strokeWidth="0.6" />
      <path d={topPath} fill="#424750" stroke="#25282e" strokeWidth="0.6" />

      {/* Inset perimeter groove */}
      <path d={groovePath} fill="none" stroke="#2a2e35" strokeWidth="0.6" />

      {/* Front edge calibration ticks */}
      {ticks}

      {/* Machined concentric bearing mounts under each shaft */}
      {uniqueShaftXs.map((sxVal, i) => {
        const [sx, sy] = project(sxVal, 0, BED_HEIGHT + 0.2, cam);
        const outerR = (SHAFT_RADIUS + 7) * cam.scale;
        const innerR = (SHAFT_RADIUS + 3) * cam.scale;
        return (
          <g key={`bearing-mount-${i}`} aria-label={`Shaft #${i + 1} bearing mount`}>
            {/* Outer flange ring */}
            <circle cx={sx} cy={sy} r={outerR} fill="#353940" stroke="#1f2227" strokeWidth="0.6" />
            {/* Inner bushing ring */}
            <circle cx={sx} cy={sy} r={innerR} fill="#4f545d" stroke="#2b2f36" strokeWidth="0.5" />
            {/* Retention ring */}
            <circle cx={sx} cy={sy} r={SHAFT_RADIUS * cam.scale + 1} fill="#1a1c20" stroke="#333" strokeWidth="0.5" />
            {/* 4 fastener dots */}
            {[0, 90, 180, 270].map(deg => {
              const rad = (deg * Math.PI) / 180;
              const fx = sx + (outerR - 2.5) * Math.cos(rad);
              const fy = sy + (outerR - 2.5) * Math.sin(rad) * 0.6;
              return <circle key={`bolt-${deg}`} cx={fx} cy={fy} r={0.8} fill="#9ca3af" />;
            })}
          </g>
        );
      })}
    </g>
  );
});
MachineBase.displayName = 'MachineBase';

/** Individual gear disc with 3D cylindrical side facets & four-tone shading */
const GearDisc: React.FC<{
  gear: GearDef;
  gx: number;
  gy: number;
  angle: number;
  shaftAngle: number;
  showPhaseMarker: boolean;
  compared: boolean;
  zBase: number;
  cam: ReturnType<typeof createCamera>;
  selected: boolean;
}> = React.memo(({ gear, gx, gy, angle, shaftAngle, showPhaseMarker, compared, zBase, cam, selected }) => {
  const topZ = zBase + GEAR_THICKNESS;

  // Four-tone side facets along the cylindrical thickness
  const facets = useMemo(() => {
    return cylinderFacets(gx, gy, zBase, topZ, gear.radius, cam, 20);
  }, [gx, gy, zBase, topZ, gear.radius, cam]);

  // Tooth outline on top face
  const toothPath = gearPath(gear.teeth, gear.radius, angle, cam, gx, gy, topZ);
  // Tooth outline on bottom face for depth rim
  const bottomRimPath = isoCirclePath(gx, gy, zBase, gear.radius, cam, 32);
  // Bevel inset on top
  const bevelPath = isoCirclePath(gx, gy, topZ, gear.radius * 0.92, cam, 32);
  // Hub ring on top
  const hubPath = isoCirclePath(gx, gy, topZ, gear.radius * 0.32, cam, 24);
  // Bore hole
  const borePath = isoCirclePath(gx, gy, topZ + 0.5, SHAFT_RADIUS + 1, cam, 16);

  // Palette selection based on state
  const sidePalette = gear.highlight
    ? PALETTE.accentShade
    : selected || compared
    ? PALETTE.selectedShade
    : PALETTE.steelShade;

  const topColor = gear.highlight
    ? PALETTE.accent
    : selected
    ? '#7aa0d0'
    : compared
    ? '#38bdf8'
    : PALETTE.steel;

  const strokeColor = gear.highlight
    ? PALETTE.accentDim
    : selected
    ? '#3b82f6'
    : compared
    ? '#0284c7'
    : '#2d3035';

  const [lx, ly] = project(gx, gy, topZ + 2, cam);
  const phaseLine = showPhaseMarker ? (() => {
    const r0 = Math.max(SHAFT_RADIUS + 2, gear.radius * 0.34);
    const r1 = gear.radius * 0.78;
    const [x0, y0] = project(gx + r0 * Math.cos(shaftAngle), gy + r0 * Math.sin(shaftAngle), topZ + 0.3, cam);
    const [x1, y1] = project(gx + r1 * Math.cos(shaftAngle), gy + r1 * Math.sin(shaftAngle), topZ + 0.3, cam);
    return { x0, y0, x1, y1 };
  })() : null;

  return (
    <g aria-label={`Gear ${gear.label}: ${gear.teeth} teeth`}>
      {/* Bottom rim shadow */}
      <path d={bottomRimPath} fill="#1a1c20" stroke={strokeColor} strokeWidth="0.5" />

      {/* 3D Cylindrical side facets with four-tone shading */}
      {facets.map((facet, fIdx) => (
        <path
          key={`facet-${fIdx}`}
          d={facet.path}
          fill={sidePalette[facet.tone]}
          stroke={sidePalette[facet.tone]}
          strokeWidth="0.3"
        />
      ))}

      {/* Top tooth profile */}
      <path d={toothPath} fill={topColor} stroke={strokeColor} strokeWidth="0.6" />

      {/* Bevel ring on face */}
      <path d={bevelPath} fill="none" stroke={gear.highlight ? PALETTE.highlight : compared ? '#e0f2fe' : '#9ca3af'} strokeWidth="0.4" opacity="0.4" />

      {/* Radial phase index mark anchored to shaft angle during comparison */}
      {phaseLine && (
        <line
          x1={phaseLine.x0.toFixed(1)}
          y1={phaseLine.y0.toFixed(1)}
          x2={phaseLine.x1.toFixed(1)}
          y2={phaseLine.y1.toFixed(1)}
          stroke={compared ? '#0f172a' : gear.highlight ? '#451a03' : '#f8fafc'}
          strokeWidth="1.6"
          strokeLinecap="round"
          opacity="0.85"
          style={{ pointerEvents: 'none' }}
        />
      )}

      {/* Machined hub */}
      <path d={hubPath} fill={gear.highlight ? '#d97706' : compared ? '#0369a1' : '#64686e'} stroke={strokeColor} strokeWidth="0.5" />

      {/* Center bore */}
      <path d={borePath} fill="#141416" stroke="#222" strokeWidth="0.4" />

      {/* Label engraving */}
      <text
        x={lx}
        y={ly - 4}
        textAnchor="middle"
        fill={gear.highlight ? PALETTE.highlight : compared ? '#f0f9ff' : PALETTE.text}
        fontSize="10"
        fontFamily="monospace"
        fontWeight="bold"
        style={{ pointerEvents: 'none' }}
      >
        {gear.label}
      </text>
      {/* Teeth count */}
      <text
        x={lx}
        y={ly + 7}
        textAnchor="middle"
        fill={gear.highlight ? '#fde68a' : compared ? '#bae6fd' : PALETTE.textDim}
        fontSize="8"
        fontFamily="monospace"
        style={{ pointerEvents: 'none' }}
      >
        {gear.teeth}T
      </text>
    </g>
  );
});
GearDisc.displayName = 'GearDisc';

/** Dashed baseline reference outline for resized/shifted gears during comparison */
const BaselineGhostOverlay: React.FC<{
  baselineModel: GearTrainModel;
  baselinePositions: Array<{ x: number; y: number }>;
  baselineAngles: number[];
  activeModel: GearTrainModel;
  activePositions: Array<{ x: number; y: number }>;
  centerOffsetX: number;
  exploded: boolean;
  cam: ReturnType<typeof createCamera>;
}> = React.memo(({
  baselineModel,
  baselinePositions,
  baselineAngles,
  activeModel,
  activePositions,
  centerOffsetX,
  exploded,
  cam,
}) => {
  const displacedIndices = baselineModel.gears
    .map((bGear, index) => {
      const cGear = activeModel.gears[index];
      const bPos = baselinePositions[index];
      const cPos = activePositions[index];
      if (!cGear || !cPos) return -1;
      return bGear.teeth !== cGear.teeth || bPos.x !== cPos.x ? index : -1;
    })
    .filter(index => index >= 0);

  if (!displacedIndices.length) return null;

  // Baseline shaft centerlines for displaced shafts
  const baselineShafts = new Map<number, { x: number; y: number; maxZ: number }>();
  for (const idx of displacedIndices) {
    const bGear = baselineModel.gears[idx];
    const bPos = baselinePositions[idx];
    const topZ = getGearZ(bGear, exploded) + GEAR_THICKNESS + 6;
    const prev = baselineShafts.get(bGear.shaft);
    if (!prev || topZ > prev.maxZ) {
      baselineShafts.set(bGear.shaft, { x: bPos.x + centerOffsetX, y: bPos.y, maxZ: topZ });
    }
  }

  return (
    <g aria-label="Pinned baseline reference" style={{ pointerEvents: 'none' }}>
      {Array.from(baselineShafts.entries()).map(([shaft, info]) => {
        const [x0, y0] = project(info.x, info.y, BED_HEIGHT, cam);
        const [x1, y1] = project(info.x, info.y, info.maxZ, cam);
        return (
          <line
            key={`base-shaft-${shaft}`}
            x1={x0.toFixed(1)}
            y1={y0.toFixed(1)}
            x2={x1.toFixed(1)}
            y2={y1.toFixed(1)}
            stroke="#fbbf24"
            strokeWidth="1"
            strokeDasharray="3 3"
            opacity="0.65"
          />
        );
      })}

      {displacedIndices.map(idx => {
        const bGear = baselineModel.gears[idx];
        const cGear = activeModel.gears[idx];
        const bPos = baselinePositions[idx];
        const cPos = activePositions[idx];
        const bx = bPos.x + centerOffsetX;
        const by = bPos.y;
        const topZ = getGearZ(bGear, exploded) + GEAR_THICKNESS + 0.6;
        const toothOutline = gearPath(
          bGear.teeth,
          bGear.radius,
          meshedGearAngle(baselineModel, idx, baselineAngles),
          cam,
          bx,
          by,
          topZ,
        );
        const pitchRing = isoCirclePath(bx, by, topZ, bGear.radius * 0.92, cam, 32);
        const shaftAngle = baselineAngles[bGear.shaft];
        const isResized = bGear.teeth !== cGear.teeth;
        const [px0, py0] = project(bx + (SHAFT_RADIUS + 2) * Math.cos(shaftAngle), by + (SHAFT_RADIUS + 2) * Math.sin(shaftAngle), topZ, cam);
        const [px1, py1] = project(bx + bGear.radius * 0.78 * Math.cos(shaftAngle), by + bGear.radius * 0.78 * Math.sin(shaftAngle), topZ, cam);
        const [labelX, labelY] = project(bx + bGear.radius * 0.45, by - bGear.radius * 0.72, topZ + 5, cam);
        const deltaX = cPos.x - bPos.x;
        const shiftY = -(Math.min(Math.max(bGear.radius, cGear.radius), 96) + 18);
        const [bStemX, bStemY] = project(bx, 0, BED_HEIGHT + 0.5, cam);
        const [cStemX, cStemY] = project(cPos.x + centerOffsetX, 0, BED_HEIGHT + 0.5, cam);
        const [c0x, c0y] = project(bx, shiftY, BED_HEIGHT + 0.5, cam);
        const [c1x, c1y] = project(cPos.x + centerOffsetX, shiftY, BED_HEIGHT + 0.5, cam);
        const midShiftX = (c0x + c1x) / 2;
        const midShiftY = (c0y + c1y) / 2 + 13;
        const baseTag = `BASE ${bGear.label} · ${bGear.teeth}T`;
        const shiftTag = `Δx ${deltaX > 0 ? `+${deltaX}` : deltaX} mm`;

        return (
          <g key={`base-gear-${idx}`}>
            <path
              d={toothOutline}
              fill="rgba(251, 191, 36, 0.06)"
              stroke="#fbbf24"
              strokeWidth={isResized ? '1.1' : '0.8'}
              strokeDasharray="4 3"
              opacity={isResized ? '0.85' : '0.5'}
            />
            {isResized && (
              <>
                <path
                  d={pitchRing}
                  fill="none"
                  stroke="#fbbf24"
                  strokeWidth="0.5"
                  strokeDasharray="2 3"
                  opacity="0.45"
                />
                <line
                  x1={px0.toFixed(1)}
                  y1={py0.toFixed(1)}
                  x2={px1.toFixed(1)}
                  y2={py1.toFixed(1)}
                  stroke="#fbbf24"
                  strokeWidth="1.6"
                  strokeDasharray="3 2"
                  strokeLinecap="round"
                  opacity="0.9"
                />
                <g>
                  <rect
                    x={(labelX - 42).toFixed(1)}
                    y={(labelY - 11).toFixed(1)}
                    width="84"
                    height="14"
                    rx="3"
                    fill="rgba(14, 14, 18, 0.9)"
                    stroke="#fbbf24"
                    strokeWidth="0.7"
                  />
                  <text
                    x={labelX.toFixed(1)}
                    y={labelY.toFixed(1)}
                    textAnchor="middle"
                    fontSize="8.5"
                    fontFamily="monospace"
                    fontWeight="bold"
                    fill="#fbbf24"
                  >
                    {baseTag}
                  </text>
                </g>
                {deltaX !== 0 && (
                  <g>
                    <line
                      x1={bStemX.toFixed(1)}
                      y1={bStemY.toFixed(1)}
                      x2={c0x.toFixed(1)}
                      y2={c0y.toFixed(1)}
                      stroke="#fbbf24"
                      strokeWidth="0.7"
                      strokeDasharray="2 2"
                      opacity="0.6"
                    />
                    <line
                      x1={cStemX.toFixed(1)}
                      y1={cStemY.toFixed(1)}
                      x2={c1x.toFixed(1)}
                      y2={c1y.toFixed(1)}
                      stroke="#38bdf8"
                      strokeWidth="0.7"
                      strokeDasharray="2 2"
                      opacity="0.6"
                    />
                    <line
                      x1={c0x.toFixed(1)}
                      y1={c0y.toFixed(1)}
                      x2={c1x.toFixed(1)}
                      y2={c1y.toFixed(1)}
                      stroke="#38bdf8"
                      strokeWidth="1.2"
                    />
                    <rect
                      x={(midShiftX - 31).toFixed(1)}
                      y={(midShiftY - 10).toFixed(1)}
                      width="62"
                      height="13"
                      rx="3"
                      fill="rgba(14, 14, 18, 0.9)"
                      stroke="#38bdf8"
                      strokeWidth="0.7"
                    />
                    <text
                      x={midShiftX.toFixed(1)}
                      y={midShiftY.toFixed(1)}
                      textAnchor="middle"
                      fontSize="8"
                      fontFamily="monospace"
                      fontWeight="bold"
                      fill="#bae6fd"
                    >
                      {shiftTag}
                    </text>
                  </g>
                )}
              </>
            )}
          </g>
        );
      })}
    </g>
  );
});
BaselineGhostOverlay.displayName = 'BaselineGhostOverlay';

/** Shaft cylinder using true 3D cylinder silhouette and shaded facets */
const ShaftElement: React.FC<{
  cx: number;
  cy: number;
  z0: number;
  z1: number;
  cam: ReturnType<typeof createCamera>;
  highlighted: boolean;
}> = React.memo(({ cx, cy, z0, z1, cam, highlighted }) => {
  const { outline, topCap } = useMemo(
    () => shaftPaths(cx, cy, z0, z1, SHAFT_RADIUS, cam, 24),
    [cx, cy, z0, z1, cam]
  );
  const facets = useMemo(
    () => cylinderFacets(cx, cy, z0, z1, SHAFT_RADIUS, cam, 12),
    [cx, cy, z0, z1, cam]
  );

  const shades = highlighted ? PALETTE.selectedShade : PALETTE.shaftShade;

  return (
    <g aria-label="Shaft assembly">
      {/* Outer silhouette outline */}
      <path d={outline} fill={shades[2]} stroke="#222" strokeWidth="0.5" />
      {/* Shaded side facets */}
      {facets.map((facet, idx) => (
        <path
          key={`shaft-f-${idx}`}
          d={facet.path}
          fill={shades[facet.tone]}
          stroke={shades[facet.tone]}
          strokeWidth="0.2"
        />
      ))}
      {/* Top collar cap */}
      <path d={topCap} fill={shades[0]} stroke="#333" strokeWidth="0.5" />
    </g>
  );
});
ShaftElement.displayName = 'ShaftElement';

/** Fig label & live readout overlay */
const CardOverlay: React.FC<{
  playing: boolean;
  rpms: number[] | null;
  reduction: number;
  baselineReduction: number | null;
  comparisonChanged: boolean;
  previewInvalid: boolean;
}> = React.memo(({ playing, rpms, reduction, baselineReduction, comparisonChanged, previewInvalid }) => {
  const statusText = previewInvalid
    ? 'PREVIEW INVALID · PAUSED'
    : !rpms
    ? 'OPERATING SPEED UNAVAILABLE'
    : playing
    ? `${rpms[0].toFixed(0)} → ${rpms[rpms.length - 1].toFixed(1)} RPM`
    : 'PAUSED';

  const ratioText = baselineReduction !== null && comparisonChanged
    ? `${formatRatio(reduction)}:1 vs ${formatRatio(baselineReduction)}:1 base`
    : `${formatRatio(reduction)}:1 reduction`;

  return (
    <g>
      {/* Fig label — top left */}
      <text x={16} y={24} fill={PALETTE.textDim} fontSize="10" fontFamily="monospace" fontWeight="bold">
        Fig 1
      </text>
      <text x={16} y={36} fill={PALETTE.text} fontSize="11" fontFamily="monospace">
        Compound Gear Train
      </text>
      {baselineReduction !== null && (
        <text x={16} y={49} fill={PALETTE.textDim} fontSize="8.5" fontFamily="monospace">
          Kinematic schematic · solid preview / dashed base
        </text>
      )}

      {/* Live readout — bottom right */}
      <text
        x={SVG_W - 16}
        y={SVG_H - 28}
        textAnchor="end"
        fill={previewInvalid ? '#f87171' : PALETTE.textDim}
        fontSize="9"
        fontFamily="monospace"
      >
        {statusText}
      </text>
      <text
        x={SVG_W - 16}
        y={SVG_H - 16}
        textAnchor="end"
        fill={comparisonChanged ? '#38bdf8' : PALETTE.accent}
        fontSize="10"
        fontFamily="monospace"
        fontWeight="bold"
      >
        {ratioText}
      </text>
    </g>
  );
});
CardOverlay.displayName = 'CardOverlay';

export default IsometricGearViewer;
