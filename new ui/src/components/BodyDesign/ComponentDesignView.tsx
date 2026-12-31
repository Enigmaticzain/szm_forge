import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { Box, Circle, Cylinder, Maximize, Minus, Move, Scissors, Square, Activity, Copy, Magnet, Undo2, Redo2, Ruler, Type } from 'lucide-react';
import { ThreadSection } from './ThreadSection';
import { InteractivePartEditor } from './InteractivePartEditor';
import type { BooleanOperation, DeformSelectionMode, SceneObject, ShapeType } from './InteractivePartEditor';
import {
  authoredFromMillimetres,
  millimetresFromAuthored,
  resolveLengthUnit,
  mixedUnitBooleanGate,
} from '../../offline/viewportUnits';
import { assetRecordFromRef } from '../../offline/assetRefs';
import { materialSelectionForOccurrence } from '../../offline/partContract';
import { inspectPartMass, isPartMaterialSelection } from '../../offline/materials';
import { DEFAULT_MATERIALS, useProject } from '../../store/ProjectContext';
import {
  buildMaterialOptions, buildPartEvidenceInput, createPartEvidenceResolver, formatPartEvidenceNumber,
  initialPartEvidence, type PartEvidence, type PartLengthUnit, type PartMaterial,
} from './partEvidence';

interface Props {
  parts: SceneObject[];
  setParts: React.Dispatch<React.SetStateAction<SceneObject[]>>;
  /** Optional injection for standalone embedding/tests; the normal entry uses the project catalogue. */
  materials?: readonly PartMaterial[];
  evidenceFetcher?: typeof fetch;
  evidenceEndpoint?: string;
}

// The editor is also embedded standalone (and tested that way). The project hook
// currently throws without its provider; keep that existing contract while using
// its catalogue whenever the normal app provides it.
function useOptionalProject(): ReturnType<typeof useProject> | null {
  try {
    return useProject();
  } catch (error) {
    if (error instanceof Error && error.message === 'useProject must be used within ProjectProvider') return null;
    throw error;
  }
}

