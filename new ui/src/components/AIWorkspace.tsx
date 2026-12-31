import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Brain, Activity, Target, Lightbulb, AlertTriangle, CheckCircle, Info, XCircle, Eye, EyeOff } from 'lucide-react';
import { AIChatBot } from './AIChatBot';
import { useBackend } from '../store/BackendContext';
import { useProject } from '../store/ProjectContext';
import { getApiBaseUrl, queryReasoning } from '../services/forgeApi';

const severityIcons: Record<string, React.ReactNode> = {
  info: <Info size={12} className="text-forge-accent" />,
  success: <CheckCircle size={12} className="text-forge-green" />,
  warning: <AlertTriangle size={12} className="text-forge-yellow" />,
  critical: <XCircle size={12} className="text-forge-red" />,
};

const typeLabels: Record<string, { label: string; color: string; bg: string }> = {
  optimization: { label: 'OPTIMIZATION', color: 'text-forge-purple', bg: 'bg-forge-purple/10' },
  warning: { label: 'WARNING', color: 'text-forge-yellow', bg: 'bg-forge-yellow/10' },
  recommendation: { label: 'RECOMMENDATION', color: 'text-forge-accent', bg: 'bg-forge-accent/10' },
  diagnostic: { label: 'DIAGNOSTIC', color: 'text-forge-teal', bg: 'bg-forge-teal/10' },
};

interface ObservationStats { total_actions: number; total_patterns: number }

