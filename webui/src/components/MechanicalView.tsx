/**
 * MechanicalView — real engineering calculators for SZM Forge.
 *
 * Schema-driven UI backed by /api/mechanical/* (ai_service), which combines:
 *   - sectionproperties (MIT) — FEM beam cross-section analysis
 *   - fluids/ChEDL (MIT, Caleb Bell) — pipe friction, valve sizing, motor curves
 *   - standard machine-design formulae cross-linked to SZM KB entities
 *     (EQ-EULER-BUCKLING, EQ-TORSION, EQ-GEAR-RATIO, EQ-SPRING-RATE,
 *      EQ-BEARING-L10, EQ-REYNOLDS, …)
 *
 * The calculator list is fetched from the backend registry, so new
 * calculators added server-side appear here automatically.
 */
import { useCallback, useEffect, useState } from 'react';

// ---------------------------------------------------------------------------
// Types (mirror of the backend registry schema)
// ---------------------------------------------------------------------------

interface InputSpec {
  key: string;
  label: string;
  unit: string;
  type: 'number' | 'select';
  default?: number | string | null;
  min?: number;
  max?: number;
  step?: number;
  options?: { value: string; label: string }[];
}

interface CalculatorMeta {
  id: string;
  name: string;
  category: string;
  description: string;
  formula?: string;
  source?: string;
  kb_reference?: string;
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
  inputs: Record<string, unknown>;
  outputs: SolveOutput[];
  notes: string[];
  formula?: string;
  kb_reference?: string | null;
  source?: string;
}

// Hand-picked working presets (params by calculator id)
const PRESETS: Record<string, { label: string; params: Record<string, unknown> }[]> = {
  'beam-section': [
    { label: 'RHS 100×50×4', params: { shape: 'hollow_rect', d: 100, b: 50, t: 4 } },
    { label: 'Solid 200×100', params: { shape: 'rect', d: 200, b: 100 } },
    { label: 'Shaft Ø50', params: { shape: 'circle', d: 50 } },
    { label: 'IPE 200', params: { shape: 'i_section', d: 200, b: 100, t_f: 8.5, t_w: 5.6, r: 12 } },
  ],
  'beam-bending': [
    { label: 'Cantilever tip load', params: { case: 'cant_tip', load: 2000, length: 1.5, youngs: 200, inertia: 835.6, neutral_offset: 40 } },
    { label: 'SS centre load', params: { case: 'ss_center', load: 5000, length: 3, youngs: 210, inertia: 835.6 } },
    { label: 'SS UDL', params: { case: 'ss_udl', load: 2000, length: 4, youngs: 200, inertia: 6666.7 } },
  ],
  'buckling-euler': [
    { label: 'Pin–pin column', params: { youngs: 200, inertia: 500, length: 3, end_factor: '1.0', area: 60, yield: 250 } },
    { label: 'Fixed–free mast', params: { youngs: 70, inertia: 300, length: 2.5, end_factor: '2.0', area: 40, yield: 240 } },
  ],
  'von-mises': [
    { label: 'Shaft + bending', params: { sx: 120, sy: 40, sz: 0, txy: 55, tyz: 0, tzx: 0, yield: 355 } },
    { label: 'Pure shear', params: { sx: 0, sy: 0, sz: 0, txy: 80, tyz: 0, tzx: 0, yield: 250 } },
  ],
  'shaft-torsion': [
    { label: '15 kW @ 1450 rpm', params: { power: 15, rpm: 1450, diameter: 40, length: 1.2, shear_modulus: 79, allowable: 40 } },
    { label: '5.5 kW @ 2900 rpm', params: { power: 5.5, rpm: 2900, diameter: 25, length: 0.6, shear_modulus: 79, allowable: 40 } },
  ],
  'gear-drive': [
    { label: '20:60 reducer', params: { teeth_driver: 20, teeth_driven: 60, module: 3, rpm_driver: 1450, torque: 98.8, efficiency: 98 } },
    { label: '17:51 gearbox', params: { teeth_driver: 17, teeth_driven: 51, module: 2, rpm_driver: 2900, torque: 18.1, efficiency: 97 } },
  ],
  'spring-rate': [
    { label: 'Music wire 0.8', params: { shear_modulus: 79, wire_diameter: 0.8, coil_diameter: 8, active_coils: 10, load: 5 } },
    { label: 'Valve spring', params: { shear_modulus: 79, wire_diameter: 4, coil_diameter: 32, active_coils: 8, load: 200 } },
  ],
  'bearing-life': [
    { label: '6205 @ 1500 rpm', params: { dynamic_capacity: 14.2, load: 1.8, rpm: 1500, type: 'ball' } },
    { label: 'Tapered roller', params: { dynamic_capacity: 62, load: 12, rpm: 750, type: 'roller' } },
  ],
  'bolt-torque': [
    { label: 'M12 8.8 dry', params: { diameter: 12, preload: 20, nut_factor: 0.2, proof: 600 } },
    { label: 'M8 lubricated', params: { diameter: 8, preload: 8, nut_factor: 0.16, proof: 600 } },
  ],
  'pipe-flow': [
    { label: 'DN50 water 10 m³/h', params: { flow: 10, diameter: 52, length: 30, roughness: 0.045, density: 998, viscosity: 0.001 } },
    { label: 'DN80 oil', params: { flow: 25, diameter: 80, length: 60, roughness: 0.05, density: 870, viscosity: 0.05 } },
  ],
  'control-valve': [
    { label: 'Size liquid 12 m³/h', params: { mode: 'size_liquid', flow: 12, delta_p: 1.5, specific_gravity: 1.0 } },
    { label: 'Kv→Cv 16', params: { mode: 'kv_to_cv', value: 16 } },
  ],
  'motor-sizing': [
    { label: '20 m³/h @ 25 m', params: { flow: 20, head: 25, specific_gravity: 1.0, pump_efficiency: 70 } },
    { label: 'Cooling loop', params: { flow: 45, head: 12, specific_gravity: 1.04, pump_efficiency: 78 } },
  ],
};

