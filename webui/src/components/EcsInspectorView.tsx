/**
 * EcsInspectorView — live view of the EnTT registry (Plan 06).
 *
 * Data sources (both shape-compatible):
 *   - C++ engine  : GET /api/ecs/stats, /api/ecs/entities, /api/ecs/systems
 *                   (src/WebAPI/EcsApi.cpp, authoritative EnTT registry)
 *   - Node backend: same routes, catalog-derived snapshot for standalone web
 *
 * The badge in the header tells the operator which one answered.
 */
import { useCallback, useEffect, useMemo, useState } from 'react';

interface ComponentStat {
  name: string;
  count: number;
  bytesPerInstance: number;
  totalBytes: number;
}

interface SystemTiming {
  name: string;
  enabled: boolean;
  priority: number;
  lastMs: number;
  avgMs: number;
  runs: number;
}

interface EcsStats {
  ok: boolean;
  backend?: string;
  source?: string;
  entityCount: number;
  rootEntityCount: number;
  componentTypes: number;
  componentInstances: number;
  componentBytes: number;
  nextEntityId: number;
  frame?: number;
  components: ComponentStat[];
  systems: SystemTiming[];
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
  selected: boolean;
  visible: boolean;
  stress: number;
  temperature: number;
  stressRatio: number;
  tempRatio: number;
  dangerous: boolean;
}

interface EntitiesResponse {
  ok: boolean;
  total: number;
  returned: number;
  entities: EcsEntity[];
}

const COMPONENT_NAMES = [
  'Id',
  'Tag',
  'Transform',
  'WorldTransform',
  'Hierarchy',
  'Mesh',
  'Material',
  'PhysicsState',
  'Visibility',
  'Selection',
  'SimulationLink',
];

const BYTES_PER_INSTANCE: Record<string, number> = {
  Id: 8,
  Tag: 64,
  Transform: 72,
  WorldTransform: 80,
  Hierarchy: 32,
  Mesh: 56,
  Material: 48,
  PhysicsState: 56,
  Visibility: 1,
  Selection: 1,
  SimulationLink: 4,
};

function buildOfflineSnapshot(): { stats: EcsStats; entities: EcsEntity[] } {
  const sampleNames = ['Frame Base', 'Left Tower', 'Right Tower', 'Actuator Arm', 'Copper Busbar'];
  const entities: EcsEntity[] = [
    {
      handle: 1,
      id: 1,
      name: 'Actuated Bracket Study',
      usdPath: '/Root/Actuated_Bracket_Study_1',
      parentHandle: 0,
      childCount: sampleNames.length,
      hasMesh: false,
      hasMaterial: false,
      hasPhysics: false,
      selected: false,
      visible: true,
      stress: 0,
      temperature: 293.15,
      stressRatio: 0,
      tempRatio: 0,
      dangerous: false,
    },
    ...sampleNames.map((name, index) => {
      const stressRatio = 0.12 + index * 0.16;
      const tempRatio = 0.05 + index * 0.09;
      return {
        handle: 1000 + index,
        id: index + 2,
        name,
        usdPath: `/Root/${name.replace(/\s+/g, '_')}_${index + 2}`,
        parentHandle: 1,
        childCount: 0,
        hasMesh: true,
        hasMaterial: true,
        hasPhysics: true,
        selected: false,
        visible: true,
        stress: 120000 + index * 420000,
        temperature: 293.15 + tempRatio * 80,
        stressRatio,
        tempRatio,
        dangerous: stressRatio > 0.8 || tempRatio > 0.8,
      };
    }),
  ];

  const counts: Record<string, number> = {
    Id: entities.length,
    Tag: entities.length,
    Transform: entities.length,
    WorldTransform: entities.length,
    Hierarchy: 1,
    Mesh: sampleNames.length,
    Material: sampleNames.length,
    PhysicsState: sampleNames.length,
    Visibility: entities.length,
    Selection: entities.length,
    SimulationLink: sampleNames.length,
  };

  const components = COMPONENT_NAMES.map(name => ({
    name,
    count: counts[name],
    bytesPerInstance: BYTES_PER_INSTANCE[name] ?? 8,
    totalBytes: counts[name] * (BYTES_PER_INSTANCE[name] ?? 8),
  })).sort((a, b) => a.name.localeCompare(b.name));

  return {
    stats: {
      ok: true,
      backend: 'offline-demo',
      source: 'No backend reachable — showing a static EnTT registry sample.',
      entityCount: entities.length,
      rootEntityCount: 1,
      componentTypes: components.length,
      componentInstances: components.reduce((sum, c) => sum + c.count, 0),
      componentBytes: components.reduce((sum, c) => sum + c.totalBytes, 0),
      nextEntityId: entities.length + 1,
      frame: 0,
      components,
      systems: [
        { name: 'TransformHierarchy', enabled: true, priority: 0, lastMs: 0.014, avgMs: 0.016, runs: 0 },
        { name: 'StructuralThermal', enabled: true, priority: 100, lastMs: 0.061, avgMs: 0.058, runs: 0 },
      ],
    },
    entities,
  };
}

