import React, { useState, useEffect, useRef } from 'react';
import { ViewportRenderMode } from '../types';
import { Viewport3D } from './Viewport3D';
// NOTE: solver metrics shown below come from the actual optimize run (when one
// has happened this session) — never from hard-coded demo numbers.
import {
  Cpu, Play, Settings,
  Grid3x3, Layers, CheckCircle,
  Activity, Gauge, Clock, Brain
} from 'lucide-react';
import { useForgeStore } from '../store/ForgeStoreContext';

interface Props {
  renderMode: ViewportRenderMode;
  viewport?: React.ReactNode;
}

const simTypes = [
  { id: 'static', label: 'Static Structural', active: true },
  { id: 'thermal', label: 'Thermal Steady-State', active: true },
  { id: 'modal', label: 'Modal Analysis', active: true },
  { id: 'cfd', label: 'CFD Flow', active: true },
  { id: 'fatigue', label: 'Fatigue Life', active: false },
  { id: 'coupled', label: 'Coupled Multi-Physics', active: false },
];

export const SimulationWorkspace: React.FC<Props> = ({ renderMode, viewport }) => {
  const [activeSim, setActiveSim] = useState('static');
  const [convergenceData, setConvergenceData] = useState<number[]>([]);
  const [optimizing, setOptimizing] = useState(false);
  /** Metrics from the most recent real optimizer run this session; null until one happens. */
  const [lastRun, setLastRun] = useState<{ iterations: number; wallTimeMs: number; finalStress: number | null } | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const { showToast } = useForgeStore();

  // No fabricated "convergence" in idle state: the chart is empty until a real
  // optimize run streams results. (USER_WORKFLOW_FINDINGS: fake numbers as real.)

  const handleOptimize = async () => {
    setOptimizing(true);
    showToast('Initializing AI Shape Optimizer...');
    setConvergenceData([]);
    const startedAt = performance.now();

    try {
      const res = await fetch('/api/simulation/optimize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ iterations: 40 })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail ?? data.error ?? `HTTP ${res.status}`);
      }

      if (Array.isArray(data.history) && data.history.length > 0) {
        let i = 0;
        const interval = setInterval(() => {
          if (i < data.history.length) {
            setConvergenceData(prev => {
              const next = [...prev, data.history[i].stress_mpa];
              if (next.length > 50) next.shift();
              return next;
            });
            i++;
          } else {
            clearInterval(interval);
            const wallTimeMs = performance.now() - startedAt;
            setLastRun({
              iterations: data.history.length,
              wallTimeMs,
              finalStress: typeof data.final_stress === 'number' ? data.final_stress : null,
            });
            showToast(`Optimization complete! Final stress: ${data.final_stress} MPa`);
            setTimeout(() => setOptimizing(false), 5000);
          }
        }, 100);
      } else {
        throw new Error('Optimizer returned no validated result history.');
      }
    } catch (err) {
      showToast(`Optimization unavailable: ${err instanceof Error ? err.message : String(err)}`, 'error');
      setOptimizing(false);
    }
  };

  // Draw convergence chart
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || convergenceData.length < 2) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const max = Math.max(...convergenceData);
    const min = Math.min(...convergenceData);
    const range = max - min || 1;

    // Grid
    ctx.strokeStyle = 'rgba(30, 30, 42, 0.5)';
    ctx.lineWidth = 0.5;
    for (let i = 0; i < 5; i++) {
      const y = (i / 4) * h;
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }

    // Line
    ctx.beginPath();
    convergenceData.forEach((v, i) => {
      const x = (i / (convergenceData.length - 1)) * w;
      const y = h - ((v - min) / range) * h * 0.9 - h * 0.05;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = '#3b82f6';
    ctx.lineWidth = 1.6;
    ctx.stroke();

    // Fill
    const lastX = w;
    const lastY = h - ((convergenceData[convergenceData.length - 1] - min) / range) * h * 0.9 - h * 0.05;
    ctx.lineTo(lastX, h);
    ctx.lineTo(0, h);
    ctx.closePath();
    const grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, 'rgba(59, 130, 246, 0.16)');
    grad.addColorStop(1, 'rgba(59, 130, 246, 0)');
    ctx.fillStyle = grad;
    ctx.fill();

    // Current value dot
    ctx.beginPath();
    ctx.arc(lastX, lastY, 3, 0, Math.PI * 2);
    ctx.fillStyle = '#3b82f6';
    ctx.fill();

  }, [convergenceData]);

  return (
    <div className="h-full flex flex-col bg-forge-black">
      {/* Sim Header */}
      <div className="h-[48px] border-b border-forge-border bg-forge-dark px-4 flex items-center gap-4 flex-shrink-0">
        <Cpu size={14} className="text-forge-cyan" />
        <span className="text-[10px] font-bold tracking-widest text-forge-cyan">SIMULATION ENGINE</span>

        <div className="flex items-center gap-1 ml-4">
          {simTypes.map(sim => (
            <button
              key={sim.id}
              type="button"
              onClick={() => {
                if (!sim.active) {
                  showToast(`${sim.label} — enable in next release`);
                  return;
                }
                setActiveSim(sim.id);
              }}
              className={`px-2.5 py-1 rounded text-[8px] font-mono tracking-wider transition-all ${
                activeSim === sim.id
                  ? 'bg-forge-cyan/10 text-forge-cyan border border-forge-cyan/30'
                  : 'text-forge-text-muted hover:text-forge-text-dim hover:bg-forge-surface border border-transparent'
              }`}
            >
              {sim.label}
            </button>
          ))}
        </div>

        <div className="ml-auto flex items-center gap-2">
          <button 
            onClick={handleOptimize}
            disabled={optimizing}
            className="flex items-center gap-1 px-3 py-1 rounded text-[9px] font-mono bg-forge-purple/10 text-forge-purple border border-forge-purple/20 hover:bg-forge-purple/20 disabled:opacity-50 transition-colors"
          >
            <Brain size={10} /> {optimizing ? 'OPTIMIZING...' : 'AI OPTIMIZE'}
          </button>
          <button 
            className="flex items-center gap-1 px-3 py-1 rounded text-[9px] font-mono bg-forge-green/10 text-forge-green border border-forge-green/20 hover:bg-forge-green/20"
            onClick={async () => {
              const { runFea, runThermal, runModal, runCfd } = await import('../services/forgeApi');
              showToast(`Initializing ${activeSim} solver...`);
              try {
                if (activeSim === 'static') await runFea(101, 'steel', 1000, 0.05, 0.01);
                else if (activeSim === 'thermal') await runThermal(101, 120);
                else if (activeSim === 'modal') await runModal(101, 6);
                else if (activeSim === 'cfd') await runCfd(101, 5.0);
                
                showToast(`Solver finished successfully for ${activeSim}`);
              } catch(e: any) {
                showToast(`Solver failed: ${e.message}`, 'error');
              }
            }}
          >
            <Play size={10} /> SOLVE
          </button>
          <button className="p-1.5 rounded text-forge-text-muted hover:bg-forge-surface">
            <Settings size={12} />
          </button>
        </div>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* Sim Setup Panel */}
        <div className="w-[260px] border-r border-forge-border bg-forge-panel overflow-y-auto">
          <div className="p-3 space-y-3">
            {/* Boundary Conditions */}
            <div>
              <div className="flex items-center gap-1.5 mb-2">
                <Layers size={10} className="text-forge-cyan" />
                <span className="text-[9px] font-semibold tracking-wider text-forge-text-dim">BOUNDARY CONDITIONS</span>
              </div>
              <div className="space-y-1">
                {[
                  { label: 'Fixed Support', target: 'Hub base face', icon: '🔒' },
                  { label: 'Centrifugal Load', target: '3200 RPM', icon: '🔄' },
                  { label: 'Pressure', target: '142 kPa (blade surfaces)', icon: '💨' },
                  { label: 'Temperature', target: '1247°C (inlet)', icon: '🌡️' },
                  { label: 'Cyclic Load', target: '±50 kN (10⁶ cycles)', icon: '📊' },
                ].map((bc, i) => (
                  <div key={i} className="flex items-center gap-2 p-2 rounded border border-forge-border/50 bg-forge-surface/20 hover:bg-forge-surface/40 transition-all cursor-pointer">
                    <span className="text-sm">{bc.icon}</span>
                    <div className="flex-1 min-w-0">
                      <div className="text-[9px] font-medium text-forge-text">{bc.label}</div>
                      <div className="text-[8px] font-mono text-forge-text-muted truncate">{bc.target}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Mesh Settings */}
            <div>
              <div className="flex items-center gap-1.5 mb-2">
                <Grid3x3 size={10} className="text-forge-cyan" />
                <span className="text-[9px] font-semibold tracking-wider text-forge-text-dim">MESH CONFIGURATION</span>
              </div>
              <div className="space-y-1.5">
                {[
                  { label: 'Element Type', value: 'Hex-dominant' },
                  { label: 'Global Size', value: '2.0 mm' },
                  { label: 'Min Size', value: '0.5 mm' },
                  { label: 'Growth Rate', value: '1.2' },
                  { label: 'Refinement', value: 'Contact regions' },
                  { label: 'Quality Target', value: '>0.7 Jacobian' },
                ].map((setting, i) => (
                  <div key={i} className="flex items-center justify-between px-2 py-1.5 rounded bg-forge-surface/20">
                    <span className="text-[8px] text-forge-text-dim">{setting.label}</span>
                    <span className="text-[9px] font-mono text-forge-accent">{setting.value}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Solver Settings */}
            <div>
              <div className="flex items-center gap-1.5 mb-2">
                <Cpu size={10} className="text-forge-cyan" />
                <span className="text-[9px] font-semibold tracking-wider text-forge-text-dim">SOLVER CONFIG</span>
              </div>
              <div className="space-y-1.5">
                {[
                  { label: 'Method', value: 'Iterative (PCG)' },
                  { label: 'Convergence', value: '1e-6' },
                  { label: 'Max Iterations', value: '1000' },
                  { label: 'Substeps', value: 'Auto (5-50)' },
                  { label: 'Nonlinearity', value: 'Large deflection ON' },
                  { label: 'Contact', value: 'Augmented Lagrange' },
                ].map((setting, i) => (
                  <div key={i} className="flex items-center justify-between px-2 py-1.5 rounded bg-forge-surface/20">
                    <span className="text-[8px] text-forge-text-dim">{setting.label}</span>
                    <span className="text-[9px] font-mono text-forge-cyan">{setting.value}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Physics ML Surrogate */}
            <div className="mt-4 pt-4 border-t border-forge-border/50">
              <div className="flex items-center gap-1.5 mb-2">
                <Brain size={10} className="text-forge-purple" />
                <span className="text-[9px] font-semibold tracking-wider text-forge-text-dim">PHYSICS ML SURROGATE</span>
              </div>
              <div className="p-2 border border-forge-purple/20 bg-forge-purple/5 rounded flex flex-col gap-2">
                <p className="text-[8px] text-forge-text-muted leading-tight">Train an AI surrogate to bypass FEA. Predicts stress in milliseconds.</p>
                <div className="flex items-center justify-between">
                  <span className="text-[9px] font-mono text-forge-text-dim">Epochs</span>
                  <input type="number" defaultValue={100} className="w-16 bg-forge-dark border border-forge-border rounded p-1 text-right text-[9px] font-mono outline-none focus:border-forge-purple" />
                </div>
                <button className="mt-1 w-full py-1.5 bg-forge-purple/10 text-forge-purple hover:bg-forge-purple/20 border border-forge-purple/30 rounded text-[9px] font-bold font-mono transition-colors"
                  onClick={async () => {
                    const { trainSurrogate } = await import('../services/forgeApi');
                    showToast("Training Surrogate Model...");
                    try {
                      const res = await trainSurrogate("Structural_ML", "torch", 100);
                      showToast(`Model Trained! MSE: ${res.mse?.toExponential(2)}`);
                    } catch (e: any) {
                      showToast(`Surrogate Training failed: ${e.message}`, "error");
                    }
                  }}
                >
                  TRAIN SURROGATE
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* 3D Viewport */}
        <div className="flex-1 flex flex-col">
          <div className="flex-1 min-h-0">
            {viewport ?? <Viewport3D renderMode={renderMode} />}
          </div>

          {/* Convergence Monitor */}
          <div className="h-[120px] border-t border-forge-border bg-forge-dark px-4 py-2 flex gap-4">
            <div className="flex-1">
              <div className="flex items-center gap-1.5 mb-1">
                <Activity size={10} className="text-forge-accent" />
                <span className="text-[9px] font-semibold tracking-wider text-forge-text-dim">CONVERGENCE MONITOR</span>
                {optimizing && <div className="w-1.5 h-1.5 rounded-full bg-forge-green animate-pulse ml-2" />}
              </div>
              {convergenceData.length < 2 && !optimizing ? (
                <div className="h-[70px] flex items-center text-[8px] font-mono text-forge-text-muted border border-dashed border-forge-border/40 rounded px-3">
                  No run yet — press OPTIMIZE to stream a real convergence history from the backend optimizer.
                </div>
              ) : (
                <canvas ref={canvasRef} width={500} height={70} className="w-full h-[70px]" />
              )}
            </div>
            <div className="w-[180px] grid grid-cols-2 gap-2">
              {[
                { label: 'ITERATION', value: lastRun ? `${lastRun.iterations}` : '—', icon: <Clock size={9} /> },
                {
                  label: 'FINAL STRESS',
                  value: lastRun && lastRun.finalStress !== null ? `${lastRun.finalStress.toFixed(1)} MPa` : '—',
                  icon: <Gauge size={9} />,
                },
                { label: 'WALL TIME', value: lastRun ? `${(lastRun.wallTimeMs / 1000).toFixed(1)} s` : '—', icon: <Clock size={9} /> },
                {
                  label: 'STATUS',
                  value: optimizing ? 'RUNNING' : lastRun ? 'COMPLETE' : 'IDLE',
                  icon: optimizing || lastRun ?
                    <CheckCircle size={9} className={optimizing ? 'text-forge-yellow' : 'text-forge-green'} /> :
                    <Clock size={9} className="text-forge-text-muted" />,
                },
              ].map((stat, i) => (
                <div key={i} className="flex flex-col justify-center">
                  <span className="text-[7px] font-mono text-forge-text-muted flex items-center gap-1">{stat.icon} {stat.label}</span>
                  <span className="text-[11px] font-bold font-mono text-forge-text">{stat.value}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
