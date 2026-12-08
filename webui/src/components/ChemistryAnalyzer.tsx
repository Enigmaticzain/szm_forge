/**
 * ChemistryAnalyzer — the real-data chemistry workbench for Chemistry Lab.
 *
 * Backed by /api/chemistry/* (ai_service), which combines three free
 * open-source datasets/libraries:
 *   - Bowserinator/Periodic-Table-JSON (CC BY-SA 3.0) — 118 elements
 *   - mendeleev (MIT) — enriched element properties
 *   - RDKit (BSD-3) — SMILES analysis, descriptors, 3D conformers
 *
 * Tools: molecule analyzer (with rotatable 3D ball-and-stick canvas),
 * element inspector, and property comparison.
 */
import { useCallback, useEffect, useRef, useState } from 'react';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface CompactElement {
  number: number;
  symbol: string;
  name: string;
  categoryShort: string;
  state: string | null;
  atomicMass: number | null;
  cpkColor: string | null;
}

interface Atom3D {
  symbol: string;
  x: number;
  y: number;
  z: number;
  color: string;
}

interface MoleculeResult {
  status: string;
  engine: string;
  formula?: string;
  molecularWeight?: number;
  exactMass?: number;
  heavyAtoms?: number;
  rings?: number;
  rotatableBonds?: number;
  hBondDonors?: number;
  hBondAcceptors?: number;
  tpsa?: number;
  logp?: number;
  canonicalSmiles?: string;
  inchiKey?: string;
  composition?: { symbol: string; count: number; massContribution: number }[];
  structure3d?: { atoms: Atom3D[]; bonds: [number, number, string][] } | null;
  structure3d_error?: string;
  note?: string;
}

interface ElementDetail extends CompactElement {
  summary?: string;
  shells?: number[];
  electronConfiguration?: string;
  block?: string;
  group?: number | null;
  period?: number | null;
  appearance?: string;
  melt?: number | null;
  boil?: number | null;
  density?: number | null;
  electronegativity?: number | null;
  ionizationEnergies?: number[];
  discoveredBy?: string;
  enrichment?: Record<string, unknown>;
}

const PRESETS: { label: string; input: string; kind: 'smiles' | 'formula' }[] = [
  { label: 'Water', input: 'H2O', kind: 'formula' },
  { label: 'Methane', input: 'C', kind: 'smiles' },
  { label: 'Ethanol', input: 'CCO', kind: 'smiles' },
  { label: 'Benzene', input: 'C1=CC=CC=C1', kind: 'smiles' },
  { label: 'Aspirin', input: 'CC(=O)OC1=CC=CC=C1C(=O)O', kind: 'smiles' },
  { label: 'Caffeine', input: 'CN1C=NC2=C1C(=O)N(C)C(=O)N2C', kind: 'smiles' },
  { label: 'Paracetamol', input: 'CC(=O)NC1=CC=C(C=C1)O', kind: 'smiles' },
  { label: 'Glucose', input: 'OCC(O)C(O)C(O)C(O)C=O', kind: 'smiles' },
];

const COMPARE_PROPS: { key: string; label: string; unit: string }[] = [
  { key: 'atomic_weight', label: 'Atomic weight', unit: 'g/mol' },
  { key: 'density', label: 'Density', unit: 'g/cm³' },
  { key: 'melting_point', label: 'Melting point', unit: 'K' },
  { key: 'boiling_point', label: 'Boiling point', unit: 'K' },
  { key: 'specific_heat_capacity', label: 'Spec. heat', unit: 'J/(g·K)' },
  { key: 'molar_heat_capacity', label: 'Molar heat', unit: 'J/(mol·K)' },
  { key: 'thermal_conductivity', label: 'Therm. cond.', unit: 'W/(m·K)' },
  { key: 'electronegativity_pauling', label: 'Electroneg.', unit: '—' },
  { key: 'abundance_crust', label: 'Crust abundance', unit: 'ppm' },
  { key: 'price_per_kg', label: 'Price', unit: 'USD/kg' },
  { key: 'atomic_radius', label: 'Atomic radius', unit: 'pm' },
  { key: 'electron_affinity', label: 'Electron. affinity', unit: 'eV' },
];

