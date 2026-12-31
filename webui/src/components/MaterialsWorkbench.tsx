/**
 * MaterialsWorkbench — materials selection & comparison lab for SZM Forge.
 *
 * Backed by /api/matdb/* (ai_service):
 *   - 88-entry engineering library (steels, alus, Cu alloys, Ni superalloys,
 *     Ti, polymers, ceramics, composites) with E / ρ / strength / k / CTE /
 *     T-max / cost
 *   - Rule-of-mixtures alloy & composite mixer (Voigt/Reuss E bounds,
 *     Wiener k bounds)
 *   - Mendeleev periodic-table sheet (elements 1-94, incl. price & producers)
 */
import partRegister from '../data/materials.json';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

// ---------------------------------------------------------------------------
// Types (mirror of the /api/matdb backend)
// ---------------------------------------------------------------------------

interface Material {
  id: string;
  name: string;
  family: string;
  cls: string;
  rho: number;          // kg/m³
  E: number;            // GPa
  nu: number;
  yield: number | null; // MPa
  uts: number | null;   // MPa
  elong: number | null; // %
  hardness: string;
  fatigue: number | null;
  cte: number;          // µm/m·K
  k: number;            // W/m·K
  cp: number;           // J/kg·K
  ec: number;           // MS/m
  tmax: number;         // °C
  cost: number;         // $/kg
  notes: string;
  apps: string;
  G?: number | null;
}

interface MixOutput {
  label: string;
  value: number | null;
  unit: string;
  note?: string;
}

interface MixResult {
  status: string;
  components: { id: string; name: string; weight_pct: number }[];
  outputs: MixOutput[];
  notes: string[];
  source: string;
}

interface Element {
  z: number;
  symbol: string;
  name: string;
  series: string;
  block: string;
  group: number | null;
  period: number;
  density_g_cm3: number | null;
  melting_k: number | null;
  boiling_k: number | null;
  thermal_cond_w_mk: number | null;
  specific_heat_j_mk: number | null;
  fusion_heat_kj_mol: number | null;
  abundance_crust_ppm: number | null;
  atomic_radius_pm: number | null;
  electronegativity: number | null;
  price_per_kg: number | null;
  top_3_producers: string | null;
}

const chip =
  'rounded-lg border border-white/10 bg-white/[0.03] p-2.5 text-[12px] text-slate-200';
const field =
  'mt-0.5 w-full rounded border border-white/10 bg-black/40 px-2 py-1 text-[12px] text-slate-100 outline-none focus:border-cyan-400/60';
const label = 'text-[10px] uppercase tracking-wide text-slate-400';

const num = (v: number | null | undefined, digits = 1): string =>
  v === null || v === undefined || !isFinite(v) ? '—' : v.toLocaleString(undefined, { maximumFractionDigits: digits });

// ---------------------------------------------------------------------------
// Ashby-style log-log chart canvas
// ---------------------------------------------------------------------------

interface Pt { m: Material }

