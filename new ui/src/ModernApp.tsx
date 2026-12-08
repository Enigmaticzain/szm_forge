import React, { useState, useCallback, useEffect, useRef } from 'react';
import * as THREE from 'three';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';
import { useForgeStore } from './store/ForgeStoreContext';
import { useSessionEvents } from './store/SessionEventContext';
import { TopCommandBar } from './components/TopCommandBar';
import { ProjectHierarchy } from './components/ProjectHierarchy';
import { ViewportShell } from './components/ViewportShell';
import { AnalysisPanel } from './components/AnalysisPanel';
import { TimelineBar } from './components/TimelineBar';
import { DigitalTwinDashboard } from './components/DigitalTwinDashboard';
import { ManufacturingDashboard } from './components/ManufacturingDashboard';
import { AIWorkspace } from './components/AIWorkspace';
import { FleetCommand } from './components/FleetCommand';
import { SimulationWorkspace } from './components/SimulationWorkspace';
import { LoadingScreen } from './components/LoadingScreen';
import { PropertyInspector } from './components/PropertyInspector';
import { UnifiedGeometryWorkspace } from './components/geometry/UnifiedGeometryWorkspace';
import { PhysicsWorkspace } from './components/PhysicsWorkspace';
import ChemistryLabView from './components/ChemistryLabView';
import CircuitDesigner from './components/CircuitDesigner';
import { CommandCenterWorkspace } from './components/CommandCenterWorkspace';
import { NodeProgrammingWorkspace } from './components/NodeProgrammingWorkspace';
import { TextToCADPanel } from './components/TextToCADPanel';
import { NotificationCenter } from './components/NotificationCenter';
import { SettingsPanel } from './components/SettingsPanel';
import { GeometryWorkspace } from './components/GeometryWorkspace';
import { MechanicalWorkspace } from './components/MechanicalWorkspace';
import { OpticsWorkspace } from './components/OpticsWorkspace';
import { CombinedAssemblyWorkspace } from './components/CombinedAssemblyWorkspace';
import { TestingLabWorkspace } from './components/TestingLabWorkspace';
import { DockingWorkspaceManager } from './components/DockingWorkspaceManager';
import { Resizer } from './components/Resizer';
import { WorkspaceLayout } from './components/WorkspaceLayout';
import { useBackend } from './store/BackendContext';
import { useProject } from './store/ProjectContext';
import { useTooltips } from './store/TooltipContext';
import { tooltips } from './data/tooltips';
import { useAuth } from './store/AuthContext';
import { LoginScreen } from './components/LoginScreen';
import { KnowledgeWorkspace } from './components/KnowledgeWorkspace';
import { ActionObserver } from './components/ActionObserver';
import { RoboticsWorkspace } from './components/RoboticsWorkspace';
import { ActivityRail } from './components/ActivityRail';
import { CommandPalette } from './components/CommandPalette';
import { useTheme } from './store/ThemeContext';

