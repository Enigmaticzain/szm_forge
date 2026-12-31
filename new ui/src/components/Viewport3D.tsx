import React from 'react';
import type { ViewportRenderMode } from '../types';
import type { FurnitureType } from '../workshop/furnitureEngine';
import type { StructuralMember } from '../workshop/structuralAssembly';
import type { SceneObject } from './BodyDesign/InteractivePartEditor';
import type { Joint } from './BodyDesign/BodyDesignLayout';
import { ViewportThree } from './ViewportThree';

interface Props {
  renderMode: ViewportRenderMode;
  furnitureType?: FurnitureType;
  assemblyMembers?: StructuralMember[];
  bodyParts?: SceneObject[];
  bodyJoints?: Joint[];
  partStress?: Record<string, number>;
  loadKg?: number;
}

/**
 * Compatibility entry point for older callers. The actual scene is the same
 * project-aware Three.js viewport used by ViewportShell; there is no synthetic
 * fallback model or inert toolbar.
 */
export const Viewport3D: React.FC<Props> = props => (
  <div className="h-full w-full">
    <ViewportThree {...props} viewMode="perspective" />
  </div>
);
