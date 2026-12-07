import { isBoxSpec, type BoxSpec } from '../engineering/groundedTools';
import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import {
  clearPersistedProject,
  encodeProjectFile,
  restoreProjectFile,
  loadPersistedProject,
  persistProject,
  type PersistResult,
} from '../offline/projectPersistence';
import {
  createFurniture,
  runAIImprove as apiAI,
  runLimitSweep as apiLimits,
  setLoad as apiSetLoad,
  getPresetMembers,
} from '../services/furnitureWorkshop';
import {
  type AIInsightDto,
  type FurniturePart,
  type FurnitureType,
  type LimitSweepRow,
  type ProjectState,
} from '../workshop/furnitureEngine';
import {
  attachPosition,
  createMember,
  type AttachEnd,
  type MemberKind,
  type StructuralMember,
} from '../workshop/structuralAssembly';
import { solveStructuralBackend } from '../services/structuralApi';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { Joint } from '../components/BodyDesign/BodyDesignLayout';

export interface CustomMaterial {
  id: string;
  name: string;
  density: number; // kg/m³
  yieldStrength: number; // MPa
  restitution: number; // 0 to 1
  color: string; // hex color
  category: string;
}

export const DEFAULT_MATERIALS: CustomMaterial[] = [
  { id: 'm1', name: 'AISI 1020 Steel', density: 7870, yieldStrength: 295, restitution: 0.1, color: '#4444ff', category: 'steel' },
  { id: 'm2', name: 'Al 7075-T6', density: 2810, yieldStrength: 503, restitution: 0.3, color: '#aaaaaa', category: 'alu' },
  { id: 'm3', name: 'Al 6061-T6', density: 2700, yieldStrength: 276, restitution: 0.3, color: '#bbbbbb', category: 'alu' },
  { id: 'm4', name: 'Carbon Fiber (UD)', density: 1600, yieldStrength: 1500, restitution: 0.4, color: '#222222', category: 'composite' },
  { id: 'm5', name: 'Titanium Ti-6Al-4V', density: 4430, yieldStrength: 880, restitution: 0.2, color: '#8888aa', category: 'steel' },
  { id: 'm6', name: 'ABS Plastic', density: 1040, yieldStrength: 40, restitution: 0.6, color: '#dddddd', category: 'plastic' }
];

function getProjectPresetMembers(type: FurnitureType, materialId: string): StructuralMember[] | null {
  if (type === 'motor') return null;
  return getPresetMembers(type, materialId);
}

interface ProjectContextValue {
  project: ProjectState | null;
  parts: FurniturePart[];
  bodyParts: SceneObject[];
  setBodyParts: React.Dispatch<React.SetStateAction<SceneObject[]>>;
  bodyJoints: Joint[];
  setBodyJoints: React.Dispatch<React.SetStateAction<Joint[]>>;
  limits: LimitSweepRow[];
  aiInsights: AIInsightDto[];
  loading: boolean;
  error: string | null;
  furnitureType: FurnitureType;
  setFurnitureType: (t: FurnitureType) => void;
  members: StructuralMember[];
  selectedMemberId: string | null;
  setSelectedMemberId: (id: string | null) => void;
  lastAction: string | null;
  newProject: (name: string) => Promise<void>;
  buildFurniture: (materialId: string, loadKg: number) => Promise<void>;
  loadPreset: (preset: 'table' | 'chair' | 'ladder', materialId: string, loadKg: number) => Promise<void>;
  addMember: (
    kind: MemberKind,
    dims: { length: number; width: number; height: number },
    materialId: string,
    attachTo: string | null,
    attachEnd: AttachEnd
  ) => void;
  removeMember: (id: string) => void;
  updateSelectedMember: (patch: Partial<StructuralMember>) => void;
  solveAssembly: (materialId: string, loadKg: number) => Promise<void>;
  applyLoad: (loadKg: number) => Promise<void>;
  measureLimits: () => Promise<void>;
  improveWithAI: () => Promise<void>;
  previewLoad: (loadKg: number) => void;
  readEngineeringSnapshot: () => string;
  applyEngineeringBox: (box: BoxSpec, expected: string, approved: boolean) => string;
  undoEngineeringBox: (id: string) => void;
  exportProjectFile: () => string;
  openProjectFile: (raw: string) => void;
  customMaterials: CustomMaterial[];
  addMaterial: (mat: Omit<CustomMaterial, 'id'>) => void;
  saveMotorProject: (motorParts: any[], rpm: number) => void;
  /** Persistence state: what was saved/restored, degraded saves, warnings. */
  persistStatus: {
    restored: boolean;
    restoredParts: number;
    savedAt: number | null;
    degraded: boolean;
    warnings: string[];
    error: string | null;
  };
  /** Delete the locally persisted project snapshot. */
  clearSavedProject: () => void;
  /**
   * A 2D profile (from DXF import) waiting to be dropped into the Sketch
   * workspace as line segments — sketch model coordinates (mm, y-up, centred).
   */
  pendingSketchImport: {
    name: string;
    segments: { p1: [number, number]; p2: [number, number] }[];
    warnings: string[];
  } | null;
  enqueueSketchImport: (payload: {
    name: string;
    segments: { p1: [number, number]; p2: [number, number] }[];
    warnings: string[];
  }) => void;
  /** Read and clear the pending sketch import (single-shot handoff). */
  consumeSketchImport: () => {
    name: string;
    segments: { p1: [number, number]; p2: [number, number] }[];
    warnings: string[];
  } | null;
}