const panel = 'rounded-lg border border-white/10 bg-black/40 p-3';
const lbl = 'mb-1 block text-[9px] font-bold uppercase tracking-wider text-slate-400';
const field =
  'w-full rounded border border-white/10 bg-slate-950/80 px-2.5 py-1.5 text-[12px] text-slate-100 outline-none focus:border-cyan-400/60';
const btn =
  'rounded bg-cyan-500/25 px-3 py-1.5 text-[11px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40';

// ---------------------------------------------------------------------------
// 3D ball-and-stick canvas (pure canvas — no three.js needed for molecules)
// ---------------------------------------------------------------------------

function Molecule3DCanvas({ structure }: { structure: { atoms: Atom3D[]; bonds: [number, number, string][] } }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const rot = useRef({ x: 0.4, y: 0.6 });
  const drag = useRef<{ x: number; y: number } | null>(null);
  const spin = useRef(true);
  const [autoSpin, setAutoSpin] = useState(true);
  spin.current = autoSpin;

  useEffect(() => {
    rot.current = { x: 0.4, y: 0.6 };
  }, [structure]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !structure.atoms.length) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    let raf = 0;

    const render = () => {
      const rect = canvas.parentElement?.getBoundingClientRect();
      const w = rect?.width ?? 400;
      const h = rect?.height ?? 300;
      const dpr = window.devicePixelRatio || 1;
      if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
        canvas.width = w * dpr;
        canvas.height = h * dpr;
        canvas.style.width = `${w}px`;
        canvas.style.height = `${h}px`;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = '#07090d';
      ctx.fillRect(0, 0, w, h);

      if (spin.current && !drag.current) rot.current.y += 0.006;

      const { atoms, bonds } = structure;
      // center + scale
      let cx = 0, cy = 0, cz = 0, maxR = 1;
      atoms.forEach(a => { cx += a.x; cy += a.y; cz += a.z; });
      cx /= atoms.length; cy /= atoms.length; cz /= atoms.length;
      atoms.forEach(a => {
        const d = Math.hypot(a.x - cx, a.y - cy, a.z - cz);
        if (d > maxR) maxR = d;
      });
      const scale = Math.min(w, h) * 0.36 / maxR;
      const cosX = Math.cos(rot.current.x), sinX = Math.sin(rot.current.x);
      const cosY = Math.cos(rot.current.y), sinY = Math.sin(rot.current.y);

      const project = (a: Atom3D) => {
        const dx = a.x - cx, dy = a.y - cy, dz = a.z - cz;
        // rotate Y then X
        const x1 = dx * cosY + dz * sinY;
        const z1 = -dx * sinY + dz * cosY;
        const y2 = dy * cosX - z1 * sinX;
        const z2 = dy * sinX + z1 * cosX;
        const persp = 3.2 / (3.2 + z2 / maxR);
        return { sx: w / 2 + x1 * scale * persp, sy: h / 2 - y2 * scale * persp, depth: z2, persp };
      };

      const pts = atoms.map(project);

      // bonds (back-to-front-ish: draw all bonds, then atoms sorted by depth)
      ctx.lineCap = 'round';
      for (const [i, j, order] of bonds) {
        const p1 = pts[i], p2 = pts[j];
        if (!p1 || !p2) continue;
        const width = order === 'DOUBLE' ? 5 : order === 'TRIPLE' ? 7 : 3;
        ctx.strokeStyle = 'rgba(148,163,184,0.75)';
        ctx.lineWidth = width * ((p1.persp + p2.persp) / 2);
        ctx.beginPath();
        ctx.moveTo(p1.sx, p1.sy);
        ctx.lineTo(p2.sx, p2.sy);
        ctx.stroke();
      }

      const order = atoms.map((_, i) => i).sort((a, b) => pts[b].depth - pts[a].depth);
      for (const i of order) {
        const p = pts[i];
        const a = atoms[i];
        const rBase = a.symbol === 'H' ? 7 : 12 + Math.sqrt(a.symbol.charCodeAt(0) % 40) * 0.9;
        const r = rBase * p.persp;
        const grad = ctx.createRadialGradient(p.sx - r * 0.35, p.sy - r * 0.35, r * 0.15, p.sx, p.sy, r);
        grad.addColorStop(0, '#ffffff');
        grad.addColorStop(0.25, a.color || '#9aa4b2');
        grad.addColorStop(1, shade(a.color || '#9aa4b2', -0.55));
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(p.sx, p.sy, r, 0, Math.PI * 2);
        ctx.fill();
        if (r > 9) {
          ctx.fillStyle = 'rgba(0,0,0,0.75)';
          ctx.font = `bold ${Math.round(r * 0.8)}px ui-monospace, monospace`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(a.symbol, p.sx, p.sy + 0.5);
        }
      }

      raf = requestAnimationFrame(render);
    };
    raf = requestAnimationFrame(render);
    return () => cancelAnimationFrame(raf);
  }, [structure]);

  const shade = (hex: string, amt: number) => {
    const n = parseInt(hex.replace('#', ''), 16);
    if (Number.isNaN(n)) return '#334155';
    const f = (c: number) => Math.max(0, Math.min(255, Math.round(c + (amt > 0 ? (255 - c) * amt : c * amt))));
    return `rgb(${f((n >> 16) & 255)},${f((n >> 8) & 255)},${f(n & 255)})`;
  };

  return (
    <div className="relative h-72 w-full overflow-hidden rounded border border-white/10 bg-[#07090d]">
      <canvas
        ref={canvasRef}
        className="h-full w-full cursor-grab active:cursor-grabbing"
        onMouseDown={e => { drag.current = { x: e.clientX, y: e.clientY }; }}
        onMouseMove={e => {
          if (!drag.current) return;
          rot.current.y += (e.clientX - drag.current.x) * 0.01;
          rot.current.x += (e.clientY - drag.current.y) * 0.01;
          drag.current = { x: e.clientX, y: e.clientY };
        }}
        onMouseUp={() => { drag.current = null; }}
        onMouseLeave={() => { drag.current = null; }}
      />
      <button
        onClick={() => setAutoSpin(s => !s)}
        className="absolute right-2 top-2 rounded bg-black/60 px-2 py-1 text-[9px] font-bold text-slate-300 hover:text-white"
      >
        {autoSpin ? '⏸ SPIN' : '▶ SPIN'}
      </button>
      <div className="absolute bottom-2 left-2 text-[9px] text-slate-500">drag to rotate · {structure.atoms.length} atoms · {structure.bonds.length} bonds</div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

type Tool = 'molecule' | 'element' | 'compare';

export default function ChemistryAnalyzer() {
  const [tool, setTool] = useState<Tool>('molecule');
  const [elements, setElements] = useState<CompactElement[]>([]);
  const [loadErr, setLoadErr] = useState<string | null>(null);

  // molecule tool
  const [molInput, setMolInput] = useState('CN1C=NC2=C1C(=O)N(C)C(=O)N2C');
  const [molKind, setMolKind] = useState<'auto' | 'smiles' | 'formula'>('auto');
  const [molEmbed, setMolEmbed] = useState(true);
  const [molResult, setMolResult] = useState<MoleculeResult | null>(null);
  const [molBusy, setMolBusy] = useState(false);
  const [molErr, setMolErr] = useState<string | null>(null);

  // element tool
  const [elQuery, setElQuery] = useState('Fe');
  const [elDetail, setElDetail] = useState<ElementDetail | null>(null);
  const [elBusy, setElBusy] = useState(false);
  const [elErr, setElErr] = useState<string | null>(null);

  // compare tool
  const [cmpSymbols, setCmpSymbols] = useState<string[]>(['Fe', 'Al', 'Cu']);
  const [cmpProps, setCmpProps] = useState<string[]>(COMPARE_PROPS.slice(0, 5).map(p => p.key));
  const [cmpResult, setCmpResult] = useState<{ properties: { key: string; unit: string }[]; rows: { symbol: string; name: string; cpkColor: string | null; values: Record<string, number> }[] } | null>(null);
  const [cmpBusy, setCmpBusy] = useState(false);
  const [cmpErr, setCmpErr] = useState<string | null>(null);

  // load element list once
  useEffect(() => {
    fetch('/api/chemistry/elements')
      .then(r => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(d => setElements(d.elements || []))
      .catch(e => setLoadErr(String((e as Error)?.message ?? e)));
  }, []);

  const analyzeMolecule = useCallback(async (input?: string, kind?: 'auto' | 'smiles' | 'formula') => {
    const value = (input ?? molInput).trim();
    if (!value) return;
    setMolBusy(true);
    setMolErr(null);
    try {
      const res = await fetch('/api/chemistry/molecule', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ input: value, kind: kind ?? molKind, embed3d: molEmbed }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
      setMolResult(data);
    } catch (e) {
      setMolErr(String((e as Error)?.message ?? e));
      setMolResult(null);
    } finally {
      setMolBusy(false);
    }
  }, [molInput, molKind, molEmbed]);

  const inspectElement = useCallback(async (symbol: string) => {
    const sym = symbol.trim();
    if (!sym) return;
    setElBusy(true);
    setElErr(null);
    try {
      const res = await fetch(`/api/chemistry/elements/${encodeURIComponent(sym)}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
      setElDetail(data);
    } catch (e) {
      setElErr(String((e as Error)?.message ?? e));
      setElDetail(null);
    } finally {
      setElBusy(false);
    }
  }, []);

  // initial analyses
  useEffect(() => {
    analyzeMolecule();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    inspectElement('Fe');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runCompare = useCallback(async () => {
    if (cmpSymbols.length < 2) {
      setCmpErr('Pick at least 2 elements');
      return;
    }
    setCmpBusy(true);
    setCmpErr(null);
    try {
      const res = await fetch('/api/chemistry/compare', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ symbols: cmpSymbols, properties: cmpProps }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
      setCmpResult(data);
    } catch (e) {
      setCmpErr(String((e as Error)?.message ?? e));
    } finally {
      setCmpBusy(false);
    }
  }, [cmpSymbols, cmpProps]);

  const toggleSymbol = (sym: string) => {
    setCmpSymbols(prev =>
      prev.includes(sym) ? prev.filter(s => s !== sym) : prev.length >= 6 ? prev : [...prev, sym]
    );
  };
  const toggleProp = (key: string) => {
    setCmpProps(prev => (prev.includes(key) ? prev.filter(p => p !== key) : [...prev, key]));
  };

  const enrich = (elDetail?.enrichment || {}) as Record<string, any>;
  const totalMass = (molResult?.composition || []).reduce((s, c) => s + (c.massContribution || 0), 0);

  return (
    <div className="flex h-full flex-col overflow-hidden bg-[#0a0c10]">
      {/* Tool tabs */}
      <div className="flex items-center gap-1 border-b border-white/10 bg-black/50 px-3 py-2">
        {([
          ['molecule', '⚛ MOLECULE (RDKit)'],
          ['element', '◆ ELEMENT INSPECTOR'],
          ['compare', '⚖ COMPARE PROPERTIES'],
        ] as [Tool, string][]).map(([id, label]) => (
          <button
            key={id}
            onClick={() => setTool(id)}
            className={`rounded px-3 py-1.5 text-[10px] font-bold tracking-wide transition ${
              tool === id ? 'bg-cyan-500/25 text-cyan-200' : 'text-slate-500 hover:text-slate-300'
            }`}
          >
            {label}
          </button>
        ))}
        <div className="flex-1" />
        <span className="hidden text-[9px] text-slate-600 md:block">
          data: Bowserinator PT-JSON (CC BY-SA) · mendeleev · RDKit
        </span>
      </div>

      <div className="flex-1 overflow-y-auto p-3">
        {loadErr && <div className="mb-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{loadErr}</div>}

        {/* ================= MOLECULE TOOL ================= */}
        {tool === 'molecule' && (
          <div className="grid gap-3 lg:grid-cols-2">
            <div className={panel}>
              <label className={lbl}>SMILES or chemical formula</label>
              <div className="flex gap-2">
                <input
                  className={field}
                  value={molInput}
                  onChange={e => setMolInput(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && analyzeMolecule()}
                  placeholder="CCO  or  H2O"
                />
                <select className={`${field} w-28`} value={molKind} onChange={e => setMolKind(e.target.value as typeof molKind)}>
                  <option value="auto">auto</option>
                  <option value="smiles">SMILES</option>
                  <option value="formula">formula</option>
                </select>
                <button onClick={() => analyzeMolecule()} disabled={molBusy} className={btn}>
                  {molBusy ? '…' : 'ANALYZE'}
                </button>
              </div>
              <label className="mt-2 flex items-center gap-1.5 text-[10px] text-slate-400">
                <input type="checkbox" checked={molEmbed} onChange={e => setMolEmbed(e.target.checked)} />
                embed 3D conformer (RDKit + MMFF)
              </label>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {PRESETS.map(p => (
                  <button
                    key={p.label}
                    onClick={() => { setMolInput(p.input); setMolKind(p.kind); analyzeMolecule(p.input, p.kind); }}
                    className="rounded-full border border-white/10 bg-slate-900/70 px-2.5 py-1 text-[10px] text-slate-300 hover:border-cyan-400/50 hover:text-cyan-200"
                  >
                    {p.label}
                  </button>
                ))}
              </div>
              {molErr && <div className="mt-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{molErr}</div>}

              {molResult && (
                <div className="mt-3 space-y-2">
                  <div className="flex flex-wrap items-baseline gap-2">
                    <span className="font-mono text-lg font-bold text-cyan-300">{molResult.formula}</span>
                    <span className="text-[11px] text-slate-400">{molResult.molecularWeight?.toFixed(3)} g/mol</span>
                    <span className="rounded bg-slate-900/70 px-1.5 py-0.5 text-[9px] text-slate-500">{molResult.engine}</span>
                  </div>
                  <div className="grid grid-cols-3 gap-1.5 md:grid-cols-4">
                    {([
                      ['Exact mass', molResult.exactMass != null ? molResult.exactMass.toFixed(4) : null],
                      ['Rings', molResult.rings],
                      ['Heavy atoms', molResult.heavyAtoms],
                      ['Rot. bonds', molResult.rotatableBonds],
                      ['H-donors', molResult.hBondDonors],
                      ['H-acceptors', molResult.hBondAcceptors],
                      ['TPSA', molResult.tpsa != null ? `${molResult.tpsa} Å²` : null],
                      ['LogP', molResult.logp],
                    ] as [string, string | number | null | undefined][]).map(([k, v]) =>
                      v != null && v !== '' ? (
                        <div key={k} className="rounded bg-slate-950/70 px-2 py-1.5">
                          <div className="text-[8px] uppercase text-slate-500">{k}</div>
                          <div className="font-mono text-[11px] text-slate-200">{v}</div>
                        </div>
                      ) : null
                    )}
                  </div>
                  {molResult.composition && molResult.composition.length > 0 && (
                    <div>
                      <div className="mb-1 text-[9px] font-bold uppercase text-slate-500">Composition (mass %)</div>
                      <div className="flex h-4 w-full overflow-hidden rounded">
                        {molResult.composition.map(c => (
                          <div
                            key={c.symbol}
                            title={`${c.symbol}: ${c.count} atom(s) · ${((c.massContribution / totalMass) * 100).toFixed(1)}%`}
                            style={{ width: `${totalMass ? (c.massContribution / totalMass) * 100 : 0}%`, backgroundColor: elements.find(e => e.symbol === c.symbol)?.cpkColor || '#64748b' }}
                          />
                        ))}
                      </div>
                      <div className="mt-1 flex flex-wrap gap-2">
                        {molResult.composition.map(c => (
                          <span key={c.symbol} className="text-[10px] text-slate-400">
                            <b className="text-slate-200">{c.symbol}</b>×{c.count} · {totalMass ? ((c.massContribution / totalMass) * 100).toFixed(1) : 0}%
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {molResult.canonicalSmiles && (
                    <div className="rounded bg-slate-950/70 p-2">
                      <div className="text-[8px] uppercase text-slate-500">Canonical SMILES</div>
                      <div className="break-all font-mono text-[10px] text-emerald-300">{molResult.canonicalSmiles}</div>
                      {molResult.inchiKey && <div className="mt-1 font-mono text-[9px] text-slate-500">{molResult.inchiKey}</div>}
                    </div>
                  )}
                  {molResult.note && <div className="text-[10px] text-amber-300/80">{molResult.note}</div>}
                </div>
              )}
            </div>

            <div className={panel}>
              <div className="mb-2 text-[9px] font-bold uppercase text-slate-500">3D structure</div>
              {molResult?.structure3d ? (
                <Molecule3DCanvas structure={molResult.structure3d} />
              ) : (
                <div className="flex h-72 items-center justify-center rounded border border-dashed border-white/10 text-[11px] text-slate-600">
                  {molBusy ? 'Embedding…' : molResult?.structure3d_error ? `3D failed: ${molResult.structure3d_error}` : 'Run a SMILES analysis with 3D embedding enabled'}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ================= ELEMENT TOOL ================= */}
        {tool === 'element' && (
          <div className="grid gap-3 lg:grid-cols-[320px_1fr]">
            <div className={panel}>
              <label className={lbl}>Element</label>
              <input
                className={field}
                list="chem-elements"
                value={elQuery}
                onChange={e => setElQuery(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && inspectElement(elQuery)}
                placeholder="symbol or name…"
              />
              <datalist id="chem-elements">
                {elements.map(e => (
                  <option key={e.symbol} value={e.symbol}>{`${e.number} · ${e.name}`}</option>
                ))}
              </datalist>
              <button onClick={() => inspectElement(elQuery)} disabled={elBusy} className={`${btn} mt-2 w-full`}>
                {elBusy ? 'LOADING…' : 'INSPECT'}
              </button>
              {elErr && <div className="mt-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">{elErr}</div>}
              {elDetail && (
                <div className="mt-3 flex items-center gap-3">
                  <div
                    className="flex h-16 w-16 items-center justify-center rounded-full text-xl font-black shadow-lg"
                    style={{ backgroundColor: `${elDetail.cpkColor || '#38bdf8'}22`, color: elDetail.cpkColor || '#38bdf8', border: `2px solid ${elDetail.cpkColor || '#38bdf8'}` }}
                  >
                    {elDetail.symbol}
                  </div>
                  <div>
                    <div className="text-[13px] font-bold text-slate-100">{elDetail.name}</div>
                    <div className="text-[10px] text-slate-500">Z={elDetail.number} · {elDetail.categoryShort} · {elDetail.state || '—'}</div>
                  </div>
                </div>
              )}
            </div>

            <div className={panel}>
              {elDetail ? (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-1.5 md:grid-cols-3">
                    {([
                      ['Atomic mass', elDetail.atomicMass != null ? `${elDetail.atomicMass} u` : null],
                      ['Density', elDetail.density != null ? `${elDetail.density} g/cm³` : null],
                      ['Melting point', elDetail.melt != null ? `${elDetail.melt} K` : null],
                      ['Boiling point', elDetail.boil != null ? `${elDetail.boil} K` : null],
                      ['Electronegativity', elDetail.enrichment?.enPauling != null ? String(elDetail.enrichment.enPauling) : elDetail.electronegativity != null ? String(elDetail.electronegativity) : null],
                      ['1st ionization', elDetail.ionizationEnergies?.[0] != null ? `${elDetail.ionizationEnergies[0]} eV` : null],
                      ['Spec. heat', elDetail.enrichment?.specificHeatCapacity != null ? `${elDetail.enrichment.specificHeatCapacity} J/(g·K)` : null],
                      ['Therm. cond.', elDetail.enrichment?.thermalConductivity != null ? `${elDetail.enrichment.thermalConductivity} W/(m·K)` : null],
                      ['Crust abundance', elDetail.enrichment?.abundanceCrust != null ? `${elDetail.enrichment.abundanceCrust} ppm` : null],
                      ['Price', elDetail.enrichment?.pricePerKg != null ? `$${elDetail.enrichment.pricePerKg}/kg` : null],
                      ['Radioactive', elDetail.enrichment?.isRadioactive != null ? (elDetail.enrichment.isRadioactive ? 'yes' : 'no') : null],
                      ['Lattice', elDetail.enrichment?.latticeStructure || null],
                    ] as [string, string | null][]).map(([k, v]) =>
                      v ? (
                        <div key={k} className="rounded bg-slate-950/70 px-2 py-1.5">
                          <div className="text-[8px] uppercase text-slate-500">{k}</div>
                          <div className="font-mono text-[11px] text-slate-200">{v}</div>
                        </div>
                      ) : null
                    )}
                  </div>

                  {elDetail.electronConfiguration && (
                    <div className="rounded bg-slate-950/70 p-2">
                      <div className="text-[8px] uppercase text-slate-500">Electron configuration</div>
                      <div className="font-mono text-[11px] text-cyan-200">{elDetail.electronConfiguration}</div>
                    </div>
                  )}

                  {elDetail.shells && elDetail.shells.length > 0 && (
                    <div>
                      <div className="mb-1 text-[9px] font-bold uppercase text-slate-500">Shells</div>
                      <div className="flex flex-wrap items-end gap-1">
                        {elDetail.shells.map((n, i) => (
                          <div key={i} className="flex flex-col items-center">
                            <div
                              className="rounded-t bg-cyan-500/40"
                              style={{ width: 18, height: Math.max(6, n * 4) }}
                            />
                            <span className="text-[9px] font-mono text-slate-400">{n}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {(enrich.description || elDetail.summary) && (
                    <div className="rounded bg-slate-950/70 p-2 text-[11px] leading-relaxed text-slate-300">
                      {enrich.description || elDetail.summary}
                    </div>
                  )}
                  {enrich.uses && (
                    <div className="rounded bg-slate-950/70 p-2">
                      <div className="text-[8px] uppercase text-slate-500">Uses</div>
                      <div className="text-[11px] leading-relaxed text-slate-300">{enrich.uses}</div>
                    </div>
                  )}
                  {(enrich.discoveryYear || elDetail.discoveredBy) && (
                    <div className="text-[10px] text-slate-500">
                      Discovered: {elDetail.discoveredBy || enrich.discoverers || '—'} {enrich.discoveryYear ? `· ${enrich.discoveryYear}` : ''}
                    </div>
                  )}
                  {Array.isArray(enrich.isotopes) && enrich.isotopes.length > 0 && (
                    <div className="text-[10px] text-slate-500">
                      Isotopes (sample): {enrich.isotopes.map((i: any) => i.mass).filter(Boolean).join(', ')}
                    </div>
                  )}
                </div>
              ) : (
                <div className="flex h-full items-center justify-center text-[11px] text-slate-600">Pick an element and press INSPECT</div>
              )}
            </div>
          </div>
        )}

        {/* ================= COMPARE TOOL ================= */}
        {tool === 'compare' && (
          <div className="space-y-3">
            <div className={panel}>
              <div className="mb-1 text-[9px] font-bold uppercase text-slate-500">
                Elements ({cmpSymbols.length}/6) — click to toggle
              </div>
              <input
                className={`${field} mb-2`}
                placeholder="filter elements…"
                onChange={e => {
                  const q = (e.target as HTMLInputElement).value.toLowerCase();
                  const box = (e.target as HTMLInputElement).parentElement?.querySelector('[data-chips]');
                  if (box) box.querySelectorAll('button').forEach(b => {
                    (b as HTMLElement).style.display =
                      !q || (b.textContent || '').toLowerCase().includes(q) ? '' : 'none';
                  });
                }}
              />
              <div data-chips className="flex max-h-28 flex-wrap gap-1 overflow-y-auto">
                {elements.map(e => (
                  <button
                    key={e.symbol}
                    onClick={() => toggleSymbol(e.symbol)}
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold transition ${
                      cmpSymbols.includes(e.symbol)
                        ? 'bg-cyan-500/30 text-cyan-100 ring-1 ring-cyan-400/60'
                        : 'bg-slate-900/70 text-slate-400 hover:text-slate-200'
                    }`}
                    title={`${e.name} · ${e.categoryShort}`}
                  >
                    {e.symbol}
                  </button>
                ))}
              </div>
            </div>

            <div className={panel}>
              <div className="mb-1 text-[9px] font-bold uppercase text-slate-500">Properties</div>
              <div className="flex flex-wrap gap-1.5">
                {COMPARE_PROPS.map(p => (
                  <button
                    key={p.key}
                    onClick={() => toggleProp(p.key)}
                    className={`rounded-full px-2.5 py-1 text-[10px] transition ${
                      cmpProps.includes(p.key)
                        ? 'bg-emerald-500/25 text-emerald-200 ring-1 ring-emerald-400/50'
                        : 'bg-slate-900/70 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {p.label} <span className="text-slate-500">({p.unit})</span>
                  </button>
                ))}
              </div>
              <button onClick={runCompare} disabled={cmpBusy} className={`${btn} mt-2`}>
                {cmpBusy ? 'COMPARING…' : '⚖ COMPARE'}
              </button>
              {cmpErr && <span className="ml-2 text-[11px] text-red-400">{cmpErr}</span>}
            </div>

            {cmpResult && (
              <div className={panel}>
                <div className="space-y-3">
                  {cmpResult.properties.map(prop => {
                    const vals = cmpResult.rows
                      .map(r => ({ symbol: r.symbol, color: r.cpkColor, v: r.values[prop.key] }))
                      .filter(x => x.v != null);
                    if (!vals.length) return null;
                    const max = Math.max(...vals.map(x => Math.abs(x.v!)));
                    return (
                      <div key={prop.key}>
                        <div className="mb-1 flex items-baseline gap-2">
                          <span className="text-[10px] font-bold text-slate-300">
                            {COMPARE_PROPS.find(p => p.key === prop.key)?.label || prop.key}
                          </span>
                          <span className="text-[9px] text-slate-500">{prop.unit}</span>
                        </div>
                        <div className="space-y-1">
                          {vals.sort((a, b) => (b.v as number) - (a.v as number)).map(x => (
                            <div key={x.symbol} className="flex items-center gap-2">
                              <span className="w-8 text-right font-mono text-[10px] text-slate-400">{x.symbol}</span>
                              <div className="h-3 flex-1 overflow-hidden rounded bg-slate-950/70">
                                <div
                                  className="h-full rounded"
                                  style={{
                                    width: `${max ? (Math.abs(x.v!) / max) * 100 : 0}%`,
                                    backgroundColor: x.color || '#38bdf8',
                                  }}
                                />
                              </div>
                              <span className="w-24 font-mono text-[10px] text-slate-200">
                                {Number(x.v).toLocaleString(undefined, { maximumFractionDigits: 3 })}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
