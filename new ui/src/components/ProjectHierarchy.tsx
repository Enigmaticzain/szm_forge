import React, { useMemo, useState } from 'react';
import { TreeNode } from '../types';
import { useProject } from '../store/ProjectContext';
import { computeClashPairs } from '../store/ProjectContext';
import {
  ChevronRight, ChevronDown, Box, Link2, Palette,
  Cpu, Radio, Brain, Layers, FolderOpen, Search,
  Wifi, Import,
} from 'lucide-react';
import { useTooltips } from '../store/TooltipContext';
import { tooltips } from '../data/tooltips';
import { useForgeStore } from '../store/ForgeStoreContext';
import { PanelHeader } from './ui/PanelHeader';
import { ToolButton } from './ui/ToolButton';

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
  assembly: <Layers size={13} className="text-[var(--szm-accent)]" />,
  part: <Box size={13} className="text-[var(--szm-info)]" />,
  constraint: <Link2 size={13} className="text-[var(--szm-warning)]" />,
  material: <Palette size={13} className="text-[var(--szm-purple)]" />,
  simulation: <Cpu size={13} className="text-[var(--szm-info)]" />,
  sensor: <Wifi size={13} className="text-[var(--szm-teal)]" />,
  agent: <Brain size={13} className="text-[var(--szm-magenta)]" />,
  twin: <Radio size={13} className="text-[var(--szm-success)]" />,
  group: <FolderOpen size={13} className="text-[var(--szm-text-muted)]" />,
};

const statusTone: Record<string, 'success' | 'warning' | 'danger' | 'info'> = {
  active: 'success',
  warning: 'warning',
  error: 'danger',
  processing: 'info',
  complete: 'success',
};

function filterTree(nodes: TreeNode[], query: string): TreeNode[] {
  if (!query) return nodes;
  const needle = query.toLocaleLowerCase();
  return nodes.flatMap(node => {
    const children = node.children ? filterTree(node.children, query) : [];
    if (node.label.toLocaleLowerCase().includes(needle) || children.length > 0) {
      return [{ ...node, children: children.length > 0 ? children : node.children }];
    }
    return [];
  });
}

const TreeItem: React.FC<{
  node: TreeNode;
  depth: number;
  selectedNode: string | null;
  setSelectedNode: (id: string | null) => void;
  searchActive: boolean;
}> = ({ node, depth, selectedNode, setSelectedNode, searchActive }) => {
  const { t } = useTooltips();
  const [expanded, setExpanded] = useState(node.expanded ?? false);
  const hasChildren = Boolean(node.children?.length);
  const isSelected = selectedNode === node.id;
  const isExpanded = searchActive || expanded;

  return (
    <div>
      <button
        type="button"
        onClick={() => {
          if (hasChildren) setExpanded(value => !value);
          setSelectedNode(node.id);
        }}
        className={`group flex w-full items-center gap-1.5 py-1.5 pr-2 text-left transition-colors hover:bg-[var(--szm-surface-raised)] ${isSelected ? 'bg-[var(--szm-accent-soft)]' : ''}`}
        style={{ paddingLeft: `${depth * 14 + 8}px` }}
        title={t(typeTips[node.type] ?? tooltips.hierarchy.panel)}
        aria-expanded={hasChildren ? isExpanded : undefined}
        aria-pressed={isSelected}
      >
        <span className="flex w-3 flex-shrink-0 items-center justify-center">
          {hasChildren ? (
            isExpanded ? <ChevronDown size={11} className="text-[var(--szm-text-muted)]" /> : <ChevronRight size={11} className="text-[var(--szm-text-muted)]" />
          ) : <span className="h-1 w-1 bg-[var(--szm-border-strong)]" />}
        </span>
        <span className="flex flex-shrink-0 items-center" aria-hidden="true">{typeIcons[node.type]}</span>
        <span className={`min-w-0 flex-1 truncate text-[11px] font-medium ${isSelected ? 'text-[var(--szm-text)]' : 'text-[var(--szm-text-dim)] group-hover:text-[var(--szm-text)]'}`}>
          {node.label}
        </span>
        {node.status && <span className="szm-status-dot flex-shrink-0" data-tone={statusTone[node.status] ?? 'info'} title={node.status} />}
      </button>
      {isExpanded && hasChildren && (
        <div>
          {node.children!.map(child => (
            <TreeItem key={child.id} node={child} depth={depth + 1} selectedNode={selectedNode} setSelectedNode={setSelectedNode} searchActive={searchActive} />
          ))}
        </div>
      )}
    </div>
  );
};

