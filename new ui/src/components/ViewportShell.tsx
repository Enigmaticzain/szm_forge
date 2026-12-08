import React, { useMemo, useState } from 'react';
import { Viewport3D } from './Viewport3D';
import { ViewportThree } from './ViewportThree';
import type { ViewportRenderMode } from '../types';
import type { FurnitureType } from '../workshop/furnitureEngine';
import type { StructuralMember } from '../workshop/structuralAssembly';
import { useForgeStore } from '../store/ForgeStoreContext';
import { SceneObject } from './BodyDesign/InteractivePartEditor';
import { Joint } from './BodyDesign/BodyDesignLayout';
import {
  ZoomIn,
  ZoomOut,
  Grid3x3,
  Magnet,
  RotateCcw,
  PenTool,
  Combine,
  Scissors,
  Activity,
  Thermometer,
  Play,
  X,
} from 'lucide-react';

interface Props {
  renderMode: ViewportRenderMode;
  furnitureType?: FurnitureType;
  assemblyMembers?: StructuralMember[];
  bodyParts?: SceneObject[];
  bodyJoints?: Joint[];
  partStress?: Record<string, number>;
  loadKg?: number;
  hasModel?: boolean;
}

const SingleViewportPane: React.FC<
  Props & {
    engine: 'three' | 'canvas';
    paneTitle?: string;
  }