export const ComponentDesignView: React.FC<Props> = ({ parts: objects, setParts: setObjects, materials, evidenceFetcher, evidenceEndpoint }) => {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [transformMode, setTransformMode] = useState<'translate' | 'scale'>('scale');
  const [deformSelectionMode, setDeformSelectionMode] = useState<DeformSelectionMode>('object');
  const [booleanToolMode, setBooleanToolMode] = useState(false);
  const [booleanOperation, setBooleanOperation] = useState<BooleanOperation>('subtract');
  const [isSnappingEnabled, setIsSnappingEnabled] = useState(false);
  const [deformBrushSize, setDeformBrushSize] = useState(120);
  const [booleanMessage, setBooleanMessage] = useState<string | null>(null);
  const project = useOptionalProject();
  const projectMaterials = project?.customMaterials ?? DEFAULT_MATERIALS;
  const materialOptions = useMemo(() => buildMaterialOptions(materials ?? projectMaterials), [materials, projectMaterials]);
  const evidenceResolver = useMemo(() => createPartEvidenceResolver({ fetcher: evidenceFetcher, endpoint: evidenceEndpoint }), [evidenceFetcher, evidenceEndpoint]);
  const [materialInputError, setMaterialInputError] = useState<string | null>(null);
  const [evidenceState, setEvidenceState] = useState<PartEvidence | null>(null);
  const currentEvidenceRef = useRef<PartEvidence | null>(null);

  // Pending Creation State
  const [pendingPrimitive, setPendingPrimitive] = useState<ShapeType | null>(null);
  const [pendingSize, setPendingSize] = useState<{x:number, y:number, z:number}>({x: 100, y: 100, z: 100});

  // Snip Solid State
  const [markPointMode, setMarkPointMode] = useState(false);
  const [markedPoint, setMarkedPoint] = useState<THREE.Vector3 | null>(null);
  const [snipAxis, setSnipAxis] = useState<'x' | 'y' | 'z'>('x');

  // Undo/Redo State
  const [history, setHistory] = useState<SceneObject[][]>([objects]);
  const [threadSectionOpen, setThreadSectionOpen] = useState(false);
  const [historyIndex, setHistoryIndex] = useState(0);

  // A project opened by the surrounding context is a new history baseline,
  // not a change that can be undone into a different project.
  useEffect(() => {
    if (history[historyIndex] === objects) return;
    setHistory([objects]);
    setHistoryIndex(0);
  }, [history, historyIndex, objects]);

  const handleSetObjects = (action: React.SetStateAction<SceneObject[]>) => {
    const next = typeof action === 'function'
      ? (action as (prev: SceneObject[]) => SceneObject[])(objects)
      : action;

    // Prevent saving if no actual change (optional optimization)
    if (JSON.stringify(objects) === JSON.stringify(next)) return;

    const newHistory = history.slice(0, historyIndex + 1);
    newHistory.push(next);

    // Limit history size to 50
    if (newHistory.length > 50) {
      newHistory.shift();
    }

    setHistory(newHistory);
    setHistoryIndex(newHistory.length - 1);
    setObjects(next);
  };

  const handleUndo = () => {
    if (historyIndex > 0) {
      const newIndex = historyIndex - 1;
      setHistoryIndex(newIndex);
      setObjects(history[newIndex]);
    }
  };

  const handleRedo = () => {
    if (historyIndex < history.length - 1) {
      const newIndex = historyIndex + 1;
      setHistoryIndex(newIndex);
      setObjects(history[newIndex]);
    }
  };

  const handleAddObjectClick = (type: ShapeType) => {
    let initialSize = { x: 100, y: 100, z: 100 };
    if (type === 'plate') {
      initialSize = { x: 200, y: 10, z: 200 };
    } else if (type === 'cylinder') {
      initialSize = { x: 50, y: 150, z: 50 };
    }
    setPendingPrimitive(type);
    setPendingSize(initialSize);
  };

  const handleConfirmAddObject = () => {
    if (!pendingPrimitive) return;
    const type = pendingPrimitive;
    const id = `obj_${Date.now()}`;
    const name = `${type.charAt(0).toUpperCase() + type.slice(1)} ${objects.length + 1}`;
    
    const newObj: SceneObject = {
      id,
      name,
      type,
      position: { x: 0, y: 0, z: 0 },
      size: pendingSize,
      // Manual primitives are authored in millimetres — the inspector's unit.
      lengthUnit: 'mm',
      bendAngle: 0
    };

    handleSetObjects(prev => [...prev, newObj]);
    setSelectedId(id);
    setBooleanToolMode(false);
    setDeformSelectionMode('object');
    setPendingPrimitive(null);
  };

  const handleCancelAddObject = () => {
    setPendingPrimitive(null);
  };

  const handleObjectChange = (id: string, newSize: {x:number, y:number, z:number}, newPos: {x:number, y:number, z:number}) => {
    handleSetObjects(prev => prev.map(obj => 
      obj.id === id ? { ...obj, size: newSize, position: newPos } : obj
    ));
  };

  const handleGeometryChange = (id: string, geometry: THREE.BufferGeometry, newSize: {x:number, y:number, z:number}) => {
    handleSetObjects(prev => prev.map(obj => 
      obj.id === id ? { ...obj, customGeometry: geometry, bendAngle: 0, size: newSize } : obj
    ));
  };

  // The inspector always speaks millimetres; storage keeps authored units.
  // Selection is resolved before these handlers so edits go through the same
  // boundary the viewport renders with (assignment 007).
  const selectedObject = objects.find(o => o.id === selectedId);
  const selectedUnit = selectedObject ? resolveLengthUnit(selectedObject) : null;
  const selectedExtentMm = selectedObject
    ? {
        x: millimetresFromAuthored(selectedObject.size.x, resolveLengthUnit(selectedObject).unit),
        y: millimetresFromAuthored(selectedObject.size.y, resolveLengthUnit(selectedObject).unit),
        z: millimetresFromAuthored(selectedObject.size.z, resolveLengthUnit(selectedObject).unit),
      }
    : null;
  const selectedPositionMm = selectedObject
    ? {
        x: millimetresFromAuthored(selectedObject.position.x, resolveLengthUnit(selectedObject).unit),
        y: millimetresFromAuthored(selectedObject.position.y, resolveLengthUnit(selectedObject).unit),
        z: millimetresFromAuthored(selectedObject.position.z, resolveLengthUnit(selectedObject).unit),
      }
    : null;
  const inspectorUnit = selectedUnit
    ? selectedUnit.known
      ? 'mm'
      : 'mm — unit not recorded'
    : 'mm';

  const handleSizeInput = (axis: 'x' | 'y' | 'z', value: string) => {
    if (!selectedId) return;
    const num = parseFloat(value);
    if (!isNaN(num) && num > 0) {
      handleSetObjects(prev => prev.map(obj => obj.id === selectedId
        ? { ...obj, size: { ...obj.size, [axis]: authoredFromMillimetres(num, resolveLengthUnit(obj).unit) } }
        : obj));
    }
  };

  const handlePositionInput = (axis: 'x' | 'y' | 'z', value: string) => {
    if (!selectedId) return;
    const num = parseFloat(value);
    if (!isNaN(num)) {
      handleSetObjects(prev => prev.map(obj => obj.id === selectedId
        ? { ...obj, position: { ...obj.position, [axis]: authoredFromMillimetres(num, resolveLengthUnit(obj).unit) } }
        : obj));
    }
  };

  const handleMaterialChange = (materialId: string) => {
    if (!selectedId) return;
    handleSetObjects(prev => prev.map(obj => obj.id === selectedId ? { ...obj, materialId: materialId || undefined } : obj));
  };

  const handleLengthUnitChange = (unit: PartLengthUnit) => {
    if (!selectedId) return;
    handleSetObjects(prev => prev.map(obj => obj.id === selectedId ? Object.assign({}, obj, { lengthUnit: unit }) : obj));
  };

  const handleBendInput = (value: string) => {
    if (!selectedId) return;
    const num = parseFloat(value);
    if (!isNaN(num)) {
      // Convert degrees to radians for internal storage, limit to something reasonable
      const radians = Math.max(0, Math.min(Math.PI * 2, (num * Math.PI) / 180));
      handleSetObjects(prev => prev.map(obj => 
        obj.id === selectedId ? { ...obj, bendAngle: radians } : obj
      ));
    }
  };

  const handleBendAxisInput = (axis: 'x' | 'y' | 'z') => {
    if (!selectedId) return;
    handleSetObjects(prev => prev.map(obj => 
      obj.id === selectedId ? { ...obj, bendAxis: axis } : obj
    ));
  };

  const handlePerformCut = (targetId: string, toolId: string) => {
    const target = objects.find(o => o.id === targetId);
    const tool = objects.find(o => o.id === toolId);
    // Explicitly refuse operations whose operands cannot share one frame, and
    // keep BOTH stored sources exactly as they were (assignment 007).
    const gate = target && tool ? mixedUnitBooleanGate(target, tool) : null;
    if (gate && !gate.ok) {
      setBooleanMessage(gate.reason);
      setBooleanToolMode(false);
      return;
    }
    if (typeof (window as any)._performCSG === 'function') {
      const resultGeo = (window as any)._performCSG(targetId, toolId);
      if (resultGeo) {
        handleSetObjects(prev => {
          const filtered = prev.filter(o => o.id !== toolId);
          return filtered.map(o => {
            if (o.id !== targetId) return o;
            const bounds = new THREE.Box3().setFromBufferAttribute(
              resultGeo.getAttribute('position') as THREE.BufferAttribute,
            );
            const authoredUnit = resolveLengthUnit(o).unit;
            return {
              ...o,
              customGeometry: resultGeo,
              // Result geometry is authored-unit; size is its bbox in that unit.
              size: {
                x: bounds.max.x - bounds.min.x,
                y: bounds.max.y - bounds.min.y,
                z: bounds.max.z - bounds.min.z,
              },
              lengthUnit: authoredUnit,
            };
          });
        });
      }
    } else {
      setBooleanMessage('Boolean cancelled: the viewport is not ready — nothing was changed.');
    }
    setBooleanToolMode(false);
  };

  const handleSnipSolid = () => {
    if (!selectedId || !markedPoint) return;
    if (typeof (window as any)._performSnip === 'function') {
      // markedPoint comes from a raycast on the display frame (metres) — the
      // viewport converts its result back to authored units for storage.
      const resultGeo = (window as any)._performSnip(selectedId, markedPoint, snipAxis);
      if (resultGeo) {
        handleSetObjects(prev => prev.map(obj => 
          obj.id === selectedId ? { ...obj, customGeometry: resultGeo } : obj
        ));
      }
    }
    setMarkedPoint(null);
  };

  const handleApplyBend = () => {
    if (!selectedId) return;
    if (typeof (window as any)._bakeBend === 'function') {
      const bakedGeo = (window as any)._bakeBend(selectedId);
      if (bakedGeo) {
        handleSetObjects(prev => prev.map(obj => 
          obj.id === selectedId ? { ...obj, customGeometry: bakedGeo, bendAngle: 0 } : obj
        ));
      }
    }
  };

  const handleDuplicate = () => {
    if (!selectedId) return;
    const selectedObj = objects.find(o => o.id === selectedId);
    if (!selectedObj) return;

    const id = `obj_${Date.now()}`;
    // Simple naming logic
    const name = selectedObj.name.includes('(Copy)') 
      ? selectedObj.name 
      : `${selectedObj.name} (Copy)`;
    
    const newObj: SceneObject = {
      ...selectedObj,
      id,
      name,
      position: { 
        x: selectedObj.position.x + authoredFromMillimetres(20, resolveLengthUnit(selectedObj).unit),
        y: selectedObj.position.y + authoredFromMillimetres(20, resolveLengthUnit(selectedObj).unit),
        z: selectedObj.position.z + authoredFromMillimetres(20, resolveLengthUnit(selectedObj).unit),
      },
      customGeometry: selectedObj.customGeometry ? selectedObj.customGeometry.clone() : undefined
    };

    const asset = project?.assetRefs?.assets.find(ref => ref.occurrences.some(o => o.id === selectedId));
    if (project && asset?.receiptId) {
      const original = asset.occurrences.find(o => o.id === selectedId)!;
      project.registerAssetOccurrence(assetRecordFromRef(asset), asset.receiptId, {
        ...original, id, path: '/' + id,
      });
    }
    handleSetObjects(prev => [...prev, newObj]);
    // A duplicate has its own definition. Keep the selected evidence (even
    // an explicit clear) without attaching a historical result to the copy.
    if (project && materialSelection !== undefined) {
      project.setOccurrenceMaterialOverride('occ-' + id, materialSelection);
    }
    setSelectedId(id);
    setBooleanToolMode(false);
    setDeformSelectionMode('object');
  };

  const handleTransformMode = (mode: 'translate' | 'scale') => {
    setTransformMode(mode);
    setDeformSelectionMode('object');
    setMarkPointMode(false);
  };

  const handleDeformSelectionMode = (mode: Exclude<DeformSelectionMode, 'object'>) => {
    setBooleanToolMode(false);
    setMarkPointMode(false);
    setDeformSelectionMode(prev => prev === mode ? 'object' : mode);
  };

  const instanceId = selectedId ? `occ-${selectedId}` : null;
  const occurrence = project?.partContract?.occurrences.find(row => row.instanceId === instanceId);
  const override = occurrence?.materialOverride;
  const selectedOverride = override?.materialId === selectedObject?.materialId ? override : undefined;
  useEffect(() => { setMaterialInputError(null); }, [selectedId, selectedObject?.materialId]);
  const resolvedMaterial = instanceId ? materialSelectionForOccurrence(project?.partContract ?? null, instanceId) : undefined;
  const materialSelection = override !== undefined || resolvedMaterial?.materialId === selectedObject?.materialId
    ? resolvedMaterial : undefined;
  const measuredMass = materialSelection === undefined ? null : inspectPartMass(null, materialSelection).mass;
  const measured = measuredMass?.kind === 'measured' ? measuredMass : null;
  const evidenceShape = selectedObject ? { ...selectedObject, materialSelection } : null;
  const evidenceInput = buildPartEvidenceInput(evidenceShape, materialOptions);

  function applyDensityOverride(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!instanceId || !project || !selectedObject?.materialId) return;
    const form = new FormData(event.currentTarget);
    const readNumber = (field: string) => {
      const value = String(form.get(field) ?? '').trim();
      return value ? Number(value) : NaN;
    };
    const selection: unknown = {
      materialId: selectedObject.materialId, temperatureC: readNumber('temperature'),
      densityOverride: {
        value: readNumber('density'), unit: form.get('unit'), source: form.get('source'),
        sourceRevision: form.get('revision'), registerRevision: null, evidence: form.get('evidence'),
        temperatureRangeC: [readNumber('min'), readNumber('max')],
      },
      ...(selectedOverride?.supplierMass && selectedOverride.materialId === selectedObject.materialId
        ? { supplierMass: selectedOverride.supplierMass } : {}),
    };
    if (!isPartMaterialSelection(selection)) {
      setMaterialInputError('Enter a positive density, source, revision and a valid temperature interval. Existing inputs were retained.');
      return;
    }
    setMaterialInputError(null);
    project.setOccurrenceMaterialOverride(instanceId, selection);
  }

  const evidenceFingerprint = evidenceInput?.fingerprint ?? null;
  const evidenceRevision = evidenceInput?.revision ?? null;
  const visibleEvidence = evidenceInput && evidenceState?.occurrenceId === evidenceInput.occurrenceId
    && evidenceState.fingerprint === evidenceInput.fingerprint && evidenceState.revision === evidenceInput.revision
    ? evidenceState : evidenceInput ? initialPartEvidence(evidenceInput) : null;
  currentEvidenceRef.current = visibleEvidence;

  useEffect(() => {
    if (!selectedId || !evidenceInput) {
      evidenceResolver.invalidate();
      setEvidenceState(null);
      return;
    }
    const controller = new AbortController();
    setEvidenceState(initialPartEvidence(evidenceInput));
    if (!evidenceInput.issue) {
      void evidenceResolver.resolve(selectedId, evidenceShape, materialOptions, controller.signal).then(result => {
        if (!controller.signal.aborted && result && result.occurrenceId === selectedId && result.fingerprint === evidenceInput.fingerprint
          && currentEvidenceRef.current?.occurrenceId === result.occurrenceId && currentEvidenceRef.current.fingerprint === result.fingerprint) {
          setEvidenceState(result);
        }
      });
    }
    return () => {
      controller.abort();
      evidenceResolver.invalidate(selectedId);
    };
  }, [selectedId, evidenceFingerprint, evidenceRevision, evidenceResolver]);

  const bendDegrees = selectedObject?.bendAngle ? (selectedObject.bendAngle * 180) / Math.PI : 0;
  const bendAxis = selectedObject?.bendAxis || 'x';

  return (
    <div className="h-full w-full flex bg-forge-black relative">
      {/* CAD Toolbar sidebar */}
      <div className="w-[220px] border-r border-forge-border bg-forge-dark/80 flex flex-col flex-shrink-0 z-10">
        <div className="p-3 border-b border-forge-border">
          <h3 className="text-[10px] font-bold tracking-widest text-forge-text-dim mb-3 px-1">ADD PRIMITIVES</h3>
          
          <div className="grid grid-cols-2 gap-2 mb-4">
            <button 
              onClick={() => handleAddObjectClick('box')}
              className="flex flex-col items-center justify-center gap-1 p-2 rounded bg-forge-surface/30 hover:bg-forge-surface text-forge-text-muted hover:text-forge-text transition-colors border border-forge-border/50 hover:border-forge-accent/50"
            >
              <Box size={14} className="text-forge-accent" />
              <span className="text-[9px] font-mono">Block</span>
            </button>
            <button 
              onClick={() => handleAddObjectClick('plate')}
              className="flex flex-col items-center justify-center gap-1 p-2 rounded bg-forge-surface/30 hover:bg-forge-surface text-forge-text-muted hover:text-forge-text transition-colors border border-forge-border/50 hover:border-forge-accent/50"
            >
              <Box size={14} className="text-forge-purple" style={{ transform: 'scaleY(0.5)' }} />
              <span className="text-[9px] font-mono">Plate</span>
            </button>
            <button 
              onClick={() => handleAddObjectClick('cylinder')}
              className="flex flex-col items-center justify-center gap-1 p-2 rounded bg-forge-surface/30 hover:bg-forge-surface text-forge-text-muted hover:text-forge-text transition-colors border border-forge-border/50 hover:border-forge-accent/50"
            >
              <Cylinder size={14} className="text-forge-green" />
              <span className="text-[9px] font-mono">Cylinder</span>
            </button>
            <button 
              className="flex flex-col items-center justify-center gap-1 p-2 rounded bg-forge-surface/10 text-forge-text-muted/50 cursor-not-allowed border border-forge-border/20"
            >
              <Type size={14} />
              <span className="text-[9px] font-mono">Custom</span>
            </button>
          </div>

          {pendingPrimitive && (
            <div className="mb-4 p-2 bg-forge-panel border border-forge-accent rounded shadow-lg">
              <h4 className="text-[10px] font-bold tracking-widest text-forge-accent mb-2 uppercase">SET INITIAL SIZE (mm)</h4>
              <div className="space-y-1.5 mb-2">
                <div className="flex items-center justify-between">
                  <span className="text-[9px] font-mono text-forge-text-muted">WIDTH (X)</span>
                  <input 
                    type="number" 
                    value={pendingSize.x} 
                    onChange={(e) => setPendingSize(prev => ({...prev, x: parseFloat(e.target.value) || 1}))}
                    className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right"
                  />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[9px] font-mono text-forge-text-muted">HEIGHT (Y)</span>
                  <input 
                    type="number" 
                    value={pendingSize.y} 
                    onChange={(e) => setPendingSize(prev => ({...prev, y: parseFloat(e.target.value) || 1}))}
                    className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right"
                  />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[9px] font-mono text-forge-text-muted">DEPTH (Z)</span>
                  <input 
                    type="number" 
                    value={pendingSize.z} 
                    onChange={(e) => setPendingSize(prev => ({...prev, z: parseFloat(e.target.value) || 1}))}
                    className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right"
                  />
                </div>
              </div>
              <div className="flex gap-2">
                <button onClick={handleConfirmAddObject} className="flex-1 py-1 bg-forge-accent/20 text-forge-accent border border-forge-accent/50 hover:bg-forge-accent/40 rounded text-[9px] font-bold font-mono transition-colors">SPAWN</button>
                <button onClick={handleCancelAddObject} className="flex-1 py-1 bg-forge-surface/30 text-forge-text-muted border border-forge-border/50 hover:bg-forge-surface hover:text-forge-text rounded text-[9px] font-bold font-mono transition-colors">CANCEL</button>
              </div>
            </div>
          )}

          <h3 className="text-[10px] font-bold tracking-widest text-forge-text-dim mb-3 px-1">OPERATIONS</h3>
          <button 
            disabled={!selectedId || objects.length < 2}
            onClick={() => setBooleanToolMode(!booleanToolMode)}
            className={`w-full flex items-center justify-center gap-2 p-2 rounded transition-colors border 
              ${booleanToolMode 
                ? 'bg-forge-red/20 text-forge-red border-forge-red/50' 
                : !selectedId || objects.length < 2
                  ? 'bg-forge-surface/10 text-forge-text-muted/50 border-transparent cursor-not-allowed'
                  : 'bg-forge-surface/30 hover:bg-forge-surface text-forge-text-muted hover:text-forge-text border-forge-border/50 hover:border-forge-red/50'
              }`}
          >
            <Scissors size={14} />
            <span className="text-[9px] font-mono font-bold">BOOLEAN (CSG)</span>
          </button>
          {booleanToolMode && (
            <div className="flex gap-1 mt-2 mb-1">
              {(['subtract', 'union', 'intersect'] as BooleanOperation[]).map(op => (
                <button
                  key={op}
                  onClick={() => setBooleanOperation(op)}
                  className={`flex-1 py-1 text-[8px] font-mono font-bold rounded uppercase
                    ${booleanOperation === op
                      ? 'bg-forge-red/30 text-forge-red border border-forge-red/50'
                      : 'bg-forge-dark text-forge-text-muted border border-forge-border'}`}
                >
                  {op}
                </button>
              ))}
            </div>
          )}
          {booleanMessage && !booleanToolMode && (
            <div role="alert" className="text-[8px] font-mono text-forge-red mt-1 px-1 leading-tight mb-2">
              {booleanMessage}
              <button onClick={() => setBooleanMessage(null)} className="ml-1 underline">dismiss</button>
            </div>
          )}
          {booleanToolMode && (
             <div className="text-[8px] font-mono text-forge-red mt-1 px-1 leading-tight mb-2">
               {booleanOperation === 'subtract'
                 ? `Select shape to subtract from ${selectedObject?.name}. Tool will be deleted.`
                 : booleanOperation === 'union'
                   ? `Select shape to merge with ${selectedObject?.name}.`
                   : `Select shape to intersect with ${selectedObject?.name}.`}
             </div>
          )}
          
          <button 
            disabled={!selectedId}
            onClick={() => {
              setMarkPointMode(!markPointMode);
              setBooleanToolMode(false);
              setDeformSelectionMode('object');
            }}
            className={`w-full flex items-center justify-center gap-2 p-2 rounded transition-colors border mt-2
              ${markPointMode 
                ? 'bg-forge-yellow/20 text-forge-yellow border-forge-yellow/50' 
                : !selectedId 
                  ? 'bg-forge-surface/10 text-forge-text-muted/50 border-transparent cursor-not-allowed'
                  : 'bg-forge-surface/30 hover:bg-forge-surface text-forge-text-muted hover:text-forge-text border-forge-border/50 hover:border-forge-yellow/50'
              }`}
          >
            <Circle size={14} />
            <span className="text-[9px] font-mono font-bold">MARK POINT (SNIP)</span>
          </button>

          {markedPoint && selectedId && (
            <div className="mt-2 p-2 bg-forge-panel border border-forge-yellow/50 rounded shadow-lg">
              <div className="text-[8px] font-mono text-forge-yellow mb-2 uppercase">Point: {markedPoint.x.toFixed(1)}, {markedPoint.y.toFixed(1)}, {markedPoint.z.toFixed(1)}</div>
              <div className="flex gap-1 mb-2">
                <button onClick={() => setSnipAxis('x')} className={`flex-1 py-1 text-[9px] font-mono font-bold rounded ${snipAxis === 'x' ? 'bg-forge-yellow text-forge-black' : 'bg-forge-dark text-forge-text-muted border border-forge-border'}`}>X</button>
                <button onClick={() => setSnipAxis('y')} className={`flex-1 py-1 text-[9px] font-mono font-bold rounded ${snipAxis === 'y' ? 'bg-forge-yellow text-forge-black' : 'bg-forge-dark text-forge-text-muted border border-forge-border'}`}>Y</button>
                <button onClick={() => setSnipAxis('z')} className={`flex-1 py-1 text-[9px] font-mono font-bold rounded ${snipAxis === 'z' ? 'bg-forge-yellow text-forge-black' : 'bg-forge-dark text-forge-text-muted border border-forge-border'}`}>Z</button>
              </div>
              <button 
                onClick={handleSnipSolid}
                className="w-full py-1.5 bg-forge-red/20 text-forge-red border border-forge-red/50 hover:bg-forge-red/40 rounded text-[9px] font-bold font-mono transition-colors flex items-center justify-center gap-1"
              >
                <Scissors size={12} /> SNIP SOLID
              </button>
              <button 
                onClick={() => setMarkedPoint(null)}
                className="w-full mt-1 py-1 bg-forge-surface/30 text-forge-text-muted border border-forge-border/50 hover:text-forge-text rounded text-[9px] font-bold font-mono transition-colors"
              >
                CLEAR POINT
              </button>
            </div>
          )}

          <button 
            disabled={!selectedId}
            onClick={handleDuplicate}
            className={`w-full flex items-center justify-center gap-2 p-2 rounded transition-colors border mt-2
              ${!selectedId 
                  ? 'bg-forge-surface/10 text-forge-text-muted/50 border-transparent cursor-not-allowed'
                  : 'bg-forge-surface/30 hover:bg-forge-surface text-forge-text-muted hover:text-forge-text border-forge-border/50 hover:border-forge-accent/50'
              }`}
          >
            <Copy size={14} />
            <span className="text-[9px] font-mono font-bold">DUPLICATE SHAPE</span>
          </button>

          <h3 className="text-[10px] font-bold tracking-widest text-forge-text-dim mt-4 mb-2 px-1">FASTENER INSPECT</h3>
          <button
            type="button"
            aria-label="Inspect thread axial section"
            aria-pressed={threadSectionOpen}
            onClick={() => setThreadSectionOpen(true)}
            className={`w-full flex items-center justify-center gap-2 p-2 rounded transition-colors border ${
              threadSectionOpen
                ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/50'
                : 'bg-forge-surface/30 hover:bg-forge-surface text-forge-text-muted hover:text-forge-text border-forge-border/50 hover:border-forge-accent/50'
            }`}
          >
            <Ruler size={14} />
            <span className="text-[9px] font-mono font-bold">THREAD SECTION</span>
          </button>
        </div>

        {/* Scene List */}
        <div className="flex-1 overflow-y-auto p-3">
          <h3 className="text-[10px] font-bold tracking-widest text-forge-text-dim mb-3 px-1">SCENE OBJECTS</h3>
          {objects.length === 0 ? (
            <div className="text-[9px] text-forge-text-muted italic px-2">No objects in scene. Add a primitive to begin.</div>
          ) : (
            <div className="space-y-1">
              {objects.map(obj => (
                <button
                  key={obj.id}
                  onClick={() => setSelectedId(obj.id)}
                  className={`w-full flex items-center gap-2 px-2 py-1.5 rounded text-[10px] font-mono transition-colors text-left
                    ${selectedId === obj.id 
                      ? 'bg-forge-accent/20 text-forge-accent border border-forge-accent/40' 
                      : 'hover:bg-forge-surface/50 text-forge-text-dim border border-transparent'
                    }`}
                >
                  {obj.type === 'box' || obj.type === 'plate' ? <Box size={10} /> : <Cylinder size={10} />}
                  <span className="truncate">{obj.name}</span>
                  {obj.customGeometry && <span title="Modified by CSG" className="ml-auto flex"><Activity size={10} className="text-forge-red" /></span>}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Main viewport */}
      <div className="flex-1 flex flex-col relative overflow-hidden">
        
        {/* Transform Toolbar */}
        {!booleanToolMode && (
          <div className="absolute top-4 left-4 flex gap-1 bg-forge-panel border border-forge-border p-1 rounded z-20 shadow-lg">
            <button 
              onClick={() => handleTransformMode('translate')}
              title="Translate (Move)"
              className={`flex items-center gap-1.5 px-2 py-1.5 rounded transition-colors ${transformMode === 'translate' ? 'bg-forge-accent/20 text-forge-accent' : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'}`}
            >
              <Move size={14} />
              <span className="text-[9px] font-bold tracking-wider">MOVE</span>
            </button>
            <button 
              onClick={() => handleTransformMode('scale')}
              title="Scale"
              className={`flex items-center gap-1.5 px-2 py-1.5 rounded transition-colors ${transformMode === 'scale' ? 'bg-forge-accent/20 text-forge-accent' : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'}`}
            >
              <Maximize size={14} />
              <span className="text-[9px] font-bold tracking-wider">SCALE</span>
            </button>
            <div className="w-px h-6 bg-forge-border mx-1 self-center" />
            <button 
              onClick={() => handleDeformSelectionMode('point')}
              title="Drag shape points"
              className={`flex items-center gap-1.5 px-2 py-1.5 rounded transition-colors ${deformSelectionMode === 'point' ? 'bg-forge-yellow/20 text-forge-yellow' : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'}`}
            >
              <Circle size={14} />
              <span className="text-[9px] font-bold tracking-wider">POINT</span>
            </button>
            <button 
              onClick={() => handleDeformSelectionMode('line')}
              title="Drag shape lines"
              className={`flex items-center gap-1.5 px-2 py-1.5 rounded transition-colors ${deformSelectionMode === 'line' ? 'bg-forge-green/20 text-forge-green' : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'}`}
            >
              <Minus size={14} />
              <span className="text-[9px] font-bold tracking-wider">LINE</span>
            </button>
            <button 
              onClick={() => handleDeformSelectionMode('plane')}
              title="Drag shape planes"
              className={`flex items-center gap-1.5 px-2 py-1.5 rounded transition-colors ${deformSelectionMode === 'plane' ? 'bg-forge-purple/20 text-forge-purple' : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'}`}
            >
              <Square size={14} />
              <span className="text-[9px] font-bold tracking-wider">PLANE</span>
            </button>
            <div className="w-px h-6 bg-forge-border mx-1 self-center" />
            <button 
              onClick={() => setIsSnappingEnabled(!isSnappingEnabled)}
              title="Magnetic Snap"
              className={`flex items-center gap-1.5 px-2 py-1.5 rounded transition-colors ${isSnappingEnabled ? 'bg-forge-yellow/20 text-forge-yellow' : 'text-forge-text-muted hover:text-forge-text hover:bg-forge-surface'}`}
            >
              <Magnet size={14} />
              <span className="text-[9px] font-bold tracking-wider">SNAP</span>
            </button>
            <div className="w-px h-6 bg-forge-border mx-1 self-center" />
            <button 
              onClick={handleUndo}
              disabled={historyIndex <= 0}
              title="Undo"
              className="flex items-center gap-1.5 px-2 py-1.5 rounded transition-colors text-forge-text-muted hover:text-forge-text hover:bg-forge-surface disabled:opacity-30 disabled:cursor-not-allowed"
            >
              <Undo2 size={14} />
            </button>
            <button 
              onClick={handleRedo}
              disabled={historyIndex >= history.length - 1}
              title="Redo"
              className="flex items-center gap-1.5 px-2 py-1.5 rounded transition-colors text-forge-text-muted hover:text-forge-text hover:bg-forge-surface disabled:opacity-30 disabled:cursor-not-allowed"
            >
              <Redo2 size={14} />
            </button>
          </div>
        )}

        {/* Interactive 3D Editor */}
        <div className="absolute inset-0 z-10">
          <InteractivePartEditor 
            objects={objects} 
            selectedId={selectedId}
            transformMode={transformMode}
            deformSelectionMode={deformSelectionMode}
            booleanToolMode={booleanToolMode}
            booleanOperation={booleanOperation}
            isSnappingEnabled={isSnappingEnabled}
            deformBrushSize={deformBrushSize}
            onObjectChange={handleObjectChange}
            onGeometryChange={handleGeometryChange}
            onSelect={setSelectedId}
            onPerformCut={handlePerformCut}
            markPointMode={markPointMode}
            onMarkPoint={(point) => {
              setMarkedPoint(point);
              setMarkPointMode(false);
            }}
          />
        </div>
        
        {/* Viewport Grid Background */}
        <div className="absolute inset-0 z-0 opacity-10 pointer-events-none"
             style={{ 
               backgroundImage: 'linear-gradient(rgba(255,255,255,0.2) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.2) 1px, transparent 1px)', 
               backgroundSize: '40px 40px',
               backgroundPosition: 'center center'
             }} 
        />

        {/* Floating properties panel */}
        {selectedObject && !booleanToolMode && (
          <div className="absolute top-4 right-4 bg-forge-panel border border-forge-border rounded p-3 z-20 shadow-lg w-[240px] max-h-[75vh] overflow-y-auto">
            <h4 className="text-[10px] font-bold tracking-widest text-forge-accent mb-1 uppercase truncate">{selectedObject.name}</h4>
            
            {selectedUnit && !selectedUnit.known && (
              <div
                role="status"
                className="mt-2 p-1.5 rounded border border-forge-yellow/50 bg-forge-yellow/10 text-[8px] font-mono text-forge-yellow leading-tight"
              >
                Unit not recorded — this part is shown as metres. Confirm before editing: values are written back in metres.
              </div>
            )}
            <div className="text-[8px] font-mono text-forge-text-muted mb-2 mt-3 border-b border-forge-border pb-1">DIMENSIONS ({inspectorUnit})</div>
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-[9px] font-mono text-forge-text-muted">{selectedObject.type === 'cylinder' ? 'DIA (X)' : 'WIDTH (X)'}</span>
                <input 
                  type="number" 
                  aria-label={selectedObject.type === 'cylinder' ? 'DIA (X)' : 'WIDTH (X)'}
                  value={(selectedExtentMm?.x ?? 0).toFixed(1)}
                  onChange={(e) => handleSizeInput('x', e.target.value)}
                  disabled={!!selectedObject.customGeometry}
                  className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right disabled:opacity-50"
                />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[9px] font-mono text-forge-text-muted">HEIGHT (Y)</span>
                <input 
                  type="number" 
                  aria-label="HEIGHT (Y)"
                  value={(selectedExtentMm?.y ?? 0).toFixed(1)}
                  onChange={(e) => handleSizeInput('y', e.target.value)}
                  disabled={!!selectedObject.customGeometry}
                  className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right disabled:opacity-50"
                />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[9px] font-mono text-forge-text-muted">{selectedObject.type === 'cylinder' ? 'DIA (Z)' : 'DEPTH (Z)'}</span>
                <input 
                  type="number" 
                  aria-label={selectedObject.type === 'cylinder' ? 'DIA (Z)' : 'DEPTH (Z)'}
                  value={(selectedExtentMm?.z ?? 0).toFixed(1)}
                  onChange={(e) => handleSizeInput('z', e.target.value)}
                  disabled={!!selectedObject.customGeometry}
                  className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right disabled:opacity-50"
                />
              </div>
            </div>

            {visibleEvidence && (
              <section role="region" aria-label="Part evidence" data-fingerprint={visibleEvidence.fingerprint} className="mt-4 border-t border-forge-border pt-2 text-[9px] font-mono text-forge-text-muted">
                <h5 className="text-[8px] font-bold tracking-widest text-forge-accent mb-2">PART EVIDENCE</h5>
                <label className="flex flex-col gap-1 mb-2">
                  <span>Material</span>
                  <select
                    aria-label="Material"
                    value={selectedObject.materialId ?? ''}
                    onChange={event => handleMaterialChange(event.target.value)}
                    className="w-full bg-forge-dark border border-forge-border rounded px-1 py-1 text-forge-text focus:outline-none focus:border-forge-accent"
                  >
                    <option value="">Select material</option>
                    {selectedObject.materialId && !materialOptions.some(material => material.id === selectedObject.materialId) && (
                      <option value={selectedObject.materialId}>Unknown material ({selectedObject.materialId})</option>
                    )}
                    <optgroup label="Project materials">
                      {materialOptions.filter(material => material.catalogue === 'project').map(material => <option key={material.id} value={material.id}>{material.name}</option>)}
                    </optgroup>
                    <optgroup label="Bundled materials">
                      {materialOptions.filter(material => material.catalogue !== 'project').map(material => <option key={material.id} value={material.id}>{material.name}</option>)}
                    </optgroup>
                  </select>
                </label>
                {project && instanceId && selectedObject.materialId && (
                  <details key={instanceId} className="mb-2">
                    <summary>Occurrence density override</summary>
                    <form key={JSON.stringify([instanceId, selectedObject.materialId, selectedOverride])} onSubmit={applyDensityOverride} className="grid gap-1">
                      <label>Density <input name="density" type="number" step="any" defaultValue={selectedOverride?.densityOverride?.value} required /></label>
                      <label>Unit <select name="unit" defaultValue={selectedOverride?.densityOverride?.unit}><option>kg/m³</option><option>g/cm³</option></select></label>
                      <label>Density evidence <select name="evidence" defaultValue={selectedOverride?.densityOverride?.evidence}><option value="synthetic-estimate">Synthetic estimate</option><option value="supplier-measurement">Supplier measurement</option></select></label>
                      <label>Source <input name="source" defaultValue={selectedOverride?.densityOverride?.source} required /></label>
                      <label>Source revision <input name="revision" defaultValue={selectedOverride?.densityOverride?.sourceRevision ?? undefined} required /></label>
                      <label>Temperature °C <input name="temperature" type="number" step="any" defaultValue={selectedOverride?.temperatureC ?? undefined} required /></label>
                      <label>Minimum °C <input name="min" type="number" step="any" defaultValue={selectedOverride?.densityOverride?.temperatureRangeC?.[0]} required /></label>
                      <label>Maximum °C <input name="max" type="number" step="any" defaultValue={selectedOverride?.densityOverride?.temperatureRangeC?.[1]} required /></label>
                      <button type="submit">Apply override to this occurrence</button>
                      <button type="button" onClick={() => { setMaterialInputError(null); project.setOccurrenceMaterialOverride(instanceId, undefined); }}>Inherit recipe material</button>
                      {materialInputError && <p role="alert">{materialInputError}</p>}
                    </form>
                  </details>
                )}
                {project && instanceId && !selectedObject.materialId && override !== undefined && (
                  <button type="button" onClick={() => project.setOccurrenceMaterialOverride(instanceId, undefined)}>
                    Inherit recipe material
                  </button>
                )}
                {!selectedUnit?.known && (
                  <label className="flex flex-col gap-1 mb-2">
                    <span>Authored length unit</span>
                    <select
                      aria-label="Authored length unit"
                      value=""
                      onChange={event => { if (event.target.value === 'mm' || event.target.value === 'm') handleLengthUnitChange(event.target.value); }}
                      className="w-full bg-forge-dark border border-forge-border rounded px-1 py-1 text-forge-text focus:outline-none focus:border-forge-accent"
                    >
                      <option value="">Choose unit (no guess)</option>
                      <option value="mm">Millimetres (mm)</option>
                      <option value="m">Metres (m)</option>
                    </select>
                    <span className="text-[8px] leading-tight">Interprets existing numbers; it does not rescale them.</span>
                  </label>
                )}
                <div role="status" aria-live="polite" aria-atomic="true" className="space-y-1">
                  <div className={visibleEvidence.status === 'ready' ? 'text-forge-green' : 'text-forge-yellow'}>{visibleEvidence.message}</div>
                  <div className="flex justify-between gap-2"><span>Volume</span><span className="text-forge-text">{visibleEvidence.volume ? `${formatPartEvidenceNumber(visibleEvidence.volume.value)} mm³` : '—'}</span></div>
                  {measured && <div>Measured supplier mass: {formatPartEvidenceNumber(measured.kg)} kg ({measured.property.source}, {measured.property.sourceRevision})</div>}
                  {override !== undefined && <div>Active occurrence override: {override?.materialId ?? 'No material'}</div>}
                  <div className="flex justify-between gap-2"><span>{visibleEvidence.mass ? 'Calculated mass' : 'Calculated mass unavailable'}</span><span className="text-forge-text" title={visibleEvidence.raw?.massKg != null ? `CAD API: ${visibleEvidence.raw.massKg} kg` : undefined}>{visibleEvidence.mass ? `${formatPartEvidenceNumber(visibleEvidence.mass.value)} g` : '—'}</span></div>
                  <div>Density: <span className="text-forge-text">{visibleEvidence.density.value === null ? 'Unavailable' : `${formatPartEvidenceNumber(visibleEvidence.density.value)} kg/m³`}</span></div>
                  <div>Density source: <span className="text-forge-text">{visibleEvidence.densitySource ?? 'Not available'}</span></div>
                  <div>Density provenance: <span className="text-forge-text">{visibleEvidence.density.status === 'known' ? visibleEvidence.density.provenance === 'authored' ? 'User-authored assumption' : 'Unverified material catalogue' : 'Unavailable'}</span></div>
                  <div>Measurement origin: <span className="text-forge-text">{visibleEvidence.measurementOrigin === 'live-cad' ? 'Live CAD geometry (not density validation)' : 'Not measured'}</span></div>
                  {visibleEvidence.density.resolution?.property && (() => {
                    const property = visibleEvidence.density.resolution.property;
                    return <div>Density evidence: {property.evidence} · {property.value} {property.unit} · source revision {property.sourceRevision ?? 'not documented'} · register {property.registerRevision ?? 'not applicable'} · validity {property.temperatureRangeC?.join(' to ') ?? 'not documented'}{property.temperatureRangeC && ' °C'}</div>;
                  })()}
                  <div>Method: <span className="text-forge-text">{visibleEvidence.method ?? 'Not measured'}</span></div>
                  <div>Confidence: <span className="text-forge-text">{visibleEvidence.confidence.label}</span></div>
                  <div title={visibleEvidence.fingerprint}>Revision: <span className="text-forge-text">{visibleEvidence.revisionSource === 'occurrence' ? visibleEvidence.revision : `input ${visibleEvidence.fingerprint.slice(0, 8)}`}</span></div>
                  {typeof visibleEvidence.raw?.absoluteTolerance?.scope === 'string' && <div className="text-[8px] leading-tight">Tolerance: {visibleEvidence.raw.absoluteTolerance.scope}</div>}
                </div>
              </section>
            )}

            {(selectedObject.type === 'plate' || selectedObject.type === 'box') && (
              <>
                <div className="text-[8px] font-mono text-forge-text-muted mb-2 mt-4 border-b border-forge-border pb-1">DEFORMATION</div>
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[9px] font-mono text-forge-text-muted">BEND AXIS</span>
                    <div className="flex gap-1">
                      <button 
                        onClick={() => handleBendAxisInput('x')}
                        className={`w-5 h-5 flex items-center justify-center rounded text-[10px] font-mono font-bold transition-colors ${bendAxis === 'x' ? 'bg-forge-accent text-forge-black' : 'bg-forge-dark border border-forge-border text-forge-text-muted hover:text-forge-text'}`}
                      >
                        X
                      </button>
                      <button 
                        onClick={() => handleBendAxisInput('y')}
                        className={`w-5 h-5 flex items-center justify-center rounded text-[10px] font-mono font-bold transition-colors ${bendAxis === 'y' ? 'bg-forge-accent text-forge-black' : 'bg-forge-dark border border-forge-border text-forge-text-muted hover:text-forge-text'}`}
                      >
                        Y
                      </button>
                      <button 
                        onClick={() => handleBendAxisInput('z')}
                        className={`w-5 h-5 flex items-center justify-center rounded text-[10px] font-mono font-bold transition-colors ${bendAxis === 'z' ? 'bg-forge-accent text-forge-black' : 'bg-forge-dark border border-forge-border text-forge-text-muted hover:text-forge-text'}`}
                      >
                        Z
                      </button>
                    </div>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[9px] font-mono text-forge-text-muted">BEND (DEG)</span>
                    <input 
                      type="number" 
                      min="0"
                      max="360"
                      value={bendDegrees.toFixed(1)} 
                      onChange={(e) => handleBendInput(e.target.value)}
                      className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right"
                    />
                  </div>
                  {bendDegrees > 0 && (
                    <button
                      onClick={handleApplyBend}
                      className="w-full mt-2 py-1 px-2 text-[9px] font-mono rounded bg-forge-accent/20 text-forge-accent border border-forge-accent/50 hover:bg-forge-accent/40 transition-colors"
                    >
                      APPLY BEND (BAKE)
                    </button>
                  )}
                </div>
              </>
            )}


            <div className="text-[8px] font-mono text-forge-text-muted mb-2 mt-4 border-b border-forge-border pb-1">POSITION ({inspectorUnit === 'mm' ? 'mm' : 'mm — unit not recorded'})</div>
            {project?.assetRefs?.assets.some(asset => asset.receiptId && asset.occurrences.some(o => o.id === selectedId)) && (
              <label className="flex justify-between text-[10px]">Rotation (°)
                <input type="number" aria-label="Rotation (degrees)" className="w-16 bg-forge-dark"
                  value={selectedObject.rotation?.angleDeg ?? 0}
                  onChange={event => {
                    const angleDeg = event.target.valueAsNumber;
                    if (!Number.isFinite(angleDeg)) return;
                    handleSetObjects(rows => rows.map(row => row.id === selectedId
                      ? { ...row, rotation: { axis: row.rotation?.axis ?? { x: 0, y: 0, z: 1 }, angleDeg } } : row));
                  }} />
              </label>
            )}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-[9px] font-mono text-forge-text-muted">POS X</span>
                <input 
                  type="number" 
                  aria-label="POS X"
                  value={(selectedPositionMm?.x ?? 0).toFixed(1)}
                  onChange={(e) => handlePositionInput('x', e.target.value)}
                  className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right"
                />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[9px] font-mono text-forge-text-muted">POS Y</span>
                <input 
                  type="number" 
                  aria-label="POS Y"
                  value={(selectedPositionMm?.y ?? 0).toFixed(1)}
                  onChange={(e) => handlePositionInput('y', e.target.value)}
                  className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right"
                />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[9px] font-mono text-forge-text-muted">POS Z</span>
                <input 
                  type="number" 
                  aria-label="POS Z"
                  value={(selectedPositionMm?.z ?? 0).toFixed(1)}
                  onChange={(e) => handlePositionInput('z', e.target.value)}
                  className="w-16 bg-forge-dark border border-forge-border rounded px-1.5 py-0.5 text-[10px] font-mono text-forge-text focus:outline-none focus:border-forge-accent text-right"
                />
              </div>
            </div>
          </div>
        )}

        {/* Floating properties panel for deformation softness */}
        {deformSelectionMode !== 'object' && (
          <div className="absolute top-4 right-4 bg-forge-panel border border-forge-border rounded p-3 z-20 shadow-lg w-[200px]">
            <h4 className="text-[10px] font-bold tracking-widest text-forge-accent mb-1 uppercase truncate">FEATURE DEFORM</h4>
            <div className="text-[8px] font-mono text-forge-text-muted mb-2 mt-3 border-b border-forge-border pb-1">STRETCH SOFTNESS</div>
            <div className="space-y-1.5">
              <div className="flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <span className="text-[9px] font-mono text-forge-text-muted">SOFTNESS</span>
                  <span className="text-[10px] font-mono text-forge-accent">{deformBrushSize}</span>
                </div>
                <input 
                  type="range" 
                  min="5" 
                  max="200" 
                  value={deformBrushSize} 
                  onChange={(e) => setDeformBrushSize(parseInt(e.target.value, 10))}
                  className="w-full h-1 bg-forge-dark rounded appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-forge-accent"
                />
              </div>
            </div>
          </div>
        )}

        {/* Floating status bar */}
        <div className="absolute bottom-4 left-4 h-[32px] bg-forge-panel border border-forge-border rounded flex items-center px-4 justify-between z-20 shadow-lg">
          <div className="flex items-center gap-4">
            <span className="text-[9px] font-mono text-forge-text-muted">
              {markPointMode ? 'CLICK ON OBJECT TO MARK POINT' : booleanToolMode ? 'CSG MODE: SELECT TOOL SHAPE' : deformSelectionMode === 'object' ? 'SELECT: CLICK' : `HOLD + DRAG ${deformSelectionMode.toUpperCase()}`}
            </span>
            <span className={`text-[9px] font-mono ${markPointMode || booleanToolMode ? 'text-forge-red' : 'text-forge-accent'}`}>
              MODE: {markPointMode ? 'MARK POINT' : booleanToolMode ? 'BOOLEAN CUT' : deformSelectionMode === 'object' ? transformMode.toUpperCase() : deformSelectionMode.toUpperCase()}
            </span>
          </div>
        </div>
        {threadSectionOpen && (
          <ThreadSection onClose={() => setThreadSectionOpen(false)} />
        )}
      </div>
    </div>
  );
};