function utilizationLabel(part: { stressRatio: number | null }): string {
  return typeof part.stressRatio !== 'number' || !Number.isFinite(part.stressRatio) ? 'analysis unavailable' : `${(part.stressRatio * 100).toFixed(0)}% util`;
}

function partTreeStatus(status: string): TreeNode['status'] {
  if (status === 'ABOVE_YIELD' || status === 'FAIL') return 'error';
  if (status === 'UNAVAILABLE') return 'processing';
  if (status === 'REVIEW_REQUIRED' || status === 'WARN') return 'warning';
  return 'active';
}

function buildFurnitureTree(
  projectName: string,
  furnitureLabel: string,
  parts: { name: string; status: string; stressRatio: number | null }[],
): TreeNode[] {
  const legNodes: TreeNode[] = parts
    .filter(p => p.name.startsWith('Leg-') || p.name.startsWith('Rung-') || p.name.startsWith('Rail-'))
    .map((p, i) => ({
      id: `leg-${i}`,
      label: `${p.name} [${utilizationLabel(p)}]`,
      type: 'part' as const,
      status: partTreeStatus(p.status),
    }));
  const mainPart = parts.find(p => !p.name.includes('Leg') && !p.name.includes('Rung') && !p.name.includes('Rail'));
  let groupLabel = 'Members';
  if (parts.some(p => p.name.startsWith('Leg-'))) groupLabel = legNodes.length === 4 ? 'Legs (×4)' : 'Legs';
  else if (parts.some(p => p.name.startsWith('Rung'))) groupLabel = 'Rungs & rails';
  else if (furnitureLabel === 'Motor') groupLabel = 'Motor components';

  return [{
    id: 'furniture-asm',
    label: `${projectName} — ${furnitureLabel}`,
    type: 'assembly',
    expanded: true,
    status: 'active',
    children: [
      ...(mainPart ? [{ id: 'main-part', label: `${mainPart.name} [${utilizationLabel(mainPart)}]`, type: 'part' as const, status: partTreeStatus(mainPart.status) }] : []),
      {
        id: 'furniture-members', label: groupLabel, type: 'group', expanded: true,
        children: legNodes.length ? legNodes : parts.filter(p => p !== mainPart).map((p, i) => ({
          id: `p-${i}`, label: `${p.name} [${utilizationLabel(p)}]`, type: 'part' as const,
          status: partTreeStatus(p.status),
        })),
      },
      { id: 'sim-load', label: 'Static load study', type: 'simulation', status: 'complete' },
    ],
  }];
}