const ModernApp: React.FC = () => {
  // Fast zero-delay startup for professional engineers (no artificial splash wait)
  const [loading, setLoading] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [showWorkspaces, setShowWorkspaces] = useState(false);
  const store = useForgeStore();
  const { addEvent } = useSessionEvents();
  const { user, logout } = useAuth();
  const { toggleColorScheme } = useTheme();
  const { connected, refresh } = useBackend();
  const {
    project,
    parts,
    members,
    measureLimits,
    solveAssembly,
    refresh: refreshProject,
    bodyParts,
    bodyJoints,
    setBodyParts,
    enqueueSketchImport,
  } = useProject();
  const furnitureLoadKg = project?.loadKg ?? 0;
  const { t } = useTooltips();
  const handleLoadComplete = useCallback(() => setLoading(false), []);
  const [fps, setFps] = useState(0);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [forceSketchMode, setForceSketchMode] = useState(false);
  const [importDragging, setImportDragging] = useState(false);
  const importInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let frames = 0;
    let last = performance.now();
    let raf = 0;
    const tick = (now: number) => {
      frames += 1;
      if (now - last >= 1000) {
        setFps(frames);
        frames = 0;
        last = now;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  // One-time honest notice when 3D can't work here; individual viewports
  // degrade themselves via ViewportGuard and keep the app chrome alive.
  const webglNoticeFired = useRef(false);
  const storeShowToast = store.showToast;
  useEffect(() => {
    if (webglNoticeFired.current) return;
    webglNoticeFired.current = true;
    void import('./components/viewport/ViewportGuard').then(({ detectWebGLSupport }) => {
      const support = detectWebGLSupport();
      if (!support.supported) {
        storeShowToast(`3D viewports need WebGL — ${support.reason ?? 'unavailable'}. Sketch, analysis and other 2D workspaces stay usable.`);
      }
    });
  }, [storeShowToast]);

  const handleImportFile = useCallback((file: File | null) => {
    if (!file) return;
    const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
    if (!['step', 'stp', 'stl', 'dxf'].includes(ext)) {
      store.showToast('Unsupported format — use .step .stp .stl or .dxf');
      return;
    }
    setImportFile(file);
  }, [store]);

  const addImportedToScene = useCallback(async () => {
    if (!importFile) {
      store.showToast('Select a CAD file first');
      return;
    }
    const ext = importFile.name.split('.').pop()?.toLowerCase() ?? '';
    const id = `import_${Date.now()}`;
    const name = importFile.name.replace(/\.[^.]+$/, '');

    try {
      if (ext === 'stl') {
        const buffer = await importFile.arrayBuffer();
        const geo = new STLLoader().parse(buffer);
        geo.computeBoundingBox();
        const box = geo.boundingBox!;
        const size = new THREE.Vector3();
        box.getSize(size);
        setBodyParts(prev => [
          ...prev,
          {
            id,
            name,
            type: 'box',
            position: { x: 0, y: 0, z: 0 },
            size: {
              x: Math.max(size.x, 1),
              y: Math.max(size.y, 1),
              z: Math.max(size.z, 1),
            },
            customGeometry: geo,
            bendAngle: 0,
          },
        ]);
      } else if (ext === 'step' || ext === 'stp') {
        // Real STEP import: OpenCascade (WASM) B-Rep → triangulated meshes.
        const { parseStepBytes, looksLikeStep } = await import('./offline/stepImport');
        const bytes = new Uint8Array(await importFile.arrayBuffer());
        if (!looksLikeStep(bytes)) {
          throw new Error(`"${importFile.name}" is not a valid STEP file (missing ISO-10303-21 header).`);
        }
        const summary = await parseStepBytes(bytes, name);
        if (summary.parts.length === 0) {
          throw new Error(summary.warnings[0] ?? 'No readable solids in this STEP file.');
        }
        setBodyParts(prev => [
          ...prev,
          ...summary.parts.map((p, i) => {
            const bbox = p.geometry.boundingBox;
            const sx = bbox ? bbox.max.x - bbox.min.x : 0.1;
            const sy = bbox ? bbox.max.y - bbox.min.y : 0.1;
            const sz = bbox ? bbox.max.z - bbox.min.z : 0.1;
            return {
              id: summary.parts.length > 1 ? `${id}_${i}` : id,
              name: p.name,
              type: 'custom' as const,
              position: { x: 0, y: 0, z: 0 },
              size: { x: sx, y: sy, z: sz },
              customGeometry: p.geometry,
              bendAngle: 0,
            };
          }),
        ]);
        const warnSuffix = summary.warnings.length ? ` (${summary.warnings.join('; ')})` : '';
        store.showToast(
          `Imported STEP: ${summary.parts.length} solid(s), ${Math.round(summary.totalTriangles)} triangles${warnSuffix}`,
        );
        addEvent(
          'import',
          `STEP import: ${name} — ${summary.parts.length} solid(s)${summary.warnings.length ? ', warnings emitted' : ''}`,
          summary.warnings.length ? 'warning' : 'success',
        );
      } else {
        // DXF: genuine 2D profile import into the Sketch workspace — parsed
        // client-side (offline-first), converted to real editable segments.
        const bytes = new Uint8Array(await importFile.arrayBuffer());
        const { parseDxfBytes, profileToSketchSegments } = await import('./offline/dxfImport');
        const parsed = parseDxfBytes(bytes, importFile.name);
        const segments = profileToSketchSegments(parsed.profiles[0], 360, 240);
        enqueueSketchImport({ name: importFile.name, segments, warnings: parsed.warnings });
        store.setWorkspace('geometry');
        setForceSketchMode(true);
        store.showToast(
          `DXF imported into SKETCH: ${segments.length} segments (${parsed.units})` +
          (parsed.warnings.length ? ` — ${parsed.warnings.join('; ')}` : ''),
        );
        addEvent(
          'import',
          `DXF → Sketch: ${name} — ${segments.length} segments${parsed.warnings.length ? ', warnings emitted' : ''}`,
          parsed.warnings.length ? 'warning' : 'success',
        );
        store.setImportDialogOpen(false);
        setImportFile(null);
        return;
      }
      store.setWorkspace('geometry');
      store.setImportDialogOpen(false);
      setImportFile(null);
      if (ext === 'stl') {
        store.showToast(`Added ${name} to scene`);
        addEvent('import', `STL import: ${name}`, 'success');
      }
    } catch (e: unknown) {
      store.showToast(`Import failed: ${e instanceof Error ? e.message : String(e)}`);
      addEvent('import', `Import failed: ${name}`, 'critical');
    }
  }, [importFile, setBodyParts, store]);

  const partStress = Object.fromEntries(parts.map(p => [p.name, p.stressRatio]));
  const hasModel = (project?.hasFurniture && parts.length > 0) || members.length > 0 || bodyParts.length > 0;

  const viewport = (
    <ViewportShell
      renderMode={store.renderMode}
      hasModel={hasModel}
      furnitureType={
        members.length
          ? undefined
          : project?.hasFurniture && project.furnitureType
            ? project.furnitureType
            : undefined
      }
      assemblyMembers={members.length ? members : undefined}
      bodyParts={bodyParts}
      bodyJoints={bodyJoints}
      partStress={partStress}
      loadKg={furnitureLoadKg}
    />
  );

  const leftPanel = (
    <>
      <div className="flex-1 overflow-hidden min-h-0">
        <ProjectHierarchy
          selectedNode={store.selectedNode}
          setSelectedNode={store.setSelectedNode}
        />
      </div>
      <PropertyInspector selectedNode={store.selectedNode} />
    </>
  );

  const rightPanel = <AnalysisPanel />;

  const runSolver = useCallback(async () => {
    if (!members.length && !project?.hasFurniture) {
      const message = bodyParts.length
        ? 'Simulation unavailable: imported scene parts are not connected to the structural solver yet.'
        : 'Simulation unavailable: create or load a supported model before running.';
      store.showToast(message);
      return;
    }

    store.setSimulationStatus('solving');
    store.setSolverProgress(0);
    for (let i = 1; i <= 10; i++) {
      await new Promise(r => setTimeout(r, 80));
      if (store.simulationPaused) return;
      store.setSolverProgress(i * 10);
    }
    await refresh();
    await refreshProject();
    if (members.length) {
      await solveAssembly(project?.materialId ?? 'MAT-STEEL-STRUCT', project?.loadKg ?? 200);
    } else if (project?.hasFurniture) {
      await measureLimits();
    }
    store.setSimulationStatus('complete');
    store.showToast('Solver finished');
  }, [bodyParts.length, measureLimits, members.length, project?.hasFurniture, project?.loadKg, project?.materialId, refresh, refreshProject, solveAssembly, store]);

  const handleQuickExportUSD = useCallback(async () => {
    if (bodyParts.length === 0) {
      store.showToast('Nothing to export — load or build a part first.');
      return;
    }
    try {
      const { sceneToUsda, downloadUsda } = await import('./offline/usdExport');
      const result = sceneToUsda(bodyParts, { projectName: project?.projectName ?? 'SZM Forge Scene' });
      downloadUsda(result);
      store.showToast(`Exported ${result.partCount} part(s) → ${result.fileName}`);
      addEvent('export', `USD export: ${result.fileName} — ${result.partCount} part(s)`, 'success');
    } catch (e) {
      store.showToast(`USD export failed: ${e instanceof Error ? e.message : String(e)}`);
    }
  }, [addEvent, bodyParts, project?.projectName, store]);

  // Global keyboard shortcuts for professional CAD/CAE engineering speed
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput =
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable);

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        store.setCommandPaletteOpen(v => !v);
        return;
      }

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'i') {
        e.preventDefault();
        store.setImportDialogOpen(true);
        return;
      }

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'd') {
        e.preventDefault();
        store.toggleCompareMode();
        return;
      }

      if ((e.ctrlKey || e.metaKey) && e.key === ',') {
        e.preventDefault();
        setShowSettings(v => !v);
        return;
      }

      if (e.altKey && e.key.toLowerCase() === 't') {
        e.preventDefault();
        toggleColorScheme();
        return;
      }

      if (e.key === 'F5') {
        e.preventDefault();
        void runSolver();
        return;
      }

      if (inInput || store.commandPaletteOpen || store.importDialogOpen || showSettings) return;

      if (e.altKey) {
        const map: Record<string, Parameters<typeof store.setWorkspace>[0]> = {
          '1': 'engineering',
          '2': 'geometry',
          '3': 'mechanical',
          '4': 'simulation',
          '5': 'testing-lab',
          '6': 'manufacturing',
          '7': 'circuit-design',
          '8': 'digital-twin',
          '9': 'ai-assistant',
          '0': 'command-center',
        };
        if (map[e.key]) {
          e.preventDefault();
          store.setWorkspace(map[e.key]);
          return;
        }
      }

      if (!e.ctrlKey && !e.metaKey && !e.altKey) {
        if (e.key === '[') {
          e.preventDefault();
          store.toggleLeftPanel();
        } else if (e.key === ']') {
          e.preventDefault();
          store.toggleAIPanel();
        } else if (e.key.toLowerCase() === 'w') {
          store.setRenderMode('wireframe');
        } else if (e.key.toLowerCase() === 'v') {
          store.setRenderMode('shaded');
        } else if (e.key.toLowerCase() === 'p') {
          store.setRenderMode('stress');
        } else if (e.key.toLowerCase() === 't') {
          store.setRenderMode('thermal');
        } else if (e.key.toLowerCase() === 'x') {
          store.setRenderMode(store.renderMode === 'xray' ? 'shaded' : 'xray');
        } else if (e.key.toLowerCase() === 'g') {
          store.toggleViewportGrid();
        } else if (e.key.toLowerCase() === 'f') {
          store.setViewportZoom(1);
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [runSolver, showSettings, store, toggleColorScheme]);

  const renderMainContent = () => {
    switch (store.workspace) {
      case 'digital-twin':
        return (
          <WorkspaceLayout
            left={leftPanel}
            center={<DigitalTwinDashboard />}
            right={rightPanel}
          />
        );
      case 'manufacturing':
        return (
          <WorkspaceLayout
            left={leftPanel}
            center={<ManufacturingDashboard />}
            right={rightPanel}
          />
        );
      case 'ai-assistant':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<AIWorkspace />}
            right={rightPanel}
          />
        );
      case 'fleet-command':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<FleetCommand />}
            right={rightPanel}
          />
        );
      case 'physics':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<PhysicsWorkspace />}
            showRight={false}
          />
        );
      case 'chemistry-lab':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<ChemistryLabView />}
            showRight={false}
          />
        );
      case 'circuit-design':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<CircuitDesigner />}
            showRight={false}
          />
        );
      case 'simulation':
        return (
          <WorkspaceLayout
            left={leftPanel}
            center={<SimulationWorkspace renderMode={store.renderMode} viewport={viewport} />}
            right={rightPanel}
          />
        );
      case 'geometry':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={
              <UnifiedGeometryWorkspace
                forceMode={forceSketchMode ? 'sketch' : undefined}
                onForceModeConsumed={() => setForceSketchMode(false)}
              />
            }
            showRight={false}
          />
        );
      case 'node-programming':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<NodeProgrammingWorkspace />}
            showRight={false}
          />
        );
      case 'text-to-cad':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<TextToCADPanel />}
            showRight={false}
          />
        );
      case 'command-center':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<CommandCenterWorkspace />}
            showRight={false}
          />
        );
      case 'knowledge-base':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<KnowledgeWorkspace />}
            showRight={false}
          />
        );
      case 'components':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<GeometryWorkspace />}
            showRight={false}
          />
        );
      case 'mechanical':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<MechanicalWorkspace />}
            showRight={false}
          />
        );
      case 'optics':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<OpticsWorkspace />}
            showRight={false}
          />
        );
      case 'robotics':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<RoboticsWorkspace />}
            showRight={false}
          />
        );
      case 'combined-assembly':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<CombinedAssemblyWorkspace />}
            showRight={false}
          />
        );
      case 'testing-lab':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<TestingLabWorkspace />}
            showRight={false}
          />
        );
      case 'engineering':
      default:
        return (
          <WorkspaceLayout left={leftPanel} center={viewport} right={rightPanel} />
        );
    }
  };

  const showBottomTimeline =
    store.workspace === 'engineering' ||
    store.workspace === 'simulation' ||
    store.workspace === 'digital-twin' ||
    store.workspace === 'manufacturing';

  if (loading) {
    return <LoadingScreen onComplete={handleLoadComplete} />;
  }

  if (!user) {
    return <LoginScreen />;
  }

  return (
    <div className="w-full h-full flex flex-col bg-forge-black overflow-hidden">
      <ActionObserver />
      <TopCommandBar
        workspace={store.workspace}
        setWorkspace={store.setWorkspace}
        renderMode={store.renderMode}
        setRenderMode={store.setRenderMode}
        solverProgress={store.solverProgress}
        simulationRunning={store.simulationStatus === 'solving' || store.simulationStatus === 'meshing'}
        simulationPaused={store.simulationPaused}
        onOpenNotifications={() => setShowNotifications(true)}
        onOpenSettings={() => setShowSettings(true)}
        onOpenWorkspaces={() => setShowWorkspaces(true)}
        onRunSimulation={runSolver}
        onPauseSimulation={store.pauseSimulation}
        onResumeSimulation={store.resumeSimulation}
        onResetSimulation={store.resetSimulation}
        onToggleAIPanel={store.toggleAIPanel}
        showAIPanel={store.showAIPanel}
        notificationCount={3}
      />

      {/* Main Workstation Shell: Far-Left 40px Activity Rail + Active Workspace & Collapsible Session Log */}
      <div className="flex-1 flex overflow-hidden min-h-0">
        <ActivityRail onOpenSettings={() => setShowSettings(true)} />

        <div className="flex-1 flex flex-col overflow-hidden min-h-0">
          <div className="flex-1 flex overflow-hidden min-h-0">{renderMainContent()}</div>

          {showBottomTimeline && store.showTimeline && (
            <>
              <Resizer
                orientation="horizontal"
                onResize={delta =>
                  store.setTimelineHeight(prev => Math.max(84, Math.min(260, prev - delta)))
                }
              />
              <div style={{ height: store.timelineHeight }} className="flex-shrink-0 min-h-0">
                <TimelineBar visible onToggle={store.toggleTimeline} />
              </div>
            </>
          )}
          {showBottomTimeline && !store.showTimeline && (
            <TimelineBar visible={false} onToggle={store.toggleTimeline} />
          )}
        </div>
      </div>

      {/* 24px Precision Engineering Status Bar */}
      <footer className="h-[24px] bg-forge-dark border-t border-forge-border flex items-center px-3 justify-between flex-shrink-0 z-50 text-[10.5px] font-mono select-none">
        <div className="flex items-center gap-3">
          <div
            className="flex items-center gap-1.5"
            title={t(connected ? tooltips.backend.connected : tooltips.backend.offline)}
          >
            <span className={`w-2 h-2 rounded-full ${connected ? 'bg-forge-green' : 'bg-forge-accent'}`} />
            <span className="text-forge-text font-medium">
              {connected ? 'Solver Live (C++)' : 'Local Engine Ready'}
            </span>
          </div>
          <span className="text-forge-border-light">|</span>
          <button
            type="button"
            onClick={store.cycleUnitSystem}
            title="Click to cycle engineering units"
            className="text-forge-text-dim hover:text-forge-text transition-colors"
          >
            Units: <strong className="text-forge-text font-normal">{store.unitSystem}</strong>
          </button>
          <span className="text-forge-border-light hidden sm:inline">|</span>
          <button
            type="button"
            onClick={store.toggleSnap}
            className="hidden sm:inline text-forge-text-dim hover:text-forge-text transition-colors"
          >
            Snap: <strong className="text-forge-text font-normal">{store.snapEnabled ? '1.0 mm' : 'Off'}</strong>
          </button>
          <span className="text-forge-border-light hidden md:inline">|</span>
          <button
            type="button"
            onClick={store.toggleViewportGrid}
            className="hidden md:inline text-forge-text-dim hover:text-forge-text transition-colors"
          >
            Grid: <strong className="text-forge-text font-normal">{store.showViewportGrid ? 'On' : 'Off'}</strong>
          </button>
          <span className="text-forge-border-light hidden lg:inline">|</span>
          <span className="hidden lg:inline text-forge-text-dim">
            Solids: <strong className="text-forge-text font-normal">{bodyParts.length || members.length || parts.length || 0}</strong>
          </span>
        </div>

        <div className="flex items-center gap-3">
          <span className="hidden sm:inline text-forge-text-dim">
            Shading: <strong className="text-forge-text font-normal uppercase">{store.renderMode}</strong>
          </span>
          <span className="text-forge-border-light hidden sm:inline">|</span>
          <span className="text-forge-text-dim">
            {hasModel ? 'Model Loaded' : 'Empty Scene'}
          </span>
          <span className="text-forge-border-light">|</span>
          <span className="text-forge-green">● {fps} FPS</span>
          {user && (
            <>
              <span className="text-forge-border-light hidden md:inline">|</span>
              <span className="hidden md:inline text-forge-accent">{user.username}</span>
              <button
                type="button"
                onClick={logout}
                className="hidden md:inline text-forge-text-muted hover:text-forge-red transition-colors"
                title="Sign out"
              >
                Sign out
              </button>
            </>
          )}
        </div>
      </footer>

      {store.toast && (
        <div className="fixed bottom-8 left-1/2 -translate-x-1/2 z-[120] px-3.5 py-1.5 rounded bg-forge-panel border border-forge-accent text-[11.5px] font-mono text-forge-text shadow-xl">
          {store.toast}
        </div>
      )}

      <CommandPalette
        isOpen={store.commandPaletteOpen}
        onClose={() => store.setCommandPaletteOpen(false)}
        onRunSimulation={runSolver}
        onExportUSD={handleQuickExportUSD}
        onOpenSettings={() => setShowSettings(true)}
      />

      <NotificationCenter isOpen={showNotifications} onClose={() => setShowNotifications(false)} />
      <SettingsPanel isOpen={showSettings} onClose={() => setShowSettings(false)} />
      <DockingWorkspaceManager isOpen={showWorkspaces} onClose={() => setShowWorkspaces(false)} />

      {store.importDialogOpen && (
        <div className="fixed inset-0 z-[200] bg-black/55 flex items-center justify-center p-6">
          <div className="bg-forge-panel border border-forge-border rounded-lg w-full max-w-xl overflow-hidden shadow-2xl flex flex-col">
            <div className="flex items-center justify-between px-4 py-3 border-b border-forge-border bg-forge-dark">
              <h2 className="text-forge-text font-semibold text-[13px] tracking-wide">
                Import CAD Solid or 2D Profile
              </h2>
              <button
                type="button"
                onClick={() => { store.setImportDialogOpen(false); setImportFile(null); }}
                className="text-forge-text-muted hover:text-forge-red transition-colors"
              >
                ✕
              </button>
            </div>
            <div className="p-5 flex flex-col gap-4">
              <p className="text-forge-text-dim text-[12px] leading-relaxed">
                Import ISO-10303 STEP (.step / .stp) solids via embedded OpenCascade WASM kernel, STL triangle meshes, or 2D DXF profiles directly into the Parametric Sketch editor.
              </p>
              <input
                ref={importInputRef}
                type="file"
                accept=".step,.stp,.stl,.dxf"
                className="hidden"
                onChange={e => handleImportFile(e.target.files?.[0] ?? null)}
              />
              <div
                onDragOver={e => { e.preventDefault(); setImportDragging(true); }}
                onDragLeave={() => setImportDragging(false)}
                onDrop={e => {
                  e.preventDefault();
                  setImportDragging(false);
                  handleImportFile(e.dataTransfer.files?.[0] ?? null);
                }}
                onClick={() => importInputRef.current?.click()}
                className={`cursor-pointer rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
                  importDragging
                    ? 'border-forge-accent bg-forge-accent/10'
                    : 'border-forge-border/60 bg-forge-surface/40 hover:border-forge-accent/40'
                }`}
              >
                <div className="text-forge-text font-mono text-xs mb-2">
                  {importFile ? importFile.name : 'Drop file here or click to browse'}
                </div>
                <div className="text-forge-text-muted font-mono text-[10px]">
                  Accepts .step · .stp · .stl · .dxf
                </div>
              </div>
            </div>
            <div className="p-4 border-t border-forge-border/30 bg-forge-surface/50 flex justify-end gap-2">
              <button
                onClick={() => { store.setImportDialogOpen(false); setImportFile(null); }}
                className="px-4 py-2 text-forge-text-muted border border-forge-border/40 rounded hover:text-forge-text text-xs font-bold font-mono transition-all"
              >
                CANCEL
              </button>
              <button
                onClick={addImportedToScene}
                disabled={!importFile}
                className="px-4 py-2 bg-forge-accent/20 text-forge-accent border border-forge-accent/40 rounded hover:bg-forge-accent/30 text-xs font-bold font-mono transition-all disabled:opacity-40"
              >
                ADD TO SCENE
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ModernApp;
