/** Fail-closed inspector for real EnTT API data and catalog-only metadata. */
import { useCallback, useEffect, useMemo, useState } from 'react';

interface ComponentStat {
  name: string;
  count: number;
  bytesPerInstance: number | null;
  totalBytes: number | null;
}

interface SystemTiming {
  name: string;
  enabled: boolean;
  priority: number;
  lastMs: number | null;
  avgMs: number | null;
  runs: number | null;
}

interface CatalogCounts {
  assemblyCount: number;
  instanceCount: number;
  componentCount: number;
  materialCount: number;
  displayedRecordCount?: number;
}

interface EcsStats {
  ok: boolean;
  status?: string;
  analysisStatus?: string;
  backend?: string;
  source?: string;
  entityCount: number | null;
  rootEntityCount: number | null;
  componentTypes: number | null;
  componentInstances: number | null;
  componentBytes: number | null;
  nextEntityId: number | null;
  frame?: number | null;
  components: ComponentStat[];
  systems: SystemTiming[];
  catalog?: CatalogCounts;
}

interface EcsEntity {
  handle: number;
  id: number;
  name: string;
  usdPath: string;
  parentHandle: number;
  childCount: number;
  hasMesh: boolean;
  hasMaterial: boolean;
  hasPhysics: boolean;
  physicsStatus?: string;
  selected: boolean;
  visible: boolean;
  stress: number | null;
  temperature: number | null;
  stressRatio: number | null;
  tempRatio: number | null;
  dangerous: boolean | null;
  catalogRecordType?: 'assembly' | 'instance';
  catalogComponentId?: string | null;
  catalogComponentName?: string | null;
  catalogMaterialId?: string | null;
  catalogMaterialName?: string | null;
  catalogMassKg?: number | null;
  catalogYieldStrengthMPa?: number | null;
}

interface EntitiesResponse {
  ok: boolean;
  total: number;
  returned: number;
  entities: EcsEntity[];
}

const chip = 'rounded-md border border-white/10 bg-black/55 px-2.5 py-1.5 text-[11px] leading-tight text-slate-200 backdrop-blur';
const statCard = 'rounded-xl border border-forge-border bg-forge-surface/70 p-3 backdrop-blur';

