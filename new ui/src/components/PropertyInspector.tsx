import React from 'react';
import {
  Box, Palette, Ruler, Weight, Thermometer,
  ChevronDown, ChevronRight
} from 'lucide-react';
import { useProject } from '../store/ProjectContext';
import { HelpHint } from './ui/HelpHint';
import { tooltips } from '../data/tooltips';
import { materialOptions } from '../workshop/furnitureEngine';

interface Props {
  selectedNode: string | null;
}

export const PropertyInspector: React.FC<Props> = ({ selectedNode }) => {
  const { project, occurrences } = useProject();
  // AssemblyInspector is the authoritative occurrence readout.
  if (!selectedNode || occurrences.some(o => o.occurrenceId === selectedNode)) return null;

  const matLabel =
    project?.material ??
    materialOptions().find(m => m.id === project?.materialId)?.label ??
    'Unknown';

  return (
    <div className="border-t border-forge-border/40 glass-panel">
      <div className="px-4 py-3 border-b border-forge-border/40 flex items-center gap-2">
        <Box size={14} className="text-forge-blue" />
        <span className="text-[11px] font-semibold tracking-widest text-forge-text-dim">PROPERTIES</span>
        <HelpHint text={tooltips.properties.panel} />
      </div>

      <div className="p-2 space-y-2 max-h-[220px] overflow-y-auto">
        {/* Geometry Section */}
        <div>
          <button className="flex items-center gap-1 w-full text-left mb-1">
            <ChevronDown size={9} className="text-forge-text-muted" />
            <Ruler size={9} className="text-forge-accent" />
            <span className="text-[9px] font-semibold tracking-wider text-forge-text-dim">GEOMETRY</span>
          </button>
          <div className="pl-4 space-y-1">
            {[
              { label: 'Volume', value: 'Unknown' },
              { label: 'Surface Area', value: 'Unknown' },
              { label: 'Mass', value: 'Unknown' },
              { label: 'Center of Mass', value: 'Unknown' },
              { label: 'Bounding Box', value: 'Unknown' },
            ].map((prop, i) => (
              <div key={i} className="flex items-center justify-between py-1">
                <span className="text-[10px] text-forge-text-muted">{prop.label}</span>
                <span className="text-[10px] font-mono text-forge-text">{prop.value}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Material Section */}
        <div>
          <button className="flex items-center gap-1 w-full text-left mb-1">
            <ChevronDown size={9} className="text-forge-text-muted" />
            <Palette size={9} className="text-forge-purple" />
            <span className="text-[9px] font-semibold tracking-wider text-forge-text-dim">MATERIAL</span>
          </button>
          <div className="pl-4 space-y-1">
            {[
              { label: 'Name', value: matLabel },
              { label: 'Density', value: 'Unknown' },
              { label: "Young's Modulus", value: 'Unknown' },
              { label: "Poisson's Ratio", value: 'Unknown' },
              { label: 'Yield Strength', value: 'Unknown' },
              { label: 'UTS', value: 'Unknown' },
              { label: 'Thermal Cond.', value: 'Unknown' },
              { label: 'CTE', value: 'Unknown' },
            ].map((prop, i) => (
              <div key={i} className="flex items-center justify-between py-1">
                <span className="text-[10px] text-forge-text-muted">{prop.label}</span>
                <span className="text-[10px] font-mono text-forge-purple">{prop.value}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Thermal Section */}
        <div>
          <button className="flex items-center gap-1 w-full text-left mb-1">
            <ChevronRight size={9} className="text-forge-text-muted" />
            <Thermometer size={9} className="text-forge-orange" />
            <span className="text-[8px] font-semibold tracking-wider text-forge-text-dim">THERMAL STATE</span>
          </button>
        </div>

        {/* Weight Section */}
        <div>
          <button className="flex items-center gap-1 w-full text-left mb-1">
            <ChevronRight size={9} className="text-forge-text-muted" />
            <Weight size={9} className="text-forge-teal" />
            <span className="text-[8px] font-semibold tracking-wider text-forge-text-dim">INERTIA PROPERTIES</span>
          </button>
        </div>
      </div>
    </div>
  );
};