function AshbyCanvas({
  points, xKey, yKey, xLabel, yLabel, xLog = true, yLog = true,
}: {
  points: Pt[];
  xKey: keyof Material;
  yKey: keyof Material;
  xLabel: string;
  yLabel: string;
  xLog?: boolean;
  yLog?: boolean;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const hoverRef = useRef<number>(-1);
  const [, setHoverTick] = useState(0);

  const layout = useCallback(() => {
    const canvas = ref.current;
    if (!canvas) return null;
    const pts = points
      .map(p => ({ p: p.m, xv: p.m[xKey], yv: p.m[yKey] }))
      .filter((t): t is { p: Material; xv: number; yv: number } =>
        typeof t.xv === 'number' && t.xv > 0 && typeof t.yv === 'number' && t.yv > 0);
    return { canvas, pts };
  }, [points, xKey, yKey]);

  useEffect(() => {
    const l = layout();
    if (!l) return;
    const { canvas, pts } = l;
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);

    const padL = 46, padR = 10, padT = 12, padB = 30;
    const plotW = W - padL - padR, plotH = H - padT - padB;

    const lg = (v: number) => (v > 0 ? Math.log10(v) : 0);
    const xs = pts.map(t => (xLog ? lg(t.xv) : t.xv));
    const ys = pts.map(t => (yLog ? lg(t.yv) : t.yv));
    let xMin = Math.min(...xs), xMax = Math.max(...xs);
    let yMin = Math.min(...ys), yMax = Math.max(...ys);
    if (xMax - xMin < 0.5) { xMax += 0.25; xMin -= 0.25; }
    if (yMax - yMin < 0.5) { yMax += 0.25; yMin -= 0.25; }
    const padX = (xMax - xMin) * 0.06, padY = (yMax - yMin) * 0.06;
    xMin -= padX; xMax += padX; yMin -= padY; yMax += padY;

    const px = (v: number) => padL + ((v - xMin) / (xMax - xMin)) * plotW;
    const py = (v: number) => padT + (1 - (v - yMin) / (yMax - yMin)) * plotH;

    // grid + ticks
    ctx.strokeStyle = 'rgba(148,163,184,0.12)';
    ctx.fillStyle = 'rgba(148,163,184,0.75)';
    ctx.font = '9px ui-monospace, monospace';
    ctx.lineWidth = 1;
    const decs = (lo: number, hi: number): number[] => {
      const out: number[] = [];
      for (let d = Math.ceil(lo); d <= Math.floor(hi); d++) out.push(d);
      return out;
    };
    if (xLog) {
      for (const d of decs(xMin, xMax)) {
        const x = px(d);
        ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, padT + plotH); ctx.stroke();
        ctx.fillText(fmtTick(t => Math.pow(10, t), d), x + 2, H - 16);
      }
    } else {
      const step = niceStep(xMax - xMin, 6);
      for (let v = Math.ceil(xMin / step) * step; v <= xMax; v += step) {
        const x = px(v);
        ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, padT + plotH); ctx.stroke();
        ctx.fillText(fmtNum(v), x + 2, H - 16);
      }
    }
    if (yLog) {
      for (const d of decs(yMin, yMax)) {
        const y = py(d);
        ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
        ctx.fillText(fmtTick(t => Math.pow(10, t), d), 4, y + 3);
      }
    } else {
      const step = niceStep(yMax - yMin, 5);
      for (let v = Math.ceil(yMin / step) * step; v <= yMax; v += step) {
        const y = py(v);
        ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
        ctx.fillText(fmtNum(v), 4, y + 3);
      }
    }

    // points (colour by family)
    pts.forEach((t, i) => {
      const x = px(xLog ? lg(t.xv) : t.xv);
      const y = py(yLog ? lg(t.yv) : t.yv);
      const fam = t.p.family;
      ctx.fillStyle = famColor(fam, hoverRef.current === i ? 1 : 0.75);
      ctx.beginPath();
      ctx.arc(x, y, hoverRef.current === i ? 5 : 3.2, 0, Math.PI * 2);
      ctx.fill();
      if (hoverRef.current === i) {
        ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 1.2;
        ctx.stroke();
      }
    });

    // hovered label
    if (hoverRef.current >= 0 && hoverRef.current < pts.length) {
      const t = pts[hoverRef.current];
      const x = px(xLog ? lg(t.xv) : t.xv);
      const y = py(yLog ? lg(t.yv) : t.yv);
      ctx.font = '10px ui-monospace, monospace';
      ctx.fillStyle = '#e2e8f0';
      const txt = `${t.p.name}  [${fmtNum(t.xv)}, ${fmtNum(t.yv)}]`;
      const tw = ctx.measureText(txt).width;
      const lx = Math.min(x + 8, W - padR - tw - 4), ly = Math.max(y - 8, padT + 10);
      ctx.fillText(txt, lx, ly);
    }

    // axis labels
    ctx.fillStyle = 'rgba(148,163,184,0.9)';
    ctx.font = '10px ui-monospace, monospace';
    ctx.fillText(xLabel, padL + plotW / 2 - ctx.measureText(xLabel).width / 2, H - 4);
    ctx.save();
    ctx.translate(10, padT + plotH / 2 + ctx.measureText(yLabel).width / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText(yLabel, 0, 0);
    ctx.restore();
  });

  // family legend — redraw is cheap; draw it in the same effect via layout()
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const fams = Array.from(new Set(points.map(p => p.m.family)));
    // legend handled by parent chips instead
    void fams;
  }, [points]);

  const onMouse = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const l = layout();
    if (!l) return;
    const { canvas, pts } = l;
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left, my = e.clientY - rect.top;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    const padL = 46, padR = 10, padT = 12, padB = 30;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const lg = (v: number) => (v > 0 ? Math.log10(v) : 0);
    const xs = pts.map(t => (xLog ? lg(t.xv) : t.xv));
    const ys = pts.map(t => (yLog ? lg(t.yv) : t.yv));
    let xMin = Math.min(...xs), xMax = Math.max(...xs);
    let yMin = Math.min(...ys), yMax = Math.max(...ys);
    if (xMax - xMin < 0.5) { xMax += 0.25; xMin -= 0.25; }
    if (yMax - yMin < 0.5) { yMax += 0.25; yMin -= 0.25; }
    const padX = (xMax - xMin) * 0.06, padY = (yMax - yMin) * 0.06;
    xMin -= padX; xMax += padX; yMin -= padY; yMax += padY;
    const px = (v: number) => padL + ((v - xMin) / (xMax - xMin)) * plotW;
    const py = (v: number) => padT + (1 - (v - yMin) / (yMax - yMin)) * plotH;
    let best = -1, bestD = 100; // 10px pick radius
    pts.forEach((t, i) => {
      const dx = px(xLog ? lg(t.xv) : t.xv) - mx;
      const dy = py(yLog ? lg(t.yv) : t.yv) - my;
      const d = Math.hypot(dx, dy);
      if (d < bestD) { bestD = d; best = i; }
    });
    hoverRef.current = best;
    // force redraw
    setHoverTick(t => t + 1);
  };

  return (
    <canvas
      ref={ref}
      className="h-full w-full cursor-crosshair"
      onMouseMove={onMouse}
      onMouseLeave={() => { hoverRef.current = -1; setHoverTick(t => t + 1); }}
    />
  );
}

