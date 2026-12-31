import React, { useState, useCallback, useEffect, useMemo, useRef } from 'react';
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
import { useProject, useTreeSelectionLink } from './store/ProjectContext';
import type { AssemblyLiveState } from './store/ProjectContext';
import { Box, Ruler, Palette, Link2, RefreshCw, WifiOff, Activity } from 'lucide-react';
import { MAX_PROJECT_FILE_BYTES } from './offline/projectPersistence';
import {
  prepareDxfSketchImport,
  sketchImportPayloadFrom,
  unitLabel,
  DXF_UNIT_CHOICES,
  type DxfUnitPrompt,
} from './offline/dxfSketchImport';
import type { DxfUnitLabel } from './offline/dxfImport';
import { buildMixedUnitExample } from './offline/mixedUnitExample';
import { useTooltips } from './store/TooltipContext';
import { tooltips } from './data/tooltips';
import { useAuth } from './store/AuthContext';
import { LoginScreen } from './components/LoginScreen';
import { KnowledgeWorkspace } from './components/KnowledgeWorkspace';
import { RoboticsWorkspace } from './components/RoboticsWorkspace';
import { VirtualWorkshop } from './components/VirtualWorkshop';
import { LibraryShelf, type LibraryInsertRequest } from './components/assets/LibraryShelf';
import { ProjectTransferPreview } from './components/assets/ProjectTransferPreview';
import type { AssetOccurrence } from './offline/assetRefs';
import { memberStressRatios } from './workshop/structuralAssembly';