/** AI workspace backed by the active project and explicit remote-service state. */
export const AIWorkspace: React.FC = () => {
  const backend = useBackend();
  const { bodyParts, members, parts, aiInsights: sessionInsights } = useProject();
  const [view, setView] = useState<'reasoning' | 'assistant'>('reasoning');
  const [observationActive, setObservationActive] = useState(false);
  const [obsStats, setObsStats] = useState<ObservationStats | null>(null);
  const [observationError, setObservationError] = useState<string | null>(null);
  const [reasoning, setReasoning] = useState<null | { prompt: string; answer: string }>(null);
  const [reasoningError, setReasoningError] = useState<string | null>(null);
  const [reasoningBusy, setReasoningBusy] = useState<string | null>(null);
  const reasoningRequestRef = useRef(0);

  const hasModelContent = bodyParts.length > 0 || members.length > 0 || parts.length > 0;
  const backendLinked = backend.remoteEnabled === true && backend.remoteReachable === true;
  const remoteLabel = backendLinked ? 'LINKED' : backend.remoteEnabled ? 'UNAVAILABLE' : 'OFFLINE';

  // A response belongs to the project and remote state in which it was
  // requested. Never let a late response resurrect a stale engineering answer.
  useEffect(() => {
    reasoningRequestRef.current += 1;
    setReasoning(null);
    setReasoningBusy(null);
  }, [backendLinked, hasModelContent]);

  const readObservationStats = useCallback(async () => {
    if (!backendLinked) return;
    try {
      const response = await fetch(`${getApiBaseUrl()}/api/ai/observe/stats`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json() as { total_actions?: unknown; total_patterns_learned?: unknown };
      if (typeof data.total_actions !== 'number' || typeof data.total_patterns_learned !== 'number') {
        throw new Error('Observation statistics were incomplete');
      }
      setObsStats({ total_actions: data.total_actions, total_patterns: data.total_patterns_learned });
      setObservationError(null);
    } catch (error) {
      setObservationError(error instanceof Error ? error.message : String(error));
    }
  }, [backendLinked]);

  useEffect(() => {
    if (!observationActive || !backendLinked) return undefined;
    void readObservationStats();
    const interval = window.setInterval(() => void readObservationStats(), 1500);
    return () => window.clearInterval(interval);
  }, [observationActive, backendLinked, readObservationStats]);

  useEffect(() => {
    if (!backendLinked && observationActive) {
      setObservationActive(false);
      setObsStats(null);
    }
  }, [backendLinked, observationActive]);

  const toggleObservation = async () => {
    setObservationError(null);
    if (!backendLinked) {
      const message = 'Passive observation requires the optional Python backend — currently unavailable.';
      setObservationError(message);
      return;
    }
    const endpoint = observationActive ? 'stop' : 'start';
    try {
      const response = await fetch(`${getApiBaseUrl()}/api/ai/observe/${endpoint}`, { method: 'POST' });
      if (!response.ok) {
        let detail = `HTTP ${response.status}`;
        try {
          const payload = await response.json() as { error?: unknown; detail?: unknown };
          const reason = payload.error ?? payload.detail;
          if (typeof reason === 'string') detail += ` — ${reason}`;
        } catch { /* the HTTP status is sufficient */ }
        const message = `Observation unavailable (${detail})`;
        setObservationError(message);
        return;
      }
      if (!observationActive) {
        setObservationActive(true);
        await readObservationStats();
      } else {
        setObservationActive(false);
        setObsStats(null);
      }
    } catch (error) {
      const message = `Observation unavailable: ${error instanceof Error ? error.message : String(error)}`;
      setObservationError(message);
    }
  };

  const runAssistance = async (kind: 'review' | 'optimize' | 'safety') => {
    const requestId = ++reasoningRequestRef.current;
    setReasoning(null);
    setReasoningError(null);
    if (!hasModelContent) {
      const message = 'Load or build a model first — there is nothing to review yet.';
      setReasoningError(message);
      return;
    }
    if (!backendLinked) {
      const message = 'AI reasoning unavailable: connect the optional remote backend.';
      setReasoningError(message);
      return;
    }
    const focus = kind === 'review'
      ? 'Review the current design'
      : kind === 'optimize'
        ? 'Suggest mass/strength optimizations for the current design'
        : 'Identify safety risks in the current design';
    const contextHint = `Current project contains ${bodyParts.length + members.length} geometry occurrence(s) and ${parts.length} analysis row(s). Do not invent missing measurements.`;
    setReasoningBusy(kind);
    try {
      const result = await queryReasoning(`${focus}. ${contextHint}`);
      if (requestId !== reasoningRequestRef.current) return;
      if (!result || result.status === 'unavailable' || result.error) {
        throw new Error(result?.error || 'The reasoning service is unavailable');
      }
      if (typeof result.answer !== 'string' || !result.answer.trim()) {
        throw new Error('The reasoning service returned no validated answer');
      }
      setReasoning({ prompt: focus, answer: result.answer });
    } catch (error) {
      if (requestId !== reasoningRequestRef.current) return;
      const message = `AI reasoning unavailable: ${error instanceof Error ? error.message : String(error)}`;
      setReasoning(null);
      setReasoningError(message);
    } finally {
      if (requestId === reasoningRequestRef.current) setReasoningBusy(null);
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden bg-forge-black text-forge-text">
      <header className="flex min-h-[56px] flex-shrink-0 flex-wrap items-center gap-3 border-b border-forge-border bg-forge-dark px-4 py-2">
        <div className="flex items-center gap-2">
          <Brain size={15} className="text-forge-purple" />
          <div><div className="text-[11px] font-bold tracking-widest text-forge-purple">AI ENGINEERING INTELLIGENCE</div><div className="font-mono text-[9px] text-forge-text-muted">PROJECT REASONING · EXPLICIT SERVICE STATE</div></div>
        </div>
        <div className="ml-auto flex flex-wrap gap-3 font-mono text-[10px] text-forge-text-muted">
          <span>MODEL {hasModelContent ? 'LOADED' : 'NONE'}</span><span>REMOTE AI {remoteLabel}</span>
        </div>
      </header>

      <div className="flex flex-shrink-0 border-b border-forge-border bg-forge-surface" role="tablist" aria-label="AI workspace views">
        {([['reasoning', 'REASONING'], ['assistant', 'AI ASSISTANT']] as const).map(([id, label]) => <button key={id} type="button" role="tab" aria-selected={view === id} onClick={() => setView(id)} className={`min-h-9 px-4 text-[11px] font-semibold ${view === id ? 'border-b-2 border-forge-accent text-forge-accent' : 'text-forge-text-muted'}`}>{label}</button>)}
      </div>

      {view === 'assistant' ? (
        <div className="min-h-0 flex-1"><AIChatBot /></div>
      ) : (
        <div className="flex min-h-0 flex-1 flex-col overflow-y-auto lg:flex-row lg:overflow-hidden">
          <aside className="w-full flex-shrink-0 overflow-y-auto border-b border-forge-border bg-forge-panel p-3 lg:w-[280px] lg:border-b-0 lg:border-r" aria-label="Project and observation state">
            <div className="mb-3 flex items-center gap-2"><Activity size={12} className="text-forge-purple" /><span className="text-[10px] font-semibold tracking-widest text-forge-text-dim">PROJECT CONTEXT</span></div>
            <div className="mb-4 grid grid-cols-3 gap-2 font-mono text-[10px] text-forge-text-muted"><span>GEOMETRY {bodyParts.length}</span><span>MEMBERS {members.length}</span><span>RESULTS {parts.length}</span></div>

            <section className="border border-forge-border bg-forge-dark p-3" aria-label="Passive observation">
              <div className="flex items-center justify-between gap-2"><div className="text-[10px] font-semibold text-forge-text-dim">PASSIVE OBSERVATION</div><button type="button" aria-label={observationActive ? 'Stop passive observation' : 'Start passive observation'} onClick={() => void toggleObservation()} className={`p-1 ${observationActive ? 'text-forge-green' : 'text-forge-text-muted'}`}>{observationActive ? <Eye size={13} /> : <EyeOff size={13} />}</button></div>
              <p className="mt-2 text-[10px] leading-relaxed text-forge-text-muted">{observationActive ? 'Observation is active; values below come from the backend.' : 'Observation is off. No action capture is performed.'}</p>
              <div className="mt-3 flex justify-between font-mono text-[10px]"><span>ACTIONS <strong className="text-forge-accent">{obsStats?.total_actions ?? '—'}</strong></span><span>PATTERNS <strong className="text-forge-purple">{obsStats?.total_patterns ?? '—'}</strong></span></div>
              {observationError && <p role="alert" className="mt-2 text-[10px] leading-relaxed text-forge-red">{observationError}</p>}
            </section>

            <section className="mt-3 border border-forge-border bg-forge-dark p-3"><div className="text-[10px] font-semibold text-forge-text-dim">REMOTE SERVICE</div><p className="mt-2 text-[10px] leading-relaxed text-forge-text-muted">{backend.remoteDetail}</p></section>
          </aside>

          <main className="min-w-0 flex-1 space-y-4 overflow-y-auto p-4">
            <section className="border border-forge-border bg-forge-panel p-4">
              <div className="mb-3 flex items-center gap-2"><Brain size={13} className="text-forge-accent" /><h2 className="m-0 text-[11px] font-semibold tracking-widest text-forge-text-dim">SZM AI ASSISTANCE</h2></div>
              <p className="mb-3 text-[11px] leading-relaxed text-forge-text-muted">Send the current project summary to the configured reasoning service. Offline mode returns an explicit unavailable state; it never substitutes a canned answer.</p>
              <div className="flex flex-wrap gap-2">
                {([['review', 'REVIEW CURRENT MODEL'], ['optimize', 'SUGGEST OPTIMIZATION'], ['safety', 'CHECK SAFETY RISKS']] as const).map(([kind, label]) => <button key={kind} type="button" onClick={() => void runAssistance(kind)} disabled={reasoningBusy !== null} title={!backendLinked ? 'Remote reasoning service is unavailable; select to see the error' : undefined} className="border border-forge-accent/30 bg-forge-accent/10 px-3 py-2 font-mono text-[10px] text-forge-accent disabled:opacity-50">{reasoningBusy === kind ? 'WORKING…' : label}</button>)}
              </div>
              {reasoningError && <p role="alert" className="mt-3 text-[11px] leading-relaxed text-forge-red">{reasoningError}</p>}
              {reasoning && <div className="mt-3 border border-forge-accent/30 bg-forge-accent/5 p-3"><div className="mb-2 flex items-center justify-between gap-2"><span className="font-mono text-[10px] text-forge-accent">{reasoning.prompt.toUpperCase()}</span><button type="button" onClick={() => setReasoning(null)} className="font-mono text-[10px] text-forge-text-muted">DISMISS</button></div><pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words font-mono text-[10px] leading-relaxed text-forge-text-dim">{reasoning.answer}</pre></div>}
            </section>

            <section className="border border-forge-border bg-forge-panel p-4">
              <div className="mb-3 flex items-center gap-2"><Target size={13} className="text-forge-accent" /><h2 className="m-0 text-[11px] font-semibold tracking-widest text-forge-text-dim">OPTIMIZATION TARGETS</h2></div>
              {parts.length === 0 ? <p className="text-[11px] leading-relaxed text-forge-text-muted">No solved parts are available. Run a supported analysis to populate utilization values.</p> : <div className="space-y-3">{parts.map((part, index) => {
                const ratio = typeof part.stressRatio === 'number' && Number.isFinite(part.stressRatio) ? part.stressRatio : null;
                const stress = typeof part.stress_MPa === 'number' && Number.isFinite(part.stress_MPa) ? part.stress_MPa : null;
                const yieldStrength = typeof part.yield_MPa === 'number' && Number.isFinite(part.yield_MPa) ? part.yield_MPa : null;
                return <div key={`${part.name}-${index}`} className="border-b border-forge-border pb-2 last:border-b-0"><div className="flex flex-wrap justify-between gap-2 text-[11px]"><span>{part.name}</span><span className="font-mono text-forge-text-muted">{stress === null ? 'stress —' : `${stress.toFixed(1)} MPa`} · {yieldStrength === null ? 'yield —' : `yield ${yieldStrength.toFixed(0)} MPa`}</span></div><div className="mt-1 font-mono text-[10px] text-forge-text-muted">{ratio === null ? 'Utilization unavailable' : `${Math.round(ratio * 100)}% utilization · ${part.status}`}</div></div>;
              })}</div>}
            </section>

            <section className="border border-forge-border bg-forge-panel p-4">
              <div className="mb-3 flex items-center gap-2"><Lightbulb size={13} className="text-forge-yellow" /><h2 className="m-0 text-[11px] font-semibold tracking-widest text-forge-text-dim">AI INSIGHTS & ACTIONS</h2><span className="ml-auto font-mono text-[10px] text-forge-text-muted">{sessionInsights.length} FROM THIS SESSION</span></div>
              {sessionInsights.length === 0 ? <p className="text-[11px] leading-relaxed text-forge-text-muted">No insights yet. Deterministic analysis findings are shown as calculations; remote reasoning is not represented as an AI insight.</p> : <div className="space-y-2">{sessionInsights.map((insight, index) => { const labels = typeLabels[insight.type] ?? typeLabels.recommendation; return <article key={`${insight.title}-${index}`} className="border border-forge-border bg-forge-surface p-3"><div className="flex items-start gap-2">{severityIcons.info}<div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className="text-[11px] font-semibold">{insight.title}</span><span className={`px-1.5 py-0.5 font-mono text-[9px] ${labels.bg} ${labels.color}`}>{labels.label}</span></div><p className="mt-2 text-[10px] leading-relaxed text-forge-text-dim">{insight.description}</p><span className="mt-2 block font-mono text-[10px] text-forge-text-muted">Source: project-provided insight — verify evidence; no calibrated confidence claim</span></div></div></article>; })}</div>}
            </section>
          </main>
        </div>
      )}
    </div>
  );
};