const pKey = (_k: string) => _k; // placeholder to satisfy TS key typing
void pKey;

function fmtNum(v: number): string {
  const a = Math.abs(v);
  if (a >= 1e6 || a < 1e-2) return v.toExponential(0);
  if (a >= 100) return v.toFixed(0);
  if (a >= 10) return v.toFixed(1);
  return v.toFixed(2);
}

function fmtTick(pow10: (d: number) => number, d: number): string {
  const v = pow10(d);
  if (d >= 0 && d <= 9) return `1e${d}`;
  return fmtNum(v);
}

function niceStep(span: number, n: number): number {
  const raw = span / n;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const norm = raw / mag;
  const step = norm < 1.5 ? 1 : norm < 3.5 ? 2 : norm < 7.5 ? 5 : 10;
  return step * mag;
}

const FAMILY_COLORS: Record<string, string> = {
  Steel: '#94a3b8', Stainless: '#7dd3fc', 'Cast iron': '#64748b',
  Aluminum: '#a78bfa', Copper: '#fb923c', Nickel: '#f472b6',
  Titanium: '#facc15', Refractory: '#e879f9', Magnesium: '#86efac',
  Zinc: '#d9f99d', Lead: '#a3a3a3', Solder: '#fdba74',
  Polymer: '#34d399', Elastomer: '#6ee7b7', Ceramic: '#f87171',
  Composite: '#38bdf8',
};

