import React, { useMemo, useState } from 'react';
import { TreeNode } from '../types';
import { useProject } from '../store/ProjectContext';
import { useForgeStore } from '../store/ForgeStoreContext';
import {
  ChevronRight,
  ChevronDown,
  Box,
  Link2,
  Palette,
  Cpu,
  Radio,
  Brain,
  Layers,
  FolderOpen,
  Search,
  Eye,
  EyeOff,
  Wifi,
  Plus,
  Import,
} from 'lucide-react';
import { useTooltips } from '../store/TooltipContext';
import { tooltips } from '../data/tooltips';

interface Props {
  selectedNode: string | null;
  setSelectedNode: (id: string | null) => void;
}

const typeTips: Record<string, string> = {
  assembly: tooltips.hierarchy.assembly,
  part: tooltips.hierarchy.part,
  constraint: 'Mate, distance, or angle constraint between parts.',
  material: 'Material assignment from the SZM database.',
  simulation: tooltips.hierarchy.simulation,
  sensor: tooltips.hierarchy.sensor,
  agent: 'AI agent node for automated design tasks.',
  twin: 'Digital twin asset linked to live telemetry.',
  group: 'Organizational folder in the hierarchy.',
};

const typeIcons: Record<string, React.ReactNode> = {
  assembly: <Layers size={13} className="text-forge-accent flex-shrink-0" />,
  part: <Box size={13} className="text-forge-blue flex-shrink-0" />,
  constraint: <Link2 size={13} className="text-forge-yellow flex-shrink-0" />,
  material: <Palette size={13} className="text-forge-purple flex-shrink-0" />,
  simulation: <Cpu size={13} className="text-forge-cyan flex-shrink-0" />,
  sensor: <Wifi size={13} className="text-forge-teal flex-shrink-0" />,
  agent: <Brain size={13} className="text-forge-magenta flex-shrink-0" />,
  twin: <Radio size={13} className="text-forge-green flex-shrink-0" />,
  group: <FolderOpen size={13} className="text-forge-text-dim flex-shrink-0" />,
};

const statusColors: Record<string, string> = {
  active: 'bg-forge-green',
  warning: 'bg-forge-yellow',
  error: 'bg-forge-red',
  processing: 'bg-forge-accent',
  complete: 'bg-forge-teal',
};