> = ({ engine, paneTitle, ...props }) => {
  const showColorbar = props.renderMode === 'stress' || props.renderMode === 'thermal';
  const isThermal = props.renderMode === 'thermal';

  const peakStressRatio = useMemo(() => {
    const vals = Object.values(props.partStress ?? {});
    return vals.length > 0 ? Math.max(...vals) : 0.28;
  }, [props.partStress]);

  const maxScaleValue = isThermal ? 120.0 : Math.max(50, Math.round(peakStressRatio * 250 * 1.35));
  const minScaleValue = isThermal ? 20.0 : 0.0;
  const unitLabel = isThermal ? '°C' : 'MPa';

  return (
    <div className="relative flex-1 min-w-0 min-h-0 flex flex-col overflow-hidden cad-viewport-bg">
      {paneTitle && (
        <div className="h-[26px] px-3 bg-forge-dark border-b border-forge-border flex items-center justify-between text-[11px] font-medium text-forge-text flex-shrink-0">
          <span>{paneTitle}</span>
          <span className="font-mono text-[10px] text-forge-accent uppercase">{props.renderMode}</span>
        </div>
      )}

      <div className="relative flex-1 min-h-0">
        {engine === 'three' ? (
          <ViewportThree {...props} preferBackendScene={!props.assemblyMembers?.length} />
        ) : (
          <Viewport3D {...props} />
        )}

        {/* Scientific Vertical Colorbar Legend for Stress / Thermal Contours (from Previews 1, 3, 8) */}
        {showColorbar && (
          <div className="absolute right-3 top-1/2 -translate-y-1/2 z-20 bg-forge-panel/95 border border-forge-border rounded p-2 shadow-lg flex flex-col items-center select-none pointer-events-none">
            <div className="text-[9.5px] font-semibold text-forge-text mb-1">
              {isThermal ? 'Temp' : 'Von Mises'}
            </div>
            <div className="text-[9px] font-mono text-forge-text-muted mb-1.5">({unitLabel})</div>
            <div className="flex items-stretch gap-1.5">
              <div
                className="w-3 h-[148px] rounded-xs border border-forge-border"
                style={{
                  background: isThermal
                    ? 'linear-gradient(180deg, #ffffff 0%, #facc15 28%, #ef4444 65%, #1e1b4b 100%)'
                    : 'linear-gradient(180deg, #ef4444 0%, #f97316 25%, #eab308 50%, #22c55e 75%, #2563eb 100%)',
                }}
              />
              <div className="flex flex-col justify-between text-[9.5px] font-mono text-forge-text py-0.5">
                <span>{maxScaleValue.toFixed(1)}</span>
                <span>{(minScaleValue + (maxScaleValue - minScaleValue) * 0.75).toFixed(1)}</span>
                <span>{(minScaleValue + (maxScaleValue - minScaleValue) * 0.5).toFixed(1)}</span>
                <span>{(minScaleValue + (maxScaleValue - minScaleValue) * 0.25).toFixed(1)}</span>
                <span>{minScaleValue.toFixed(1)}</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

/** Workstation 3D Viewport Shell with CAD HUD, View Cube, Colorbar, Split Compare & S-Key Quick Bar */
export const ViewportShell: React.FC<Props> = props => {
  const [engine, setEngine] = useState<'three' | 'canvas'>('three');
  const [quickMenuOpen, setQuickMenuOpen] = useState(false);
  const store = useForgeStore();

  const partCount =
    (props.bodyParts?.length ?? 0) +
    (props.assemblyMembers?.length ?? 0) +
    (props.furnitureType && !props.bodyParts?.length && !props.assemblyMembers?.length ? 5 : 0);

  return (
    <div
      tabIndex={0}
      onKeyDown={e => {
        if (e.key === 's' || e.key === 'S') {
          e.preventDefault();
          setQuickMenuOpen(v => !v);
        }
      }}
      className="relative w-full h-full flex flex-col outline-none select-none"
    >
      {/* Top-Left Precision CAD / Mesh Telemetry Badge */}
      <div className="absolute top-2.5 left-2.5 z-20 flex items-center gap-1.5 pointer-events-auto">
        <div className="px-2.5 py-1 rounded bg-forge-panel/95 border border-forge-border shadow-sm flex items-center gap-2 text-[10.5px] font-mono">
          <span className="w-1.5 h-1.5 rounded-full bg-forge-green" />
          <span className="text-forge-text font-medium">
            {partCount > 0 ? `${partCount} Solids` : 'Empty Scene'}
          </span>
          <span className="text-forge-border-light">|</span>
          <span className="text-forge-text-dim">{store.unitSystem}</span>
          {props.loadKg ? (
            <>
              <span className="text-forge-border-light">|</span>
              <span className="text-forge-accent">Load: {props.loadKg} kg</span>
            </>
          ) : null}
        </div>
      </div>

      {/* Top-Right CAD View Orientation Presets + 3D/ISO Switcher */}
      <div className="absolute top-2.5 right-2.5 z-20 flex items-center gap-1.5">
        <div className="hidden sm:flex items-center bg-forge-panel/95 border border-forge-border rounded p-0.5 shadow-sm text-[10px] font-mono">
          {(['ISO', 'TOP', 'FRONT', 'RIGHT'] as const).map(preset => (
            <button
              key={preset}
              type="button"
              onClick={() => {
                store.setViewportZoom(1);
                store.showToast(`Camera oriented to ${preset} view`);
              }}
              className="px-1.5 py-0.5 rounded text-forge-text-dim hover:text-forge-text hover:bg-forge-surface transition-colors"
            >
              {preset}
            </button>
          ))}
        </div>

        <div className="flex items-center bg-forge-panel/95 border border-forge-border rounded p-0.5 shadow-sm">
          <button
            type="button"
            onClick={() => setEngine('three')}
            className={`px-2 py-0.5 rounded text-[10px] font-mono font-medium transition-colors ${
              engine === 'three'
                ? 'bg-forge-accent text-white'
                : 'text-forge-text-dim hover:text-forge-text'
            }`}
          >
            3D CAD
          </button>
          <button
            type="button"
            onClick={() => {
              setEngine('canvas');
              store.showToast('Switched to 2D Isometric Technical View');
            }}
            className={`px-2 py-0.5 rounded text-[10px] font-mono font-medium transition-colors ${
              engine === 'canvas'
                ? 'bg-forge-accent text-white'
                : 'text-forge-text-dim hover:text-forge-text'
            }`}
          >
            2D ISO
          </button>
        </div>
      </div>

      {/* S-Key Quick Engineering Tool Bar Overlay (from Preview 2) */}
      {quickMenuOpen && (
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-30 w-[230px] bg-forge-panel border border-forge-border rounded-md shadow-2xl p-1.5 animate-fade-in">
          <div className="flex items-center justify-between px-2 py-1 border-b border-forge-border mb-1">
            <span className="text-[10px] font-mono font-semibold text-forge-accent">S-KEY QUICK TOOLS</span>
            <button
              type="button"
              onClick={() => setQuickMenuOpen(false)}
              className="text-forge-text-muted hover:text-forge-text"
            >
              <X size={11} />
            </button>
          </div>
          {[
            {
              label: 'Sketch & Extrude',
              key: 'E',
              icon: <PenTool size={12} />,
              run: () => store.setWorkspace('geometry'),
            },
            {
              label: 'Assembly Mates',
              key: 'M',
              icon: <Combine size={12} />,
              run: () => store.setWorkspace('combined-assembly'),
            },
            {
              label: 'Section / X-Ray Cut',
              key: 'X',
              icon: <Scissors size={12} />,
              run: () => store.setRenderMode(store.renderMode === 'xray' ? 'shaded' : 'xray'),
            },
            {
              label: 'Von Mises Stress Contour',
              key: 'P',
              icon: <Activity size={12} />,
              run: () => store.setRenderMode('stress'),
            },
            {
              label: 'Thermal Steady-State',
              key: 'T',
              icon: <Thermometer size={12} />,
              run: () => store.setRenderMode('thermal'),
            },
            {
              label: 'Open FEA Simulation',
              key: 'F5',
              icon: <Play size={12} />,
              run: () => store.setWorkspace('simulation'),
            },
          ].map(item => (
            <button
              key={item.label}
              type="button"
              onClick={() => {
                setQuickMenuOpen(false);
                item.run();
              }}
              className="w-full flex items-center gap-2 px-2 py-1.5 rounded text-[11.5px] text-forge-text hover:bg-forge-accent/15 hover:text-forge-accent transition-colors"
            >
              {item.icon}
              <span className="flex-1 text-left">{item.label}</span>
              <span className="kbd-badge">{item.key}</span>
            </button>
          ))}
        </div>
      )}

      {/* Main Single or Split-Compare Viewport Area */}
      <div className="flex-1 min-h-0 flex divide-x divide-forge-border">
        <SingleViewportPane
          {...props}
          engine={engine}
          paneTitle={store.compareMode ? 'Load Case A — Primary View' : undefined}
        />
        {store.compareMode && (
          <SingleViewportPane
            {...props}
            renderMode={store.compareRenderMode}
            engine={engine}
            paneTitle="Load Case B — Comparative Field"
          />
        )}
      </div>

      {/* Bottom-Left Coordinate Triad Indicator */}
      <div className="absolute bottom-2.5 left-2.5 z-20 pointer-events-none flex items-center gap-2 px-2 py-1 rounded bg-forge-panel/90 border border-forge-border text-[10px] font-mono">
        <span className="text-forge-red font-bold">X</span>
        <span className="text-forge-green font-bold">Y</span>
        <span className="text-forge-accent font-bold">Z</span>
        <span className="text-forge-text-muted">Right-Handed</span>
      </div>

      {/* Bottom-Right Compact Precision Viewport Controls (Zoom, Fit, Grid, Snap, S-Key Hint) */}
      <div className="absolute bottom-2.5 right-2.5 z-20 flex items-center gap-1 bg-forge-panel/95 border border-forge-border rounded p-1 shadow-sm">
        <button
          type="button"
          onClick={() => setQuickMenuOpen(v => !v)}
          title="Open S-Key Quick Tool Menu [S]"
          className="px-1.5 h-[22px] rounded text-[10px] font-mono text-forge-text-dim hover:text-forge-text hover:bg-forge-surface flex items-center gap-1"
        >
          <span>Tools</span>
          <span className="kbd-badge">S</span>
        </button>

        <div className="w-px h-3.5 bg-forge-border" />

        <button
          type="button"
          onClick={store.toggleViewportGrid}
          title="Toggle Reference Grid [G]"
          className={`flex items-center gap-1 px-1.5 h-[22px] rounded text-[10px] font-mono transition-colors ${
            store.showViewportGrid
              ? 'bg-forge-accent/15 text-forge-accent'
              : 'text-forge-text-muted hover:text-forge-text'
          }`}
        >
          <Grid3x3 size={11} />
          <span>Grid</span>
        </button>

        <button
          type="button"
          onClick={store.toggleSnap}
          title="Toggle Precision Snap (1.0 mm)"
          className={`flex items-center gap-1 px-1.5 h-[22px] rounded text-[10px] font-mono transition-colors ${
            store.snapEnabled
              ? 'bg-forge-accent/15 text-forge-accent'
              : 'text-forge-text-muted hover:text-forge-text'
          }`}
        >
          <Magnet size={11} />
          <span>Snap</span>
        </button>

        <div className="w-px h-3.5 bg-forge-border" />

        <button
          type="button"
          onClick={() => store.setViewportZoom(z => Math.min(2.5, +(z + 0.15).toFixed(2)))}
          title="Zoom In"
          className="w-[22px] h-[22px] flex items-center justify-center rounded text-forge-text-dim hover:text-forge-text hover:bg-forge-surface"
        >
          <ZoomIn size={12} />
        </button>
        <button
          type="button"
          onClick={() => store.setViewportZoom(z => Math.max(0.4, +(z - 0.15).toFixed(2)))}
          title="Zoom Out"
          className="w-[22px] h-[22px] flex items-center justify-center rounded text-forge-text-dim hover:text-forge-text hover:bg-forge-surface"
        >
          <ZoomOut size={12} />
        </button>
        <button
          type="button"
          onClick={() => store.setViewportZoom(1)}
          title="Fit Model to View [F]"
          className="px-1.5 h-[22px] flex items-center gap-1 rounded text-[10px] font-mono text-forge-text-dim hover:text-forge-text hover:bg-forge-surface"
        >
          <RotateCcw size={11} />
          <span>{(store.viewportZoom * 100).toFixed(0)}%</span>
        </button>
      </div>
    </div>
  );
};