const ModernApp: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [showNotifications, setShowNotifications] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [showWorkspaces, setShowWorkspaces] = useState(false);
  const [showLibraryShelf, setShowLibraryShelf] = useState(false);
  const [libraryInsertions, setLibraryInsertions] = useState<string[]>([]);
  const store = useForgeStore();
  const { addEvent, events } = useSessionEvents();
  const { user, logout } = useAuth();
  const { connected, refresh, offline, remoteEnabled, remoteReachable } = useBackend();
  const {
    project,
    parts,
    members,
    measureLimits,
    solveAssembly,
    gearboxStudy,
    hasActiveDocument,
    exportProjectFile,
    openProjectFile,
    assetRefs, partContract, customMaterials, sketch,
    registerAssetOccurrence,
    removeAssetOccurrence,
    bodyParts,
    bodyJoints,
    setBodyParts,
    enqueueSketchImport,
  } = useProject();
  const furnitureLoadKg = project?.furnitureType === 'motor' ? 0 : project?.loadKg ?? 0;
  const { t } = useTooltips();
  const handleLoadComplete = useCallback(() => setLoading(false), []);
  const [fps, setFps] = useState(0);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [forceSketchMode, setForceSketchMode] = useState(false);
  const [importDragging, setImportDragging] = useState(false);
  const importInputRef = useRef<HTMLInputElement>(null);
  const projectInputRef = useRef<HTMLInputElement>(null);
  const importDialogRef = useRef<HTMLDialogElement>(null);
  const [projectFileError, setProjectFileError] = useState<string | null>(null);
  /** A DXF whose header declares no usable unit: chosen unit is required before geometry exists. */
  const [dxfUnitPrompt, setDxfUnitPrompt] = useState<
    { prompt: DxfUnitPrompt; bytes: Uint8Array } | null
  >(null);
  const [dxfUnitChoice, setDxfUnitChoice] = useState<DxfUnitLabel>('mm');
  const [readingProjectFile, setReadingProjectFile] = useState(false);
  const [exampleConfirmOpen, setExampleConfirmOpen] = useState(false);
  const [buildingExample, setBuildingExample] = useState(false);
  const [projectViewVersion, setProjectViewVersion] = useState(0);
  const solverPending = useRef(false);
  const cadImportPending = useRef(false);
  const projectReadPending = useRef(false);

  useEffect(() => {
    const dialog = importDialogRef.current;
    if (!store.importDialogOpen || !dialog) return;
    const trigger = document.activeElement;
    dialog.showModal();
    return () => {
      dialog.close();
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
    };
  }, [store.importDialogOpen]);

  const closeFileDialog = () => {
    if (projectReadPending.current || cadImportPending.current) return;
    store.setImportDialogOpen(false);
    setImportFile(null);
    setProjectFileError(null);
    setExampleConfirmOpen(false);
  };

  /** Serialize the active project exactly like Save project file, without side effects. */
  const downloadProjectCopy = () => {
    const url = URL.createObjectURL(new Blob([exportProjectFile()], { type: 'application/json' }));
    const link = document.createElement('a');
    const name = project?.projectName.replace(/[^a-zA-Z0-9_-]+/g, '-').slice(0, 80);
    link.href = url;
    link.download = `${name || 'szm-forge'}.szm-project.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const saveProject = () => {
    setProjectFileError(null);
    try {
      downloadProjectCopy();
      store.setImportDialogOpen(false);
      store.showToast('Project file downloaded.');
    } catch (error) {
      setProjectFileError(error instanceof Error ? error.message : 'Could not save project.');
    }
  };

  /** Prompt action: keep a copy of the current project before it is replaced. */
  const saveSeparateCopy = () => {
    setProjectFileError(null);
    try {
      downloadProjectCopy();
      store.showToast('Separate copy downloaded — the open project is unchanged.');
    } catch (error) {
      setProjectFileError(error instanceof Error ? error.message : 'Could not save project.');
    }
  };

  /**
   * Build the whole mixed-unit example first; only a complete, validated
   * payload reaches openProjectFile, so a failed build (missing, corrupt or
   * wrong-sized sample) leaves the current document untouched.
   */
  const openExampleProject = async () => {
    if (projectReadPending.current || buildingExample) return;
    projectReadPending.current = true;
    setBuildingExample(true);
    setProjectFileError(null);
    try {
      if (solverPending.current || cadImportPending.current) {
        throw new Error('Wait for the current analysis or component import to finish.');
      }
      const { raw } = await buildMixedUnitExample();
      openProjectFile(raw);
      setProjectViewVersion(version => version + 1);
      store.setSelectedNode(null);
      store.setSimulationStatus('idle');
      store.setSolverProgress(0);
      setForceSketchMode(false);
      setImportFile(null);
      setExampleConfirmOpen(false);
      store.setImportDialogOpen(false);
      store.setWorkspace('geometry');
      store.showToast('Mixed-unit example opened: 100 mm block + 10 mm STEP cube.');
      addEvent('import', 'Mixed-unit example opened (100 mm block + 10 mm STEP cube)', 'success');
    } catch (error) {
      const reason = error instanceof Error ? error.message : 'Could not open the example.';
      setProjectFileError(reason);
      addEvent('import', `Example open failed: ${reason}`, 'critical');
    } finally {
      projectReadPending.current = false;
      setBuildingExample(false);
    }
  };

  const openProject = async (file: File) => {
    if (projectReadPending.current) return;
    projectReadPending.current = true;
    setProjectFileError(null);
    setReadingProjectFile(true);
    try {
      if (file.size > MAX_PROJECT_FILE_BYTES) throw new Error('Project files are limited to 20 MiB.');
      const raw = await file.text();
      if (solverPending.current || cadImportPending.current) {
        throw new Error('Wait for the current analysis or component import to finish.');
      }
      openProjectFile(raw);
      setProjectViewVersion(version => version + 1);
      store.setSelectedNode(null);
      store.setSimulationStatus('idle');
      store.setSolverProgress(0);
      setForceSketchMode(false);
      setImportFile(null);
      store.setImportDialogOpen(false);
      store.showToast('Project file opened. Run a new analysis for this project.');
    } catch (error) {
      setProjectFileError(error instanceof Error ? error.message : 'Could not open project.');
    } finally {
      projectReadPending.current = false;
      setReadingProjectFile(false);
    }
  };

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

  const handleSelectNode = useTreeSelectionLink(store.selectedNode, store.setSelectedNode);

  const handleImportFile = useCallback((file: File | null) => {
    setDxfUnitPrompt(null);
    if (!file) return;
    const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
    if (!['step', 'stp', 'stl', 'dxf'].includes(ext)) {
      store.showToast('Unsupported format — use .step .stp .stl or .dxf');
      return;
    }
    setImportFile(file);
  }, [store]);

  /**
   * Hand a parsed DXF to the sketch workspace in real millimetres. `units`
   * resolves a drawing whose header declares no usable unit; without it the
   * import halts at a unit prompt instead of guessing.
   */
  const applyDxfImport = useCallback((bytes: Uint8Array, fileName: string, units?: DxfUnitLabel) => {
    const prepared = prepareDxfSketchImport(bytes, fileName, { units });
    if (prepared.status === 'error') {
      store.showToast(`Import failed: ${prepared.message}`);
      addEvent('import', `DXF import failed: ${fileName}`, 'critical');
      return;
    }
    if (prepared.status === 'needs-unit') {
      setDxfUnitChoice(prepared.prompt.suggested);
      setDxfUnitPrompt({ prompt: prepared.prompt, bytes });
      store.showToast(`${fileName}: the drawing declares no units — choose the unit to continue.`);
      addEvent('import', `DXF waiting for a unit decision: ${fileName}`, 'warning');
      return;
    }

    const payload = sketchImportPayloadFrom(prepared);
    enqueueSketchImport(payload);
    setDxfUnitPrompt(null);
    store.setWorkspace('geometry');
    setForceSketchMode(true);
    store.showToast(
      `DXF imported into SKETCH at ${prepared.extents.width.toFixed(1)} × ${prepared.extents.height.toFixed(1)} mm` +
      ` (${prepared.unitNote})` +
      (prepared.warnings.length ? ` — ${prepared.warnings.join('; ')}` : ''),
    );
    addEvent(
      'import',
      `DXF → Sketch: ${fileName} — ${payload.segments.length} segments, ${prepared.unitNote}` +
      (prepared.warnings.length ? ', warnings emitted' : ''),
      prepared.warnings.length ? 'warning' : 'success',
    );
    store.setImportDialogOpen(false);
    setImportFile(null);
  }, [addEvent, enqueueSketchImport, store]);

  const addImportedToScene = useCallback(async () => {
    if (cadImportPending.current || projectReadPending.current) return;
    if (!importFile) {
      store.showToast('Select a CAD file first');
      return;
    }
    const ext = importFile.name.split('.').pop()?.toLowerCase() ?? '';
    const id = `import_${Date.now()}`;
    const name = importFile.name.replace(/\.[^.]+$/, '');
    cadImportPending.current = true;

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
              lengthUnit: 'm' as const,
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
        // client-side (offline-first) at the drawing's physical size. If the
        // file declares no usable unit we stop and ask before creating any
        // geometry (assignment 006, acceptance check 2).
        const bytes = new Uint8Array(await importFile.arrayBuffer());
        applyDxfImport(bytes, importFile.name, undefined /* ask when units are unknown */);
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
    } finally {
      cadImportPending.current = false;
    }
  }, [applyDxfImport, importFile, setBodyParts, store]);


  // 12.004: insert a staged library asset as a placed scene occurrence.
  // The occurrence id is the shelf-minted stable identity; the source identity rides in
  // the part name so a reopened project still shows which library source
  // each occurrence came from. Undo removes exactly that occurrence.
  const handleLibraryInsert = useCallback(
    (request: LibraryInsertRequest) => {
      const hasRecord = Boolean(request.assetRecord);
      const hasReceipt = Boolean(request.receiptId);
      if (hasRecord !== hasReceipt || (request.receipt.status === 'complete' && (!hasRecord || !hasReceipt))) {
        const error = new Error('The staged asset is missing its receipt-bound normalized record.');
        store.showToast(`Asset insertion refused: ${error.message}`);
        addEvent('import', `Library insert refused: ${error.message}`, 'critical');
        throw error;
      }
      if (request.assetRecord && request.receiptId) {
        const occurrence: AssetOccurrence = {
          id: request.occurrenceId,
          path: `/${request.occurrenceId}`,
          prototype: request.preview.package_id,
          parent: null,
          translation_m: [request.position.x, request.position.y, request.position.z],
          rotation_xyzw: [0, 0, 0, 1],
          scale: [1, 1, 1],
        };
        try {
          // Register first: a malformed or conflicting receipt must not leave a
          // scene occurrence that cannot be represented in the project file.
          registerAssetOccurrence(request.assetRecord, request.receiptId, occurrence);
        } catch (error) {
          const reason = error instanceof Error ? error.message : String(error);
          store.showToast(`Asset insertion refused: ${reason}`);
          addEvent('import', `Library insert refused: ${reason}`, 'critical');
          throw error;
        }
      }
      setBodyParts(prev => [
        ...prev,
        {
          id: request.occurrenceId,
          assetReceiptId: request.receiptId,
          name: `${request.preview.package_id} (${request.occurrenceId})`,
          type: 'box' as const,
          lengthUnit: 'm' as const,
          position: request.position,
          size: { x: 0.047, y: 0.047, z: 0.014 },
          bendAngle: 0,
        },
      ]);
      setLibraryInsertions(prev => [...prev, request.occurrenceId]);
      store.showToast(`Inserted ${request.preview.package_id} from ${request.sourceId}`);
      addEvent(
        'import',
        `Library insert: ${request.occurrenceId} from ${request.sourceId}`,
        'success',
      );
    },
    [addEvent, registerAssetOccurrence, setBodyParts, store],
  );

  const handleLibraryUndo = useCallback(
    (occurrenceId: string) => {
      removeAssetOccurrence(occurrenceId);
      setLibraryInsertions(prev => prev.filter(id => id !== occurrenceId));
    },
    [removeAssetOccurrence],
  );

  const projectRevision = useMemo(() => ({
    project, members, bodyParts, bodyJoints, partContract, customMaterials, sketch, gearboxStudy, assetRefs,
  }), [project, members, bodyParts, bodyJoints, partContract, customMaterials, sketch, gearboxStudy, assetRefs]);

  const knownOccurrenceIds = useMemo(() => Array.from(new Set([
    ...bodyParts.map(part => part.id),
    ...(assetRefs?.assets.flatMap(asset => asset.occurrences.map(item => item.id)) ?? []),
  ].filter((id): id is string => typeof id === 'string'))), [assetRefs, bodyParts]);

  useEffect(() => {
    // A reopened project is the source of truth for receipt-bound occurrence
    // counts and undo availability, including after a page reload.
    if (assetRefs === null) {
      setLibraryInsertions(prev => prev.length === 0 ? prev : []);
      return;
    }
    const restored = assetRefs.assets.flatMap(asset => asset.occurrences.map(item => item.id))
      .filter((id): id is string => typeof id === 'string');
    setLibraryInsertions(prev => (
      prev.length === restored.length && prev.every((id, index) => id === restored[index]) ? prev : restored
    ));
  }, [assetRefs]);

  const partStress = memberStressRatios(members, parts);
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
      onOpenExample={() => {
        if (hasActiveDocument) {
          store.setImportDialogOpen(true);
          setExampleConfirmOpen(true);
        } else {
          void openExampleProject();
        }
      }}
    />
  );

  const leftPanel = (
    <>
      <div className="flex-1 overflow-hidden min-h-0">
        <ProjectHierarchy
          selectedNode={store.selectedNode}
          setSelectedNode={handleSelectNode}
        />
      </div>
      <PropertyInspector selectedNode={store.selectedNode} />
      <AssemblyInspector />
    </>
  );

  const rightPanel = <AnalysisPanel />;

  const runSolver = async () => {
    if (!project || (!members.length && !project.hasFurniture)) {
      const message = bodyParts.length
        ? 'Simulation unavailable: imported scene parts are not connected to the structural solver yet.'
        : 'Simulation unavailable: create or load a supported model before running.';
      store.showToast(message);
      return;
    }

    if (project.furnitureType === 'motor') {
      store.showToast('Structural analysis is unavailable for motor projects without a supported structural model.');
      return;
    }
    if (!project.materialId?.trim() || !Number.isFinite(project.loadKg) || project.loadKg <= 0) {
      store.showToast('Solver unavailable: assign a material and enter a positive finite structural load.');
      return;
    }
    if (!members.length && !['table', 'chair', 'ladder'].includes(project.furnitureType ?? '')) {
      store.showToast('Solver unavailable: add structural members or load a supported furniture preset.');
      return;
    }

    if (solverPending.current) return;
    if (store.simulationPaused) {
      store.showToast('Resume the current run before starting another analysis.');
      return;
    }
    solverPending.current = true;
    store.setSimulationStatus('solving');
    store.setSolverProgress(0);
    try {
      const solved = members.length
        ? await solveAssembly(project.materialId, project.loadKg)
        : await measureLimits([project.loadKg]);
      if (!solved) throw new Error('The solver did not return a current result.');
      await refresh();
      store.setSolverProgress(100);
      store.setSimulationStatus('complete');
      store.showToast('Solver finished with the active project inputs');
    } catch (error) {
      store.setSimulationStatus('error');
      store.showToast(`Solver failed: ${error instanceof Error ? error.message : String(error)}`, 'error');
    } finally {
      solverPending.current = false;
    }
  };

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const isEditing = target?.matches('input, textarea, select, [contenteditable="true"]') ?? false;
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
        event.preventDefault();
        saveProject();
        return;
      }
      if (isEditing || !event.altKey) return;
      const key = event.key.toLowerCase();
      if (key === 'i') {
        event.preventDefault();
        store.setImportDialogOpen(true);
      } else if (key === 'r') {
        event.preventDefault();
        void runSolver();
      } else if (key === '1' || key === '2' || key === '3') {
        event.preventDefault();
        store.setWorkspace(key === '1' ? 'engineering' : key === '2' ? 'geometry' : 'simulation');
      }
    };
    window.addEventListener('keydown', handleShortcut);
    return () => window.removeEventListener('keydown', handleShortcut);
  }, [store, saveProject, runSolver]);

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
            center={<SimulationWorkspace renderMode={store.renderMode} viewport={viewport} onRunSimulation={runSolver} />}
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
      case 'virtual-workshop':
        return (
          <WorkspaceLayout
            showLeft={false}
            center={<VirtualWorkshop />}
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
    <div className="w-full min-w-0 h-full flex flex-col bg-forge-black overflow-hidden">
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
        notificationCount={events.filter(event => event.severity === 'critical').length}
        onToggleLibrary={() => setShowLibraryShelf(value => !value)}
        libraryOpen={showLibraryShelf}
        libraryCount={libraryInsertions.length}
      />


      <div className="flex items-center gap-2 px-3 py-1 border-b border-white/10">
        <ProjectTransferPreview project={assetRefs} />
      </div>
      {showLibraryShelf ? (
        <LibraryShelf
          key={projectViewVersion}
          projectRevision={projectRevision}
          onInsert={handleLibraryInsert}
          onUndoInsert={handleLibraryUndo}
          canUndo={libraryInsertions.length > 0}
          existingOccurrenceIds={knownOccurrenceIds}
          existingAssets={assetRefs?.assets}
        />
      ) : null}

      <div className="flex-1 flex flex-col overflow-hidden min-h-0">
        <div key={projectViewVersion} className="flex-1 flex overflow-hidden min-h-0">{renderMainContent()}</div>

        {showBottomTimeline && store.showTimeline && (
          <>
            <Resizer
              orientation="horizontal"
              onResize={delta =>
                store.setTimelineHeight(prev => Math.max(64, Math.min(280, prev - delta)))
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

      <footer className="z-50 flex h-7 flex-shrink-0 items-center justify-between border-t border-[var(--szm-border)] bg-[var(--szm-surface)] px-3 text-[10px] text-[var(--szm-text-muted)]">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex flex-shrink-0 items-center gap-1.5" title={t(connected ? tooltips.backend.connected : tooltips.backend.offline)}>
            <span className="szm-status-dot" data-tone={remoteEnabled && !remoteReachable ? 'warning' : 'success'} />
            <span className="font-mono">{remoteEnabled && remoteReachable ? 'BACKEND LIVE' : remoteEnabled ? 'BACKEND OFFLINE' : 'LOCAL ENGINE'}</span>
          </div>
          <span className="hidden truncate font-mono sm:inline">PROJECT · {project?.projectName ?? 'Untitled'}</span>
          <span className="hidden font-mono md:inline">OBJECTS · {bodyParts.length + members.length}</span>
          {offline && <span className="hidden font-mono lg:inline">OFFLINE WORKSPACE</span>}
        </div>
        <div className="flex flex-shrink-0 items-center gap-3 font-mono">
          <span className="hidden sm:inline">VIEW · {store.renderMode}</span>
          <span className="hidden md:inline">{hasModel ? 'MODEL ACTIVE' : 'NO MODEL'}</span>
          <span className="text-[var(--szm-success)]" title="Measured browser frame rate">{fps} FPS</span>
          {user && (
            <>
              <span className="hidden text-[var(--szm-accent)] lg:inline">{user.mode === 'offline' ? 'OFFLINE SESSION' : user.username}</span>
              <button onClick={logout} className="text-[10px] text-[var(--szm-text-muted)] hover:text-[var(--szm-danger)]" title="Sign out">Sign out</button>
            </>
          )}
        </div>
      </footer>

      {store.toast && (
        <div
          role={store.toastLevel === 'warning' || store.toastLevel === 'error' ? 'alert' : 'status'}
          aria-live={store.toastLevel === 'warning' || store.toastLevel === 'error' ? 'assertive' : 'polite'}
          aria-atomic="true"
          className={`fixed bottom-10 left-1/2 -translate-x-1/2 z-[100] px-4 py-2 rounded-lg border text-[11px] font-mono shadow-lg ${
            store.toastLevel === 'warning'
              ? 'bg-amber-500/20 border-amber-400/60 text-amber-200'
              : store.toastLevel === 'error'
                ? 'bg-red-500/20 border-red-400/60 text-red-200'
                : 'bg-forge-accent/20 border-forge-accent/50 text-forge-accent'
          }`}
        >
          <div className="flex items-center gap-3">
            <span>{store.toast}</span>
            <button
              type="button"
              aria-label="Dismiss notification"
              onClick={store.dismissToast}
              className="rounded px-1 text-current/70 hover:text-current focus-visible:outline focus-visible:outline-1"
            >
              ×
            </button>
          </div>
        </div>
      )}

      <NotificationCenter isOpen={showNotifications} onClose={() => setShowNotifications(false)} />
      <SettingsPanel isOpen={showSettings} onClose={() => setShowSettings(false)} />
      <DockingWorkspaceManager isOpen={showWorkspaces} onClose={() => setShowWorkspaces(false)} />

      {store.importDialogOpen && (
        <dialog
          ref={importDialogRef}
          aria-labelledby="project-files-title"
          className="m-auto w-[calc(100%-2rem)] max-w-2xl bg-transparent backdrop:bg-black/60 backdrop:backdrop-blur-sm"
          onCancel={event => { event.preventDefault(); closeFileDialog(); }}
        >
          <div className="bg-forge-dark/95 border border-forge-border/40 rounded-xl w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col">
            <div className="flex items-center justify-between p-4 border-b border-forge-border/30">
              <h2 id="project-files-title" className="text-forge-text font-mono text-sm tracking-wider">PROJECT AND COMPONENT FILES</h2>
              <button
                onClick={closeFileDialog}
                disabled={readingProjectFile}
                aria-label="Close files dialog"
                className="text-forge-text-muted hover:text-forge-red transition-colors"
              >
                ✕
              </button>
            </div>
            <div className="p-6 flex flex-col gap-4">
              <div className="flex flex-col gap-2">
                <div className="flex flex-wrap gap-2">
                  <button
                    className="px-3 py-2 border border-forge-border rounded text-xs text-forge-text"
                    disabled={readingProjectFile || !hasActiveDocument}
                    onClick={saveProject}
                  >Save project file</button>
                  <button
                    className="px-3 py-2 border border-forge-border rounded text-xs text-forge-text"
                    disabled={readingProjectFile || buildingExample}
                    onClick={() => projectInputRef.current?.click()}
                  >{readingProjectFile ? 'Opening project…' : 'Open project file'}</button>
                  <button
                    className="px-3 py-2 border border-forge-green/50 rounded text-xs text-forge-green hover:bg-forge-green/10"
                    disabled={readingProjectFile || buildingExample}
                    onClick={() => {
                      setProjectFileError(null);
                      if (hasActiveDocument) setExampleConfirmOpen(true);
                      else void openExampleProject();
                    }}
                  >{buildingExample ? 'Building example…' : 'Open example project'}</button>
                  <input
                    ref={projectInputRef}
                    aria-label="Project file"
                    type="file"
                    accept=".json,application/json"
                    className="hidden"
                    onChange={event => {
                      const file = event.currentTarget.files?.[0];
                      event.currentTarget.value = '';
                      if (file) void openProject(file);
                    }}
                  />
                </div>
                <p className="text-forge-text-dim text-xs">
                  Opening a project replaces the active project. Save it first to keep a copy.
                </p>
                {exampleConfirmOpen && (
                  <div
                    role="group"
                    aria-label="Open example confirmation"
                    className="rounded border border-forge-yellow/40 bg-forge-yellow/10 p-3 flex flex-col gap-2"
                  >
                    <p className="text-forge-text-dim text-xs">
                      The current project has unsaved changes. Opening the mixed-unit example
                      replaces it — save a separate copy first to keep it.
                    </p>
                    <div className="flex flex-wrap gap-2">
                      <button
                        className="px-3 py-2 border border-forge-border rounded text-xs text-forge-text"
                        disabled={readingProjectFile || buildingExample}
                        onClick={saveSeparateCopy}
                      >Save a separate copy</button>
                      <button
                        className="px-3 py-2 border border-forge-border rounded text-xs text-forge-text-muted"
                        disabled={buildingExample}
                        onClick={() => setExampleConfirmOpen(false)}
                      >Cancel</button>
                      <button
                        className="px-3 py-2 border border-forge-green/50 rounded text-xs font-bold text-forge-green hover:bg-forge-green/10"
                        disabled={readingProjectFile || buildingExample}
                        onClick={() => void openExampleProject()}
                      >{buildingExample ? 'Building example…' : 'Open example'}</button>
                    </div>
                  </div>
                )}
                {projectFileError && <p role="alert" className="text-forge-red text-xs">{projectFileError}</p>}
              </div>
              <p className="text-forge-text-dim font-sans text-xs">
                Import STEP or STL into the active scene. STEP solids are triangulated by the embedded OpenCascade kernel (mm → m); STL loads mesh geometry. DXF 2D profiles open in the Sketch workspace at their physical size in millimetres.
              </p>
              {dxfUnitPrompt && (
                <div
                  role="group"
                  aria-label="DXF drawing units"
                  data-testid="dxf-unit-prompt"
                  className="rounded-xl border border-forge-amber/50 bg-forge-amber/10 p-3 flex flex-col gap-2"
                >
                  <p className="text-forge-amber text-xs font-mono" role="alert">
                    {dxfUnitPrompt.prompt.question}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {DXF_UNIT_CHOICES.map(unit => (
                      <button
                        key={unit}
                        type="button"
                        aria-pressed={dxfUnitChoice === unit}
                        onClick={() => setDxfUnitChoice(unit)}
                        className={`px-3 py-1.5 rounded border text-[10px] font-mono ${
                          dxfUnitChoice === unit
                            ? 'bg-forge-amber/30 text-forge-amber border-forge-amber/60'
                            : 'bg-forge-surface/40 text-forge-text-muted border-forge-border/50'
                        }`}
                      >
                        {unitLabel(unit)}
                      </button>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      className="px-3 py-1.5 rounded bg-forge-accent/20 text-forge-accent border border-forge-accent/40 text-[10px] font-bold font-mono"
                      onClick={() => {
                        const pending = dxfUnitPrompt;
                        if (!pending) return;
                        applyDxfImport(pending.bytes, pending.prompt.fileName, dxfUnitChoice);
                      }}
                    >
                      IMPORT AS {unitLabel(dxfUnitChoice).toUpperCase()}
                    </button>
                    <button
                      type="button"
                      className="px-3 py-1.5 rounded border border-forge-border/50 text-forge-text-muted text-[10px] font-mono"
                      onClick={() => {
                        setDxfUnitPrompt(null);
                        store.showToast('DXF import cancelled — no geometry was created.');
                      }}
                    >
                      CANCEL IMPORT
                    </button>
                  </div>
                </div>
              )}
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
                onClick={closeFileDialog}
                disabled={readingProjectFile}
                className="px-4 py-2 text-forge-text-muted border border-forge-border/40 rounded hover:text-forge-text text-xs font-bold font-mono transition-all"
              >
                CANCEL
              </button>
              <button
                onClick={addImportedToScene}
                disabled={!importFile || readingProjectFile}
                className="px-4 py-2 bg-forge-accent/20 text-forge-accent border border-forge-accent/40 rounded hover:bg-forge-accent/30 text-xs font-bold font-mono transition-all disabled:opacity-40"
              >
                ADD TO SCENE
              </button>
            </div>
          </div>
        </dialog>
      )}
    </div>
  );
};

function fmtMm(metres: number): string {
  return `${(metres * 1000).toFixed(2)} mm`;
}

function fmtKg(kg: number | null): string {
  if (kg === null || !Number.isFinite(kg)) return 'Unavailable';
  if (kg < 1) return `${(kg * 1000).toFixed(2)} g`;
  return `${kg.toFixed(3)} kg`;
}

function fmtVecMm(v: { x: number; y: number; z: number }): string {
  return `(${fmtMm(v.x)}, ${fmtMm(v.y)}, ${fmtMm(v.z)})`;
}

function fmtMmTriple(v: [number, number, number]): string {
  return `(${v[0].toFixed(2)}, ${v[1].toFixed(2)}, ${v[2].toFixed(2)}) mm`;
}

function serviceChip(live: AssemblyLiveState, hasCurrentLive: boolean): {
  text: string;
  className: string;
} {
  switch (live.status) {
    case 'pending':
      return { text: 'SYNCING…', className: 'border-forge-accent/50 text-forge-accent' };
    case 'available':
      return hasCurrentLive
        ? { text: `CAD LIVE · REV ${live.revision ?? '?'}`, className: 'border-forge-green/40 text-forge-green' }
        : { text: 'CAD LIVE · VALUES STALE', className: 'border-forge-yellow/50 text-forge-yellow' };
    case 'unavailable':
      return { text: 'CAD OFFLINE', className: 'border-forge-yellow/50 text-forge-yellow' };
    case 'failed':
      return { text: 'REPORT FAILED', className: 'border-forge-red/50 text-forge-red' };
    default:
      return { text: 'NO LIVE DATA', className: 'border-forge-border/40 text-forge-text-muted' };
  }
}

/**
 * Desktop assembly inspector (10.007 · F25). Selection resolves by occurrence
 * ID in both directions with the project tree. Estimates (offline, Three.js
 * world matrices) stay distinctly labeled from live service values, which are
 * only fed when revision-matched; pending responses after edits or disconnects
 * are discarded and only recomputed values become current.
 */
const AssemblyInspector: React.FC = () => {
  const {
    occurrences,
    selectedOccurrenceId,
    inspect,
    assemblyLive,
    assemblyRevision,
    refreshAssemblyReport,
    disconnectAssemblyService,
  } = useProject();
  const report = selectedOccurrenceId
    ? inspect({ occurrenceId: selectedOccurrenceId })
    : null;
  const live = report?.live ?? null;
  const chip = serviceChip(assemblyLive, live !== null);

  if (occurrences.length === 0) return null;

  return (
    <section className="szm-panel max-h-[46%] overflow-y-auto border-t border-[var(--szm-border)]" aria-label="Assembly inspector">
      <div className="border-b border-[var(--szm-border)] bg-[var(--szm-surface)] px-3 py-2">
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <Box size={14} className="flex-shrink-0 text-[var(--szm-info)]" />
            <span className="truncate text-[11px] font-semibold text-[var(--szm-text-dim)]">Assembly inspector</span>
          </div>
          <span data-testid="assembly-service-chip" className={`flex flex-shrink-0 items-center gap-1 border px-1.5 py-1 font-mono text-[10px] ${chip.className}`}>
            {assemblyLive.status === 'unavailable' ? <WifiOff size={11} /> : <Activity size={11} />}
            {chip.text}
          </span>
        </div>
        <div className="mt-2 flex gap-1">
          <button onClick={() => void refreshAssemblyReport()} title="Request live assembly values from the CAD service (POST /cad/assembly-report)" className="szm-tool-button flex-1 !min-h-7 !px-2 !text-[10px]">
            <RefreshCw size={11} /> Refresh
          </button>
          <button onClick={disconnectAssemblyService} title="Disconnect the CAD service: pending and live values are discarded; estimates remain" className="szm-tool-button flex-1 !min-h-7 !px-2 !text-[10px]">
            <WifiOff size={11} /> Disconnect
          </button>
        </div>
      </div>

      {!report ? (
        <div className="p-4 text-center">
          <p className="text-[10px] text-forge-text-muted leading-relaxed">
            {occurrences.length === 0
              ? 'No assembly occurrences yet — add parts or members to inspect their bounds, mass and BOM.'
              : 'Select an assembly occurrence in the project tree to inspect its dimensions, material, mass and BOM.'}
          </p>
        </div>
      ) : (
        <div className="p-2 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-mono text-forge-text">{report.label}</span>
            <span className="text-[9px] font-mono text-forge-text-muted">
              {report.occurrenceId} · {report.definitionId} · #{report.instanceIndex + 1} · REV {report.revision}
            </span>
          </div>

          <Section icon={<Ruler size={9} className="text-forge-accent" />} title="LOCAL (AUTHORED) · ESTIMATE">
            <Row
              label="Size"
              value={`${fmtMm(report.local.size.x)} × ${fmtMm(report.local.size.y)} × ${fmtMm(report.local.size.z)}`}
            />
            <Row label="Volume" value={`${report.local.volumeM3.toExponential(3)} m³`} />
            <Row label="Mass" value={report.local.massKg === null ? 'Unavailable' : fmtKg(report.local.massKg)} highlight />
          </Section>

          <Section icon={<Ruler size={9} className="text-forge-cyan" />} title="WORLD (TRANSFORMED) · ESTIMATE">
            <Row label="Position" value={fmtVecMm(report.world.position)} />
            <Row
              label="AABB size"
              value={`${fmtMm(report.world.size.x)} × ${fmtMm(report.world.size.y)} × ${fmtMm(report.world.size.z)}`}
            />
            <Row label="Bounds min" value={fmtVecMm(report.world.min)} />
            <Row label="Bounds max" value={fmtVecMm(report.world.max)} />
          </Section>

          <Section icon={<Palette size={9} className="text-forge-purple" />} title="MATERIAL · ESTIMATE">
            <Row label="Name" value={report.materialName} />
            <Row label="Density" value={report.densityKgM3 === null ? 'Unknown' : `${report.densityKgM3.toLocaleString()} kg/m³`} />
          </Section>

          <Section icon={<Link2 size={9} className="text-forge-teal" />} title="LIVE (SERVICE) · REVISION-MATCHED">
            {live ? (
              <>
                <Row label="ID" value={report.occurrenceId} />
                <Row label="Density" value={live.densityKgM3 === null ? 'Unknown' : `${live.densityKgM3.toLocaleString()} kg/m³`} />
                <Row label="Mass" value={live.massKg !== null ? fmtKg(live.massKg) : '—'} highlight />
                <Row label="Volume" value={`${(live.volumeMm3 / 1000).toFixed(3)} cm³`} />
                <Row label="World COM" value={fmtMmTriple(live.centerOfMassMm)} />
                <Row label="Bounds (svc)" value={fmtMmTriple(live.bboxSizeMm)} />
                {live.bomRow ? (
                  <>
                    <Row label={`BOM · ${live.bomRow.label}`} value={`qty ${live.bomRow.quantity}`} />
                    <Row
                      label="BOM unit / total"
                      value={`${live.bomRow.unitMassKg !== null ? fmtKg(live.bomRow.unitMassKg) : '—'} / ${
                        live.bomRow.totalMassKg !== null ? fmtKg(live.bomRow.totalMassKg) : '—'
                      }`}
                      highlight
                    />
                  </>
                ) : (
                  <p className="text-[10px] text-forge-text-muted">No matching live BOM row.</p>
                )}
                <p className="text-[9px] text-forge-text-muted leading-relaxed pt-1">
                  World bounds and mass from CAD revision {live.revision}.
                </p>
              </>
            ) : (
              <p className="text-[10px] text-forge-text-muted leading-relaxed">
                {assemblyLive.status === 'pending'
                  ? 'Requesting live values from the CAD service…'
                  : assemblyLive.lastSyncedRevision !== null
                    ? `Live values discarded (edited at rev ${assemblyRevision} after rev ${assemblyLive.lastSyncedRevision}) — press REFRESH to recompute.`
                    : 'No live values yet — press REFRESH to request them from the CAD service.'}
              </p>
            )}
            {assemblyLive.error && (
              <p role="alert" className="text-[9px] text-forge-yellow leading-relaxed pt-1">
                {assemblyLive.error}
              </p>
            )}
          </Section>
        </div>
      )}
    </section>
  );
};

function Section({
  icon,
  title,
  children,
}: {
  icon: React.ReactNode;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <div className="flex items-center gap-1 mb-1">
        {icon}
        <span className="text-[9px] font-semibold tracking-wider text-forge-text-dim">{title}</span>
      </div>
      <div className="pl-4 space-y-0.5">{children}</div>
    </div>
  );
}

function Row({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className="flex items-center justify-between py-0.5">
      <span className="text-[10px] text-forge-text-muted">{label}</span>
      <span className={`text-[10px] font-mono ${highlight ? 'text-forge-accent' : 'text-forge-text'}`}>{value}</span>
    </div>
  );
}

export default ModernApp;
