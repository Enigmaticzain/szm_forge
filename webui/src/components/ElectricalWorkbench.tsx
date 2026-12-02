/**
 * ElectricalWorkbench — real electrical engineering workbench for SZM Forge.
 *
 * Backed by /api/electrical/* (ai_service):
 *   - 25-calculator schema registry (Ohm, dividers, bridges, LED/Zener,
 *     IEC 60062 colour codes, ASTM B258 AWG, RC/555/LC timing, three-phase,
 *     motors, batteries, rectifier ripple, transformers, skin depth, dB,
 *     Δ-Y, op-amp gain, current-sense shunts)
 *   - Circuit solver: SPICE netlist → DC operating point (numpy MNA),
 *     transfer function H(s), Bode sweep, pole/ζ/Q (lcapy + sympy)
 *   - RF lab: lumped two-port ABCD → S-parameters, VSWR (scikit-rf)
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

// ---------------------------------------------------------------------------
// Types (mirror of the backend registry schema)
// ---------------------------------------------------------------------------

interface InputSpec {
  key: string;
  label: string;
  unit: string;
  type: 'number' | 'select';
  default?: number | string | null;
  options?: { value: string; label: string }[];
}

interface CalculatorMeta {
  id: string;
  name: string;
  category: string;
  description: string;
  formula?: string;
  source?: string;
  inputs: InputSpec[];
}

interface SolveOutput {
  label: string;
  value: number | string | null;
  unit: string;
  note?: string;
}

interface SolveResult {
  status: string;
  calculator: string;
  name: string;
  outputs: SolveOutput[];
  notes: string[];
  formula?: string;
  source?: string;
}

interface PoleInfo {
  real: number;
  imag: number;
  f_hz: number;
  zeta?: number | null;
  q?: number | null;
  note?: string;
}

interface CircuitResult {
  status: string;
  engine_used: string;
  node_voltages: Record<string, number>;
  currents: Record<string, number>;
  power_dissipation: Record<string, number>;
  transfer_function: string | null;
  poles: PoleInfo[];
  bode: {
    f_hz: number[];
    mag_db: number[];
    phase_deg: number[];
    dc_gain?: number;
  } | null;
}

interface RFResult {
  status: string;
  engine_used: string;
  topology: string;
  topology_label: string;
  z0_ohm: number;
  summary: Record<string, number | null>;
  frequency_hz: number[];
  s21_db: (number | null)[];
  s11_db: (number | null)[];
  vswr: (number | null)[];
  s11_complex: [number, number][];
}

interface Preset {
  label: string;
  netlist: string;
  in_plus?: string;
  in_minus?: string;
  out_plus?: string;
  out_minus?: string;
  f_start?: number;
  f_stop?: number;
  note?: string;
}

interface RFTopology {
  label: string;
  kind: string;
  desc: string;
}

const chip =
  'rounded-lg border border-white/10 bg-white/[0.03] p-2.5 text-[12px] text-slate-200';
const field =
  'mt-0.5 w-full rounded border border-white/10 bg-black/40 px-2 py-1 text-[12px] text-slate-100 outline-none focus:border-cyan-400/60';
const label = 'text-[10px] uppercase tracking-wide text-slate-400';

const fmtHz = (f: number): string => {
  if (f >= 1e9) return `${(f / 1e9).toFixed(f >= 1e10 ? 0 : 2)} GHz`;
  if (f >= 1e6) return `${(f / 1e6).toFixed(f >= 1e8 ? 0 : 2)} MHz`;
  if (f >= 1e3) return `${(f / 1e3).toFixed(f >= 1e5 ? 0 : 2)} kHz`;
  return `${f.toFixed(f >= 10 ? 0 : 2)} Hz`;
};

// ---------------------------------------------------------------------------
// Bode plot canvas (log-f, magnitude dB + phase)
// ---------------------------------------------------------------------------

function BodeCanvas({
  f, mag, phase, magLabel = 'dB', phaseLabel = 'deg',
}: {
  f: number[];
  mag: (number | null)[];
  phase?: (number | null)[];
  magLabel?: string;
  phaseLabel?: string;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !f.length) return;
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);

    const padL = 42, padR = 8, padT = 10, padB = 22;
    const splitPhase = phase && phase.some(v => v !== null && v !== 0);
    const plotH = splitPhase ? (H - padT - padB) * 0.62 : H - padT - padB;
    const phaseH = splitPhase ? (H - padT - padB) * 0.38 - 6 : 0;
    const phaseTop = padT + plotH + 6;

    const lf = f.map(v => Math.log10(Math.max(v, 1e-9)));
    const fMin = Math.min(...lf), fMax = Math.max(...lf);
    const px = (i: number) => padL + ((lf[i] - fMin) / (fMax - fMin || 1)) * (W - padL - padR);

    const magVals = mag.filter((v): v is number => v !== null && isFinite(v));
    let mMin = magVals.length ? Math.min(...magVals) : -100;
    let mMax = magVals.length ? Math.max(...magVals) : 0;
    mMin = Math.max(mMin, mMax - 140);
    if (mMax - mMin < 20) { mMax += 10; mMin -= 10; }
    const my = (v: number) => padT + (1 - (v - mMin) / (mMax - mMin || 1)) * plotH;

    // grid: decades + 3 dB steps
    ctx.strokeStyle = 'rgba(148,163,184,0.12)';
    ctx.fillStyle = 'rgba(148,163,184,0.75)';
    ctx.font = '9px ui-monospace, monospace';
    ctx.lineWidth = 1;
    for (let d = Math.ceil(fMin); d <= Math.floor(fMax); d++) {
      const x = padL + ((d - fMin) / (fMax - fMin || 1)) * (W - padL - padR);
      ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, padT + plotH); ctx.stroke();
      const lab = d >= 9 ? `10${'0'.repeat(d - 9)}` : `10^${d}`;
      ctx.fillText(d >= 0 && d <= 12 ? `1e${d}` : lab, x + 2, H - 8);
    }
    const step = (mMax - mMin) > 80 ? 20 : 10;
    for (let v = Math.ceil(mMin / step) * step; v <= mMax; v += step) {
      const y = my(v);
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
      ctx.fillText(`${v}`, 6, y + 3);
    }
    // 0 dB line
    if (mMin < 0 && mMax > 0) {
      ctx.strokeStyle = 'rgba(34,211,238,0.35)';
      ctx.beginPath(); ctx.moveTo(padL, my(0)); ctx.lineTo(W - padR, my(0)); ctx.stroke();
    }

    const trace = (vals: (number | null)[], yFn: (v: number) => number, color: string) => {
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      let started = false;
      vals.forEach((v, i) => {
        if (v === null || !isFinite(v)) { started = false; return; }
        const x = px(i), y = yFn(v);
        if (!started) { ctx.moveTo(x, y); started = true; }
        else ctx.lineTo(x, y);
      });
      ctx.stroke();
    };

    trace(mag, my, '#22d3ee');
    if (splitPhase && phase) {
      const phVals = phase.filter((v): v is number => v !== null && isFinite(v));
      let pMin = phVals.length ? Math.min(...phVals) : -180;
      let pMax = phVals.length ? Math.max(...phVals) : 0;
      if (pMax - pMin < 30) { const mid = (pMax + pMin) / 2; pMin = mid - 15; pMax = mid + 15; }
      const py = (v: number) => phaseTop + (1 - (v - pMin) / (pMax - pMin || 1)) * phaseH;
      ctx.strokeStyle = 'rgba(148,163,184,0.12)';
      ctx.strokeRect(padL, phaseTop, W - padL - padR, phaseH);
      trace(phase, py, '#fbbf24');
      ctx.fillStyle = 'rgba(148,163,184,0.75)';
      ctx.fillText(phaseLabel, 6, phaseTop + 10);
    }
    ctx.fillStyle = 'rgba(34,211,238,0.9)';
    ctx.fillText(magLabel, 6, padT + 8);
  }, [f, mag, phase, magLabel, phaseLabel]);

  return <canvas ref={ref} className="h-52 w-full" />;
}

// ---------------------------------------------------------------------------
// Smith chart canvas
// ---------------------------------------------------------------------------

function SmithCanvas({ pts }: { pts: [number, number][] }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);

    const R = Math.min(W, H) / 2 - 10;
    const cx = W / 2, cy = H / 2;
    // Γ → canvas
    const gx = (re: number) => cx + re * R;
    const gy = (im: number) => cy - im * R;

    // constant-resistance circles
    ctx.lineWidth = 1;
    for (const r of [0.2, 0.5, 1, 2, 5]) {
      const c = r / (1 + r), rad = 1 / (1 + r);
      ctx.strokeStyle = r === 1 ? 'rgba(148,163,184,0.4)' : 'rgba(148,163,184,0.15)';
      ctx.beginPath(); ctx.arc(gx(c), cy, rad * R, 0, 2 * Math.PI); ctx.stroke();
    }
    // constant-reactance arcs (centres at (1, ±1/x), radius 1/|x|; only the
    // half inside |Γ| ≤ 1 is drawn — clip via the unit circle)
    ctx.save();
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, 2 * Math.PI); ctx.clip();
    for (const x of [0.5, 1, 2]) {
      for (const sign of [1, -1]) {
        const ccy = sign / x, rad = 1 / Math.abs(x);
        ctx.strokeStyle = 'rgba(148,163,184,0.12)';
        ctx.beginPath();
        ctx.arc(gx(1), gy(ccy), rad * R, 0, 2 * Math.PI);
        ctx.stroke();
      }
    }
    ctx.restore();
    // outer unit circle + real axis
    ctx.strokeStyle = 'rgba(34,211,238,0.5)';
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, 2 * Math.PI); ctx.stroke();
    ctx.strokeStyle = 'rgba(148,163,184,0.3)';
    ctx.beginPath(); ctx.moveTo(cx - R, cy); ctx.lineTo(cx + R, cy); ctx.stroke();

    // trace
    if (pts.length > 1) {
      ctx.lineWidth = 1.8;
      for (let i = 1; i < pts.length; i++) {
        const t = i / pts.length;
        ctx.strokeStyle = `rgba(${Math.round(34 + t * 217)}, ${Math.round(211 - t * 20)}, ${Math.round(238 - t * 200)}, 0.9)`;
        ctx.beginPath();
        ctx.moveTo(gx(pts[i - 1][0]), gy(pts[i - 1][1]));
        ctx.lineTo(gx(pts[i][0]), gy(pts[i][1]));
        ctx.stroke();
      }
      // start/end markers
      ctx.fillStyle = '#22d3ee';
      ctx.beginPath(); ctx.arc(gx(pts[0][0]), gy(pts[0][1]), 3, 0, 2 * Math.PI); ctx.fill();
      ctx.fillStyle = '#fbbf24';
      ctx.beginPath(); ctx.arc(gx(pts[pts.length - 1][0]), gy(pts[pts.length - 1][1]), 3, 0, 2 * Math.PI); ctx.fill();
    }
    ctx.fillStyle = 'rgba(148,163,184,0.8)';
    ctx.font = '9px ui-monospace, monospace';
    ctx.fillText('Smith · Z₀ ref', 8, 12);
  }, [pts]);
  return <canvas ref={ref} className="h-56 w-full" />;
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function ElectricalWorkbench() {
  const [tab, setTab] = useState<'calc' | 'circuit' | 'rf'>('calc');

  // ---- calculators ----
  const [categories, setCategories] = useState<Record<string, CalculatorMeta[]>>({});
  const [calcId, setCalcId] = useState<string>('');
  const [params, setParams] = useState<Record<string, unknown>>({});
  const [result, setResult] = useState<SolveResult | null>(null);
  const [calcBusy, setCalcBusy] = useState(false);
  const [calcErr, setCalcErr] = useState<string | null>(null);

  // ---- circuit ----
  const [presets, setPresets] = useState<Record<string, Preset>>({});
  const [netlist, setNetlist] = useState('V1 1 0 dc 10\nR1 1 2 100\nR2 2 0 400');
  const [inPlus, setInPlus] = useState('1');
  const [inMinus, setInMinus] = useState('0');
  const [outPlus, setOutPlus] = useState('2');
  const [outMinus, setOutMinus] = useState('0');
  const [fStart, setFStart] = useState(10);
  const [fStop, setFStop] = useState(1e6);
  const [circuitRes, setCircuitRes] = useState<CircuitResult | null>(null);
  const [circuitBusy, setCircuitBusy] = useState(false);
  const [circuitErr, setCircuitErr] = useState<string | null>(null);

  // ---- RF ----
  const [rfTopos, setRfTopos] = useState<Record<string, RFTopology>>({});
  const [rfDefaults, setRfDefaults] = useState<Record<string, Record<string, number>>>({});
  const [topo, setTopo] = useState('lp_T');
  const [z0, setZ0] = useState(50);
  const [lNH, setLNH] = useState(47);
  const [cPF, setCPF] = useState(220);
  const [attDb, setAttDb] = useState(20);
  const [rfFStart, setRfFStart] = useState(1e6);
  const [rfFStop, setRfFStop] = useState(1e9);
  const [rfRes, setRfRes] = useState<RFResult | null>(null);
  const [rfBusy, setRfBusy] = useState(false);
  const [rfErr, setRfErr] = useState<string | null>(null);

  const post = useCallback(async (url: string, body: unknown) => {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body),
    });
    const j = await res.json().catch(() => null);
    if (!res.ok) throw new Error(j?.detail ? String(j.detail) : `HTTP ${res.status}`);
    return j;
  }, []);

  // initial loads
  useEffect(() => {
    fetch('/api/electrical/calculators')
      .then(r => r.json())
      .then(j => {
        const cats = (j.categories || {}) as Record<string, CalculatorMeta[]>;
        setCategories(cats);
        const lists = Object.values(cats);
        const first = lists.length && lists[0].length ? lists[0][0] : undefined;
        if (first) {
          setCalcId(first.id);
          setParams(Object.fromEntries(first.inputs.map((i: InputSpec) => [i.key, i.default ?? ''])));
        }
      })
      .catch(() => setCalcErr('calculators endpoint unavailable'));
    fetch('/api/electrical/presets')
      .then(r => r.json())
      .then(j => {
        setPresets(j.circuits || {});
        setRfTopos(j.rf_topologies || {});
        setRfDefaults(j.rf_defaults || {});
      })
      .catch(() => {});
  }, []);

  const selectCalc = (meta: CalculatorMeta) => {
    setCalcId(meta.id);
    setResult(null);
    setCalcErr(null);
    setParams(Object.fromEntries(meta.inputs.map(i => [i.key, i.default ?? ''])));
  };

  const runCalc = async () => {
    setCalcBusy(true);
    setCalcErr(null);
    try {
      const j = await post('/api/electrical/solve', { id: calcId, params });
      setResult(j);
    } catch (e) {
      setResult(null);
      setCalcErr(e instanceof Error ? e.message : String(e));
    } finally {
      setCalcBusy(false);
    }
  };

  const applyPreset = (key: string) => {
    const p = presets[key];
    if (!p) return;
    setNetlist(p.netlist);
    setInPlus(p.in_plus ?? '1');
    setInMinus(p.in_minus ?? '0');
    setOutPlus(p.out_plus ?? '');
    setOutMinus(p.out_minus ?? '0');
    if (p.f_start) setFStart(p.f_start);
    if (p.f_stop) setFStop(p.f_stop);
    setCircuitErr(null);
  };

  const runCircuit = async () => {
    setCircuitBusy(true);
    setCircuitErr(null);
    try {
      const j = await post('/api/electrical/circuit', {
        netlist,
        in_plus: inPlus, in_minus: inMinus,
        out_plus: outPlus, out_minus: outMinus,
        f_start: fStart, f_stop: fStop, points: 161,
      });
      setCircuitRes(j);
    } catch (e) {
      setCircuitRes(null);
      setCircuitErr(e instanceof Error ? e.message : String(e));
    } finally {
      setCircuitBusy(false);
    }
  };

  const applyTopoDefaults = (t: string) => {
    setTopo(t);
    setRfErr(null);
    const d = rfDefaults[t];
    if (!d) return;
    if (d.L_nH !== undefined) setLNH(d.L_nH);
    if (d.C_pF !== undefined) setCPF(d.C_pF);
    if (d.att_db !== undefined) setAttDb(d.att_db);
    if (d.f_start_hz !== undefined) setRfFStart(d.f_start_hz);
    if (d.f_stop_hz !== undefined) setRfFStop(d.f_stop_hz);
  };

  const runRF = async () => {
    setRfBusy(true);
    setRfErr(null);
    try {
      const j = await post('/api/electrical/rf', {
        topology: topo, z0,
        L_nH: lNH, C_pF: cPF, att_db: attDb,
        f_start_hz: rfFStart, f_stop_hz: rfFStop, points: 201,
      });
      setRfRes(j);
    } catch (e) {
      setRfRes(null);
      setRfErr(e instanceof Error ? e.message : String(e));
    } finally {
      setRfBusy(false);
    }
  };

  const calcMeta: CalculatorMeta | undefined = useMemo(() => {
    for (const list of Object.values(categories)) {
      const m = list.find(c => c.id === calcId);
      if (m) return m;
    }
    return undefined;
  }, [categories, calcId]);

  const isFilter = rfTopos[topo] && (rfTopos[topo].kind === 'filter');
  const isPad = rfTopos[topo] && rfTopos[topo].kind === 'pad';

  return (
    <div className="flex h-full flex-col bg-[#0a0e14] text-slate-200">
      {/* header + tabs */}
      <div className="flex items-center gap-3 border-b border-white/10 px-4 py-2">
        <h1 className="text-[14px] font-bold tracking-wide text-cyan-300">⚡ ELECTRICAL WORKBENCH</h1>
        <div className="ml-2 flex gap-1">
          {([['calc', 'CALCULATORS'], ['circuit', 'CIRCUIT SOLVER'], ['rf', 'RF LAB']] as const).map(([id, lab]) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`rounded px-3 py-1 text-[11px] font-semibold ${
                tab === id ? 'bg-cyan-500/25 text-cyan-100' : 'bg-slate-800/60 text-slate-400 hover:bg-slate-700/60'
              }`}
            >
              {lab}
            </button>
          ))}
        </div>
        <div className="ml-auto text-[10px] text-slate-500">
          lcapy MNA · sympy Bode · scikit-rf ABCD→S · IEC 60062 · ASTM B258
        </div>
      </div>

      {/* ---------------- CALCULATORS ---------------- */}
      {tab === 'calc' && (
        <div className="flex min-h-0 flex-1">
          <div className="w-64 shrink-0 overflow-y-auto border-r border-white/10 p-2">
            {Object.entries(categories).map(([cat, list]) => (
              <div key={cat} className="mb-2">
                <div className={`${label} mb-1 px-1`}>{cat}</div>
                {list.map(m => (
                  <button
                    key={m.id}
                    onClick={() => selectCalc(m)}
                    className={`mb-0.5 block w-full rounded px-2 py-1 text-left text-[11px] ${
                      calcId === m.id ? 'bg-cyan-500/20 text-cyan-100' : 'text-slate-300 hover:bg-slate-800/60'
                    }`}
                  >
                    {m.name}
                  </button>
                ))}
              </div>
            ))}
            {!Object.keys(categories).length && (
              <div className="p-2 text-[11px] text-slate-500">Loading registry…</div>
            )}
          </div>
          <div className="min-w-0 flex-1 overflow-y-auto p-4">
            {calcMeta && (
              <div className="mx-auto max-w-2xl">
                <div className="mb-1 text-[15px] font-semibold text-cyan-200">{calcMeta.name}</div>
                <div className="mb-1 text-[12px] text-slate-400">{calcMeta.description}</div>
                {calcMeta.formula && (
                  <div className="mb-3 rounded bg-black/40 px-2 py-1 font-mono text-[11px] text-amber-200">
                    {calcMeta.formula}
                  </div>
                )}
                <div className="mb-3 grid grid-cols-2 gap-2">
                  {calcMeta.inputs.map(inp => (
                    <div key={inp.key}>
                      <div className={label}>
                        {inp.label}{inp.unit ? ` (${inp.unit})` : ''}
                      </div>
                      {inp.type === 'select' ? (
                        <select
                          className={field}
                          value={String(params[inp.key] ?? '')}
                          onChange={e => setParams({ ...params, [inp.key]: e.target.value })}
                        >
                          {(inp.options || []).map(o => (
                            <option key={o.value} value={o.value}>{o.label}</option>
                          ))}
                        </select>
                      ) : (
                        <input
                          type="number"
                          step="any"
                          className={field}
                          value={String(params[inp.key] ?? '')}
                          onChange={e => setParams({ ...params, [inp.key]: e.target.value })}
                        />
                      )}
                    </div>
                  ))}
                </div>
                <button
                  onClick={runCalc}
                  disabled={calcBusy}
                  className="rounded bg-cyan-500/25 px-4 py-1.5 text-[12px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40"
                >
                  {calcBusy ? 'SOLVING…' : '⚡ SOLVE'}
                </button>
                {calcErr && (
                  <div className="mt-3 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">
                    {calcErr}
                  </div>
                )}
                {result && (
                  <div className={`${chip} mt-3`}>
                    <div className="mb-2 grid gap-1">
                      {result.outputs.map((o, i) => (
                        <div key={i} className="flex items-baseline justify-between gap-2 border-b border-white/5 pb-1">
                          <span className="text-slate-300">
                            {o.label}
                            {o.note && <span className="ml-1 text-[10px] text-slate-500">{o.note}</span>}
                          </span>
                          <span className="font-mono text-[13px] text-amber-200">
                            {o.value === null || o.value === undefined ? '—' : o.value} {o.unit}
                          </span>
                        </div>
                      ))}
                    </div>
                    {result.notes.map((n, i) => (
                      <div key={i} className="text-[11px] text-slate-400">• {n}</div>
                    ))}
                    {result.source && (
                      <div className="mt-2 text-[10px] text-slate-500">source: {result.source}</div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ---------------- CIRCUIT SOLVER ---------------- */}
      {tab === 'circuit' && (
        <div className="flex min-h-0 flex-1">
          <div className="w-[420px] shrink-0 overflow-y-auto border-r border-white/10 p-3">
            <div className={`${label} mb-1`}>Presets (SPICE netlist syntax)</div>
            <div className="mb-3 flex flex-wrap gap-1">
              {Object.entries(presets).map(([key, p]) => (
                <button
                  key={key}
                  onClick={() => applyPreset(key)}
                  className="rounded bg-slate-800/70 px-2 py-1 text-[10px] text-slate-300 hover:bg-slate-700/70"
                  title={p.note}
                >
                  {p.label}
                </button>
              ))}
            </div>
            <div className={label}>Netlist</div>
            <textarea
              className={`${field} h-40 font-mono !text-[11px]`}
              value={netlist}
              onChange={e => setNetlist(e.target.value)}
              spellCheck={false}
            />
            <div className="mt-2 grid grid-cols-4 gap-1.5">
              {[[inPlus, setInPlus, 'in +'], [inMinus, setInMinus, 'in −'],
                [outPlus, setOutPlus, 'out +'], [outMinus, setOutMinus, 'out −']].map(([v, set, lab], i) => (
                <div key={i}>
                  <div className={label}>{lab as string}</div>
                  <input
                    className={field}
                    value={v as string}
                    onChange={e => (set as (s: string) => void)(e.target.value)}
                  />
                </div>
              ))}
            </div>
            <div className="mt-2 grid grid-cols-3 gap-1.5">
              <div>
                <div className={label}>f start (Hz)</div>
                <input type="number" className={field} value={fStart} onChange={e => setFStart(+e.target.value)} />
              </div>
              <div>
                <div className={label}>f stop (Hz)</div>
                <input type="number" className={field} value={fStop} onChange={e => setFStop(+e.target.value)} />
              </div>
              <div className="flex items-end">
                <button
                  onClick={runCircuit}
                  disabled={circuitBusy}
                  className="w-full rounded bg-cyan-500/25 px-3 py-1.5 text-[12px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40"
                >
                  {circuitBusy ? 'SOLVING…' : '▶ SOLVE'}
                </button>
              </div>
            </div>
            <div className="mt-2 text-[10px] leading-relaxed text-slate-500">
              Elements: R, L, C, independent V/I (dc). Capacitors open / inductors short at DC.
              Transfer function out+ − out− over in+ − in− (leave out+ empty for DC-only).
            </div>
            {circuitErr && (
              <div className="mt-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">
                {circuitErr}
              </div>
            )}
          </div>

          <div className="min-w-0 flex-1 overflow-y-auto p-3">
            {!circuitRes && !circuitErr && (
              <div className="p-8 text-center text-[12px] text-slate-500">
                Load a preset or write a netlist, then SOLVE — DC operating point, H(s), Bode &amp; poles appear here.
              </div>
            )}
            {circuitRes && (
              <div className="space-y-3">
                <div className="flex flex-wrap gap-2">
                  <div className={`${chip} flex-1`}>
                    <div className={label}>Node voltages (DC)</div>
                    {Object.entries(circuitRes.node_voltages).sort((a, b) => +a[0] - +b[0]).map(([n, v]) => (
                      <div key={n} className="flex justify-between font-mono text-[11px]">
                        <span className="text-slate-400">V({n})</span>
                        <span className="text-cyan-200">{v.toFixed(4)} V</span>
                      </div>
                    ))}
                  </div>
                  <div className={`${chip} flex-1`}>
                    <div className={label}>Branch currents</div>
                    {Object.entries(circuitRes.currents).map(([n, v]) => (
                      <div key={n} className="flex justify-between font-mono text-[11px]">
                        <span className="text-slate-400">{n}</span>
                        <span className="text-emerald-200">{(v * 1e3).toFixed(3)} mA</span>
                      </div>
                    ))}
                  </div>
                  <div className={`${chip} flex-1`}>
                    <div className={label}>Source power (delivered)</div>
                    {Object.keys(circuitRes.power_dissipation).length === 0 && (
                      <div className="text-[11px] text-slate-500">—</div>
                    )}
                    {Object.entries(circuitRes.power_dissipation).map(([n, v]) => (
                      <div key={n} className="flex justify-between font-mono text-[11px]">
                        <span className="text-slate-400">{n}</span>
                        <span className={v > 0 ? 'text-amber-200' : 'text-red-300'}>{(v * 1e3).toFixed(2)} mW</span>
                      </div>
                    ))}
                  </div>
                </div>

                {circuitRes.transfer_function && (
                  <div className={chip}>
                    <div className={label}>Transfer function H(s)</div>
                    <div className="font-mono text-[13px] text-amber-200">{circuitRes.transfer_function}</div>
                    {circuitRes.bode?.dc_gain !== undefined && (
                      <div className="mt-0.5 text-[11px] text-slate-400">
                        DC gain: <span className="font-mono text-cyan-200">{circuitRes.bode.dc_gain}</span>
                      </div>
                    )}
                    {circuitRes.poles.length > 0 && (
                      <div className="mt-1.5 grid gap-0.5">
                        {circuitRes.poles.map((p, i) => (
                          <div key={i} className="font-mono text-[10px] text-slate-400">
                            {p.note ? (
                              <span className="text-slate-500">{p.note}</span>
                            ) : (
                              <>
                                pole {p.real.toFixed(1)} {p.imag >= 0 ? '+' : '−'} {p.imag.toFixed(1)}j ·{' '}
                                f = {fmtHz(p.f_hz)}
                                {p.zeta !== undefined && p.zeta !== null && (
                                  <> · ζ = {p.zeta} · Q = {p.q ?? '—'}</>
                                )}
                              </>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {circuitRes.bode && (
                  <div className={chip}>
                    <div className={label}>Bode plot — {fmtHz(fStart)} … {fmtHz(fStop)}</div>
                    <BodeCanvas
                      f={circuitRes.bode.f_hz}
                      mag={circuitRes.bode.mag_db}
                      phase={circuitRes.bode.phase_deg}
                    />
                  </div>
                )}
                <div className="text-[10px] text-slate-500">engine: {circuitRes.engine_used}</div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ---------------- RF LAB ---------------- */}
      {tab === 'rf' && (
        <div className="flex min-h-0 flex-1">
          <div className="w-[380px] shrink-0 overflow-y-auto border-r border-white/10 p-3">
            <div className={label}>Two-port topology</div>
            <select
              className={field}
              value={topo}
              onChange={e => applyTopoDefaults(e.target.value)}
            >
              {Object.entries(rfTopos).map(([id, t]) => (
                <option key={id} value={id}>{t.label}</option>
              ))}
            </select>
            {rfTopos[topo] && (
              <div className="mt-1 text-[11px] text-slate-400">{rfTopos[topo].desc}</div>
            )}
            <div className="mt-3 grid grid-cols-2 gap-2">
              {isFilter && (
                <>
                  <div>
                    <div className={label}>L (nH)</div>
                    <input type="number" step="any" className={field} value={lNH} onChange={e => setLNH(+e.target.value)} />
                  </div>
                  <div>
                    <div className={label}>C (pF)</div>
                    <input type="number" step="any" className={field} value={cPF} onChange={e => setCPF(+e.target.value)} />
                  </div>
                </>
              )}
              {isPad && (
                <div>
                  <div className={label}>Attenuation (dB)</div>
                  <input type="number" step="any" className={field} value={attDb} onChange={e => setAttDb(+e.target.value)} />
                </div>
              )}
              <div>
                <div className={label}>Z₀ (Ω)</div>
                <input type="number" step="any" className={field} value={z0} onChange={e => setZ0(+e.target.value)} />
              </div>
              <div>
                <div className={label}>f start (Hz)</div>
                <input type="number" className={field} value={rfFStart} onChange={e => setRfFStart(+e.target.value)} />
              </div>
              <div>
                <div className={label}>f stop (Hz)</div>
                <input type="number" className={field} value={rfFStop} onChange={e => setRfFStop(+e.target.value)} />
              </div>
            </div>
            <button
              onClick={runRF}
              disabled={rfBusy}
              className="mt-3 w-full rounded bg-cyan-500/25 px-3 py-1.5 text-[12px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40"
            >
              {rfBusy ? 'SWEEPING…' : '▶ RUN SWEEP'}
            </button>
            {rfErr && (
              <div className="mt-2 rounded border border-red-500/40 bg-red-950/40 p-2 text-[11px] text-red-300">
                {rfErr}
              </div>
            )}
            {rfRes && (
              <div className={`${chip} mt-3`}>
                <div className={label}>Summary — {rfRes.topology_label}</div>
                {Object.entries(rfRes.summary).map(([k, v]) => (
                  <div key={k} className="flex justify-between text-[11px]">
                    <span className="text-slate-400">
                      {k === 'cutoff_hz' || k === 'center_hz' || k === 'bandwidth_hz'
                        ? k.replace(/_hz$/, '')
                        : k.replace(/_/g, ' ')}
                    </span>
                    <span className="font-mono text-cyan-200">
                      {v === null || v === undefined
                        ? '—'
                        : k.endsWith('_hz')
                          ? fmtHz(v)
                          : `${v}`}
                    </span>
                  </div>
                ))}
              </div>
            )}
            <div className="mt-2 text-[10px] text-slate-500">
              Lumped-element ABCD cascade → S-parameters (scikit-rf). Ideal L/C/R; no parasitics.
            </div>
          </div>

          <div className="min-w-0 flex-1 overflow-y-auto p-3">
            {!rfRes && !rfErr && (
              <div className="p-8 text-center text-[12px] text-slate-500">
                Pick a topology and run a sweep — S21/S11 Bode + Smith chart appear here.
              </div>
            )}
            {rfRes && (
              <div className="space-y-3">
                <div className={chip}>
                  <div className={label}>Insertion loss S21 / return loss S11 (dB)</div>
                  <BodeCanvas f={rfRes.frequency_hz} mag={rfRes.s21_db} phase={undefined} magLabel="dB" />
                  <div className="mt-1 flex gap-4 text-[10px]">
                    <span className="text-cyan-300">— S21 (through)</span>
                    <span className="text-slate-400">Z₀ = {rfRes.z0_ohm} Ω · {rfRes.frequency_hz.length} pts</span>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className={chip}>
                    <div className={label}>Return loss S11 (dB) vs f</div>
                    <BodeCanvas f={rfRes.frequency_hz} mag={rfRes.s11_db} magLabel="dB" />
                  </div>
                  <div className={chip}>
                    <div className={label}>Smith chart — Γ(f) sweep</div>
                    <SmithCanvas pts={rfRes.s11_complex} />
                  </div>
                </div>
                <div className={chip}>
                  <div className={label}>VSWR (worst in band)</div>
                  <div className="font-mono text-[13px] text-amber-200">
                    {(() => {
                      const vals = rfRes.vswr.filter((v): v is number => v !== null && isFinite(v));
                      if (!vals.length) return '—';
                      const worst = Math.max(...vals);
                      return `${worst.toFixed(2)} : 1 @ ${fmtHz(rfRes.frequency_hz[rfRes.vswr.indexOf(worst)])}`;
                    })()}
                  </div>
                </div>
                <div className="text-[10px] text-slate-500">engine: {rfRes.engine_used}</div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}