const panel = 'rounded-lg border border-white/10 bg-black/40 p-3';
const lbl = 'mb-1 block text-[9px] font-bold uppercase tracking-wider text-slate-400';
const field =
  'w-full rounded border border-white/10 bg-slate-950/80 px-2.5 py-1.5 text-[12px] text-slate-100 outline-none focus:border-amber-400/60';
const btn =
  'rounded bg-amber-500/25 px-3 py-1.5 text-[11px] font-semibold text-amber-100 hover:bg-amber-500/40 disabled:opacity-40';

type Params = Record<string, string>;

export default function MechanicalView() {
  const [calculators, setCalculators] = useState<CalculatorMeta[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [params, setParams] = useState<Params>({});
  const [result, setResult] = useState<SolveResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const active = calculators.find((c) => c.id === activeId) || null;

  // Load the registry
  useEffect(() => {
    (async () => {
      try {
        const res = await fetch('/api/mechanical/calculators');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        const all: CalculatorMeta[] = Object.values(data.categories || {})
          .flat()
          .map((c: Record<string, unknown>) => c as unknown as CalculatorMeta);
        setCalculators(all);
        setCategories(Object.keys(data.categories || {}));
        if (all.length) setActiveId(all[0].id);
      } catch (e) {
        setLoadError(e instanceof Error ? e.message : 'Failed to load calculator registry');
      }
    })();
  }, []);

  // Reset params when switching calculator
  useEffect(() => {
    if (!active) return;
    const next: Params = {};
    for (const spec of active.inputs) {
      next[spec.key] = spec.default !== null && spec.default !== undefined ? String(spec.default) : '';
    }
    setParams(next);
    setResult(null);
    setError(null);
  }, [activeId]); // eslint-disable-line react-hooks/exhaustive-deps

  const solve = useCallback(async () => {
    if (!active) return;
    setBusy(true);
    setError(null);
    try {
      const numeric: Record<string, unknown> = {};
      for (const spec of active.inputs) {
        const raw = params[spec.key];
        if (raw === '' || raw === undefined) continue;
        numeric[spec.key] = spec.type === 'select' ? raw : Number(raw);
      }
      const res = await fetch('/api/mechanical/solve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: active.id, params: numeric }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
      setResult(data as SolveResult);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Solve failed');
      setResult(null);
    } finally {
      setBusy(false);
    }
  }, [active, params]);

  const applyPreset = (p: Record<string, unknown>) => {
    const next: Params = {};
    for (const spec of active?.inputs || []) {
      const v = p[spec.key];
      next[spec.key] = v !== undefined && v !== null ? String(v) : '';
    }
    setParams(next);
  };

  return (
    <div className="flex h-full w-full overflow-hidden bg-slate-950 text-slate-100">
      {/* Sidebar — calculator registry */}
      <div className="flex w-60 shrink-0 flex-col border-r border-white/10 bg-slate-900/60">
        <div className="border-b border-white/10 px-3 py-2.5">
          <div className="text-[11px] font-bold tracking-widest text-amber-300">⚙ MECHANICAL</div>
          <div className="mt-0.5 text-[9px] text-slate-500">
            sectionproperties · fluids/ChEDL · ISO 281 · Shigley formulae
          </div>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {loadError && <div className="p-2 text-[11px] text-rose-300">{loadError}</div>}
          {categories.map((cat) => (
            <div key={cat} className="mb-3">
              <div className="mb-1 px-1 text-[9px] font-bold uppercase tracking-widest text-slate-500">{cat}</div>
              {calculators
                .filter((c) => c.category === cat)
                .map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setActiveId(c.id)}
                    className={`mb-0.5 block w-full rounded px-2 py-1.5 text-left text-[11px] transition ${
                      c.id === activeId
                        ? 'bg-amber-500/20 text-amber-200'
                        : 'text-slate-300 hover:bg-white/5'
                    }`}
                  >
                    {c.name}
                  </button>
                ))}
            </div>
          ))}
          {!loadError && !calculators.length && (
            <div className="p-2 text-[11px] text-slate-500">Loading registry…</div>
          )}
        </div>
      </div>

      {/* Main panel */}
      <div className="flex-1 overflow-y-auto p-4">
        {active && (
          <>
            <div className="mb-3 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-[15px] font-bold text-slate-100">{active.name}</h2>
                <p className="mt-0.5 max-w-xl text-[11px] leading-relaxed text-slate-400">{active.description}</p>
              </div>
              {active.kb_reference && (
                <span className="shrink-0 rounded border border-cyan-400/30 bg-cyan-500/10 px-2 py-1 text-[9px] font-bold text-cyan-300">
                  KB · {active.kb_reference}
                </span>
              )}
            </div>

            {/* Presets */}
            {PRESETS[active.id] && (
              <div className="mb-3 flex flex-wrap gap-1.5">
                {PRESETS[active.id].map((p) => (
                  <button
                    key={p.label}
                    onClick={() => applyPreset(p.params)}
                    className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-[10px] text-slate-300 hover:border-amber-400/40 hover:text-amber-200"
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            )}

            <div className="grid gap-4 lg:grid-cols-2">
              {/* Inputs */}
              <div className={panel}>
                <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-400">Inputs</div>
                <div className="grid grid-cols-2 gap-2.5">
                  {active.inputs.map((spec) => (
                    <div key={spec.key} className={spec.type === 'select' ? 'col-span-2' : ''}>
                      <label className={lbl}>
                        {spec.label}
                        {spec.unit && <span className="ml-1 text-slate-600">({spec.unit})</span>}
                      </label>
                      {spec.type === 'select' ? (
                        <select className={field} value={params[spec.key] ?? ''}
                          onChange={(e) => setParams({ ...params, [spec.key]: e.target.value })}>
                          {(spec.options || []).map((o) => (
                            <option key={o.value} value={o.value} className="bg-slate-950">{o.label}</option>
                          ))}
                        </select>
                      ) : (
                        <input
                          type="number"
                          className={field}
                          value={params[spec.key] ?? ''}
                          min={spec.min}
                          max={spec.max}
                          step={spec.step ?? 'any'}
                          onChange={(e) => setParams({ ...params, [spec.key]: e.target.value })}
                          onKeyDown={(e) => e.key === 'Enter' && solve()}
                        />
                      )}
                    </div>
                  ))}
                </div>
                <button onClick={solve} disabled={busy} className={`${btn} mt-3 w-full`}>
                  {busy ? 'Solving…' : '▶ SOLVE'}
                </button>
                {active.formula && (
                  <div className="mt-3 rounded border border-white/5 bg-slate-950/60 px-2.5 py-2 font-mono text-[10px] leading-relaxed text-slate-400">
                    {active.formula}
                  </div>
                )}
              </div>

              {/* Results */}
              <div className={panel}>
                <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-400">Results</div>
                {error && (
                  <div className="mb-2 rounded border border-rose-400/30 bg-rose-500/10 px-2.5 py-2 text-[11px] text-rose-200">
                    {error}
                  </div>
                )}
                {result ? (
                  <>
                    <div className="space-y-1.5">
                      {result.outputs.map((o, i) => (
                        <div key={i} className="flex items-baseline justify-between gap-2 rounded border border-white/5 bg-slate-950/60 px-2.5 py-1.5">
                          <div className="min-w-0">
                            <div className="truncate text-[11px] text-slate-300">{o.label}</div>
                            {o.note && <div className="text-[9px] italic text-slate-500">{o.note}</div>}
                          </div>
                          <div className="shrink-0 text-right">
                            <span className="font-mono text-[13px] font-semibold text-amber-200">
                              {o.value === null ? '—' : o.value}
                            </span>
                            <span className="ml-1 text-[9px] text-slate-500">{o.unit}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                    {result.notes.map((n, i) => (
                      <div key={i} className="mt-2 text-[9.5px] leading-relaxed text-slate-500">▸ {n}</div>
                    ))}
                    <div className="mt-3 border-t border-white/5 pt-2 text-[9px] text-slate-600">
                      Engine: {result.source || '—'}
                      {result.kb_reference ? ` · cross-linked to KB ${result.kb_reference}` : ''}
                    </div>
                  </>
                ) : (
                  !error && (
                    <div className="flex h-40 items-center justify-center text-[11px] text-slate-600">
                      Set inputs and press SOLVE
                    </div>
                  )
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