// stressToParts removed since solveAssembly is removed.

const ProjectContext = createContext<ProjectContextValue | null>(null);

export const ProjectProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Hydrate synchronously on first render so nothing flashes empty and later
  // restores. Version/corruption mismatches come back as warnings, not crashes.
  const [hydration] = useState(() => loadPersistedProject());
  const restored = hydration.data;

  const [project, setProject] = useState<ProjectState | null>(restored?.project ?? null);
  const [parts, setParts] = useState<FurniturePart[]>([]);
  const [bodyParts, setBodyParts] = useState<SceneObject[]>(restored?.bodyParts ?? []);
  const [bodyJoints, setBodyJoints] = useState<Joint[]>(restored?.bodyJoints ?? []);
  const [limits, setLimits] = useState<LimitSweepRow[]>([]);
  const [aiInsights, setAiInsights] = useState<AIInsightDto[]>([]);
  const [loading, setLoading] = useState(false);
  const operationLoading = useRef(loading);
  operationLoading.current = loading;
  const [error, setError] = useState<string | null>(null);
  const [furnitureType, setFurnitureType] = useState<FurnitureType>(
    restored?.project?.furnitureType ?? 'ladder',
  );
  const [lastAction, setLastAction] = useState<string | null>(() => {
    if (!restored) return null;
    const n = (restored.bodyParts?.length ?? 0) + (restored.members?.length ?? 0);
    return n > 0 ? `Restored saved project — ${n} component(s) recovered.` : null;
  });
  const [members, setMembers] = useState<StructuralMember[]>(restored?.members ?? []);
  const [selectedMemberId, setSelectedMemberId] = useState<string | null>(null);
  const activeSolves = useRef(0);
  const structuralRevision = useRef(0);
  const [customMaterials, setCustomMaterials] = useState<CustomMaterial[]>(
    restored?.customMaterials?.length ? restored.customMaterials : DEFAULT_MATERIALS,
  );
  const [persistStatus, setPersistStatus] = useState({
    restored: restored !== null,
    restoredParts: (restored?.bodyParts?.length ?? 0) + (restored?.members?.length ?? 0),
    savedAt: restored?.savedAt ?? null,
    degraded: false,
    warnings: hydration.warnings,
    error: null as string | null,
  });
  const persistTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const addMaterial = useCallback((mat: Omit<CustomMaterial, 'id'>) => {
    setCustomMaterials(prev => [...prev, { ...mat, id: `mat_${Date.now()}` }]);
    setLastAction(`Synthesized new material: ${mat.name}`);
  }, []);

  // ── Auto-persist: debounced snapshot of the working project ──────────────
  // Only writes when there is something worth keeping, so an empty first
  // mount never clobbers a previously saved project.
  useEffect(() => {
    const hasContent =
      project !== null ||
      members.length > 0 ||
      bodyParts.length > 0 ||
      bodyJoints.length > 0;
    if (!hasContent) return undefined;

    if (persistTimer.current) clearTimeout(persistTimer.current);
    persistTimer.current = setTimeout(() => {
      const result: PersistResult = persistProject({
        project,
        members,
        bodyParts,
        bodyJoints,
        parts: [],
        customMaterials,
      });
      setPersistStatus(prev => ({
        ...prev,
        savedAt: result.savedAt ?? prev.savedAt,
        degraded: result.degraded ?? false,
        error: result.ok ? null : (result.error ?? 'Save failed'),
        warnings: [
          ...prev.warnings.filter(w => w.startsWith('Custom geometry') === false),
          ...(result.droppedGeometry.length
            ? [`Custom geometry not saved for: ${result.droppedGeometry.join(', ')}`]
            : []),
        ],
      }));
    }, 400);
    return () => {
      if (persistTimer.current) clearTimeout(persistTimer.current);
    };
  }, [project, members, bodyParts, bodyJoints, customMaterials]);

  const clearSavedProject = useCallback(() => {
    clearPersistedProject();
    setPersistStatus(prev => ({
      ...prev,
      restored: false,
      restoredParts: 0,
      savedAt: null,
      degraded: false,
      warnings: [],
      error: null,
    }));
    setLastAction('Saved project snapshot deleted.');
  }, []);

  // —— DXF → Sketch single-shot import handoff ————————————————
  const [pendingSketchImport, setPendingSketchImport] = useState<{
    name: string;
    segments: { p1: [number, number]; p2: [number, number] }[];
    warnings: string[];
  } | null>(null);
  const pendingSketchImportRef = useRef(pendingSketchImport);
  pendingSketchImportRef.current = pendingSketchImport;

  const enqueueSketchImport = useCallback((payload: {
    name: string;
    segments: { p1: [number, number]; p2: [number, number] }[];
    warnings: string[];
  }) => {
    setPendingSketchImport(payload);
  }, []);

  const consumeSketchImport = useCallback(() => {
    const current = pendingSketchImportRef.current;
    setPendingSketchImport(null);
    return current;
  }, []);

  const exportProjectFile = useCallback(() => encodeProjectFile({
    project, members, bodyParts, bodyJoints, parts: [], customMaterials,
  }), [project, members, bodyParts, bodyJoints, customMaterials]);

  const engineeringEpoch = useRef(0);
  const readEngineeringSnapshot = useCallback(() => {
    const document = JSON.parse(exportProjectFile());
    delete document.savedAt;
    document.sessionEpoch = engineeringEpoch.current;
    return JSON.stringify(document);
  }, [exportProjectFile]);

  const latestEngineeringSnapshot = useRef(readEngineeringSnapshot);
  latestEngineeringSnapshot.current = readEngineeringSnapshot;
  const claimedSnapshot = useRef<string | null>(null);
  const lastEngineeringInsertion = useRef<{ id: string; before: string; part: SceneObject } | null>(null);
  const applyEngineeringBox = useCallback((box: BoxSpec, expected: string, approved: boolean) => {
    if (!approved) throw new Error('User confirmation is required.');
    if (!isBoxSpec(box)) throw new Error('Invalid box dimensions in mm.');
    const current = latestEngineeringSnapshot.current();
    if (expected !== current || claimedSnapshot.current === current) {
      throw new Error('Project changed. Preview the operation again.');
    }
    const id = crypto.randomUUID();
    claimedSnapshot.current = current;
    const part: SceneObject = {
      id, name: 'Box', type: 'box', position: { x: 0, y: 0, z: 0 },
      size: { x: box.xMm, y: box.yMm, z: box.zMm },
      lengthUnit: 'mm',
    };
    lastEngineeringInsertion.current = { id, before: current, part };
    setBodyParts(previous => [...previous, part]);
    return id;
  }, []);

  const undoEngineeringBox = useCallback((id: string) => {
    const insertion = lastEngineeringInsertion.current;
    const current = JSON.parse(latestEngineeringSnapshot.current());
    const part = current.bodyParts.find((row: SceneObject) => row.id === id);
    current.bodyParts = current.bodyParts.filter((row: SceneObject) => row.id !== id);
    if (!insertion || insertion.id !== id || JSON.stringify(part) !== JSON.stringify(insertion.part)
      || JSON.stringify(current) !== insertion.before) {
      throw new Error('Project changed. Undo is unavailable for this insertion.');
    }
    lastEngineeringInsertion.current = null;
    engineeringEpoch.current++;
    setBodyParts(previous => previous.filter(row => row.id !== id));
  }, []);

  const invalidateStructuralResults = useCallback(() => {
    const revision = ++structuralRevision.current;
    setParts([]);
    setLimits([]);
    setAiInsights([]);
    return revision;
  }, []);

  const openProjectFile = useCallback((raw: string) => {
    if (operationLoading.current || activeSolves.current) throw new Error('Wait for the active project operation to finish.');
    const data = restoreProjectFile(raw);
    engineeringEpoch.current++;
    if (persistTimer.current) clearTimeout(persistTimer.current);
    setProject(data.project);
    setMembers(data.members);
    setBodyParts(data.bodyParts);
    setBodyJoints(data.bodyJoints);
    setCustomMaterials(data.customMaterials.length ? data.customMaterials : DEFAULT_MATERIALS);
    setFurnitureType(data.project?.furnitureType ?? 'ladder');
    setSelectedMemberId(null);
    setPendingSketchImport(null);
    pendingSketchImportRef.current = null;
    invalidateStructuralResults();
    setError(null);
    setLastAction('Opened project file.');
    setPersistStatus({
      restored: true,
      restoredParts: data.bodyParts.length + data.members.length,
      savedAt: data.savedAt,
      degraded: false,
      warnings: [],
      error: null,
    });
  }, [invalidateStructuralResults]);

  const runLocalSolve = useCallback(
    async (mList: StructuralMember[], materialId: string, loadKg: number) => {
      const revision = invalidateStructuralResults();
      if (mList.length === 0) return null;

      activeSolves.current++;
      try {
        const res = await solveStructuralBackend(mList, materialId, loadKg);
        if (revision !== structuralRevision.current) return null;
        if (res?.ok && res.parts?.length) {
          setParts(res.parts);
          setError(null);
          return res.parts;
        }
        setError(res?.error ?? 'Solve failed');
        setParts([]);
        return null;
      } catch (cause) {
        if (revision === structuralRevision.current) {
          setError(cause instanceof Error ? cause.message : 'Solve failed');
        }
        return null;
      } finally {
        activeSolves.current--;
      }
    },
    [invalidateStructuralResults],
  );

  const newProject = useCallback(
    async (name: string) => {
      setLoading(true);
      setError(null);
      if (persistTimer.current) clearTimeout(persistTimer.current);
      clearPersistedProject();
      engineeringEpoch.current++;
      invalidateStructuralResults();
      setBodyParts([]);
      setBodyJoints([]);
      setMembers([]);
      setSelectedMemberId(null);
      setProject({
        projectName: name,
        hasFurniture: false,
        furnitureType,
        materialId: 'MAT-STEEL-STRUCT',
        material: 'Structural Steel',
        loadKg: 200,
        aiImproved: false,
      });
      setLastAction(`Created project "${name}" — add members in KIT or pick a preset.`);
      setLoading(false);
    },
    [furnitureType, invalidateStructuralResults]
  );

  const loadPreset = useCallback(
    async (preset: 'table' | 'chair' | 'ladder', materialId: string, loadKg: number) => {
      setLoading(true);
      setError(null);
      const list = getPresetMembers(preset, materialId);
      setMembers(list);
      setFurnitureType(preset);
      setProject({
        projectName: `${preset.charAt(0).toUpperCase()}${preset.slice(1)} Study`,
        hasFurniture: true,
        furnitureType: preset,
        materialId,
        material: list[0]?.materialId ?? materialId,
        loadKg,
        aiImproved: false,
      });
      setLastAction(`Loaded ${preset} preset (${list.length} members) — drag load or SOLVE.`);
      await runLocalSolve(list, materialId, loadKg);
      setLoading(false);
    },
    [runLocalSolve]
  );

  const addMember = useCallback(
    (
      kind: MemberKind,
      dims: { length: number; width: number; height: number },
      materialId: string,
      attachTo: string | null,
      attachEnd: AttachEnd
    ) => {
      const name = `${kind}-${members.length + 1}`;
      const m = createMember(kind, name, dims, materialId, attachTo, attachEnd, members);
      const next = [...members, m];
      setMembers(next);
      setSelectedMemberId(m.id);
      const load = project?.loadKg ?? 200;
      void runLocalSolve(next, materialId, load);
      setProject(prev => ({
        projectName: prev?.projectName ?? 'Structural Assembly',
        hasFurniture: true,
        furnitureType: prev?.furnitureType ?? 'table',
        materialId,
        material: materialId,
        loadKg: load,
        aiImproved: false,
      }));
      setLastAction(`Added ${name} (${kind})${attachTo ? ' — attached' : ''}.`);
    },
    [members, project, runLocalSolve]
  );

  const removeMember = useCallback(
    (id: string) => {
      const next = members.filter(m => m.id !== id);
      setMembers(next);
      if (selectedMemberId === id) setSelectedMemberId(null);
      void runLocalSolve(next, project?.materialId ?? 'MAT-STEEL-STRUCT', project?.loadKg ?? 200);
      setLastAction('Member removed.');
    },
    [members, selectedMemberId, project, runLocalSolve]
  );

  const updateSelectedMember = useCallback(
    (patch: Partial<StructuralMember>) => {
      if (!selectedMemberId) return;
      const next = members.map(m => {
        if (m.id !== selectedMemberId) return m;
        const updated = { ...m, ...patch };
        if (patch.attachTo !== undefined && patch.attachTo) {
          const parent = members.find(p => p.id === patch.attachTo);
          if (parent) Object.assign(updated, attachPosition(parent, updated, updated.attachEnd));
        }
        return updated;
      });
      setMembers(next);
      void runLocalSolve(next, project?.materialId ?? 'MAT-STEEL-STRUCT', project?.loadKg ?? 200);
      setLastAction('Member updated — stress recalculated.');
    },
    [selectedMemberId, members, project, runLocalSolve]
  );

  const solveAssemblyAction = useCallback(
    async (materialId: string, loadKg: number) => {
      setLoading(true);
      if (!members.length) {
        setError('Add members or load a preset first.');
        setLoading(false);
        return;
      }
      setProject(prev => ({
        projectName: prev?.projectName ?? 'Structural Assembly',
        hasFurniture: true,
        furnitureType: prev?.furnitureType ?? 'table',
        materialId,
        material: materialId,
        loadKg,
        aiImproved: false,
      }));
      const result = await runLocalSolve(members, materialId, loadKg);
      if (result) setLastAction(`Solved ${members.length} members — von Mises + beam bending + rod buckling check.`);
      setLoading(false);
    },
    [members, runLocalSolve]
  );

  const buildFurniture = useCallback(
    async (materialId: string, loadKg: number) => {
      setLoading(true);
      setError(null);
      const revision = invalidateStructuralResults();
      const res = await createFurniture(furnitureType, materialId, loadKg);
      if (revision !== structuralRevision.current) {
        setLoading(false);
        return;
      }
      const built = res?.parts ?? [];
      if (res?.members) setMembers(res.members);
      setParts(built);
      setProject(res?.project ?? {
        projectName: `${furnitureType} Study`,
        hasFurniture: true,
        furnitureType,
        materialId,
        material: built[0]?.material ?? materialId,
        loadKg,
        aiImproved: false,
      });
      setLastAction(
        `Built ${furnitureType} (${built.length} parts). Press APPLY LOAD or LIMITS.`,
      );
      setLoading(false);
    },
    [furnitureType, invalidateStructuralResults],
  );

  const applyLoad = useCallback(
    async (loadKg: number) => {
      setLoading(true);
      setError(null);
      const materialId = project?.materialId ?? 'MAT-STEEL-STRUCT';
      if (members.length > 0) {
        setProject(prev => (prev ? { ...prev, loadKg } : prev));
        const result = await runLocalSolve(members, materialId, loadKg);
        if (result) setLastAction(`Applied ${loadKg} kg to assembly — see 3D stress colors.`);
        setLoading(false);
        return;
      }
      setProject(prev => (prev ? { ...prev, loadKg } : prev));
      if (project?.hasFurniture) {
        const mList = getProjectPresetMembers(project.furnitureType ?? furnitureType, materialId);
        if (!mList) {
          setError('Structural analysis is unavailable for motor projects without structural members.');
          setLoading(false);
          return;
        }
        const revision = invalidateStructuralResults();
        const res = await apiSetLoad(loadKg, mList, materialId);
        if (revision !== structuralRevision.current) {
          setLoading(false);
          return;
        }
        if (res?.parts) setParts(res.parts);
      }
      setLastAction(`Applied ${loadKg} kg — check viewport (Stress mode) and Analysis → RESULTS.`);
      setLoading(false);
    },
    [project, members, furnitureType, runLocalSolve, invalidateStructuralResults],
  );

  const measureLimits = useCallback(async () => {
    setLoading(true);
    setError(null);
    const materialId = project?.materialId ?? 'MAT-STEEL-STRUCT';
    const mList = members.length > 0
      ? members
      : getProjectPresetMembers(project?.furnitureType ?? furnitureType, materialId);
    if (!mList) {
      setError('Structural analysis is unavailable for motor projects without structural members.');
      setLoading(false);
      return;
    }
    const revision = structuralRevision.current;
    const res = await apiLimits(mList, materialId);
    if (revision === structuralRevision.current && res?.results) {
      setLimits(res.results);
      setLastAction(
        `Limit sweep: safe up to ${res.maxSafeLoadKg ?? '?'} kg` +
          (res.firstFailureLoadKg != null ? `; failure near ${res.firstFailureLoadKg} kg.` : '.'),
      );
    }
    setLoading(false);
  }, [project, members, furnitureType]);

  const previewLoad = useCallback(
    (loadKg: number) => {
      const materialId = project?.materialId ?? 'MAT-STEEL-STRUCT';
      if (members.length > 0) {
        void runLocalSolve(members, materialId, loadKg);
        setProject(prev => (prev ? { ...prev, loadKg, hasFurniture: true } : prev));
        return;
      }
      if (project?.hasFurniture) {
        invalidateStructuralResults();
        setProject(prev => (prev ? { ...prev, loadKg } : prev));
      }
    },
    [project, members, runLocalSolve, invalidateStructuralResults],
  );

  const improveWithAI = useCallback(async () => {
    setLoading(true);
    setError(null);
    const materialId = project?.materialId ?? 'MAT-STEEL-STRUCT';
    const loadKg = project?.loadKg ?? 200;
    const mList = members.length > 0
      ? members
      : getProjectPresetMembers(project?.furnitureType ?? furnitureType, materialId);
    if (!mList) {
      setError('Structural analysis is unavailable for motor projects without structural members.');
      setLoading(false);
      return;
    }
    const revision = invalidateStructuralResults();
    const res = await apiAI(mList, materialId, loadKg);
    if (revision !== structuralRevision.current) {
      setLoading(false);
      return;
    }
    if (res?.insights) setAiInsights(res.insights);
    if (res?.parts) setParts(res.parts);
    if (res?.materialId) {
      setProject(prev =>
        prev
          ? {
              ...prev,
              materialId: res.materialId!,
              material: res.materialId,
              aiImproved: true,
            }
          : prev,
      );
    } else {
      setProject(prev => (prev ? { ...prev, aiImproved: true } : prev));
    }
    setLastAction('AI improvements applied — review insights in Analysis panel.');
    setLoading(false);
  }, [project, members, furnitureType, invalidateStructuralResults]);

  const saveMotorProject = useCallback((motorParts: any[], rpm: number) => {
    const newParts: FurniturePart[] = motorParts.map((p, i) => ({
      name: `${p.type.toUpperCase()}_${i}`,
      stress_MPa: 0,
      yield_MPa: 100,
      stressRatio: p.type === 'bearing' ? 0.8 : 0.2, // Arbitrary for visualization
      status: p.type === 'bearing' ? 'WARN' : 'ACTIVE',
      material: p.material || p.lubricant || 'Unknown',
    }));
    
    invalidateStructuralResults();
    setParts(newParts);
    setFurnitureType('motor');
    setProject({
      projectName: 'Custom Motor Design',
      hasFurniture: true,
      furnitureType: 'motor',
      materialId: 'mixed',
      material: 'Custom Assembly',
      loadKg: rpm, // Hijack loadKg to store RPM for display
      aiImproved: false,
    });
    setLastAction(`Saved Custom Motor Project with ${newParts.length} parts and ${rpm.toFixed(1)} RPM.`);
  }, [invalidateStructuralResults]);

  return (
    <ProjectContext.Provider
      value={{
        project,
        parts,
        bodyParts,
        setBodyParts,
        bodyJoints,
        setBodyJoints,
        limits,
        aiInsights,
        loading,
        error,
        furnitureType,
        setFurnitureType,
        members,
        selectedMemberId,
        setSelectedMemberId,
        lastAction,
        newProject,
        buildFurniture,
        loadPreset,
        addMember,
        removeMember,
        updateSelectedMember,
        solveAssembly: solveAssemblyAction,
        applyLoad,
        measureLimits,
        improveWithAI,
        previewLoad,
        readEngineeringSnapshot,
        applyEngineeringBox,
        undoEngineeringBox,
        exportProjectFile,
        openProjectFile,
        customMaterials,
        addMaterial,
        saveMotorProject,
        persistStatus,
        clearSavedProject,
        pendingSketchImport,
        enqueueSketchImport,
        consumeSketchImport,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
};

export function useProject() {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error('useProject must be used within ProjectProvider');
  return ctx;
}
