import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle, XCircle, Activity, MapPin } from 'lucide-react';
import { fetchJson, isOfflineMode, type SimulationComponentDto, type SimulationStatusDto } from '../services/forgeApi';

const statusTone = (status: string): string => {
  const normalized = status.toLowerCase();
  if (normalized.includes('fail') || normalized.includes('critical')) return 'text-[var(--szm-danger)] border-[var(--szm-danger)] bg-[var(--szm-accent-soft)]';
  if (normalized.includes('warn') || normalized.includes('degraded') || normalized.includes('maintenance')) return 'text-[var(--szm-warning)] border-[var(--szm-warning)] bg-[var(--szm-accent-soft)]';
  if (normalized.includes('offline')) return 'text-[var(--szm-text-muted)] border-[var(--szm-border)] bg-[var(--szm-surface)]';
  return 'text-[var(--szm-success)] border-[var(--szm-success)] bg-[var(--szm-surface)]';
};

/** A read-only view of simulation components, not a fabricated physical fleet. */
export const DigitalTwinDashboard: React.FC = () => {
  const [components, setComponents] = useState<SimulationComponentDto[]>([]);
  const [simTime, setSimTime] = useState<number | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const offline = isOfflineMode();

  useEffect(() => {
    if (offline) return undefined;
    let cancelled = false;
    const pull = async () => {
      try {
        const data = await fetchJson<SimulationStatusDto>('/api/simulation/status');
        if (cancelled) return;
        if (!data) {
          setError('Simulation status is unavailable.');
          setComponents([]);
          setSimTime(null);
          return;
        }
        setError(null);
        setSimTime(Number.isFinite(data.simTime) ? data.simTime : null);
        setComponents(Array.isArray(data.components) ? data.components : []);
      } catch (cause) {
        if (!cancelled) setError(cause instanceof Error ? cause.message : 'Simulation status request failed.');
      }
    };
    void pull();
    const timer = window.setInterval(() => void pull(), 5000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [offline]);

  const selected = components.find(component => component.name === selectedId) ?? components[0] ?? null;

  return (
    <div className="h-full overflow-y-auto bg-[var(--szm-bg)] p-4 text-[var(--szm-text)]">
      <header className="mb-4 flex flex-wrap items-end justify-between gap-3 border-b border-[var(--szm-border)] pb-3">
        <div>
          <h2 className="m-0 text-[16px] font-semibold">Digital twin</h2>
          <p className="mt-1 text-[11px] text-[var(--szm-text-muted)]">Simulation component snapshot · no physical-machine health is inferred</p>
        </div>
        <span className="font-mono text-[11px] text-[var(--szm-text-muted)]">{simTime === null ? 'time unavailable' : `simulation t = ${simTime}s`}</span>
      </header>

      <div className="mb-4 flex items-start gap-2 border border-[var(--szm-warning)] bg-[var(--szm-accent-soft)] p-3 text-[11px] leading-relaxed text-[var(--szm-warning)]">
        <AlertTriangle size={13} className="mt-0.5 flex-shrink-0" />
        <p className="m-0">These cards mirror the components returned by <code>/api/simulation/status</code>. They are not registered machines. Stress, temperature and status are reported values; health, load, uptime and maintenance fields are not derived or invented.</p>
      </div>

      {error && <p role="alert" className="mb-3 border border-[var(--szm-danger)] p-3 text-[11px] text-[var(--szm-danger)]">{error}</p>}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
        <section aria-label="Simulation components">
          <div className="mb-2 flex items-center gap-2"><Activity size={14} className="text-[var(--szm-info)]" /><h3 className="m-0 text-[12px] font-semibold">Components ({components.length})</h3></div>
          {components.length === 0 ? (
            <div className="border border-dashed border-[var(--szm-border-strong)] p-6 text-center">
              <XCircle size={20} className="mx-auto mb-2 text-[var(--szm-text-muted)]" />
              <p className="m-0 text-[12px]">No simulation components</p>
              <p className="mt-2 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">{offline ? 'Offline mode has no remote simulation stream. Run a supported local analysis or connect a backend.' : 'Start a backend simulation to populate this view.'}</p>
            </div>
          ) : (
            <div className="grid gap-2 md:grid-cols-2">
              {components.map((component, index) => {
                const id = `${component.name}-${index}`;
                const active = selectedId === null ? index === 0 : component.name === selectedId;
                return (
                  <button key={id} type="button" onClick={() => setSelectedId(component.name)} aria-pressed={active} className={`border p-3 text-left ${active ? 'border-[var(--szm-accent)] bg-[var(--szm-accent-soft)]' : 'border-[var(--szm-border)] bg-[var(--szm-panel)] hover:border-[var(--szm-border-strong)]'}`}>
                    <div className="flex items-start justify-between gap-2">
                      <span className="truncate text-[12px] font-semibold">{component.name || `Component ${index + 1}`}</span>
                      <span className={`flex-shrink-0 border px-1.5 py-0.5 font-mono text-[9px] uppercase ${statusTone(component.status)}`}>{component.status || 'UNKNOWN'}</span>
                    </div>
                    <div className="mt-3 grid grid-cols-2 gap-2 font-mono text-[11px]">
                      <span>Stress <strong>{Number.isFinite(component.stress_MPa) ? component.stress_MPa.toFixed(2) : '—'} MPa</strong></span>
                      <span>Temp <strong>{Number.isFinite(component.temperature_C) ? component.temperature_C.toFixed(1) : '—'} °C</strong></span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </section>

        <aside className="border border-[var(--szm-border)] bg-[var(--szm-panel)] p-3" aria-label="Selected component telemetry">
          <h3 className="m-0 text-[12px] font-semibold">Reported telemetry</h3>
          {selected ? (
            <div className="mt-3 space-y-2 text-[11px]">
              <div className="flex justify-between gap-2"><span className="text-[var(--szm-text-muted)]">Component</span><span className="break-words text-right">{selected.name}</span></div>
              <div className="flex justify-between gap-2"><span className="text-[var(--szm-text-muted)]">Stress</span><span className="font-mono">{selected.stress_MPa} MPa</span></div>
              <div className="flex justify-between gap-2"><span className="text-[var(--szm-text-muted)]">Temperature</span><span className="font-mono">{selected.temperature_C} °C</span></div>
              <div className="flex justify-between gap-2"><span className="text-[var(--szm-text-muted)]">Stress ratio</span><span className="font-mono">{selected.stressRatio}</span></div>
              <div className="flex justify-between gap-2"><span className="text-[var(--szm-text-muted)]">Temperature ratio</span><span className="font-mono">{selected.tempRatio}</span></div>
              <div className="flex justify-between gap-2"><span className="text-[var(--szm-text-muted)]">Reported status</span><span>{selected.status}</span></div>
              <p className="flex items-center gap-1 border-t border-[var(--szm-border)] pt-2 text-[10px] text-[var(--szm-text-muted)]"><MapPin size={11} />Location: simulation space</p>
            </div>
          ) : <p className="mt-3 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">Select a returned component to inspect its values.</p>}
          <div className="mt-4 flex items-center gap-1 text-[10px] text-[var(--szm-success)]"><CheckCircle size={11} />Only service-returned fields are shown</div>
        </aside>
      </div>
    </div>
  );
};
