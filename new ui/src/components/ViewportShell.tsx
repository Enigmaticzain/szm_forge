import React, { useState } from 'react';
import { Box, Grid3x3, Import, Minus, Plus, FolderOpen } from 'lucide-react';
import { ViewportThree, type ViewportViewMode } from './ViewportThree';
import type { ViewportRenderMode } from '../types';
import type { FurnitureType } from '../workshop/furnitureEngine';
import type { StructuralMember } from '../workshop/structuralAssembly';
import { useForgeStore } from '../store/ForgeStoreContext';
import { SceneObject } from './BodyDesign/InteractivePartEditor';
import { Joint } from './BodyDesign/BodyDesignLayout';
import { ToolButton } from './ui/ToolButton';

interface Props {
  renderMode: ViewportRenderMode;
  furnitureType?: FurnitureType;
  assemblyMembers?: StructuralMember[];
  bodyParts?: SceneObject[];
  bodyJoints?: Joint[];
  partStress?: Record<string, number>;
  loadKg?: number;
  hasModel?: boolean;
  onOpenExample?: () => void;
}

/** Shared viewport chrome; both camera modes use the same Three.js scene. */
export const ViewportShell: React.FC<Props> = props => {
  const [viewMode, setViewMode] = useState<ViewportViewMode>('perspective');
  const { setImportDialogOpen, viewportZoom, setViewportZoom, showViewportGrid, toggleViewportGrid } = useForgeStore();

  return (
    <div className="relative flex h-full w-full flex-col overflow-hidden bg-[var(--szm-viewport)]">
      <div className="pointer-events-none absolute inset-x-0 top-0 z-20 flex items-start justify-between p-2">
        <div className="pointer-events-auto flex h-7 items-center gap-2 border border-[var(--szm-border)] bg-[var(--szm-panel)] px-2 font-mono text-[10px] text-[var(--szm-text-muted)]">
          <span>{viewMode === 'isometric' ? 'Isometric' : 'Perspective'}</span><span className="text-[var(--szm-border-strong)]">/</span><span>mm</span>
        </div>
        <div className="pointer-events-auto flex gap-1" role="group" aria-label="Viewport camera">
          <ToolButton
            label="3D"
            active={viewMode === 'perspective'}
            aria-label="Perspective viewport"
            aria-pressed={viewMode === 'perspective'}
            className="!min-h-7 !px-2 !text-[10px]"
            onClick={() => setViewMode('perspective')}
          />
          <ToolButton
            label="ISO"
            active={viewMode === 'isometric'}
            aria-label="Isometric viewport"
            aria-pressed={viewMode === 'isometric'}
            className="!min-h-7 !px-2 !text-[10px]"
            onClick={() => setViewMode('isometric')}
          />
        </div>
      </div>

      <div className="min-h-0 flex-1">
        <ViewportThree {...props} viewMode={viewMode} />
      </div>

      {!props.hasModel && (
        <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center p-6">
          <div className="pointer-events-auto w-full max-w-sm border border-[var(--szm-border-strong)] bg-[var(--szm-panel)] p-5 text-center">
            <Box size={22} className="mx-auto mb-3 text-[var(--szm-accent)]" />
            <h2 className="m-0 text-[14px] font-semibold text-[var(--szm-text)]">Start with geometry</h2>
            <p className="mx-auto mt-2 max-w-xs text-[11px] leading-relaxed text-[var(--szm-text-muted)]">Import a STEP, STL or DXF file, or open the packaged mixed-unit example.</p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              <ToolButton label="Import geometry" icon={<Import size={13} />} variant="primary" onClick={() => setImportDialogOpen(true)} />
              {props.onOpenExample && <ToolButton label="Open example" icon={<FolderOpen size={13} />} onClick={props.onOpenExample} />}
            </div>
          </div>
        </div>
      )}

      <div className="pointer-events-none absolute inset-x-0 bottom-0 z-20 flex items-end justify-between p-2">
        <div className="pointer-events-auto flex gap-1">
          <ToolButton label="Toggle viewport grid" icon={<Grid3x3 size={13} />} showLabel={false} active={showViewportGrid} onClick={toggleViewportGrid} />
          <ToolButton label="Zoom out" icon={<Minus size={13} />} showLabel={false} onClick={() => setViewportZoom(value => Math.max(0.25, value - 0.1))} />
          <ToolButton label="Zoom in" icon={<Plus size={13} />} showLabel={false} onClick={() => setViewportZoom(value => Math.min(4, value + 0.1))} />
        </div>
        <span className="pointer-events-none hidden font-mono text-[10px] text-[var(--szm-text-muted)] sm:inline">Orbit · pan · zoom · {viewportZoom.toFixed(1)}×</span>
      </div>
    </div>
  );
};