function famColor(fam: string, alpha: number): string {
  const hex = FAMILY_COLORS[fam] ?? '#94a3b8';
  const r = parseInt(hex.slice(1, 3), 16), g = parseInt(hex.slice(3, 5), 16), b = parseInt(hex.slice(5, 7), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

type NumProp = 'E' | 'yield' | 'uts' | 'rho' | 'k' | 'tmax' | 'cost' | 'cte' | 'fatigue' | 'elong';

const PROPS: { key: NumProp; label: string }[] = [
  { key: 'E', label: 'Youngs E (GPa)' },
  { key: 'yield', label: 'Yield (MPa)' },
  { key: 'uts', label: 'UTS (MPa)' },
  { key: 'rho', label: 'Density (kg/m³)' },
  { key: 'k', label: 'Conductivity k (W/m·K)' },
  { key: 'tmax', label: 'Max temp (°C)' },
  { key: 'cost', label: 'Cost ($/kg)' },
  { key: 'cte', label: 'CTE (µm/m·K)' },
  { key: 'fatigue', label: 'Fatigue (MPa)' },
  { key: 'elong', label: 'Elongation (%)' },
];

const MIX_PRESETS: { label: string; comps: [string, number][] }[] = [
  { label: 'Al-SiC 20% (MMC)', comps: [['al-6061', 80], ['cer-sic', 20]] },
  { label: 'CFRP laminate', comps: [['pe-epoxy', 35], ['cf-cfrp-ud', 65]] },
  { label: 'Bronze bushing', comps: [['cu-c932', 88], ['cu-cuni', 12]] },
  { label: 'GFRP panel', comps: [['pe-epoxy', 30], ['cf-gfrp', 70]] },
  { label: 'Sn-Pb eutectic-ish', comps: [['sol-sn63', 60], ['sol-sac305', 40]] },
];

function PartPropertyRegister() {
  const [selectedId, setSelectedId] = useState('');
  const material = partRegister.entries.find(item => item.id === selectedId);
  const provenance = partRegister.propertyRegister;
  const keys = Object.keys(provenance.properties) as (keyof typeof provenance.properties)[];
  const names: Record<(typeof keys)[number], string> = {
    density_kg_m3: 'Density', youngsModulus_GPa: 'Young’s modulus', poissonsRatio: 'Poisson’s ratio',
    yieldStrength_MPa: 'Yield strength', ultimateStrength_MPa: 'Ultimate strength',
    thermalExpansion_1_K: 'Thermal expansion', thermalConductivity_W_mK: 'Thermal conductivity',
  };
  return (
    <section className={`${chip} min-h-0 overflow-auto`} aria-label="Part material register">
      <label className="block max-w-lg">
        <span className={label}>Part material reference</span>
        <select className={field} value={selectedId} onChange={event => setSelectedId(event.target.value)}>
          <option value="">Select a reference material</option>
          {partRegister.entries.map(item => <option key={item.id} value={item.id}>{item.name} ({item.id})</option>)}
        </select>
      </label>
      <p className="mt-2 text-slate-400">Reference only. Selecting a row here does not assign it to a part.</p>
      {material && (
        <>
          <p className="mt-3 text-amber-300">Unverified reference values, not supplier measurements. No documented temperature interval; do not use these values as temperature-qualified inputs.</p>
          <dl className="mt-2 grid gap-1 sm:grid-cols-[12rem_1fr]">
            <dt>Source</dt><dd>{material.source || 'Unavailable'}</dd>
            <dt>Source revision</dt><dd>{provenance.sourceRevision ?? 'Not documented'}</dd>
            <dt>Register revision</dt><dd className="break-all font-mono">{provenance.registerRevision}</dd>
            <dt>Temperature validity</dt><dd>Not documented</dd>
            <dt>Data rights</dt><dd>{provenance.rights}</dd>
            {keys.map(key => <div key={key} className="contents"><dt>{names[key]}</dt><dd>{material[key] == null ? 'Unavailable' : `${num(material[key], 10)} ${provenance.properties[key]}`}</dd></div>)}
          </dl>
        </>
      )}
    </section>
  );
}

export default function MaterialsWorkbench() {
  const [tab, setTab] = useState<'select' | 'register' | 'mix' | 'elements'>('select');

  // ---- library state ----
  const [mats, setMats] = useState<Material[]>([]);
  const [families, setFamilies] = useState<string[]>([]);
  const [libErr, setLibErr] = useState<string | null>(null);
  const [q, setQ] = useState('');
  const [selFams, setSelFams] = useState<string[]>([]);
  const [compare, setCompare] = useState<string[]>([]);

  // ---- ashby axes ----
  const [xProp, setXProp] = useState<keyof Material>('rho');
  const [yProp, setYProp] = useState<keyof Material>('E');
  const [selPt, setSelPt] = useState<Material | null>(null);

  // ---- mixer ----
  const [mixSel, setMixSel] = useState<[string, number][]>([['al-6061', 80], ['cer-sic', 20]]);
  const [mixRes, setMixRes] = useState<MixResult | null>(null);
  const [mixBusy, setMixBusy] = useState(false);
  const [mixErr, setMixErr] = useState<string | null>(null);
  const [mixQ, setMixQ] = useState('');

  // ---- elements ----
  const [elements, setElements] = useState<Element[]>([]);
  const [elQ, setElQ] = useState('');
  const [elBusy, setElBusy] = useState(false);
  const [elErr, setElErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const r = await fetch('/api/matdb/materials');
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const j = await r.json();
      setMats(j.materials);
      setFamilies(j.families);
      setCompare(['al-6061', 'steel-1045', 'ti-64']);
    } catch (e) {
      setLibErr(String(e));
    }
  }, []);

  const loadElements = useCallback(async () => {
    if (elements.length || elBusy) return;
    setElBusy(true);
    try {
      const r = await fetch('/api/matdb/elements');
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const j = await r.json();
      setElements(j.elements);
    } catch (e) {
      setElErr(String(e));
    } finally {
      setElBusy(false);
    }
  }, [elements.length, elBusy]);

  useEffect(() => { load(); }, [load]);

  const filtered = useMemo(() => {
    const qq = q.trim().toLowerCase();
    return mats.filter(m => {
      if (selFams.length && !selFams.includes(m.family)) return false;
      if (!qq) return true;
      return (
        m.name.toLowerCase().includes(qq) ||
        m.family.toLowerCase().includes(qq) ||
        m.cls.toLowerCase().includes(qq) ||
        m.id.toLowerCase().includes(qq) ||
        m.apps.toLowerCase().includes(qq) ||
        m.notes.toLowerCase().includes(qq)
      );
    });
  }, [mats, q, selFams]);

  const chartPts: Pt[] = useMemo(
    () => filtered.map(m => ({ m })),
    [filtered],
  );

  const runMix = useCallback(async () => {
    setMixBusy(true);
    setMixErr(null);
    try {
      const r = await fetch('/api/matdb/mix', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          components: mixSel.map(([id, w]) => ({ id, weight_pct: w })),
        }),
      });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
      setMixRes(j as MixResult);
    } catch (e) {
      setMixErr(String(e));
    } finally {
      setMixBusy(false);
    }
  }, [mixSel]);

  const toggleFam = (f: string) =>
    setSelFams(prev => prev.includes(f) ? prev.filter(x => x !== f) : [...prev, f]);

  const toggleCompare = (id: string) =>
    setCompare(prev =>
      prev.includes(id) ? prev.filter(x => x !== id) : prev.length >= 5 ? [...prev.slice(1), id] : [...prev, id],
    );

  const compareMats = compare
    .map(id => mats.find(m => m.id === id))
    .filter((m): m is Material => Boolean(m));

  const mixOptions = useMemo(() => {
    const qq = mixQ.trim().toLowerCase();
    if (!qq) return mats;
    return mats.filter(m => m.name.toLowerCase().includes(qq) || m.family.toLowerCase().includes(qq) || m.id.includes(qq));
  }, [mats, mixQ]);

  const elFiltered = useMemo(() => {
    const qq = elQ.trim().toLowerCase();
    if (!qq) return elements;
    return elements.filter(e =>
      e.name.toLowerCase().includes(qq) || e.symbol.toLowerCase().includes(qq) ||
      String(e.z) === qq || (e.series && e.series.toLowerCase().includes(qq)));
  }, [elements, elQ]);

  const xPropDef = PROPS.find(p => p.key === xProp) ?? PROPS[0];
  const yPropDef = PROPS.find(p => p.key === yProp) ?? PROPS[1];

  return (
    <div className="flex h-full flex-col gap-3 overflow-hidden p-4">
      {/* header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold tracking-wide text-slate-100">MATERIALS LAB</h1>
          <p className="text-[11px] text-slate-400">
            88-material engineering library · rule-of-mixtures estimates · Mendeleev element sheet
          </p>
        </div>
        <div className="flex gap-1 rounded-lg border border-white/10 bg-black/30 p-1">
          {([['select', 'SELECT'], ['register', 'PART REGISTER'], ['mix', 'MIXER'], ['elements', 'ELEMENTS']] as const).map(([id, lbl]) => (
            <button
              key={id}
              onClick={() => { setTab(id); if (id === 'elements') loadElements(); }}
              className={`rounded px-3 py-1 text-[11px] tracking-wider ${
                tab === id ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      {libErr && tab !== 'register' && (
        <div className="rounded border border-red-500/30 bg-red-500/10 p-2 text-[12px] text-red-300">
          Library load failed: {libErr}
        </div>
      )}

      {tab === 'register' && <PartPropertyRegister />}

      {/* ---------------- SELECT TAB ---------------- */}
      {tab === 'select' && (
        <div className="grid min-h-0 flex-1 grid-cols-[340px_1fr] gap-3">
          {/* left: list */}
          <div className="flex min-h-0 flex-col gap-2">
            <div className={chip}>
              <input
                value={q}
                onChange={e => setQ(e.target.value)}
                placeholder="Search name / family / application…"
                className={field}
              />
              <div className="mt-2 flex flex-wrap gap-1">
                {families.map(f => (
                  <button
                    key={f}
                    onClick={() => toggleFam(f)}
                    className={`rounded border px-1.5 py-0.5 text-[10px] ${
                      selFams.includes(f)
                        ? 'border-cyan-400/50 bg-cyan-500/15 text-cyan-200'
                        : 'border-white/10 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {f}
                  </button>
                ))}
                {selFams.length > 0 && (
                  <button onClick={() => setSelFams([])} className="px-1 text-[10px] text-rose-300">clear</button>
                )}
              </div>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto rounded-lg border border-white/10 bg-black/20">
              {filtered.map(m => (
                <div
                  key={m.id}
                  className={`flex cursor-pointer items-center justify-between border-b border-white/5 px-2 py-1.5 text-[12px] hover:bg-white/5 ${
                    selPt?.id === m.id ? 'bg-cyan-500/10' : ''
                  }`}
                  onClick={() => setSelPt(m)}
                >
                  <div className="min-w-0">
                    <div className="truncate text-slate-200">{m.name}</div>
                    <div className="truncate text-[10px] text-slate-500">
                      {m.family} · E {num(m.E, 0)} GPa · ρ {num(m.rho, 0)} · {num(m.cost, 1)} $/kg
                    </div>
                  </div>
                  <button
                    onClick={e => { e.stopPropagation(); toggleCompare(m.id); }}
                    className={`ml-2 shrink-0 rounded border px-1.5 py-0.5 text-[10px] ${
                      compare.includes(m.id)
                        ? 'border-amber-400/50 bg-amber-500/15 text-amber-200'
                        : 'border-white/10 text-slate-500 hover:text-slate-300'
                    }`}
                    title="Add to compare (max 5)"
                  >
                    ⇄
                  </button>
                </div>
              ))}
              {filtered.length === 0 && (
                <div className="p-3 text-[12px] text-slate-500">No materials match.</div>
              )}
            </div>
            {compareMats.length > 0 && (
              <div className={`${chip} max-h-52 overflow-y-auto`}>
                <div className={`${label} mb-1`}>Compare ({compareMats.length}/5)</div>
                <table className="w-full text-[11px]">
                  <thead>
                    <tr className="text-slate-500">
                      <th className="text-left font-normal">Property</th>
                      {compareMats.map(m => (
                        <th key={m.id} className="max-w-24 truncate px-1 text-left font-normal text-slate-300" title={m.name}>
                          {m.name.split(' ')[0]}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {PROPS.map(p => (
                      <tr key={p.key} className="border-t border-white/5">
                        <td className="py-0.5 text-slate-500">{p.label.split(' (')[0]}</td>
                        {compareMats.map(m => (
                          <td key={m.id} className="px-1 py-0.5 text-slate-200">
                            {num(m[p.key] as number | null, 1)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* right: chart + detail */}
          <div className="flex min-h-0 flex-col gap-3">
            <div className={`${chip} flex flex-wrap items-center gap-3`}>
              <div>
                <div className={label}>X axis</div>
                <select value={xProp} onChange={e => setXProp(e.target.value as NumProp)} className={field + ' w-48'}>
                  {PROPS.map(p => <option key={p.key} value={p.key}>{p.label}</option>)}
                </select>
              </div>
              <div>
                <div className={label}>Y axis</div>
                <select value={yProp} onChange={e => setYProp(e.target.value as NumProp)} className={field + ' w-48'}>
                  {PROPS.map(p => <option key={p.key} value={p.key}>{p.label}</option>)}
                </select>
              </div>
              <div className="flex-1 text-[11px] text-slate-500">
                {filtered.length} materials plotted · hover for labels · click a point (or row) for details
              </div>
            </div>
            <div className="min-h-0 flex-1 rounded-lg border border-white/10 bg-black/20 p-1">
              <AshbyCanvas
                points={chartPts}
                xKey={xProp}
                yKey={yProp}
                xLabel={xPropDef.label}
                yLabel={yPropDef.label}
              />
            </div>
            {selPt && (
              <div className={`${chip} shrink-0`}>
                <div className="flex items-baseline justify-between">
                  <div className="text-[13px] font-semibold text-slate-100">{selPt.name}</div>
                  <div className="text-[11px] text-slate-500">{selPt.id} · {selPt.family} · {selPt.cls}</div>
                </div>
                <div className="mt-1 grid grid-cols-5 gap-2 text-[11px]">
                  <div><span className={label}>E</span><div className="text-slate-200">{num(selPt.E, 1)} GPa</div></div>
                  <div><span className={label}>Yield</span><div className="text-slate-200">{num(selPt.yield, 0)} MPa</div></div>
                  <div><span className={label}>UTS</span><div className="text-slate-200">{num(selPt.uts, 0)} MPa</div></div>
                  <div><span className={label}>ρ</span><div className="text-slate-200">{num(selPt.rho, 0)} kg/m³</div></div>
                  <div><span className={label}>ν</span><div className="text-slate-200">{num(selPt.nu, 2)}</div></div>
                  <div><span className={label}>k</span><div className="text-slate-200">{num(selPt.k, 1)} W/m·K</div></div>
                  <div><span className={label}>CTE</span><div className="text-slate-200">{num(selPt.cte, 1)} µm/m·K</div></div>
                  <div><span className={label}>cp</span><div className="text-slate-200">{num(selPt.cp, 0)} J/kg·K</div></div>
                  <div><span className={label}>T-max</span><div className="text-slate-200">{num(selPt.tmax, 0)} °C</div></div>
                  <div><span className={label}>Cost</span><div className="text-slate-200">{num(selPt.cost, 2)} $/kg</div></div>
                </div>
                <div className="mt-1 text-[11px] text-slate-400"><span className={label}>Notes:</span> {selPt.notes}</div>
                <div className="text-[11px] text-slate-400"><span className={label}>Typical apps:</span> {selPt.apps}</div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ---------------- MIXER TAB ---------------- */}
      {tab === 'mix' && (
        <div className="grid min-h-0 flex-1 grid-cols-[360px_1fr] gap-3">
          <div className="flex min-h-0 flex-col gap-2">
            <div className={`${chip} shrink-0`}>
              <div className={`${label} mb-1`}>Presets</div>
              <div className="flex flex-wrap gap-1">
                {MIX_PRESETS.map(p => (
                  <button
                    key={p.label}
                    onClick={() => setMixSel(p.comps.map(([id, w]) => [id, w] as [string, number]))}
                    className="rounded border border-white/10 px-1.5 py-0.5 text-[10px] text-slate-300 hover:border-cyan-400/40 hover:text-cyan-200"
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>
            <div className={chip}>
              <input value={mixQ} onChange={e => setMixQ(e.target.value)} placeholder="Search material to add…" className={field} />
              <div className="mt-2 max-h-32 overflow-y-auto rounded border border-white/5">
                {mixOptions.slice(0, 40).map(m => (
                  <button
                    key={m.id}
                    onClick={() => setMixSel(prev => [...prev, [m.id, 0] as [string, number]])}
                    className="flex w-full justify-between px-2 py-0.5 text-left text-[11px] text-slate-300 hover:bg-white/5"
                  >
                    <span className="truncate">{m.name}</span>
                    <span className="ml-2 shrink-0 text-slate-500">+ add</span>
                  </button>
                ))}
              </div>
            </div>
            <div className={`${chip} min-h-0 flex-1 overflow-y-auto`}>
              <div className={`${label} mb-1`}>Blend ({mixSel.length} components)</div>
              {mixSel.map(([id, w], i) => {
                const m = mats.find(x => x.id === id);
                return (
                  <div key={`${id}-${i}`} className="mb-1 flex items-center gap-2">
                    <span className="min-w-0 flex-1 truncate text-[11px] text-slate-300" title={m?.name}>
                      {m ? m.name : id}
                    </span>
                    <input
                      type="number"
                      min={0}
                      max={100}
                      value={w}
                      onChange={e => setMixSel(prev => prev.map((c, j) => j === i ? [c[0], Number(e.target.value)] as [string, number] : c))}
                      className="w-16 rounded border border-white/10 bg-black/40 px-1 py-0.5 text-right text-[11px] text-slate-100"
                    />
                    <span className="text-[10px] text-slate-500">%</span>
                    <button
                      onClick={() => setMixSel(prev => prev.filter((_, j) => j !== i))}
                      className="text-[11px] text-rose-400 hover:text-rose-300"
                    >
                      ✕
                    </button>
                  </div>
                );
              })}
              <button
                onClick={runMix}
                disabled={mixBusy || mixSel.length === 0}
                className="mt-2 w-full rounded bg-cyan-500/20 py-1.5 text-[12px] text-cyan-200 hover:bg-cyan-500/30 disabled:opacity-40"
              >
                {mixBusy ? 'Blending…' : '▶ Blend'}
              </button>
              <div className="mt-1 text-center text-[10px] text-slate-500">
                Σ = {num(mixSel.reduce((s, c) => s + (c[1] || 0), 0), 1)}% (auto-normalized)
              </div>
            </div>
          </div>

          <div className="min-h-0 overflow-y-auto rounded-lg border border-white/10 bg-black/20 p-3">
            {mixErr && <div className="mb-2 rounded border border-red-500/30 bg-red-500/10 p-2 text-[12px] text-red-300">{mixErr}</div>}
            {!mixRes && !mixErr && (
              <div className="p-6 text-center text-[12px] text-slate-500">
                Pick components and press Blend — Voigt/Reuss modulus bounds, Wiener transport bounds,
                weakest-link T-max, and cost roll-up.
              </div>
            )}
            {mixRes && (
              <div>
                <div className="mb-2 text-[12px] text-slate-300">
                  {mixRes.components.map(c => `${c.name} ${c.weight_pct}%`).join(' + ')}
                </div>
                <div className="grid grid-cols-2 gap-2 xl:grid-cols-3">
                  {mixRes.outputs.map(o => (
                    <div key={o.label} className="rounded-lg border border-white/10 bg-white/[0.02] p-2">
                      <div className={label}>{o.label}</div>
                      <div className="text-[15px] text-slate-100">
                        {num(o.value, 2)} <span className="text-[11px] text-slate-500">{o.unit}</span>
                      </div>
                      {o.note && <div className="text-[10px] text-slate-500">{o.note}</div>}
                    </div>
                  ))}
                </div>
                {mixRes.notes.length > 0 && (
                  <div className="mt-3 space-y-1">
                    {mixRes.notes.map((n, i) => (
                      <div key={i} className="rounded border border-amber-500/20 bg-amber-500/5 px-2 py-1 text-[11px] text-amber-200/90">
                        ⚠ {n}
                      </div>
                    ))}
                  </div>
                )}
                <div className="mt-3 text-[10px] text-slate-600">source: {mixRes.source}</div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ---------------- ELEMENTS TAB ---------------- */}
      {tab === 'elements' && (
        <div className="flex min-h-0 flex-1 flex-col gap-2">
          <div className={`${chip} flex shrink-0 items-center gap-3`}>
            <input
              value={elQ}
              onChange={e => setElQ(e.target.value)}
              placeholder="Search element (Fe / iron / 26 / lanthanide)…"
              className={field + ' max-w-md'}
            />
            <div className="text-[11px] text-slate-500">
              {elBusy ? 'Loading periodic sheet…' : `${elFiltered.length} elements · Mendeleev (MIT) · Z 1–94`}
            </div>
            {elErr && <div className="text-[11px] text-red-300">{elErr}</div>}
          </div>
          <div className="min-h-0 flex-1 overflow-auto rounded-lg border border-white/10 bg-black/20">
            <table className="w-full text-[11px]">
              <thead className="sticky top-0 bg-[#0b1220]">
                <tr className="text-left text-slate-500">
                  <th className="px-2 py-1.5 font-normal">Z</th>
                  <th className="px-2 py-1.5 font-normal">El</th>
                  <th className="px-2 py-1.5 font-normal">Name</th>
                  <th className="px-2 py-1.5 font-normal">Series</th>
                  <th className="px-2 py-1.5 text-right font-normal">ρ (g/cm³)</th>
                  <th className="px-2 py-1.5 text-right font-normal">T melt (K)</th>
                  <th className="px-2 py-1.5 text-right font-normal">T boil (K)</th>
                  <th className="px-2 py-1.5 text-right font-normal">k (W/m·K)</th>
                  <th className="px-2 py-1.5 text-right font-normal">χ Pauling</th>
                  <th className="px-2 py-1.5 text-right font-normal">$ / kg</th>
                  <th className="px-2 py-1.5 font-normal">Top producers</th>
                </tr>
              </thead>
              <tbody>
                {elFiltered.map(e => (
                  <tr key={e.z} className="border-t border-white/5 text-slate-200 hover:bg-white/5">
                    <td className="px-2 py-1 text-slate-500">{e.z}</td>
                    <td className="px-2 py-1 font-semibold text-cyan-300">{e.symbol}</td>
                    <td className="px-2 py-1">{e.name}</td>
                    <td className="px-2 py-1 text-slate-400">{e.series} · {e.block}-block</td>
                    <td className="px-2 py-1 text-right">{num(e.density_g_cm3, 2)}</td>
                    <td className="px-2 py-1 text-right">{num(e.melting_k, 0)}</td>
                    <td className="px-2 py-1 text-right">{num(e.boiling_k, 0)}</td>
                    <td className="px-2 py-1 text-right">{num(e.thermal_cond_w_mk, 1)}</td>
                    <td className="px-2 py-1 text-right">{num(e.electronegativity, 2)}</td>
                    <td className="px-2 py-1 text-right">{num(e.price_per_kg, 2)}</td>
                    <td className="max-w-52 truncate px-2 py-1 text-slate-500" title={e.top_3_producers || ''}>
                      {e.top_3_producers}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}