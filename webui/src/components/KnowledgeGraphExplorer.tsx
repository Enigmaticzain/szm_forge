/**
 * KnowledgeGraphExplorer — force-directed view of the seeded SZM ontology.
 *
 * Reuses: /api/kg/graph (ai_service), d3-force (ISC, npm) for layout.
 * Canvas 2D rendering; type filters; hover highlight + tooltip.
 */
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  forceSimulation,
  forceLink,
  forceManyBody,
  forceCenter,
  forceCollide,
  type Simulation,
  type SimulationNodeDatum,
  type SimulationLinkDatum,
} from 'd3-force';

interface KgNode extends SimulationNodeDatum {
  id: string;
  name: string;
  type: string;
  description: string;
  degree: number;
}

interface KgEdge {
  source: string | KgNode;
  target: string | KgNode;
  type: string;
  reasoning: string;
}

interface GraphData {
  nodes: Omit<KgNode, 'degree'>[];
  edges: { source: string; target: string; type: string; reasoning: string }[];
}

const TYPE_HEX: Record<string, string> = {
  material: '#fbbf24',
  equation: '#22d3ee',
  process: '#34d399',
  machine_element: '#38bdf8',
  system: '#a78bfa',
  treatment: '#fb7185',
  standard: '#94a3b8',
  property: '#f472b6',
};