export const ProjectHierarchy: React.FC<Props> = ({ selectedNode, setSelectedNode }) => {
  const { t } = useTooltips();
  const store = useForgeStore();
  const { project, parts, furnitureType, occurrences, bodyParts, members } = useProject();
  const [query, setQuery] = useState('');

  const hasFurniture = project?.hasFurniture ?? false;
  const furnitureLabel = furnitureType === 'chair' ? 'Chair' : furnitureType === 'ladder' ? 'Ladder' : furnitureType === 'motor' ? 'Motor' : 'Table';
  const tree: TreeNode[] | null = hasFurniture && parts.length > 0
    ? buildFurnitureTree(project!.projectName, furnitureLabel, parts)
    : null;

  const clashing = useMemo(() => {
    const set = new Set<string>();
    for (const p of computeClashPairs(occurrences)) { set.add(p.i); set.add(p.j); }
    return set;
  }, [occurrences]);

  const assemblyTree: TreeNode[] = useMemo(() => {
    if (occurrences.length === 0) return [];
    const counts: Record<string, number> = {};
    for (const occurrence of occurrences) counts[occurrence.definitionId] = (counts[occurrence.definitionId] ?? 0) + 1;
    const children: TreeNode[] = occurrences.map(occurrence => ({
      id: occurrence.occurrenceId,
      label: `${occurrence.label} · ${occurrence.instanceIndex + 1}/${counts[occurrence.definitionId]}`,
      type: 'part' as const,
      status: clashing.has(occurrence.occurrenceId) ? 'warning' as const : 'active' as const,
    }));
    return [{ id: 'assembly-occurrences', label: 'Assembly occurrences', type: 'assembly' as const, expanded: true, status: 'active' as const, children }];
  }, [occurrences, clashing]);

  const visibleTree = useMemo(() => tree ? filterTree(tree, query.trim()) : null, [tree, query]);
  const visibleAssemblyTree = useMemo(() => filterTree(assemblyTree, query.trim()), [assemblyTree, query]);
  const isEmpty = (!visibleTree || visibleTree.length === 0) && visibleAssemblyTree.length === 0;
  const authoredCount = bodyParts.length + members.length;

  return (
    <section className="szm-panel flex h-full min-h-0 flex-col" aria-label="Project hierarchy">
      <PanelHeader title="Project hierarchy" icon={<Layers size={14} />} />
      <div className="border-b border-[var(--szm-border)] p-2">
        <label className="flex h-8 items-center gap-2 border border-[var(--szm-border)] bg-[var(--szm-surface-raised)] px-2 focus-within:border-[var(--szm-accent)]">
          <Search size={13} className="flex-shrink-0 text-[var(--szm-text-muted)]" />
          <input
            type="search"
            value={query}
            onChange={event => setQuery(event.target.value)}
            placeholder="Filter project tree"
            aria-label="Filter project tree"
            title={t(tooltips.hierarchy.search)}
            className="min-w-0 flex-1 bg-transparent text-[11px] text-[var(--szm-text)] outline-none placeholder:text-[var(--szm-text-muted)]"
          />
        </label>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto py-1">
        {isEmpty ? (
          <div className="m-3 border border-dashed border-[var(--szm-border-strong)] p-4 text-center">
            <Layers size={17} className="mx-auto mb-2 text-[var(--szm-text-muted)]" />
            <p className="text-[11px] leading-relaxed text-[var(--szm-text-muted)]">
              {query ? 'No project objects match this filter.' : 'No geometry in this project yet.'}
            </p>
            {!query && (
              <ToolButton label="Import geometry" icon={<Import size={13} />} className="mt-3" onClick={() => store.setImportDialogOpen(true)} />
            )}
          </div>
        ) : (
          <>
            {visibleTree?.map(node => <TreeItem key={node.id} node={node} depth={0} selectedNode={selectedNode} setSelectedNode={setSelectedNode} searchActive={Boolean(query.trim())} />)}
            {visibleAssemblyTree.map(node => <TreeItem key={node.id} node={node} depth={0} selectedNode={selectedNode} setSelectedNode={setSelectedNode} searchActive={Boolean(query.trim())} />)}
          </>
        )}
      </div>

      <footer className="grid grid-cols-3 border-t border-[var(--szm-border)] bg-[var(--szm-surface)] px-2 py-2 text-center">
        <div><div className="text-[10px] text-[var(--szm-text-muted)]">PARTS</div><div className="mt-0.5 font-mono text-[11px] text-[var(--szm-text)]">{authoredCount}</div></div>
        <div><div className="text-[10px] text-[var(--szm-text-muted)]">RESULTS</div><div className="mt-0.5 font-mono text-[11px] text-[var(--szm-text)]">{parts.length}</div></div>
        <div><div className="text-[10px] text-[var(--szm-text-muted)]">INSTANCES</div><div className="mt-0.5 font-mono text-[11px] text-[var(--szm-text)]">{occurrences.length}</div></div>
      </footer>
    </section>
  );
};