const TreeItem: React.FC<{
  node: TreeNode;
  depth: number;
  selectedNode: string | null;
  setSelectedNode: (id: string | null) => void;
  hiddenIds: Set<string>;
  onToggleHidden: (id: string) => void;
}> = ({ node, depth, selectedNode, setSelectedNode, hiddenIds, onToggleHidden }) => {
  const { t } = useTooltips();
  const [expanded, setExpanded] = useState(node.expanded ?? true);
  const hasChildren = node.children && node.children.length > 0;
  const isSelected = selectedNode === node.id;
  const isHidden = hiddenIds.has(node.id);

  return (
    <div>
      <div
        className={`w-full flex items-center gap-1.5 h-[26px] pr-2 transition-colors group select-none cursor-pointer ${
          isSelected
            ? 'bg-forge-accent/15 text-forge-text border-l-2 border-forge-accent'
            : 'hover:bg-forge-surface text-forge-text-dim border-l-2 border-transparent'
        } ${isHidden ? 'opacity-50' : ''}`}
        style={{ paddingLeft: `${depth * 14 + 8}px` }}
        onClick={() => setSelectedNode(node.id)}
        title={t(typeTips[node.type] ?? tooltips.hierarchy.panel)}
      >
        <button
          type="button"
          onClick={e => {
            e.stopPropagation();
            if (hasChildren) setExpanded(!expanded);
          }}
          className="w-3.5 h-3.5 flex-shrink-0 flex items-center justify-center text-forge-text-muted hover:text-forge-text"
        >
          {hasChildren ? (
            expanded ? (
              <ChevronDown size={11} />
            ) : (
              <ChevronRight size={11} />
            )
          ) : (
            <span className="w-1 h-1 rounded-full bg-forge-border-light" />
          )}
        </button>

        {typeIcons[node.type]}

        <span
          className={`text-[11.5px] truncate flex-1 ${
            isSelected ? 'font-medium text-forge-text' : 'group-hover:text-forge-text'
          }`}
        >
          {node.label}
        </span>

        {node.status && (
          <span
            className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${
              statusColors[node.status] || 'bg-forge-text-muted'
            }`}
          />
        )}

        {(node.type === 'part' || node.type === 'assembly') && (
          <button
            type="button"
            onClick={e => {
              e.stopPropagation();
              onToggleHidden(node.id);
            }}
            title={isHidden ? 'Show component' : 'Hide component'}
            className={`p-0.5 rounded text-forge-text-muted hover:text-forge-text transition-opacity ${
              isHidden ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'
            }`}
          >
            {isHidden ? <EyeOff size={11} /> : <Eye size={11} />}
          </button>
        )}
      </div>

      {expanded && hasChildren && (
        <div>
          {node.children!.map(child => (
            <TreeItem
              key={child.id}
              node={child}
              depth={depth + 1}
              selectedNode={selectedNode}
              setSelectedNode={setSelectedNode}
              hiddenIds={hiddenIds}
              onToggleHidden={onToggleHidden}
            />
          ))}
        </div>
      )}
    </div>
  );
};

function buildFurnitureTree(
  projectName: string,
  furnitureLabel: string,
  parts: { name: string; status: string; stressRatio: number }[],
): TreeNode[] {
  const legNodes: TreeNode[] = parts
    .filter(p => p.name.startsWith('Leg-') || p.name.startsWith('Rung-') || p.name.startsWith('Rail-'))
    .map((p, i) => ({
      id: `leg-${i}`,
      label: `${p.name} (${(p.stressRatio * 100).toFixed(0)}%)`,
      type: 'part' as const,
      status: p.status === 'FAIL' ? ('error' as const) : p.status === 'WARN' ? ('warning' as const) : ('active' as const),
    }));
  const mainPart = parts.find(
    p => !p.name.includes('Leg') && !p.name.includes('Rung') && !p.name.includes('Rail'),
  );
  let groupLabel = 'Structural Members';
  if (parts.some(p => p.name.startsWith('Leg-'))) groupLabel = legNodes.length === 4 ? 'Legs (×4)' : 'Legs';
  else if (parts.some(p => p.name.startsWith('Rung'))) groupLabel = 'Rungs & Rails';
  else if (furnitureLabel === 'Motor') groupLabel = 'Motor Sub-Assembly';

  return [
    {
      id: 'furniture-asm',
      label: `${projectName} (${furnitureLabel})`,
      type: 'assembly',
      expanded: true,
      status: 'active',
      children: [
        ...(mainPart
          ? [
              {
                id: 'main-part',
                label: `${mainPart.name} (${(mainPart.stressRatio * 100).toFixed(0)}%)`,
                type: 'part' as const,
                status:
                  mainPart.status === 'FAIL'
                    ? ('error' as const)
                    : mainPart.status === 'WARN'
                      ? ('warning' as const)
                      : ('active' as const),
              },
            ]
          : []),
        {
          id: 'furniture-members',
          label: groupLabel,
          type: 'group',
          expanded: true,
          children: legNodes.length
            ? legNodes
            : parts
                .filter(p => p !== mainPart)
                .map((p, i) => ({
                  id: `p-${i}`,
                  label: `${p.name} (${(p.stressRatio * 100).toFixed(0)}%)`,
                  type: 'part' as const,
                  status:
                    p.status === 'FAIL'
                      ? ('error' as const)
                      : p.status === 'WARN'
                        ? ('warning' as const)
                        : ('active' as const),
                })),
        },
        {
          id: 'sim-load',
          label: 'Static Structural Study',
          type: 'simulation',
          status: 'complete',
        },
      ],
    },
  ];
}

export const ProjectHierarchy: React.FC<Props> = ({ selectedNode, setSelectedNode }) => {
  const { t } = useTooltips();
  const store = useForgeStore();
  const {
    project,
    parts,
    bodyParts,
    bodyJoints,
    members,
    furnitureType,
    loadPreset,
  } = useProject();
  const [filterText, setFilterText] = useState('');
  const [hiddenIds, setHiddenIds] = useState<Set<string>>(new Set());

  const toggleHidden = (id: string) => {
    setHiddenIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const hasFurniture = project?.hasFurniture ?? false;
  const furnitureLabel =
    furnitureType === 'chair'
      ? 'Chair'
      : furnitureType === 'ladder'
        ? 'Ladder'
        : furnitureType === 'motor'
          ? 'Motor'
          : 'Table';

  const tree: TreeNode[] | null = useMemo(() => {
    if (bodyParts.length > 0 || members.length > 0) {
      const children: TreeNode[] = [
        ...bodyParts.map(bp => ({
          id: bp.id,
          label: `${bp.name} (${bp.size.x.toFixed(0)}×${bp.size.y.toFixed(0)}×${bp.size.z.toFixed(0)} mm)`,
          type: 'part' as const,
          status: 'active' as const,
        })),
        ...members.map(m => ({
          id: m.id,
          label: `${m.name || m.kind} (${(m.length * 1000).toFixed(0)} mm)`,
          type: 'part' as const,
          status: 'active' as const,
        })),
      ];
      if (bodyJoints.length > 0) {
        children.push({
          id: 'mates-folder',
          label: `Constraints / Mates (${bodyJoints.length})`,
          type: 'group',
          expanded: true,
          children: bodyJoints.map(j => ({
            id: j.id,
            label: `${j.type.toUpperCase()} — ${j.partA} ↔ ${j.partB}`,
            type: 'constraint' as const,
            status: 'complete' as const,
          })),
        });
      }
      return [
        {
          id: 'active-cad-asm',
          label: project?.projectName || 'Active_Assembly',
          type: 'assembly',
          expanded: true,
          status: 'active',
          children,
        },
      ];
    }

    if (hasFurniture && parts.length > 0) {
      return buildFurnitureTree(project!.projectName, furnitureLabel, parts);
    }

    return null;
  }, [bodyJoints, bodyParts, furnitureLabel, hasFurniture, members, parts, project]);

  const filteredTree = useMemo(() => {
    const q = filterText.trim().toLowerCase();
    if (!q || !tree) return tree;
    const filterNode = (node: TreeNode): TreeNode | null => {
      const childMatches = node.children?.map(filterNode).filter((x): x is TreeNode => x !== null) ?? [];
      if (node.label.toLowerCase().includes(q) || childMatches.length > 0) {
        return { ...node, expanded: true, children: childMatches.length ? childMatches : node.children };
      }
      return null;
    };
    return tree.map(filterNode).filter((x): x is TreeNode => x !== null);
  }, [filterText, tree]);

  const totalPartCount = bodyParts.length + members.length + (bodyParts.length === 0 && members.length === 0 ? parts.length : 0);

  return (
    <div className="h-full flex flex-col bg-forge-panel border-r border-forge-border">
      {/* Header */}
      <div className="h-[34px] px-3 border-b border-forge-border flex items-center justify-between bg-forge-dark">
        <div className="flex items-center gap-2">
          <Layers size={13} className="text-forge-accent" />
          <span className="text-[11px] font-semibold tracking-wider text-forge-text">
            MODEL TREE
          </span>
        </div>
        <span className="text-[10px] font-mono text-forge-text-muted">
          {totalPartCount} {totalPartCount === 1 ? 'item' : 'items'}
        </span>
      </div>

      {/* Filter Input */}
      <div className="p-2 border-b border-forge-border">
        <div
          className="flex items-center gap-2 px-2.5 h-[26px] bg-forge-surface rounded border border-forge-border focus-within:border-forge-accent transition-colors"
          title={t(tooltips.hierarchy.search)}
        >
          <Search size={12} className="text-forge-text-muted flex-shrink-0" />
          <input
            type="text"
            value={filterText}
            onChange={e => setFilterText(e.target.value)}
            placeholder="Filter parts, mates, studies..."
            className="bg-transparent text-[11.5px] text-forge-text placeholder-forge-text-muted outline-none w-full"
          />
        </div>
      </div>

      {/* Tree Content */}
      <div className="flex-1 overflow-y-auto py-1">
        {filteredTree === null ? (
          <div className="p-4 m-2.5 rounded border border-dashed border-forge-border bg-forge-surface/40">
            <div className="flex items-center gap-2 mb-1.5">
              <Box size={14} className="text-forge-accent" />
              <span className="text-[12px] font-semibold text-forge-text">No Active CAD Assembly</span>
            </div>
            <p className="text-[11px] text-forge-text-dim leading-relaxed mb-3">
              Import a STEP/STL/DXF part, sketch parametric solids, or load a verified structural assembly to inspect & solve.
            </p>
            <div className="grid grid-cols-1 gap-1.5">
              <button
                type="button"
                onClick={() => {
                  void loadPreset('table', 'MAT-STEEL-STRUCT', 200);
                  store.showToast('Loaded Structural Steel Table Assembly (200 kg)');
                }}
                className="w-full flex items-center justify-center gap-1.5 h-[28px] px-2.5 rounded bg-forge-accent hover:bg-forge-accent-dim text-white text-[11px] font-medium transition-colors"
              >
                <Plus size={12} />
                <span>Load Steel Frame Assembly (200 kg)</span>
              </button>
              <div className="grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  onClick={() => store.setImportDialogOpen(true)}
                  className="flex items-center justify-center gap-1 h-[26px] px-2 rounded bg-forge-surface hover:bg-forge-border/60 border border-forge-border text-[11px] text-forge-text transition-colors"
                >
                  <Import size={11} />
                  <span>Import STEP</span>
                </button>
                <button
                  type="button"
                  onClick={() => store.setWorkspace('geometry')}
                  className="flex items-center justify-center gap-1 h-[26px] px-2 rounded bg-forge-surface hover:bg-forge-border/60 border border-forge-border text-[11px] text-forge-text transition-colors"
                >
                  <Box size={11} />
                  <span>New Sketch</span>
                </button>
              </div>
            </div>
          </div>
        ) : filteredTree.length === 0 ? (
          <div className="px-3 py-6 text-center text-[11px] text-forge-text-muted">
            No tree items match "{filterText}".
          </div>
        ) : (
          filteredTree.map(node => (
            <TreeItem
              key={node.id}
              node={node}
              depth={0}
              selectedNode={selectedNode}
              setSelectedNode={setSelectedNode}
              hiddenIds={hiddenIds}
              onToggleHidden={toggleHidden}
            />
          ))
        )}
      </div>

      {/* Compact Tree Summary Footer */}
      <div className="h-[28px] px-3 border-t border-forge-border bg-forge-dark flex items-center justify-between text-[10.5px] font-mono text-forge-text-dim">
        <span>Parts: <strong className="text-forge-text">{totalPartCount}</strong></span>
        <span>Mates: <strong className="text-forge-text">{bodyJoints.length}</strong></span>
        <span>DOF: <strong className="text-forge-green">{totalPartCount > 0 ? '0 Fixed' : '—'}</strong></span>
      </div>
    </div>
  );
};