export default function KnowledgeGraphExplorer() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const simRef = useRef<Simulation<KgNode, KgEdge> | null>(null);
  const nodesRef = useRef<KgNode[]>([]);
  const edgesRef = useRef<KgEdge[]>([]);
  const hoverRef = useRef<KgNode | null>(null);

  const [data, setData] = useState<GraphData | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [hiddenTypes, setHiddenTypes] = useState<Set<string>>(new Set());
  const [tooltip, setTooltip] = useState<{ x: number; y: number; node: KgNode; degree: number } | null>(null);

  useEffect(() => {
    fetch('/api/kg/graph')
      .then(r => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setData)
      .catch(e => setErr(String(e?.message ?? e)));
  }, []);

  const types = useMemo(() => {
    if (!data) return [] as string[];
    const counts: Record<string, number> = {};
    for (const n of data.nodes) counts[n.type] = (counts[n.type] ?? 0) + 1;
    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .map(([t]) => t);
  }, [data]);

  // ---- simulation + render --------------------------------------------------
  useEffect(() => {
    const canvas = canvasRef.current;
    const wrap = wrapRef.current;
    if (!canvas || !wrap || !data) return;

    const degree: Record<string, number> = {};
    for (const e of data.edges) {
      degree[e.source] = (degree[e.source] ?? 0) + 1;
      degree[e.target] = (degree[e.target] ?? 0) + 1;
    }
    const nodes: KgNode[] = data.nodes.map(n => ({ ...n, degree: degree[n.id] ?? 0 }));
    const edges: KgEdge[] = data.edges
      .filter(e => degree[e.source] !== undefined && degree[e.target] !== undefined)
      .map(e => ({ ...e }));
    nodesRef.current = nodes;
    edgesRef.current = edges;

    const width = wrap.clientWidth || 800;
    const height = wrap.clientHeight || 600;

    const sim = forceSimulation<KgNode>(nodes)
      .force(
        'link',
        forceLink<KgNode, KgEdge>(edges)
          .id(d => d.id)
          .distance(l => {
            const sourceDegree = typeof l.source === 'string' ? degree[l.source] ?? 0 : l.source.degree;
            const targetDegree = typeof l.target === 'string' ? degree[l.target] ?? 0 : l.target.degree;
            return 46 + 6 * Math.min(sourceDegree + targetDegree, 10);
          })
          .strength(0.5)
      )
      .force('charge', forceManyBody<KgNode>().strength(-120))
      .force('center', forceCenter(width / 2, height / 2))
      .force('collide', forceCollide<KgNode>(d => 6 + Math.min(d.degree, 12)))
      .alpha(1)
      .alphaDecay(0.028);
    simRef.current = sim;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const ctx = canvas.getContext('2d');

    const visible = (n: KgNode) => !hiddenTypes.has(n.type);

    const draw = () => {
      if (!ctx) return;
      ctx.save();
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      const hovered = hoverRef.current;
      const neighborIds = new Set<string>();
      if (hovered) {
        neighborIds.add(hovered.id);
        for (const e of edgesRef.current) {
          const s = typeof e.source === 'string' ? e.source : e.source.id;
          const t = typeof e.target === 'string' ? e.target : e.target.id;
          if (s === hovered.id) neighborIds.add(t);
          if (t === hovered.id) neighborIds.add(s);
        }
      }

      // edges
      for (const e of edgesRef.current) {
        const s = e.source as KgNode;
        const t = e.target as KgNode;
        if (!visible(s) || !visible(t)) continue;
        const touchesHover = hovered && (s.id === hovered.id || t.id === hovered.id);
        ctx.beginPath();
        ctx.moveTo(s.x!, s.y!);
        ctx.lineTo(t.x!, t.y!);
        ctx.strokeStyle = touchesHover ? 'rgba(34,211,238,0.75)' : 'rgba(148,163,184,0.16)';
        ctx.lineWidth = touchesHover ? 1.6 : 0.7;
        ctx.stroke();
      }

      // nodes
      for (const n of nodesRef.current) {
        if (!visible(n)) continue;
        const isHover = hovered?.id === n.id;
        const isNeighbor = neighborIds.has(n.id);
        const dim = hovered && !isNeighbor;
        const r = 3.5 + Math.min(n.degree, 12) * 0.55;
        ctx.beginPath();
        ctx.arc(n.x!, n.y!, isHover ? r + 2 : r, 0, Math.PI * 2);
        ctx.fillStyle = TYPE_HEX[n.type] ?? '#94a3b8';
        ctx.globalAlpha = dim ? 0.18 : 1;
        ctx.fill();
        ctx.globalAlpha = 1;
        if (isHover) {
          ctx.strokeStyle = '#e2e8f0';
          ctx.lineWidth = 1.4;
          ctx.stroke();
        }
        // labels for hubs and hover/neighbors
        if ((n.degree >= 5 || isHover || isNeighbor) && !dim) {
          ctx.font = `${isHover ? '600 ' : ''}10px ui-sans-serif, system-ui`;
          ctx.fillStyle = isHover ? '#f1f5f9' : 'rgba(203,213,225,0.75)';
          const label = n.name.length > 26 ? n.name.slice(0, 25) + '…' : n.name;
          ctx.fillText(label, n.x! + r + 3, n.y! + 3);
        }
      }
      ctx.restore();
    };

    sim.on('tick', draw);
    // ensure first paint even if sim cools instantly
    requestAnimationFrame(draw);
    const settle = window.setTimeout(draw, 1200);

    // hover + tooltip
    const onMove = (ev: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      const mx = ev.clientX - rect.left;
      const my = ev.clientY - rect.top;
      let best: KgNode | null = null;
      let bestD = 10;
      for (const n of nodesRef.current) {
        if (!visible(n)) continue;
        const d = Math.hypot((n.x ?? 0) - mx, (n.y ?? 0) - my);
        if (d < bestD + 3 + Math.min(n.degree, 12) * 0.5) {
          bestD = d;
          best = n;
        }
      }
      hoverRef.current = best;
      setTooltip(best ? { x: mx, y: my, node: best, degree: best.degree } : null);
      draw();
    };
    const onLeave = () => {
      hoverRef.current = null;
      setTooltip(null);
      draw();
    };
    canvas.addEventListener('mousemove', onMove);
    canvas.addEventListener('mouseleave', onLeave);

    const resize = () => {
      const w = Math.max(1, wrap.clientWidth);
      const h = Math.max(1, wrap.clientHeight);
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      (sim.force('center') as ReturnType<typeof forceCenter<KgNode>>)?.x(w / 2);
      draw();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(wrap);

    return () => {
      sim.stop();
      ro.disconnect();
      canvas.removeEventListener('mousemove', onMove);
      canvas.removeEventListener('mouseleave', onLeave);
      window.clearTimeout(settle);
      simRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, hiddenTypes]);

  const toggleType = (t: string) =>
    setHiddenTypes(prev => {
      const next = new Set(prev);
      if (next.has(t)) next.delete(t);
      else next.add(t);
      return next;
    });

  if (err) {
    return (
      <div className="p-4 text-[12px] text-red-300">
        Graph unavailable: {err} — is ai_service running on :8001?
      </div>
    );
  }
  if (!data) {
    return <div className="p-4 text-[12px] text-slate-400">Loading ontology graph…</div>;
  }

  return (
    <div className="flex h-full flex-col">
      {/* type filters */}
      <div className="flex flex-wrap items-center gap-1.5 border-b border-white/10 px-3 py-2">
        <span className="mr-1 text-[10px] uppercase tracking-wide text-slate-500">types</span>
        {types.map(t => {
          const off = hiddenTypes.has(t);
          return (
            <button
              key={t}
              onClick={() => toggleType(t)}
              className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] ${
                off
                  ? 'border-white/5 bg-transparent text-slate-600 line-through'
                  : 'border-white/15 bg-slate-800/70 text-slate-200'
              }`}
            >
              <span className="inline-block h-2 w-2 rounded-full" style={{ background: TYPE_HEX[t] ?? '#94a3b8' }} />
              {t.replace('_', ' ')}
            </button>
          );
        })}
        <span className="ml-auto text-[10px] text-slate-500">
          {data.nodes.length} nodes · {data.edges.length} edges · hover to inspect
        </span>
      </div>

      {/* canvas */}
      <div ref={wrapRef} className="relative flex-1 overflow-hidden">
        <canvas ref={canvasRef} className="block h-full w-full" />
        {tooltip && (
          <div
            className="pointer-events-none absolute z-10 max-w-[260px] rounded-md border border-cyan-400/30 bg-black/85 px-2.5 py-1.5 text-[11px] text-slate-100 backdrop-blur"
            style={{ left: Math.min(tooltip.x + 14, (wrapRef.current?.clientWidth ?? 400) - 270), top: tooltip.y + 10 }}
          >
            <div className="font-semibold" style={{ color: TYPE_HEX[tooltip.node.type] ?? '#94a3b8' }}>
              {tooltip.node.name}
            </div>
            <div className="text-slate-400">
              {tooltip.node.type.replace('_', ' ')} · {tooltip.degree} link{tooltip.degree === 1 ? '' : 's'}
            </div>
            {tooltip.node.description && <div className="mt-0.5 text-slate-300">{tooltip.node.description}</div>}
          </div>
        )}
      </div>
    </div>
  );
}