function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${bytes} B`;
}

const chip =
  'rounded-md border border-white/10 bg-black/55 px-2.5 py-1.5 text-[11px] leading-tight text-slate-200 backdrop-blur';

const statCard =
  'rounded-xl border border-forge-border bg-forge-surface/70 p-3 backdrop-blur';

function statusColor(entity: EcsEntity): string {
  if (entity.dangerous) return 'text-red-400';
  if (!entity.hasPhysics) return 'text-slate-400';
  return 'text-emerald-400';
}

export default function EcsInspectorView() {
  const [stats, setStats] = useState<EcsStats | null>(null);
  const [entities, setEntities] = useState<EcsEntity[]>([]);
  const [total, setTotal] = useState(0);
  const [filter, setFilter] = useState('');
  const [onlyDangerous, setOnlyDangerous] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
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
      const nextStats = (await statsResponse.json()) as EcsStats;
      const nextEntities = (await entitiesResponse.json()) as EntitiesResponse;
      setStats(nextStats);
      setEntities(Array.isArray(nextEntities.entities) ? nextEntities.entities : []);
      setTotal(Number(nextEntities.total) || 0);
    } catch {
      const fallback = buildOfflineSnapshot();
      setStats(fallback.stats);
      setEntities(fallback.entities);
      setTotal(fallback.entities.length);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    const run = () => {
      if (!cancelled) void load();
    };

    run();
    const timer = window.setInterval(run, 2500);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [load]);

  const toggleSystem = async (system: SystemTiming) => {
    const nextEnabled = !system.enabled;
    setBusySystem(system.name);

    // Optimistic update keeps the toggle responsive between polls.
    setStats(prev =>
      prev
        ? {
            ...prev,
            systems: prev.systems.map(item =>
              item.name === system.name ? { ...item, enabled: nextEnabled } : item,
            ),
          }
        : prev,
    );

    try {
      await fetch(`/api/ecs/systems/${encodeURIComponent(system.name)}/enabled`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: nextEnabled }),
      });
    } catch {
      // Offline: the optimistic toggle is all we can offer.
    } finally {
      setBusySystem(null);
      void load();
    }
  };

  const visibleEntities = useMemo(() => {
    const query = filter.trim().toLowerCase();
    return entities.filter(entity => {
      if (onlyDangerous && !entity.dangerous) return false;
      if (!query) return true;
      return (
        entity.name.toLowerCase().includes(query) ||
        entity.usdPath.toLowerCase().includes(query) ||
        String(entity.id) === query
      );
    });
  }, [entities, filter, onlyDangerous]);

  const selectedEntity = useMemo(
    () => entities.find(entity => entity.handle === selected) ?? null,
    [entities, selected],
  );

  const backendBadge = stats?.backend ?? 'unknown';
  const badgeClass =
    backendBadge === 'entt'
      ? 'border-emerald-500/40 text-emerald-300'
      : backendBadge === 'web-estimate'
        ? 'border-amber-500/40 text-amber-300'
        : 'border-slate-500/40 text-slate-300';

  const frameTime = stats?.systems.reduce((sum, system) => sum + (system.enabled ? system.lastMs : 0), 0) ?? 0;

  return (
    <div className="h-full overflow-y-auto bg-forge-bg p-5 space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[11px] uppercase tracking-[0.25em] text-forge-text-muted">
            Plan 06 · EnTT
          </div>
          <h1 className="text-xl font-semibold text-forge-text">ECS Inspector</h1>
          <p className="text-[11px] text-forge-text-dim">
            Entity/component pools, system pipeline and world transforms straight from the
            registry.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className={`${chip} ${badgeClass}`}>backend: {backendBadge}</span>
          <span className={chip}>frame {stats?.frame ?? 0}</span>
          <button
            onClick={() => void load()}
            className="rounded-md border border-forge-accent/40 bg-forge-accent/10 px-3 py-1.5 text-[11px] font-semibold text-forge-accent transition hover:bg-forge-accent/20"
          >
            Refresh
          </button>
        </div>
      </header>

      {loading ? (
        <div className="text-sm text-forge-text-dim">Loading registry…</div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            <div className={statCard}>
              <div className="text-[9px] uppercase tracking-wider text-forge-text-muted">
                Entities
              </div>
              <div className="text-lg font-semibold text-forge-text">
                {stats?.entityCount ?? 0}
              </div>
              <div className="text-[10px] text-forge-text-dim">
                {stats?.rootEntityCount ?? 0} roots
              </div>
            </div>
            <div className={statCard}>
              <div className="text-[9px] uppercase tracking-wider text-forge-text-muted">
                Component instances
              </div>
              <div className="text-lg font-semibold text-forge-text">
                {stats?.componentInstances ?? 0}
              </div>
              <div className="text-[10px] text-forge-text-dim">
                {stats?.componentTypes ?? 0} types
              </div>
            </div>
            <div className={statCard}>
              <div className="text-[9px] uppercase tracking-wider text-forge-text-muted">
                Pool memory
              </div>
              <div className="text-lg font-semibold text-forge-text">
                {formatBytes(stats?.componentBytes ?? 0)}
              </div>
              <div className="text-[10px] text-forge-text-dim">estimated</div>
            </div>
            <div className={statCard}>
              <div className="text-[9px] uppercase tracking-wider text-forge-text-muted">
                System time
              </div>
              <div className="text-lg font-semibold text-forge-text">
                {frameTime.toFixed(3)} ms
              </div>
              <div className="text-[10px] text-forge-text-dim">
                {stats?.systems.filter(system => system.enabled).length ?? 0} active
              </div>
            </div>
            <div className={statCard}>
              <div className="text-[9px] uppercase tracking-wider text-forge-text-muted">
                Next entity id
              </div>
              <div className="text-lg font-semibold text-forge-text">
                {stats?.nextEntityId ?? 0}
              </div>
              <div className="text-[10px] text-forge-text-dim">stable across saves</div>
            </div>
          </div>

          {stats?.source && (
            <div className="text-[10px] text-forge-text-dim">{stats.source}</div>
          )}

          <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
            {/* ---------------- Entities ---------------- */}
            <section className="rounded-xl border border-forge-border bg-forge-surface/60">
              <div className="flex flex-wrap items-center gap-2 border-b border-forge-border px-3 py-2">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-forge-text-muted">
                  Entities
                </span>
                <input
                  value={filter}
                  onChange={event => setFilter(event.target.value)}
                  placeholder="Filter name, USD path or id"
                  className="ml-auto w-52 rounded-md border border-forge-border bg-black/40 px-2 py-1 text-[11px] text-forge-text outline-none focus:border-forge-accent/60"
                />
                <label className="flex items-center gap-1 text-[10px] text-forge-text-dim">
                  <input
                    type="checkbox"
                    checked={onlyDangerous}
                    onChange={event => setOnlyDangerous(event.target.checked)}
                  />
                  danger only
                </label>
                <span className="text-[10px] text-forge-text-dim">
                  {visibleEntities.length}/{total}
                </span>
              </div>

              <div className="max-h-[360px] overflow-y-auto">
                <table className="w-full text-left text-[11px]">
                  <thead className="sticky top-0 bg-forge-panel/90 text-[9px] uppercase tracking-wider text-forge-text-muted">
                    <tr>
                      <th className="px-3 py-1.5">ID</th>
                      <th className="px-3 py-1.5">Name</th>
                      <th className="px-3 py-1.5">Parent</th>
                      <th className="px-3 py-1.5">Stress</th>
                      <th className="px-3 py-1.5">Temp</th>
                      <th className="px-3 py-1.5">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visibleEntities.map(entity => (
                      <tr
                        key={entity.handle}
                        onClick={() => setSelected(entity.handle)}
                        className={`cursor-pointer border-t border-forge-border/50 transition hover:bg-forge-accent/5 ${
                          selected === entity.handle ? 'bg-forge-accent/10' : ''
                        }`}
                      >
                        <td className="px-3 py-1.5 font-mono text-forge-text-dim">{entity.id}</td>
                        <td className="px-3 py-1.5 text-forge-text">
                          {entity.name}
                          {entity.childCount > 0 && (
                            <span className="ml-1 text-[9px] text-forge-text-dim">
                              ({entity.childCount})
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-1.5 text-forge-text-dim">
                          {entity.parentHandle || '—'}
                        </td>
                        <td className="px-3 py-1.5 text-forge-text">
                          {entity.hasPhysics ? (entity.stress / 1e6).toFixed(3) : '—'}
                        </td>
                        <td className="px-3 py-1.5 text-forge-text">
                          {entity.hasPhysics ? (entity.temperature - 273.15).toFixed(1) : '—'}
                        </td>
                        <td className={`px-3 py-1.5 font-semibold ${statusColor(entity)}`}>
                          {entity.hasPhysics ? (entity.dangerous ? 'DANGER' : 'OK') : 'GROUP'}
                        </td>
                      </tr>
                    ))}
                    {visibleEntities.length === 0 && (
                      <tr>
                        <td colSpan={6} className="px-3 py-4 text-center text-forge-text-dim">
                          No entities match the filter.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              {selectedEntity && (
                <div className="border-t border-forge-border px-3 py-2 text-[10px] text-forge-text-dim">
                  <div className="text-forge-text">
                    Selected: <span className="font-semibold">{selectedEntity.name}</span>
                  </div>
                  <div className="font-mono">{selectedEntity.usdPath}</div>
                  <div className="mt-1 flex flex-wrap gap-3">
                    <span>handle {selectedEntity.handle}</span>
                    <span>children {selectedEntity.childCount}</span>
                    <span>stress ratio {selectedEntity.stressRatio.toFixed(3)}</span>
                    <span>temp ratio {selectedEntity.tempRatio.toFixed(3)}</span>
                  </div>
                </div>
              )}
            </section>

            {/* ---------------- Systems ---------------- */}
            <section className="rounded-xl border border-forge-border bg-forge-surface/60">
              <div className="border-b border-forge-border px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-forge-text-muted">
                System pipeline
              </div>
              <div className="divide-y divide-forge-border/60">
                {(stats?.systems ?? []).map(system => (
                  <div key={system.name} className="px-3 py-2.5 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <div className="text-[11px] font-medium text-forge-text">{system.name}</div>
                        <div className="text-[9px] text-forge-text-dim">
                          priority {system.priority} · {system.runs} runs
                        </div>
                      </div>
                      <button
                        disabled={busySystem === system.name}
                        onClick={() => void toggleSystem(system)}
                        className={`rounded-md border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider transition ${
                          system.enabled
                            ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                            : 'border-slate-500/40 bg-slate-500/10 text-slate-400'
                        }`}
                      >
                        {system.enabled ? 'enabled' : 'disabled'}
                      </button>
                    </div>
                    <div className="h-1 w-full overflow-hidden rounded-full bg-black/40">
                      <div
                        className="h-full rounded-full bg-forge-accent transition-all"
                        style={{
                          width: `${Math.min(100, Math.max(3, system.lastMs * 4000))}%`,
                        }}
                      />
                    </div>
                    <div className="flex justify-between text-[9px] text-forge-text-dim">
                      <span>last {system.lastMs.toFixed(4)} ms</span>
                      <span>avg {system.avgMs.toFixed(4)} ms</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>

          {/* ---------------- Component pools ---------------- */}
          <section className="rounded-xl border border-forge-border bg-forge-surface/60">
            <div className="border-b border-forge-border px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-forge-text-muted">
              Component pools
            </div>
            <div className="grid grid-cols-2 gap-x-6 gap-y-1 px-4 py-3 md:grid-cols-3 lg:grid-cols-4">
              {(stats?.components ?? []).map(component => (
                <div key={component.name} className="flex items-center justify-between text-[11px]">
                  <span className="text-forge-text">{component.name}</span>
                  <span className="font-mono text-forge-text-dim">
                    {component.count}
                    <span className="ml-2 text-[9px]">{formatBytes(component.totalBytes)}</span>
                  </span>
                </div>
              ))}
            </div>
          </section>

          <div className="text-[10px] text-forge-text-dim">
            EnTT registry · component pools grow in place, entities are recycled with generation
            counters. Enable/disable toggles are applied to the running system scheduler.
          </div>
        </>
      )}
    </div>
  );
}