function formatBytes(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  if (value >= 1024 * 1024) return `${(value / (1024 * 1024)).toFixed(2)} MB`;
  if (value >= 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${value} B`;
}

function formatNumber(value: number | null | undefined, digits = 3): string {
  return value === null || value === undefined || !Number.isFinite(value) ? '—' : value.toFixed(digits);
}

function statusColor(entity: EcsEntity): string {
  if (entityStatus(entity) === 'UNAVAILABLE') return 'text-slate-400';
  if (entity.dangerous) return 'text-red-400';
  return 'text-emerald-400';
}

function entityStatus(entity: EcsEntity): string {
  if (entity.physicsStatus === 'unavailable' || !entity.hasPhysics || entity.dangerous === null) return 'UNAVAILABLE';
  if (!entity.hasPhysics) return 'GROUP';
  return entity.dangerous ? 'DANGER' : 'OK';
}

export default function EcsInspectorView() {
  const [stats, setStats] = useState<EcsStats | null>(null);
  const [entities, setEntities] = useState<EcsEntity[]>([]);
  const [total, setTotal] = useState(0);
  const [filter, setFilter] = useState('');
  const [onlyDangerous, setOnlyDangerous] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busySystem, setBusySystem] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [statsResponse, entitiesResponse] = await Promise.all([
        fetch('/api/ecs/stats'),
        fetch('/api/ecs/entities?limit=500'),
      ]);
      if (!statsResponse.ok || !entitiesResponse.ok) {
        throw new Error(`HTTP ${statsResponse.status}/${entitiesResponse.status}`);
      }
      const nextStats = await statsResponse.json() as EcsStats;
      const nextEntities = await entitiesResponse.json() as EntitiesResponse;
      if (!nextStats || nextStats.ok === false || !Array.isArray(nextStats.components)
        || !Array.isArray(nextStats.systems)
        || !nextEntities || nextEntities.ok === false || !Array.isArray(nextEntities.entities)) {
        throw new Error('The ECS service returned an unavailable or malformed response.');
      }
      setStats(nextStats);
      setEntities(nextEntities.entities);
      setTotal(Number.isFinite(nextEntities.total) ? nextEntities.total : nextEntities.entities.length);
      setLoadError(null);
    } catch (cause) {
      setStats(null);
      setEntities([]);
      setTotal(0);
      setLoadError(cause instanceof Error ? cause.message : 'ECS registry is unavailable.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => void load(), 2500);
    return () => window.clearInterval(timer);
  }, [load]);

  const toggleSystem = async (system: SystemTiming) => {
    setBusySystem(system.name);
    setActionError(null);
    try {
      const response = await fetch(`/api/ecs/systems/${encodeURIComponent(system.name)}/enabled`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: !system.enabled }),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      await load();
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : 'The system state could not be updated.');
      await load();
    } finally {
      setBusySystem(null);
    }
  };

  const visibleEntities = useMemo(() => {
    const query = filter.trim().toLowerCase();
    return entities.filter(entity => {
      if (onlyDangerous && entity.dangerous !== true) return false;
      if (!query) return true;
      return entity.name.toLowerCase().includes(query)
        || entity.usdPath.toLowerCase().includes(query)
        || String(entity.id) === query;
    });
  }, [entities, filter, onlyDangerous]);

  const selectedEntity = useMemo(
    () => entities.find(entity => entity.handle === selected) ?? null,
    [entities, selected],
  );

  const backendBadge = stats?.backend ?? 'unknown';
  const catalogOnly = stats?.status === 'catalog_only'
    || stats?.analysisStatus === 'unavailable' || backendBadge === 'web-catalog';
  const frameTime = stats?.systems.reduce((sum, system) => sum + (system.lastMs ?? 0), 0) ?? 0;

  return (
    <div className="h-full overflow-y-auto bg-forge-bg p-5 space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[11px] uppercase tracking-[0.25em] text-forge-text-muted">Plan 06 · EnTT</div>
          <h1 className="text-xl font-semibold text-forge-text">ECS Inspector</h1>
          <p className="text-[11px] text-forge-text-dim">
            Real registry data is shown when available. Catalog metadata never substitutes for physics or scheduler results.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`${chip} ${catalogOnly ? 'border-amber-500/40 text-amber-300' : 'border-emerald-500/40 text-emerald-300'}`}>
            backend: {backendBadge}
          </span>
          <span className={chip}>frame {stats?.frame ?? '—'}</span>
          <button onClick={() => void load()} className="rounded-md border border-forge-accent/40 bg-forge-accent/10 px-3 py-1.5 text-[11px] font-semibold text-forge-accent">
            Refresh
          </button>
        </div>
      </header>

      {actionError && <div role="alert" className="rounded-xl border border-forge-warning/40 bg-forge-warning/10 p-3 text-sm text-forge-warning">Scheduler action unavailable: {actionError}</div>}
      {loading ? <div className="text-sm text-forge-text-dim">Loading registry…</div> : loadError ? (
        <div role="alert" className="rounded-xl border border-forge-warning/40 bg-forge-warning/10 p-4 text-sm text-forge-warning">
          ECS data unavailable: {loadError}. No demo registry or engineering values were substituted.
        </div>
      ) : stats ? (
        <>
          {catalogOnly && (
            <div role="status" className="rounded-xl border border-forge-warning/40 bg-forge-warning/10 p-3 text-[11px] text-forge-warning">
              Catalog metadata only. No live EnTT registry exists in this backend. Physics values, registry statistics, and scheduler timings are unavailable.
            </div>
          )}
          {catalogOnly && stats.catalog ? (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">Catalog assemblies</div><div className="text-lg font-semibold">{stats.catalog.assemblyCount}</div></div>
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">Catalog instances</div><div className="text-lg font-semibold">{stats.catalog.instanceCount}</div></div>
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">Catalog components</div><div className="text-lg font-semibold">{stats.catalog.componentCount}</div></div>
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">Catalog materials</div><div className="text-lg font-semibold">{stats.catalog.materialCount}</div></div>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">Entities</div><div className="text-lg font-semibold">{stats.entityCount ?? '—'}</div><div className="text-[10px]">{stats.rootEntityCount ?? '—'} roots</div></div>
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">Component instances</div><div className="text-lg font-semibold">{stats.componentInstances ?? '—'}</div><div className="text-[10px]">{stats.componentTypes ?? '—'} types</div></div>
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">Pool memory</div><div className="text-lg font-semibold">{formatBytes(stats.componentBytes)}</div><div className="text-[10px]">reported by backend</div></div>
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">System time</div><div className="text-lg font-semibold">{stats.systems.length ? `${formatNumber(frameTime)} ms` : '—'}</div><div className="text-[10px]">{stats.systems.filter(system => system.enabled).length} active</div></div>
              <div className={statCard}><div className="text-[9px] uppercase text-forge-text-muted">Next entity id</div><div className="text-lg font-semibold">{stats.nextEntityId ?? '—'}</div><div className="text-[10px]">reported by backend</div></div>
            </div>
          )}
          {stats.source && <div className="text-[10px] text-forge-text-dim">{stats.source}</div>}

          <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
            <section className="rounded-xl border border-forge-border bg-forge-surface/60">
              <div className="flex flex-wrap items-center gap-2 border-b border-forge-border px-3 py-2">
                <span className="text-[10px] font-semibold uppercase">{catalogOnly ? 'Catalog records' : 'Entities'}</span>
                <input value={filter} onChange={event => setFilter(event.target.value)} placeholder="Filter name, USD path or id" className="ml-auto w-52 rounded-md border border-forge-border bg-black/40 px-2 py-1 text-[11px]" />
                {!catalogOnly && <label className="flex items-center gap-1 text-[10px]"><input type="checkbox" checked={onlyDangerous} onChange={event => setOnlyDangerous(event.target.checked)} /> danger only</label>}
                <span className="text-[10px]">{visibleEntities.length}/{total}</span>
              </div>
              <div className="max-h-[360px] overflow-y-auto">
                <table className="w-full text-left text-[11px]">
                  <thead className="sticky top-0 bg-forge-panel/90 text-[9px] uppercase"><tr><th className="px-3 py-1.5">ID</th><th className="px-3 py-1.5">Name</th><th className="px-3 py-1.5">Parent</th><th className="px-3 py-1.5">Stress</th><th className="px-3 py-1.5">Temp</th><th className="px-3 py-1.5">Status</th></tr></thead>
                  <tbody>
                    {visibleEntities.map(entity => (
                      <tr key={entity.handle} onClick={() => setSelected(entity.handle)} className={`cursor-pointer border-t border-forge-border/50 ${selected === entity.handle ? 'bg-forge-accent/10' : ''}`}>
                        <td className="px-3 py-1.5 font-mono">{entity.id}</td>
                        <td className="px-3 py-1.5">{entity.catalogComponentName || entity.name}{entity.childCount > 0 && <span className="ml-1 text-[9px]">({entity.childCount})</span>}</td>
                        <td className="px-3 py-1.5">{entity.parentHandle || '—'}</td>
                        <td className="px-3 py-1.5">{entity.hasPhysics && entity.stress !== null ? formatNumber(entity.stress / 1e6) : '—'}</td>
                        <td className="px-3 py-1.5">{entity.hasPhysics && entity.temperature !== null ? formatNumber(entity.temperature - 273.15, 1) : '—'}</td>
                        <td className={`px-3 py-1.5 font-semibold ${statusColor(entity)}`}>{entityStatus(entity)}</td>
                      </tr>
                    ))}
                    {visibleEntities.length === 0 && <tr><td colSpan={6} className="px-3 py-4 text-center">No records match the filter.</td></tr>}
                  </tbody>
                </table>
              </div>
              {selectedEntity && <div className="border-t border-forge-border px-3 py-2 text-[10px] space-y-1">
                <div>Selected: <strong>{selectedEntity.catalogComponentName || selectedEntity.name}</strong></div>
                <div className="font-mono">{selectedEntity.usdPath}</div>
                {catalogOnly ? <div className="space-y-1">
                  <div>component id: {selectedEntity.catalogComponentId ?? '—'} · material id: {selectedEntity.catalogMaterialId ?? '—'}</div>
                  <div>material: {selectedEntity.catalogMaterialName ?? '—'} · catalog mass: {formatNumber(selectedEntity.catalogMassKg)} kg · catalog yield strength: {formatNumber(selectedEntity.catalogYieldStrengthMPa)} MPa</div>
                  <div>These are submitted catalog values, not computed engineering results.</div>
                </div> : <div className="mt-1 flex flex-wrap gap-3"><span>handle {selectedEntity.handle}</span><span>children {selectedEntity.childCount}</span><span>stress ratio {formatNumber(selectedEntity.stressRatio)}</span><span>temp ratio {formatNumber(selectedEntity.tempRatio)}</span></div>}
              </div>}
            </section>

            <section className="rounded-xl border border-forge-border bg-forge-surface/60">
              <div className="border-b border-forge-border px-3 py-2 text-[10px] font-semibold uppercase">System pipeline</div>
              <div className="divide-y divide-forge-border/60">
                {(stats.systems ?? []).map(system => <div key={system.name} className="px-3 py-2.5 space-y-1.5"><div className="flex items-center justify-between gap-2"><div><div className="text-[11px]">{system.name}</div><div className="text-[9px]">priority {system.priority} · {system.runs ?? '—'} runs</div></div><button disabled={busySystem === system.name} onClick={() => void toggleSystem(system)} className="rounded-md border px-2 py-1 text-[9px] uppercase">{system.enabled ? 'enabled' : 'disabled'}</button></div><div className="flex justify-between text-[9px]"><span>last {formatNumber(system.lastMs, 4)} ms</span><span>avg {formatNumber(system.avgMs, 4)} ms</span></div></div>)}
                {stats.systems.length === 0 && <div className="p-4 text-[11px] text-forge-text-muted">No live scheduler systems are available; controls are unavailable.</div>}
              </div>
            </section>
          </div>

          {!catalogOnly && <section className="rounded-xl border border-forge-border bg-forge-surface/60">
            <div className="border-b border-forge-border px-3 py-2 text-[10px] font-semibold uppercase">Component pools</div>
            <div className="grid grid-cols-2 gap-x-6 gap-y-1 px-4 py-3 md:grid-cols-3 lg:grid-cols-4">
              {stats.components.map(component => <div key={component.name} className="flex items-center justify-between text-[11px]"><span>{component.name}</span><span className="font-mono">{component.count}<span className="ml-2 text-[9px]">{formatBytes(component.totalBytes)}</span></span></div>)}
            </div>
          </section>}
        </>
      ) : <div role="status" className="text-sm text-forge-text-muted">ECS data unavailable. No values were inferred.</div>}
    </div>
  );
}
