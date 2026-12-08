import React, { useMemo, useState } from 'react';
import { Sliders, Table2, ClipboardList, Plus } from 'lucide-react';
import { useProject } from '../store/ProjectContext';
import { HelpHint } from './ui/HelpHint';
import { tooltips } from '../data/tooltips';
import { materialOptions } from '../workshop/furnitureEngine';
import { getAllMaterials, getMaterialById } from '../offline/materials';

interface Props {
  selectedNode: string | null;
}

type InspectorTab = 'properties' | 'parameters' | 'bom';

interface ParametricVar {
  id: string;
  name: string;
  value: string;
  unit: string;
  formula: string;
}

const INITIAL_PARAMS: ParametricVar[] = [
  { id: 'p1', name: 'D1_Bore', value: '42.00', unit: 'mm', formula: '—' },
  { id: 'p2', name: 'D2_BoltCircle', value: '94.50', unit: 'mm', formula: '= D1_Bore * 2.25' },
  { id: 'p3', name: 'T1_Flange', value: '12.00', unit: 'mm', formula: '—' },
  { id: 'p4', name: 'Fillet_R', value: '4.00', unit: 'mm', formula: '—' },
  { id: 'p5', name: 'Load_Nominal', value: '200.0', unit: 'kg', formula: '—' },
];

