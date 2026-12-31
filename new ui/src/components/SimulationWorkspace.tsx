import React from 'react';
import { Activity, Brain, Cpu, Play } from 'lucide-react';
import type { ViewportRenderMode } from '../types';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useProject } from '../store/ProjectContext';
import { useBackend } from '../store/BackendContext';
import { ToolButton } from './ui/ToolButton';

interface Props {
  renderMode: ViewportRenderMode;
  viewport?: React.ReactNode;
  onRunSimulation?: () => Promise<void> | void;
}

function Detail({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-[var(--szm-border)] py-2 last:border-b-0">
      <span className="text-[11px] text-[var(--szm-text-muted)]">{label}</span>
      <span className="min-w-0 break-words text-right font-mono text-[11px] text-[var(--szm-text)]">{value}</span>
    </div>
  );
}

/** Simulation workspace backed by the active project and the existing solver action. */
export const SimulationWorkspace: React.FC<Props> = ({ renderMode, viewport, onRunSimulation }) => {
  const store = useForgeStore();
  const { project, members, bodyParts, parts } = useProject();
  const { simulation, remoteReachable } = useBackend();

  const supported = Boolean(project && (members.length > 0 || project.hasFurniture));
  const analysisLabel = members.length > 0
    ? 'Structural assembly'
    : project?.hasFurniture ? 'Furniture limit sweep' : 'No supported analysis';

  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--szm-bg)]">
      <header className="szm-panel-header flex-shrink-0">
        <Cpu size={14} className="text-[var(--szm-info)]" />
        <span className="szm-panel-title">SIMULATION ENGINE</span>
        <span className="ml-auto font-mono text-[10px] uppercase text-[var(--szm-text-muted)]">{store.simulationStatus} · {renderMode}</span>
      </header>

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <aside className="w-full flex-shrink-0 overflow-y-auto border-b border-[var(--szm-border)] bg-[var(--szm-panel)] lg:w-[280px] lg:border-b-0 lg:border-r" aria-label="Simulation setup">
          <div className="p-3">
            <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Active project</h2>
            <Detail label="Project" value={project?.projectName ?? 'None'} />
            <Detail label="Analysis" value={analysisLabel} />
            <Detail label="Material" value={project?.material ?? project?.materialId ?? 'Not assigned'} />
            <Detail
              label={project?.furnitureType === 'motor' ? 'Authored motor speed' : 'Authored load'}
              value={project?.furnitureType === 'motor'
                ? project.motorRpm !== undefined ? `${project.motorRpm.toLocaleString()} RPM` : 'Not recorded'
                : project ? `${project.loadKg.toLocaleString()} kg` : 'Not recorded'}
            />
            <Detail label="Scene objects" value={bodyParts.length + members.length} />
            <Detail label="Local results" value={parts.length} />
            <Detail label="Backend snapshot" value={simulation ? `${simulation.componentCount} components · t = ${simulation.simTime}s` : 'Unavailable'} />

            <div className="mt-4 flex flex-col gap-2">
              <ToolButton
                label={store.simulationStatus === 'solving' ? 'Analysis running…' : 'Run structural analysis'}
                icon={<Play size={13} />}
                variant="primary"
                disabled={!supported || store.simulationStatus === 'solving'}
                onClick={() => void onRunSimulation?.()}
                title={!supported ? 'Load a supported assembly or furniture project first' : 'Run the existing project solver'}
              />
              {!supported && <p className="text-[11px] leading-relaxed text-[var(--szm-text-muted)]">Open or create a supported model in the Engineering workspace. Imported scene parts are not silently treated as solver members.</p>}
            </div>

            <section className="mt-5 border-t border-[var(--szm-border)] pt-3" aria-label="Solver information">
              <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Solver evidence</h3>
              <p className="text-[11px] leading-relaxed text-[var(--szm-text-muted)]">The local structural solver returns part stress and utilization. Mesh size, residuals, iteration counts and resource usage are not supplied by this interface and are not estimated.</p>
              {simulation && <p className="mt-2 font-mono text-[10px] text-[var(--szm-info)]">Backend: {remoteReachable ? 'live snapshot' : 'no live components'} · {simulation.componentCount} component(s)</p>}
            </section>

            <section className="mt-5 border-t border-[var(--szm-border)] pt-3" aria-label="AI optimization status">
              <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]"><Brain size={12} /> AI optimization</h3>
              <p className="text-[11px] leading-relaxed text-[var(--szm-text-muted)]">No validated optimizer is connected. No optimization samples, design changes, or AI confidence scores are available. Local structural analysis remains available.</p>
            </section>
          </div>
        </aside>

        <section className="flex min-h-0 min-w-0 flex-1 flex-col" aria-label="Simulation viewport and results">
          <div className="min-h-[240px] flex-1">{viewport ?? <div className="flex h-full items-center justify-center p-6 text-[11px] text-[var(--szm-text-muted)]">No viewport was supplied to this workspace.</div>}</div>
          <div className="max-h-[42%] overflow-y-auto border-t border-[var(--szm-border)] bg-[var(--szm-panel)] p-3">
            <div className="mb-2 flex items-center gap-2">
              <Activity size={13} className="text-[var(--szm-accent)]" />
              <h2 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--szm-text-dim)]">Returned solver results</h2>
            </div>
            {parts.length === 0 ? (
              <p className="border border-dashed border-[var(--szm-border-strong)] p-3 text-[11px] text-[var(--szm-text-muted)]">No results yet. Run a supported structural analysis to populate this view.</p>
            ) : (
              <div>
                {parts.map((part, index) => <div key={`${part.name}-${index}`} className="mb-1 flex items-center justify-between gap-2 border-b border-[var(--szm-border)] py-1.5 text-[11px]"><span className="truncate">{part.name}</span><span className="font-mono">{part.stress_MPa === null ? 'Analysis unavailable' : `${part.stress_MPa.toFixed(2)} MPa`} · {part.status}</span></div>)}
              </div>
            )}
            <p className="mt-2 font-mono text-[10px] text-[var(--szm-text-muted)]">Stress values come only from returned solver output; no optimizer timing is reported.</p>
          </div>
        </section>
      </div>
    </div>
  );
};
