/**
 * Virtual Workshop — a digital-twin workshop an engineer can walk through in
 * AR/VR (or desktop), lay out with real machines and materials, and test like a
 * real commissioning bay.
 *
 * Left: virtual store room (catalogue) · Centre: immersive 3D workshop ·
 * Right: layout / test bench / run history.
 */
import React, { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react';
import {
  Activity, Box, Boxes, CheckCircle2, ChevronRight, Cpu, Download,
  Gauge, History, LayoutGrid, Play, Plus, RefreshCw, Search,
  ShieldCheck, Square, Thermometer, Trash2, TriangleAlert, Upload, Wrench, Zap,
} from 'lucide-react';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useSessionEvents } from '../store/SessionEventContext';
import { ViewportGuard } from './viewport/ViewportGuard';
import { VirtualWorkshopViewport } from './VirtualWorkshopViewport';
import {
  catalogCategories,
  catalogSize,
  commitCustomMachine,
  createCustomMachine,
  CUSTOM_MACHINE_DEFAULTS,
  getCatalogItem,
  getProfile,
  isMachine,
  listCatalog,
  listProfiles,
  loadCustomMachines,
  TelemetrySimulator,
  TEST_PROFILES,
  CATEGORY_LABELS,
} from '../workshop/virtualWorkshop';
import type {
  CatalogItem,
  CustomMachineInput,
  ItemCategory,
  MachineState,
  PlacedItem,
  TelemetrySample,
  TestProfile,
  TestRun,
  WorkshopSession,
  XRMode,
  XRSupport,
} from '../workshop/virtualWorkshop';
import {
  canTest,
  createSession,
  inventorySummary,
  loadSession,
  parseSession,
  saveSession,
  serialiseSession,
  workshopReducer,
} from '../workshop/virtualWorkshop';
import { createTestRun, probeXRSupport, syncSessionToBackend } from '../services/virtualWorkshopApi';
import { COMPONENT_LIBRARY, FAMILY_LABELS, getLibraryModel } from './library/componentLibrary';
import { defaultParametricConfig, materialDensity, parametricDesignation, parametricEnvelope, type ParametricConfig } from './library/parametricComponents';
import { createParametricGeometry, geometryVolumeMm3 } from './library/parametricGeometry';
import { generateParametricPart } from './library/parametricScene';
import { ParametricObjectEditor } from './library/ParametricObjectEditor';
import type { SceneObject } from './BodyDesign/InteractivePartEditor';

const STARTER_LAYOUT = [
  'mac-cnc-mill',
  'mac-cnc-lathe',
  'mac-robot-arm',
  'mac-3d-printer',
  'mat-steel-bar',
  'mat-alu-sheet',
  'sf-extinguisher',
  'sf-eyewash',
];

const LIBRARY_FAMILIES = Array.from(new Set(
  COMPONENT_LIBRARY.filter(model => model.category !== 'reference').map(model => model.family),
));

const CATEGORY_ICONS: Record<ItemCategory, React.ReactNode> = {
  machine: <Cpu size={12} />,
  tool: <Wrench size={12} />,
  material: <Boxes size={12} />,
  component: <Box size={12} />,
  safety: <ShieldCheck size={12} />,
};

const STATE_BADGE: Record<MachineState, string> = {
  idle: 'text-forge-text-muted border-forge-border/50',
  running: 'text-forge-green border-forge-green/50',
  fault: 'text-forge-red border-forge-red/50',
  maintenance: 'text-forge-yellow border-forge-yellow/50',
};

const XR_BADGE: Record<XRMode, string> = {
  desktop: 'text-forge-text-muted border-forge-border/50',
  simulated: 'text-forge-yellow border-forge-yellow/50',
  vr: 'text-forge-green border-forge-green/50',
  ar: 'text-forge-purple border-forge-purple/50',
};

interface ActiveRun {
  instanceId: string;
  catalogId: string;
  profileId: string;
  profileName: string;
  timeScale: number;
}

type RightTab = 'layout' | 'test' | 'history';