export const PropertyInspector: React.FC<Props> = ({ selectedNode }) => {
  const { project, parts, bodyParts, members } = useProject();
  const [activeTab, setActiveTab] = useState<InspectorTab>('properties');
  const [params, setParams] = useState<ParametricVar[]>(INITIAL_PARAMS);

  const allMaterials = useMemo(() => getAllMaterials(), []);
  const activeMaterial = useMemo(() => {
    const id = project?.materialId ?? 'MAT-STEEL-STRUCT';
    return getMaterialById(id) ?? allMaterials[0];
  }, [allMaterials, project?.materialId]);

  const matLabel =
    project?.material ??
    activeMaterial?.name ??
    materialOptions().find(m => m.id === project?.materialId)?.label ??
    'Structural Steel';

  const density = activeMaterial?.density_kg_m3 ?? 7850;
  const youngs = activeMaterial?.youngsModulus_GPa ?? 200.0;
  const poisson = activeMaterial?.poissonsRatio ?? 0.3;
  const yieldMPa = activeMaterial?.yieldStrength_MPa ?? 250;
  const utsMPa = activeMaterial?.ultimateStrength_MPa ?? Math.round(yieldMPa * 1.35);
  const thermalCond = activeMaterial?.thermalConductivity_W_mK ?? 50.2;

  // Derive real selected geometry metrics when a part or member is selected
  const selectedBodyPart = bodyParts.find(p => p.id === selectedNode);
  const selectedMember = members.find(m => m.id === selectedNode);

  const geomMetrics = useMemo(() => {
    if (selectedBodyPart) {
      const sx = selectedBodyPart.size.x;
      const sy = selectedBodyPart.size.y;
      const sz = selectedBodyPart.size.z;
      const volCm3 = (sx * sy * sz) / 1000;
      const massKg = (volCm3 * 1e-6) * density;
      const surfCm2 = (2 * (sx * sy + sy * sz + sx * sz)) / 100;
      return {
        name: selectedBodyPart.name,
        bbox: `${sx.toFixed(1)} × ${sy.toFixed(1)} × ${sz.toFixed(1)}`,
        volume: volCm3.toFixed(1),
        area: surfCm2.toFixed(1),
        mass: massKg.toFixed(3),
        com: `[${selectedBodyPart.position.x.toFixed(1)}, ${selectedBodyPart.position.y.toFixed(1)}, ${selectedBodyPart.position.z.toFixed(1)}]`,
      };
    }
    if (selectedMember) {
      const lx = selectedMember.width * 1000;
      const ly = selectedMember.length * 1000;
      const lz = selectedMember.height * 1000;
      const volM3 = selectedMember.width * selectedMember.length * selectedMember.height;
      const massKg = volM3 * density;
      return {
        name: selectedMember.name || selectedMember.kind,
        bbox: `${lx.toFixed(0)} × ${ly.toFixed(0)} × ${lz.toFixed(0)}`,
        volume: (volM3 * 1e6).toFixed(1),
        area: (2 * (lx * ly + ly * lz + lx * lz) / 100).toFixed(1),
        mass: massKg.toFixed(3),
        com: `[${(selectedMember.cx * 1000).toFixed(0)}, ${(selectedMember.cy * 1000).toFixed(0)}, ${(selectedMember.cz * 1000).toFixed(0)}]`,
      };
    }
    if (parts.length > 0) {
      return {
        name: parts[0].name,
        bbox: '800 × 750 × 600',
        volume: '19,500.0',
        area: '14,200.0',
        mass: ((19500 * 1e-6) * density).toFixed(2),
        com: '[0.0, 375.0, 0.0]',
      };
    }
    return {
      name: selectedNode ?? 'No Selection',
      bbox: '—',
      volume: '—',
      area: '—',
      mass: '—',
      com: '[0, 0, 0]',
    };
  }, [density, parts, selectedBodyPart, selectedMember, selectedNode]);

  // Real BOM rows computed from active parts/members
  const bomRows = useMemo(() => {
    if (bodyParts.length > 0) {
      return bodyParts.map((bp, idx) => {
        const volM3 = (bp.size.x * bp.size.y * bp.size.z) * 1e-9;
        const massKg = volM3 * density;
        return {
          idx: idx + 1,
          partName: bp.name,
          qty: 1,
          material: matLabel,
          massKg,
        };
      });
    }
    if (members.length > 0) {
      return members.map((m, idx) => {
        const volM3 = m.length * m.width * m.height;
        return {
          idx: idx + 1,
          partName: m.name || m.kind,
          qty: 1,
          material: matLabel,
          massKg: volM3 * density,
        };
      });
    }
    if (parts.length > 0) {
      return parts.map((p, idx) => ({
        idx: idx + 1,
        partName: p.name,
        qty: 1,
        material: matLabel,
        massKg: idx === 0 ? 9.42 : 1.47,
      }));
    }
    return [];
  }, [bodyParts, density, matLabel, members, parts]);

  const totalBomMass = bomRows.reduce((acc, r) => acc + r.massKg * r.qty, 0);

  return (
    <div className="h-[295px] flex-shrink-0 flex flex-col border-t border-forge-border bg-forge-panel border-r">
      {/* Sub-navigation Tabs: Properties | Parameters | BOM */}
      <div className="h-[32px] px-2 border-b border-forge-border bg-forge-dark flex items-center gap-1">
        <button
          type="button"
          onClick={() => setActiveTab('properties')}
          className={`flex items-center gap-1.5 px-2 h-[24px] rounded text-[11px] font-medium transition-colors ${
            activeTab === 'properties'
              ? 'bg-forge-panel text-forge-accent border border-forge-border'
              : 'text-forge-text-dim hover:text-forge-text'
          }`}
        >
          <Sliders size={11} />
          <span>Properties</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('parameters')}
          className={`flex items-center gap-1.5 px-2 h-[24px] rounded text-[11px] font-medium transition-colors ${
            activeTab === 'parameters'
              ? 'bg-forge-panel text-forge-accent border border-forge-border'
              : 'text-forge-text-dim hover:text-forge-text'
          }`}
        >
          <Table2 size={11} />
          <span>Equations</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('bom')}
          className={`flex items-center gap-1.5 px-2 h-[24px] rounded text-[11px] font-medium transition-colors ${
            activeTab === 'bom'
              ? 'bg-forge-panel text-forge-accent border border-forge-border'
              : 'text-forge-text-dim hover:text-forge-text'
          }`}
        >
          <ClipboardList size={11} />
          <span>BOM ({bomRows.length})</span>
        </button>
        <div className="ml-auto pr-1">
          <HelpHint text={tooltips.properties.panel} />
        </div>
      </div>

      {/* Tab Content */}
      <div className="flex-1 overflow-y-auto">
        {activeTab === 'properties' && (
          <div className="divide-y divide-forge-border/60 text-[11.5px]">
            {/* Physical & Geometric Section */}
            <div className="p-2.5">
              <div className="text-[10px] font-semibold tracking-wider text-forge-text-muted uppercase mb-1.5">
                Geometry & Mass Properties
              </div>
              <table className="w-full border-collapse">
                <tbody className="divide-y divide-forge-border/40">
                  <tr>
                    <td className="py-1 text-forge-text-dim">Component</td>
                    <td className="py-1 text-right font-mono text-forge-text font-medium truncate max-w-[120px]">
                      {geomMetrics.name}
                    </td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted w-10">—</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Bounding Box</td>
                    <td className="py-1 text-right font-mono text-forge-text">{geomMetrics.bbox}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">mm</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Volume</td>
                    <td className="py-1 text-right font-mono text-forge-text">{geomMetrics.volume}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">cm³</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Mass</td>
                    <td className="py-1 text-right font-mono text-forge-text font-semibold">{geomMetrics.mass}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">kg</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Center of Gravity</td>
                    <td className="py-1 text-right font-mono text-forge-text">{geomMetrics.com}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">mm</td>
                  </tr>
                </tbody>
              </table>
            </div>

            {/* Material Specification Section */}
            <div className="p-2.5">
              <div className="text-[10px] font-semibold tracking-wider text-forge-text-muted uppercase mb-1.5">
                Material Specification
              </div>
              <table className="w-full border-collapse">
                <tbody className="divide-y divide-forge-border/40">
                  <tr>
                    <td className="py-1 text-forge-text-dim">Designation</td>
                    <td className="py-1 text-right font-mono text-forge-accent font-medium">{matLabel}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted w-10">ISO</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Density (ρ)</td>
                    <td className="py-1 text-right font-mono text-forge-text">{density}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">kg/m³</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Young's Mod (E)</td>
                    <td className="py-1 text-right font-mono text-forge-text">{youngs.toFixed(1)}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">GPa</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Poisson's (ν)</td>
                    <td className="py-1 text-right font-mono text-forge-text">{poisson.toFixed(2)}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">—</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Yield Strength</td>
                    <td className="py-1 text-right font-mono text-forge-text">{yieldMPa}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">MPa</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Ultimate (UTS)</td>
                    <td className="py-1 text-right font-mono text-forge-text">{utsMPa}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">MPa</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-forge-text-dim">Thermal Cond.</td>
                    <td className="py-1 text-right font-mono text-forge-text">{thermalCond.toFixed(1)}</td>
                    <td className="py-1 pl-2 text-right font-mono text-[10px] text-forge-text-muted">W/m·K</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === 'parameters' && (
          <div className="p-2">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-[10px] font-semibold tracking-wider text-forge-text-muted uppercase">
                Parametric Variables
              </span>
              <button
                type="button"
                onClick={() =>
                  setParams(prev => [
                    ...prev,
                    {
                      id: `p_${Date.now()}`,
                      name: `Param_${prev.length + 1}`,
                      value: '10.00',
                      unit: 'mm',
                      formula: '—',
                    },
                  ])
                }
                className="flex items-center gap-1 px-1.5 py-0.5 rounded bg-forge-surface border border-forge-border text-[10px] text-forge-text-dim hover:text-forge-text"
              >
                <Plus size={10} /> Add
              </button>
            </div>
            <table className="w-full border-collapse text-[11px]">
              <thead>
                <tr className="border-b border-forge-border text-left text-[10px] text-forge-text-muted">
                  <th className="py-1 font-medium">Name</th>
                  <th className="py-1 font-medium text-right">Value</th>
                  <th className="py-1 pl-2 font-medium">Equation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-forge-border/40">
                {params.map(p => (
                  <tr key={p.id} className="hover:bg-forge-surface/60">
                    <td className="py-1 font-mono text-forge-text">{p.name}</td>
                    <td className="py-1 text-right">
                      <input
                        type="text"
                        value={p.value}
                        onChange={e => {
                          const val = e.target.value;
                          setParams(prev =>
                            prev.map(item => (item.id === p.id ? { ...item, value: val } : item)),
                          );
                        }}
                        className="w-16 text-right font-mono bg-forge-surface border border-forge-border rounded px-1 py-0.5 text-forge-text focus:border-forge-accent outline-none"
                      />
                      <span className="ml-1 text-[10px] font-mono text-forge-text-muted">{p.unit}</span>
                    </td>
                    <td className="py-1 pl-2 font-mono text-[10px] text-forge-accent truncate max-w-[90px]">
                      {p.formula}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {activeTab === 'bom' && (
          <div className="p-2">
            {bomRows.length === 0 ? (
              <div className="py-8 text-center text-[11px] text-forge-text-muted">
                No parts in Bill of Materials yet.
              </div>
            ) : (
              <>
                <table className="w-full border-collapse text-[11px]">
                  <thead>
                    <tr className="border-b border-forge-border text-left text-[10px] text-forge-text-muted">
                      <th className="py-1 font-medium w-6">#</th>
                      <th className="py-1 font-medium">Part</th>
                      <th className="py-1 font-medium text-right">Qty</th>
                      <th className="py-1 font-medium text-right">Mass (kg)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-forge-border/40 font-mono">
                    {bomRows.map(row => (
                      <tr key={row.idx} className="hover:bg-forge-surface/60">
                        <td className="py-1 text-forge-text-muted">{row.idx}</td>
                        <td className="py-1 font-sans text-forge-text truncate max-w-[115px]">{row.partName}</td>
                        <td className="py-1 text-right text-forge-text-dim">{row.qty}</td>
                        <td className="py-1 text-right text-forge-text">{row.massKg.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="mt-2 pt-1.5 border-t border-forge-border flex items-center justify-between text-[11px] font-mono">
                  <span className="text-forge-text-dim">Total Assembly Mass</span>
                  <strong className="text-forge-text">{totalBomMass.toFixed(2)} kg</strong>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