export const VirtualWorkshop: React.FC = () => {
  const store = useForgeStore();
  const { addEvent } = useSessionEvents();

  const [session, dispatch] = useReducer(
    workshopReducer,
    null as WorkshopSession | null,
    initial => loadSession() ?? initial ?? createSession(),
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [category, setCategory] = useState<ItemCategory>('machine');
  const [family, setFamily] = useState('all');
  const [search, setSearch] = useState('');
  const [rightTab, setRightTab] = useState<RightTab>('test');
  const [xrSupport, setXrSupport] = useState<XRSupport | null>(null);
  const [savedAt, setSavedAt] = useState<Date | null>(null);
  const [busy, setBusy] = useState(false);

  const [activeRun, setActiveRun] = useState<ActiveRun | null>(null);
  const [liveSample, setLiveSample] = useState<TelemetrySample | null>(null);
  const [liveSamples, setLiveSamples] = useState<TelemetrySample[]>([]);
  const [lastResult, setLastResult] = useState<TestRun | null>(null);
  const [fault, setFault] = useState<'none' | 'bearing-wear' | 'coolant-loss' | 'spindle-unbalance'>('none');
  const [timeScale, setTimeScale] = useState(5);
  const [customItems, setCustomItems] = useState<CatalogItem[]>(() => loadCustomMachines());
  const [showBuilder, setShowBuilder] = useState(false);
  const [builder, setBuilder] = useState<CustomMachineInput>(CUSTOM_MACHINE_DEFAULTS);

  const simRef = useRef<TelemetrySimulator | null>(null);
  const timeScaleRef = useRef(timeScale);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => { timeScaleRef.current = timeScale; }, [timeScale]);

  // Persist every change (offline-first).
  useEffect(() => {
    saveSession(session);
    setSavedAt(new Date(session.updatedAt));
  }, [session]);

  // Probe immersive hardware once.
  useEffect(() => {
    let alive = true;
    void probeXRSupport().then(support => {
      if (!alive) return;
      setXrSupport(support);
      if (!support.vr && !support.ar) {
        store.showToast('No immersive headset detected — Simulated HMD rehearses the session.');
      }
    });
    return () => { alive = false; };
  }, [store]);

  const selected = useMemo(
    () => session.placed.find(p => p.instanceId === selectedId) ?? null,
    [session.placed, selectedId],
  );

  const selectedParametricObject = useMemo<SceneObject | null>(() => {
    if (!selected?.parametric) return null;
    try {
      const geometry = createParametricGeometry(selected.parametric);
      const envelope = parametricEnvelope(selected.parametric);
      return {
        id: selected.instanceId,
        name: selected.name,
        type: 'custom',
        // Workshop placement is edited in the viewport, not this CAD form.
        position: { x: 0, y: 0, z: 0 },
        size: envelope,
        parametric: selected.parametric,
        customGeometry: geometry,
      };
    } catch {
      return null;
    }
    // Moving a placed item must not regenerate its mesh on every drag frame.
  }, [selected?.instanceId, selected?.name, selected?.parametric]);
  useEffect(() => () => selectedParametricObject?.customGeometry?.dispose(), [selectedParametricObject]);

  const placeCatalogItem = (item: CatalogItem) => {
    if (item.parametricKind) {
      try {
        const config = defaultParametricConfig(item.parametricKind);
        const generated = generateParametricPart(config);
        generated.geometry.dispose();
        dispatch({ type: 'place', catalogId: item.id, parametric: config, massKg: generated.massKg });
        store.showToast(`Issued editable ${item.name}. Select it in the workshop to modify its specifications.`);
        addEvent('import', `Issued editable ${item.name}: ${parametricDesignation(config)}`, 'success');
      } catch (error) {
        store.showToast(`Could not generate ${item.name}: ${error instanceof Error ? error.message : String(error)}`);
      }
      return;
    }
    dispatch({ type: 'place', catalogId: item.id });
    addEvent('import', `Issued ${item.name} to workshop`, 'success');
  };

  const updateSelectedParametric = (config: ParametricConfig) => {
    if (!selected || !selectedParametricObject) return;
    try {
      const geometry = createParametricGeometry(config);
      const massKg = geometryVolumeMm3(geometry) * materialDensity(String(config.values.materialGrade)) / 1e9;
      geometry.dispose();
      dispatch({ type: 'updateParametric', instanceId: selected.instanceId, parametric: config, massKg });
      addEvent('import', `Updated workshop component: ${parametricDesignation(config)}`, 'success');
    } catch (error) {
      store.showToast(`Specification not applied: ${error instanceof Error ? error.message : String(error)}`);
      throw error;
    }
  };

  const machines = useMemo(() => session.placed.filter(canTest), [session.placed]);
  const testMachineId = canTest(selected) ? selected?.instanceId ?? machines[0]?.instanceId ?? '' : machines[0]?.instanceId ?? '';
  const testMachine = session.placed.find(p => p.instanceId === testMachineId) ?? null;
  const testProfileId = testMachine?.testProfileId ?? 'prof-acceptance';
  const testProfile = getProfile(testProfileId) ?? TEST_PROFILES[0];

  const filteredCatalog = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return listCatalog(category).filter(item => {
      const model = item.assetId ? getLibraryModel(item.assetId) : undefined;
      if (family !== 'all' && model?.family !== family) return false;
      return !needle ||
        item.name.toLowerCase().includes(needle) ||
        item.sku.toLowerCase().includes(needle) ||
        item.description.toLowerCase().includes(needle);
    });
  }, [category, family, search, customItems]);

  const buildMachine = () => {
    const item = createCustomMachine(builder);
    setCustomItems(prev => commitCustomMachine(item, prev));
    setBuilder({ ...CUSTOM_MACHINE_DEFAULTS, name: '' });
    setShowBuilder(false);
    setCategory('machine');
    store.showToast(`Built "${item.name}" — ${item.machine!.axes} axes, ${item.machine!.spindleRpm[1]} rpm`);
    addEvent('import', `Built custom machine: ${item.name}`, 'success');
  };

  // ── Test execution ─────────────────────────────────────────────────────────
  // The completion handler is kept in a ref so the interval effect depends only
  // on `activeRun` and is not torn down by unrelated context re-renders.
  const completeRef = useRef<(sim: TelemetrySimulator, run: ActiveRun) => void>(() => {});
  useEffect(() => {
    completeRef.current = (sim, run) => {
      const evaluation = sim.evaluate();
      const record = createTestRun({
        instanceId: run.instanceId,
        catalogId: run.catalogId,
        profileId: run.profileId,
        profileName: run.profileName,
        durationSec: sim.elapsed,
        samples: sim.samples,
        evaluation,
        status: sim.wasAborted ? 'aborted' : evaluation.passed ? 'passed' : 'failed',
      });
      dispatch({ type: 'recordRun', run: record });
      dispatch({ type: 'setState', instanceId: run.instanceId, state: 'idle' });
      setLastResult(record);
      setActiveRun(null);
      simRef.current = null;
      store.showToast(
        record.status === 'aborted'
          ? 'Test aborted'
          : evaluation.passed
            ? `Acceptance test PASSED · ${run.profileName}`
            : `Acceptance test FAILED · ${run.profileName}`,
        record.status === 'aborted' ? 'info' : evaluation.passed ? 'success' : 'error',
      );
      addEvent('simulation', `Virtual test ${record.status}: ${run.profileName}`, evaluation.passed ? 'success' : 'critical');
    };
  });

  useEffect(() => {
    if (!activeRun) return;
    const sim = simRef.current;
    if (!sim) return;
    const id = window.setInterval(() => {
      const emitted = sim.step(0.1 * timeScaleRef.current);
      if (emitted.length > 0) {
        setLiveSample(emitted[emitted.length - 1]);
        setLiveSamples(prev => [...prev, ...emitted].slice(-800));
      }
      if (sim.finished) {
        window.clearInterval(id);
        completeRef.current(sim, activeRun);
      }
    }, 100);
    return () => window.clearInterval(id);
  }, [activeRun]);

  const startTest = () => {
    if (!testMachine) {
      store.showToast('Place a machine in the workshop before running a test.');
      return;
    }
    if (activeRun) return;
    const item = getCatalogItem(testMachine.catalogId);
    const profile = getProfile(testProfileId) ?? TEST_PROFILES[0];
    if (!item?.machine) {
      store.showToast('Only machines can be test-run.');
      return;
    }
    const sim = new TelemetrySimulator(item, profile, {
      seed: Math.floor(Math.random() * 1_000_000),
      fault,
    });
    simRef.current = sim;
    setLiveSamples([]);
    setLiveSample(null);
    setLastResult(null);
    setActiveRun({
      instanceId: testMachine.instanceId,
      catalogId: testMachine.catalogId,
      profileId: profile.id,
      profileName: profile.name,
      timeScale,
    });
    dispatch({ type: 'setState', instanceId: testMachine.instanceId, state: 'running' });
    dispatch({ type: 'assignProfile', instanceId: testMachine.instanceId, profileId: profile.id });
    addEvent('simulation', `Started ${profile.name} on ${item.name}`, 'info');
  };

  const abortTest = () => {
    const sim = simRef.current;
    if (!sim) return;
    sim.abort();
  };

  // ── Session actions ────────────────────────────────────────────────────────
  const loadStarter = () => {
    STARTER_LAYOUT.forEach(id => dispatch({ type: 'place', catalogId: id }));
    addEvent('import', `Starter workshop loaded (${STARTER_LAYOUT.length} items)`, 'success');
  };

  const exportSession = () => {
    const blob = new Blob([serialiseSession(session)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `${session.name.replace(/[^a-z0-9]+/gi, '_') || 'workshop'}.workshop.json`;
    anchor.click();
    URL.revokeObjectURL(url);
    addEvent('export', `Workshop exported: ${session.name}`, 'success');
  };

  const importSession = async (file: File) => {
    try {
      const sessionParsed = parseSession(await file.text());
      dispatch({ type: 'load', session: sessionParsed });
      setSelectedId(null);
      store.showToast(`Loaded workshop "${sessionParsed.name}"`);
      addEvent('import', `Workshop imported: ${sessionParsed.name}`, 'success');
    } catch (error) {
      store.showToast(`Import failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  };

  const syncSession = async () => {
    setBusy(true);
    const result = await syncSessionToBackend(session);
    setBusy(false);
    store.showToast(
      result.ok
        ? `Workshop synced to backend (${result.remoteId ?? 'saved'})`
        : 'Backend unavailable — workshop stays saved locally',
      result.ok ? 'success' : 'info',
    );
    addEvent('export', `Workshop sync ${result.ok ? 'ok' : 'offline'}`, result.ok ? 'success' : 'info');
  };

  const resetSession = () => {
    dispatch({ type: 'reset', name: session.name });
    setSelectedId(null);
    setLastResult(null);
    setLiveSamples([]);
    setLiveSample(null);
    store.showToast('Workshop cleared — catalogue items removed');
  };

  const handleXRModeChange = useCallback((mode: XRMode) => {
    dispatch({ type: 'setXRMode', mode });
  }, []);

  const handleViewportError = useCallback((message: string) => {
    store.showToast(message);
  }, [store]);

  const handleViewportStatus = useCallback((message: string) => {
    store.showToast(message);
  }, [store]);

  const handleSelect = useCallback((id: string | null) => {
    setSelectedId(id);
  }, []);

  const handleMove = useCallback((instanceId: string, position: { x: number; y: number; z: number }) => {
    dispatch({ type: 'move', instanceId, position });
  }, []);

  const summary = inventorySummary(session);

  return (
    <div className="flex flex-col h-full min-h-0 bg-forge-black">
      {/* ── Session bar ─────────────────────────────────────────────────────── */}
      <div className="flex items-center gap-3 px-3 py-2 border-b border-forge-border/30 bg-forge-dark/70 flex-shrink-0">
        <div className="flex items-center gap-2">
          <LayoutGrid size={14} className="text-forge-accent" />
          <input
            value={session.name}
            onChange={e => dispatch({ type: 'rename', name: e.target.value })}
            className="bg-transparent text-[12px] font-mono tracking-wider text-forge-text outline-none border-b border-transparent focus:border-forge-accent/50 w-52"
            aria-label="Workshop name"
          />
        </div>
        <span className={`px-2 py-0.5 rounded border text-[9px] font-mono ${XR_BADGE[session.xrMode]}`}>
          {session.xrMode.toUpperCase()}
        </span>
        <span className="text-[9px] font-mono text-forge-text-muted">
          {summary.placedCount} ITEMS · {summary.totalMassKg} kg · {summary.totalPowerKw} kW
        </span>
        <span className="text-[9px] font-mono text-forge-text-muted">
          {summary.passedRuns}/{summary.testRuns} TESTS PASS
        </span>
        <div className="ml-auto flex items-center gap-1.5">
          {session.placed.length === 0 && (
            <button onClick={loadStarter} className="flex items-center gap-1 px-2 py-1 rounded text-[10px] font-mono text-forge-accent border border-forge-accent/40 hover:bg-forge-accent/10">
              <Plus size={11} /> STARTER LAYOUT
            </button>
          )}
          <button onClick={() => fileInputRef.current?.click()} title="Import workshop JSON" className="p-1.5 rounded text-forge-text-muted hover:text-forge-text hover:bg-forge-surface">
            <Upload size={13} />
          </button>
          <button onClick={exportSession} title="Export workshop JSON" className="p-1.5 rounded text-forge-text-muted hover:text-forge-text hover:bg-forge-surface">
            <Download size={13} />
          </button>
          <button onClick={syncSession} disabled={busy} title="Sync to backend (optional)" className="p-1.5 rounded text-forge-text-muted hover:text-forge-text hover:bg-forge-surface disabled:opacity-40">
            <RefreshCw size={13} className={busy ? 'animate-spin' : ''} />
          </button>
          <button onClick={resetSession} title="Clear workshop" className="p-1.5 rounded text-forge-text-muted hover:text-forge-red hover:bg-forge-surface">
            <Trash2 size={13} />
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept="application/json,.json"
            className="hidden"
            onChange={e => {
              const file = e.target.files?.[0];
              if (file) void importSession(file);
              e.target.value = '';
            }}
          />
          <span className="text-[8px] font-mono text-forge-text-muted">
            {savedAt ? `SAVED ${savedAt.toLocaleTimeString()}` : 'LOCAL'}
          </span>
        </div>
      </div>

      <div className="flex flex-1 min-h-0">
        {/* ── Catalogue (virtual store room) ───────────────────────────────── */}
        <aside className="w-64 flex-shrink-0 border-r border-forge-border/30 bg-forge-dark/40 flex flex-col min-h-0">
          <div className="p-2 border-b border-forge-border/30">
            <div className="flex items-center gap-1.5 px-2 py-1.5 rounded bg-forge-surface/60 border border-forge-border/40">
              <Search size={12} className="text-forge-text-muted" />
              <input
                value={search}
                onChange={e => setSearch(e.target.value)}
                placeholder="Search store room"
                className="bg-transparent outline-none text-[11px] font-mono text-forge-text placeholder:text-forge-text-muted w-full"
              />
            </div>
            <button
              onClick={() => setShowBuilder(v => !v)}
              className="mt-2 w-full flex items-center justify-center gap-1.5 px-2 py-1.5 rounded border border-forge-purple/40 text-forge-purple text-[10px] font-mono tracking-wider hover:bg-forge-purple/10"
            >
              <Wrench size={11} /> {showBuilder ? 'CLOSE BUILDER' : 'BUILD MACHINE'}
            </button>
            {showBuilder && (
              <div className="mt-2 rounded border border-forge-purple/40 bg-forge-surface/40 p-2 space-y-1.5">
                <div className="grid grid-cols-2 gap-1.5">
                  <div className="col-span-2">
                    <BuilderField label="MACHINE NAME" ariaLabel="Machine name" value={builder.name} onChange={v => setBuilder(b => ({ ...b, name: v }))} />
                  </div>
                  <BuilderField label="AXES" value={builder.axes} onChange={v => setBuilder(b => ({ ...b, axes: Number(v) }))} />
                  <BuilderField label="MAX SPINDLE (RPM)" value={builder.maxSpindleRpm} onChange={v => setBuilder(b => ({ ...b, maxSpindleRpm: Number(v) }))} />
                  <BuilderField label="POWER (kW)" value={builder.powerKw} onChange={v => setBuilder(b => ({ ...b, powerKw: Number(v) }))} />
                  <BuilderField label="ACCURACY (µm)" value={builder.accuracyMicron} onChange={v => setBuilder(b => ({ ...b, accuracyMicron: Number(v) }))} />
                  <BuilderField label="ENVELOPE X (mm)" value={builder.envelopeMm.x} onChange={v => setBuilder(b => ({ ...b, envelopeMm: { ...b.envelopeMm, x: Number(v) } }))} />
                  <BuilderField label="ENVELOPE Y (mm)" value={builder.envelopeMm.y} onChange={v => setBuilder(b => ({ ...b, envelopeMm: { ...b.envelopeMm, y: Number(v) } }))} />
                  <BuilderField label="ENVELOPE Z (mm)" value={builder.envelopeMm.z} onChange={v => setBuilder(b => ({ ...b, envelopeMm: { ...b.envelopeMm, z: Number(v) } }))} />
                  <BuilderField label="PAYLOAD (kg)" value={builder.payloadKg} onChange={v => setBuilder(b => ({ ...b, payloadKg: Number(v) }))} />
                </div>
                <button
                  onClick={buildMachine}
                  className="w-full px-2 py-1.5 rounded bg-forge-purple/20 text-forge-purple border border-forge-purple/50 text-[10px] font-mono tracking-wider hover:bg-forge-purple/30"
                >
                  CREATE MACHINE
                </button>
              </div>
            )}
            <div className="flex flex-wrap gap-1 mt-2">
              {catalogCategories().map(cat => (
                <button
                  key={cat}
                  onClick={() => { setCategory(cat); setFamily('all'); }}
                  className={`flex items-center gap-1 px-2 py-1 rounded text-[9px] font-mono tracking-wider border transition-colors ${
                    category === cat
                      ? 'border-forge-accent/50 text-forge-accent bg-forge-accent/10'
                      : 'border-forge-border/40 text-forge-text-muted hover:text-forge-text'
                  }`}
                >
                  {CATEGORY_ICONS[cat]}
                  {CATEGORY_LABELS[cat].toUpperCase()}
                </button>
              ))}
            </div>
            {category === 'component' && (
              <div className="mt-2 border-t border-forge-border/30 pt-2">
                <div className="text-[8px] font-mono text-forge-text-muted mb-1">3D COMPONENT FAMILY</div>
                <div className="flex flex-wrap gap-1">
                  {[{ id: 'all', label: 'ALL' }, ...LIBRARY_FAMILIES.map(id => ({ id, label: FAMILY_LABELS[id] ?? id }))].map(option => (
                    <button
                      key={option.id}
                      onClick={() => setFamily(option.id)}
                      className={`px-2 py-1 rounded text-[8px] font-mono border transition-colors ${
                        family === option.id
                          ? 'border-forge-purple/50 text-forge-purple bg-forge-purple/10'
                          : 'border-forge-border/40 text-forge-text-muted hover:text-forge-text'
                      }`}
                    >
                      {option.label.toUpperCase()}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
          <div className="flex-1 overflow-y-auto p-2 space-y-1.5">
            {filteredCatalog.length === 0 && (
              <div className="text-[10px] font-mono text-forge-text-muted p-2">No items match.</div>
            )}
            {filteredCatalog.map(item => (
              <CatalogCard
                key={item.id}
                item={item}
                custom={Boolean(item.specs.custom)}
                onAdd={() => placeCatalogItem(item)}
              />
            ))}
          </div>
          <div className="p-2 border-t border-forge-border/30 text-[8px] font-mono text-forge-text-muted">
            OFFLINE STORE ROOM · {catalogSize()} SKUs
            {customItems.length > 0 ? ` · ${customItems.length} BUILT` : ''}
          </div>
        </aside>

        {/* ── 3D workshop ──────────────────────────────────────────────────── */}
        <div className="flex-1 min-w-0 min-h-0">
          <ViewportGuard featureName="Virtual Workshop viewport">
            <VirtualWorkshopViewport
              session={session}
              selectedId={selectedId}
              onSelect={handleSelect}
              onMove={handleMove}
              xrMode={session.xrMode}
              xrSupport={xrSupport}
              onXRModeChange={handleXRModeChange}
              onError={handleViewportError}
              onStatus={handleViewportStatus}
              runningInstanceId={activeRun?.instanceId ?? null}
            />
          </ViewportGuard>
        </div>

        {/* ── Right panel ──────────────────────────────────────────────────── */}
        <aside className="w-80 flex-shrink-0 border-l border-forge-border/30 bg-forge-dark/40 flex flex-col min-h-0">
          <div className="flex border-b border-forge-border/30">
            {([
              { id: 'layout', label: 'LAYOUT', icon: <LayoutGrid size={11} /> },
              { id: 'test', label: 'TEST BENCH', icon: <Activity size={11} /> },
              { id: 'history', label: 'HISTORY', icon: <History size={11} /> },
            ] as { id: RightTab; label: string; icon: React.ReactNode }[]).map(tab => (
              <button
                key={tab.id}
                onClick={() => setRightTab(tab.id)}
                className={`flex-1 flex items-center justify-center gap-1 py-2 text-[9px] font-mono tracking-wider border-b-2 transition-colors ${
                  rightTab === tab.id
                    ? 'border-forge-accent text-forge-accent'
                    : 'border-transparent text-forge-text-muted hover:text-forge-text'
                }`}
              >
                {tab.icon}
                {tab.label}
              </button>
            ))}
          </div>

          <div className="flex-1 overflow-y-auto min-h-0">
            {selectedParametricObject && (
              <div className="border-b border-forge-border/30 p-2">
                <ParametricObjectEditor object={selectedParametricObject} onChange={updateSelectedParametric} />
              </div>
            )}
            {rightTab === 'layout' && (
              <LayoutPanel
                session={session}
                selectedId={selectedId}
                onSelect={setSelectedId}
                onRotate={(id, delta) => dispatch({ type: 'rotate', instanceId: id, deltaDeg: delta })}
                onRemove={id => {
                  dispatch({ type: 'remove', instanceId: id });
                  if (selectedId === id) setSelectedId(null);
                }}
                summary={summary}
              />
            )}

            {rightTab === 'test' && (
              <TestBenchPanel
                machines={machines}
                testMachine={testMachine}
                testProfile={testProfile}
                onSelectMachine={id => setSelectedId(id)}
                onProfileChange={profileId => {
                  if (testMachine) dispatch({ type: 'assignProfile', instanceId: testMachine.instanceId, profileId });
                }}
                fault={fault}
                onFaultChange={setFault}
                timeScale={timeScale}
                onTimeScaleChange={setTimeScale}
                activeRun={activeRun}
                liveSample={liveSample}
                liveSamples={liveSamples}
                lastResult={lastResult}
                onStart={startTest}
                onAbort={abortTest}
              />
            )}

            {rightTab === 'history' && <HistoryPanel session={session} onSelectRun={setLastResult} />}
          </div>
        </aside>
      </div>
    </div>
  );
};

// ── Catalogue card ───────────────────────────────────────────────────────────

const BuilderField: React.FC<{
  label: string;
  value: number | string;
  onChange: (value: string) => void;
  ariaLabel?: string;
}> = ({ label, value, onChange, ariaLabel }) => (
  <label className="block">
    <span className="text-[8px] font-mono text-forge-text-muted">{label}</span>
    <input
      type={typeof value === 'number' ? 'number' : 'text'}
      value={value}
      aria-label={ariaLabel}
      onChange={e => onChange(e.target.value)}
      className="mt-0.5 w-full rounded bg-forge-black/50 border border-forge-border/40 px-1.5 py-1 text-[10px] font-mono text-forge-text outline-none focus:border-forge-purple/60"
    />
  </label>
);

const CatalogCard: React.FC<{ item: CatalogItem; custom?: boolean; onAdd: () => void }> = ({ item, custom, onAdd }) => (
  <div className="rounded-lg border border-forge-border/40 bg-forge-surface/40 p-2 hover:border-forge-accent/40 transition-colors">
    <div className="flex items-start justify-between gap-2">
      <div className="min-w-0">
        <div className="text-[11px] font-mono text-forge-text truncate">{item.name}</div>
        <div className="text-[8px] font-mono text-forge-text-muted">{item.sku}</div>
      </div>
      <div className="flex gap-1 flex-shrink-0">
        {custom && (
          <span className="px-1.5 py-0.5 rounded bg-forge-purple/15 text-forge-purple text-[8px] font-mono">
            BUILT
          </span>
        )}
        {isMachine(item) && (
          <span className="px-1.5 py-0.5 rounded bg-forge-accent/15 text-forge-accent text-[8px] font-mono">
            MACHINE
          </span>
        )}
        {item.parametricKind && (
          <span className="px-1.5 py-0.5 rounded bg-forge-green/15 text-forge-green text-[8px] font-mono">EDITABLE</span>
        )}
        {item.assetId && (
          <span
            className="px-1.5 py-0.5 rounded bg-forge-purple/15 text-forge-purple text-[8px] font-mono"
            title={getLibraryModel(item.assetId)?.notes}
          >
            3D {item.specs.format}
          </span>
        )}
      </div>
    </div>
    <p className="text-[9px] font-sans text-forge-text-dim mt-1 line-clamp-2">{item.description}</p>
    <div className="flex items-center justify-between mt-1.5">
      <span className="text-[8px] font-mono text-forge-text-muted">
        {item.footprint.x.toFixed(3)}×{item.footprint.z.toFixed(3)} m · {item.parametricKind ? 'mass estimated on add' : item.massKg > 0 ? `${item.massKg} kg` : 'mass unknown'}
        {item.powerKw ? ` · ${item.powerKw} kW` : ''}
      </span>
      <button
        onClick={onAdd}
        className="flex items-center gap-1 px-2 py-0.5 rounded bg-forge-green/15 text-forge-green border border-forge-green/40 text-[9px] font-mono hover:bg-forge-green/25"
      >
        <Plus size={10} /> ADD
      </button>
    </div>
  </div>
);

// ── Layout panel ─────────────────────────────────────────────────────────────

interface LayoutPanelProps {
  session: WorkshopSession;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  onRotate: (id: string, delta: number) => void;
  onRemove: (id: string) => void;
  summary: ReturnType<typeof inventorySummary>;
}

const LayoutPanel: React.FC<LayoutPanelProps> = ({ session, selectedId, onSelect, onRotate, onRemove, summary }) => (
  <div className="p-2 space-y-2">
    <div className="grid grid-cols-2 gap-1.5">
      {[
        { label: 'PLACED', value: summary.placedCount },
        { label: 'TOTAL MASS', value: `${summary.totalMassKg} kg` },
        { label: 'CONNECTED LOAD', value: `${summary.totalPowerKw} kW` },
        { label: 'TEST RUNS', value: summary.testRuns },
      ].map(stat => (
        <div key={stat.label} className="rounded border border-forge-border/40 bg-forge-surface/40 p-2">
          <div className="text-[8px] font-mono text-forge-text-muted">{stat.label}</div>
          <div className="text-[12px] font-mono text-forge-text">{stat.value}</div>
        </div>
      ))}
    </div>

    {session.placed.length === 0 && (
      <div className="rounded border border-forge-border/40 bg-forge-surface/30 p-3 text-[10px] font-mono text-forge-text-muted text-center">
        Workshop is empty. Add machines from the store room.
      </div>
    )}

    <div className="space-y-1">
      {session.placed.map(placed => {
        const item = getCatalogItem(placed.catalogId);
        const active = placed.instanceId === selectedId;
        return (
          <div
            key={placed.instanceId}
            onClick={() => onSelect(active ? null : placed.instanceId)}
            className={`rounded border p-2 cursor-pointer transition-colors ${
              active ? 'border-forge-accent/60 bg-forge-accent/10' : 'border-forge-border/40 bg-forge-surface/30 hover:border-forge-accent/30'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[10px] font-mono text-forge-text truncate">{placed.name}</div>
                <div className="text-[8px] font-mono text-forge-text-muted">
                  x {placed.position.x.toFixed(1)} · z {placed.position.z.toFixed(1)} · {placed.rotationDeg}°
                </div>
              </div>
              <span className={`px-1.5 py-0.5 rounded border text-[8px] font-mono flex-shrink-0 ${STATE_BADGE[placed.state]}`}>
                {placed.state.toUpperCase()}
              </span>
            </div>
            <div className="flex items-center gap-1 mt-1.5">
              <button
                onClick={e => { e.stopPropagation(); onRotate(placed.instanceId, -15); }}
                className="px-1.5 py-0.5 rounded border border-forge-border/40 text-forge-text-muted hover:text-forge-text text-[8px] font-mono"
              >
                ⟲ 15°
              </button>
              <button
                onClick={e => { e.stopPropagation(); onRotate(placed.instanceId, 15); }}
                className="px-1.5 py-0.5 rounded border border-forge-border/40 text-forge-text-muted hover:text-forge-text text-[8px] font-mono"
              >
                ⟳ 15°
              </button>
              <button
                onClick={e => { e.stopPropagation(); onRemove(placed.instanceId); }}
                className="ml-auto px-1.5 py-0.5 rounded border border-forge-red/40 text-forge-red hover:bg-forge-red/10 text-[8px] font-mono"
              >
                <Trash2 size={10} />
              </button>
            </div>
            {item?.machine && (
              <div className="text-[8px] font-mono text-forge-text-muted mt-1">
                {item.machine.axes} axes · {item.machine.spindleRpm[1]} rpm · {item.machine.control}
              </div>
            )}
          </div>
        );
      })}
    </div>
  </div>
);

// ── Test bench panel ─────────────────────────────────────────────────────────

interface TestBenchPanelProps {
  machines: PlacedItem[];
  testMachine: PlacedItem | null;
  testProfile: TestProfile;
  onSelectMachine: (id: string) => void;
  onProfileChange: (profileId: string) => void;
  fault: 'none' | 'bearing-wear' | 'coolant-loss' | 'spindle-unbalance';
  onFaultChange: (fault: 'none' | 'bearing-wear' | 'coolant-loss' | 'spindle-unbalance') => void;
  timeScale: number;
  onTimeScaleChange: (scale: number) => void;
  activeRun: ActiveRun | null;
  liveSample: TelemetrySample | null;
  liveSamples: TelemetrySample[];
  lastResult: TestRun | null;
  onStart: () => void;
  onAbort: () => void;
}

const TestBenchPanel: React.FC<TestBenchPanelProps> = ({
  machines,
  testMachine,
  testProfile,
  onSelectMachine,
  onProfileChange,
  fault,
  onFaultChange,
  timeScale,
  onTimeScaleChange,
  activeRun,
  liveSample,
  liveSamples,
  lastResult,
  onStart,
  onAbort,
}) => {
  const item = testMachine ? getCatalogItem(testMachine.catalogId) : null;
  const caps = item?.machine;

  return (
    <div className="p-2 space-y-2">
      {/* Machine selector */}
      <label className="block">
        <span className="text-[8px] font-mono text-forge-text-muted">MACHINE UNDER TEST</span>
        <select
          value={testMachine?.instanceId ?? ''}
          onChange={e => onSelectMachine(e.target.value)}
          disabled={machines.length === 0}
          className="mt-0.5 w-full rounded bg-forge-surface/60 border border-forge-border/40 px-2 py-1.5 text-[10px] font-mono text-forge-text outline-none focus:border-forge-accent/50"
        >
          {machines.length === 0 && <option value="">No machines placed</option>}
          {machines.map(m => (
            <option key={m.instanceId} value={m.instanceId}>{m.name}</option>
          ))}
        </select>
      </label>

      {item && (
        <div className="rounded border border-forge-border/40 bg-forge-surface/30 p-2">
          <div className="text-[9px] font-mono text-forge-text">{item.name}</div>
          {caps && (
            <div className="text-[8px] font-mono text-forge-text-muted mt-1 space-y-0.5">
              <div>CONTROL · {caps.control}</div>
              <div>AXES · {caps.axes} · ENVELOPE · {caps.workEnvelopeMm.join(' × ')} mm</div>
              <div>ACCURACY · ±{caps.accuracyMicron} µm · PAYLOAD · {caps.payloadKg} kg</div>
              <div>POWER · {item.powerKw} kW · COOLANT · {caps.hasCoolant ? 'YES' : 'NO'}</div>
            </div>
          )}
        </div>
      )}

      {/* Profile selector */}
      <label className="block">
        <span className="text-[8px] font-mono text-forge-text-muted">TEST PROFILE</span>
        <select
          value={testProfile?.id ?? ''}
          onChange={e => onProfileChange(e.target.value)}
          className="mt-0.5 w-full rounded bg-forge-surface/60 border border-forge-border/40 px-2 py-1.5 text-[10px] font-mono text-forge-text outline-none focus:border-forge-accent/50"
        >
          {listProfiles().map(p => (
            <option key={p.id} value={p.id}>{p.name} · {p.durationSec}s</option>
          ))}
        </select>
      </label>
      {testProfile && (
        <p className="text-[9px] font-sans text-forge-text-dim">{testProfile.description}</p>
      )}

      {/* Fault injection + time scale */}
      <div className="grid grid-cols-2 gap-1.5">
        <label className="block">
          <span className="text-[8px] font-mono text-forge-text-muted">INJECT FAULT</span>
          <select
            value={fault}
            onChange={e => onFaultChange(e.target.value as typeof fault)}
            className="mt-0.5 w-full rounded bg-forge-surface/60 border border-forge-border/40 px-2 py-1.5 text-[10px] font-mono text-forge-text outline-none focus:border-forge-accent/50"
          >
            <option value="none">None</option>
            <option value="bearing-wear">Bearing wear</option>
            <option value="coolant-loss">Coolant loss</option>
            <option value="spindle-unbalance">Spindle unbalance</option>
          </select>
        </label>
        <label className="block">
          <span className="text-[8px] font-mono text-forge-text-muted">TIME SCALE</span>
          <select
            value={timeScale}
            onChange={e => onTimeScaleChange(Number(e.target.value))}
            className="mt-0.5 w-full rounded bg-forge-surface/60 border border-forge-border/40 px-2 py-1.5 text-[10px] font-mono text-forge-text outline-none focus:border-forge-accent/50"
          >
            <option value={1}>1× real time</option>
            <option value={5}>5×</option>
            <option value={20}>20×</option>
            <option value={60}>60×</option>
          </select>
        </label>
      </div>

      {/* Run controls */}
      <div className="flex gap-1.5">
        {!activeRun ? (
          <button
            onClick={onStart}
            disabled={!testMachine}
            className="flex-1 flex items-center justify-center gap-1.5 px-3 py-2 rounded bg-forge-green/15 text-forge-green border border-forge-green/40 text-[11px] font-mono hover:bg-forge-green/25 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <Play size={12} /> RUN TEST
          </button>
        ) : (
          <button
            onClick={onAbort}
            className="flex-1 flex items-center justify-center gap-1.5 px-3 py-2 rounded bg-forge-red/15 text-forge-red border border-forge-red/40 text-[11px] font-mono hover:bg-forge-red/25"
          >
            <Square size={12} /> ABORT
          </button>
        )}
      </div>

      {/* Live telemetry */}
      <div className="rounded border border-forge-border/40 bg-forge-surface/30 p-2">
        <div className="flex items-center justify-between">
          <span className="text-[8px] font-mono text-forge-text-muted">LIVE TELEMETRY</span>
          {activeRun && (
            <span className="text-[8px] font-mono text-forge-green">
              RUNNING · {liveSamples.length ? liveSample?.t.toFixed(1) : '0.0'} s
            </span>
          )}
        </div>
        <div className="grid grid-cols-4 gap-1 mt-1.5">
          <LiveStat icon={<Gauge size={10} />} label="RPM" value={liveSample ? Math.round(liveSample.rpm).toString() : '—'} />
          <LiveStat icon={<Thermometer size={10} />} label="TEMP" value={liveSample ? `${liveSample.tempC.toFixed(0)}°` : '—'} />
          <LiveStat icon={<Zap size={10} />} label="POWER" value={liveSample ? `${liveSample.powerKw.toFixed(1)}` : '—'} />
          <LiveStat icon={<Activity size={10} />} label="VIB" value={liveSample ? liveSample.vibrationMms.toFixed(1) : '—'} />
        </div>
        <TelemetryChart samples={liveSamples} />
      </div>

      {/* Result */}
      {lastResult && !activeRun && (
        <div className={`rounded border p-2 ${lastResult.status === 'passed' ? 'border-forge-green/50 bg-forge-green/10' : lastResult.status === 'aborted' ? 'border-forge-yellow/50 bg-forge-yellow/10' : 'border-forge-red/50 bg-forge-red/10'}`}>
          <div className="flex items-center gap-1.5">
            {lastResult.status === 'passed' ? (
              <CheckCircle2 size={13} className="text-forge-green" />
            ) : (
              <TriangleAlert size={13} className={lastResult.status === 'aborted' ? 'text-forge-yellow' : 'text-forge-red'} />
            )}
            <span className={`text-[11px] font-mono ${lastResult.status === 'passed' ? 'text-forge-green' : lastResult.status === 'aborted' ? 'text-forge-yellow' : 'text-forge-red'}`}>
              {lastResult.status === 'passed' ? 'PASS' : lastResult.status === 'aborted' ? 'ABORTED' : 'FAIL'}
            </span>
            <span className="text-[8px] font-mono text-forge-text-muted ml-auto">{lastResult.profileName}</span>
          </div>
          <div className="mt-1.5 space-y-1">
            {lastResult.results.map(result => (
              <div key={result.checkId} className="flex items-center justify-between gap-2 text-[9px] font-mono">
                <span className="text-forge-text-dim truncate">{result.label}</span>
                <span className={result.passed ? 'text-forge-green' : 'text-forge-red'}>
                  {result.observed}{result.unit} / {result.limit}{result.unit}
                </span>
              </div>
            ))}
          </div>
          <p className="text-[8px] font-sans text-forge-text-muted mt-1.5">{lastResult.summary}</p>
        </div>
      )}
    </div>
  );
};

const LiveStat: React.FC<{ icon: React.ReactNode; label: string; value: string }> = ({ icon, label, value }) => (
  <div className="rounded bg-forge-black/40 border border-forge-border/30 p-1.5 text-center">
    <div className="flex items-center justify-center gap-0.5 text-forge-text-muted">{icon}</div>
    <div className="text-[10px] font-mono text-forge-text mt-0.5">{value}</div>
    <div className="text-[7px] font-mono text-forge-text-muted">{label}</div>
  </div>
);

const TelemetryChart: React.FC<{ samples: TelemetrySample[] }> = ({ samples }) => {
  const width = 260;
  const height = 90;
  if (samples.length < 2) {
    return (
      <div
        className="mt-1.5 rounded bg-forge-black/40 border border-forge-border/30 flex items-center justify-center text-[8px] font-mono text-forge-text-muted"
        style={{ height }}
      >
        NO DATA
      </div>
    );
  }
  const temps = samples.map(s => s.tempC);
  const vibes = samples.map(s => s.vibrationMms);
  const tMin = Math.min(...temps);
  const tMax = Math.max(...temps);
  const vMin = Math.min(...vibes);
  const vMax = Math.max(...vibes);
  const x = (i: number) => (i / (samples.length - 1)) * width;
  const yT = (v: number) => height - ((v - tMin) / Math.max(1e-6, tMax - tMin || 1)) * (height - 6) - 3;
  const yV = (v: number) => height - ((v - vMin) / Math.max(1e-6, vMax - vMin || 1)) * (height - 6) - 3;
  const path = (values: number[], yFn: (v: number) => number) =>
    values.map((v, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${yFn(v).toFixed(1)}`).join(' ');

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="mt-1.5 w-full rounded bg-forge-black/40 border border-forge-border/30" preserveAspectRatio="none">
      <path d={path(temps, yT)} fill="none" stroke="#ff8a3c" strokeWidth="1.4" />
      <path d={path(vibes, yV)} fill="none" stroke="#00d4ff" strokeWidth="1.4" />
      <line x1="0" y1={height - 1} x2={width} y2={height - 1} stroke="#2a2f38" strokeWidth="1" />
    </svg>
  );
};

// ── History panel ────────────────────────────────────────────────────────────

const HistoryPanel: React.FC<{ session: WorkshopSession; onSelectRun: (run: TestRun) => void }> = ({ session, onSelectRun }) => (
  <div className="p-2 space-y-1.5">
    {session.runs.length === 0 && (
      <div className="rounded border border-forge-border/40 bg-forge-surface/30 p-3 text-[10px] font-mono text-forge-text-muted text-center">
        No test runs yet.
      </div>
    )}
    {session.runs.map(run => {
      const item = getCatalogItem(run.catalogId);
      const placed = session.placed.find(p => p.instanceId === run.instanceId);
      const tone = run.status === 'passed' ? 'text-forge-green border-forge-green/40' : run.status === 'aborted' ? 'text-forge-yellow border-forge-yellow/40' : 'text-forge-red border-forge-red/40';
      return (
        <button
          key={run.id}
          onClick={() => onSelectRun(run)}
          className="w-full text-left rounded border border-forge-border/40 bg-forge-surface/30 p-2 hover:border-forge-accent/40 transition-colors"
        >
          <div className="flex items-center justify-between gap-2">
            <span className={`px-1.5 py-0.5 rounded border text-[8px] font-mono ${tone}`}>
              {run.status.toUpperCase()}
            </span>
            <span className="text-[8px] font-mono text-forge-text-muted">
              {new Date(run.startedAt).toLocaleTimeString()}
            </span>
          </div>
          <div className="text-[10px] font-mono text-forge-text mt-1">{run.profileName}</div>
          <div className="text-[8px] font-mono text-forge-text-muted truncate">
            {placed?.name ?? item?.name ?? run.catalogId} · {run.samples.length} samples · {run.durationSec.toFixed(0)} s
          </div>
          <div className="flex items-center gap-1 mt-1 text-[8px] font-mono text-forge-text-muted">
            <ChevronRight size={9} />
            {run.results.filter(r => r.passed).length}/{run.results.length} checks
          </div>
        </button>
      );
    })}
  </div>
);
