/**
 * AssemblyBomView — kernel-audited bill of materials.
 *
 * Backend: GET /api/assemblies -> pick assembly, GET /api/assemblies/:id/bom
 * (node backend recomputes each part's mass through the CAD kernel:
 *  scene geometry x material density x qty) and audits it against the
 *  catalog-stated mass. UI only — no mass math here.
 */
import { useEffect, useState } from 'react';

interface BomRow {
  partId: string;
  name: string;
  category: string;
  qty: number;
  material: string;
  density_kg_m3: number | null;
  geometry: { type: string; args: number[] };
  catalog_mass_kg: number;
  kernel: {
    volume_mm3?: number | null;
    mass_kg_each?: number | null;
    mass_kg_total?: number | null;
    error?: string;
  } | null;
  delta_pct: number | null;
}

interface Bom {
  assembly: { id: string; name: string; bounds?: string };
  unit_convention: string;
  kernel_service: string;
  rows: BomRow[];
  totals: {
    line_items: number;
    quantity: number;
    catalog_mass_kg: number;
    kernel_mass_kg: number | null;
  };
}

const chip =
  'rounded-md border border-white/10 bg-black/55 px-2.5 py-1.5 text-[11px] leading-tight text-slate-200 backdrop-blur';

export default function AssemblyBomView() {
  const [assemblyId, setAssemblyId] = useState<string | null>(null);
  const [bom, setBom] = useState<Bom | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [applying, setApplying] = useState(false);
  const [appliedNote, setAppliedNote] = useState<string | null>(null);

  useEffect(() => {
    fetch('/api/assemblies')
      .then(r => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(list => {
        const arr = Array.isArray(list) ? list : list?.assemblies ?? [];
        if (arr.length) setAssemblyId(arr[0].id);
      })
      .catch(e => setErr(String(e?.message ?? e)));
  }, []);

  const loadBom = (id: string) => {
    setBusy(true);
    setErr(null);
    fetch(`/api/assemblies/${id}/bom`)
      .then(r => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setBom)
      .catch(e => setErr(String(e?.message ?? e)))
      .finally(() => setBusy(false));
  };

  useEffect(() => {
    if (assemblyId) loadBom(assemblyId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assemblyId]);

  const applyKernelMasses = () => {
    if (!assemblyId) return;
    setApplying(true);
    setErr(null);
    setAppliedNote(null);
    fetch(`/api/assemblies/${assemblyId}/bom/apply`, { method: 'POST' })
      .then(r => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(data => {
        const n = data?.applied?.length ?? 0;
        setAppliedNote(
          n
            ? `✓ kernel masses written to catalog: ${n} parts · assembly total now ${data.total_mass_kg} kg`
            : 'No kernel-computed masses available to apply'
        );
        loadBom(assemblyId);
      })
      .catch(e => setErr(String(e?.message ?? e)))
      .finally(() => setApplying(false));
  };

  return (
    <div className="h-full overflow-y-auto p-4">
      <div className="mx-auto max-w-5xl">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-[15px] font-semibold tracking-wide text-cyan-300">ASSEMBLY BOM — kernel-audited</h2>
            <p className="text-[11px] text-slate-400">
              Every line's mass recomputed by the CAD kernel (geometry × material density × qty) and compared
              against the catalog value
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => assemblyId && loadBom(assemblyId)}
              disabled={!assemblyId || busy}
              className="rounded bg-white/10 px-3 py-1.5 text-[11px] font-semibold text-slate-200 hover:bg-white/20 disabled:opacity-40"
            >
              {busy ? 'RECOMPUTING…' : '↻ RECOMPUTE'}
            </button>
            <button
              onClick={applyKernelMasses}
              disabled={!assemblyId || applying || busy}
              title="Write kernel-computed masses (geometry × density) into the component catalog"
              className="rounded bg-emerald-500/25 px-3 py-1.5 text-[11px] font-semibold text-emerald-100 hover:bg-emerald-500/40 disabled:opacity-40"
            >
              {applying ? 'APPLYING…' : '✓ APPLY KERNEL MASSES'}
            </button>
          </div>
        </div>

        {err && <div className="mb-3 rounded border border-red-500/40 bg-red-950/40 p-2 text-[12px] text-red-300">{err}</div>}
        {appliedNote && (
          <div className="mb-3 rounded border border-emerald-500/40 bg-emerald-950/40 p-2 text-[12px] text-emerald-300">
            {appliedNote}
          </div>
        )}

        {bom && (
          <>
            {/* totals */}
            <div className="mb-3 grid grid-cols-2 gap-2 md:grid-cols-4">
              <div className={chip}>
                <div className="text-lg font-bold text-white">{bom.totals.quantity}</div>
                <div className="text-slate-400">pieces · {bom.totals.line_items} line items</div>
              </div>
              <div className={chip}>
                <div className="text-lg font-bold text-amber-300">{bom.totals.catalog_mass_kg} kg</div>
                <div className="text-slate-400">catalog mass (as-stated)</div>
              </div>
              <div className={chip}>
                <div className="text-lg font-bold text-emerald-300">
                  {bom.totals.kernel_mass_kg != null ? `${bom.totals.kernel_mass_kg} kg` : '—'}
                </div>
                <div className="text-slate-400">kernel mass (computed)</div>
              </div>
              <div className={chip}>
                <div className="truncate text-[11px] text-slate-300">{bom.assembly.name}</div>
                <div className="text-slate-500">{bom.assembly.bounds || 'bounds n/a'}</div>
              </div>
            </div>

            {/* BOM table */}
            <div className="overflow-x-auto rounded-md border border-white/10">
              <table className="w-full min-w-[760px] text-left text-[12px]">
                <thead className="bg-slate-900/80 text-[10px] uppercase tracking-wide text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Part</th>
                    <th className="px-3 py-2">Qty</th>
                    <th className="px-3 py-2">Material</th>
                    <th className="px-3 py-2">Geometry (dm)</th>
                    <th className="px-3 py-2 text-right">Catalog kg</th>
                    <th className="px-3 py-2 text-right">Kernel kg</th>
                    <th className="px-3 py-2 text-right">Δ %</th>
                    <th className="px-3 py-2 text-right">Volume mm³</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {bom.rows.map(row => {
                    const mismatch = row.delta_pct != null && Math.abs(row.delta_pct) > 25;
                    return (
                      <tr key={row.partId} className="hover:bg-white/5">
                        <td className="px-3 py-2">
                          <div className="font-medium text-slate-100">{row.name}</div>
                          <div className="text-[10px] text-slate-500">{row.category}</div>
                        </td>
                        <td className="px-3 py-2 font-mono text-slate-300">{row.qty}</td>
                        <td className="px-3 py-2">
                          <div className="text-slate-300">{row.material}</div>
                          {row.density_kg_m3 != null && (
                            <div className="text-[10px] text-slate-500">ρ {row.density_kg_m3} kg/m³</div>
                          )}
                        </td>
                        <td className="px-3 py-2 font-mono text-[11px] text-slate-400">
                          {row.geometry.type} [{row.geometry.args.slice(0, 3).join(', ')}]
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-amber-200">{row.catalog_mass_kg}</td>
                        <td className="px-3 py-2 text-right font-mono text-emerald-300">
                          {row.kernel?.mass_kg_total != null ? row.kernel.mass_kg_total : (
                            <span className="text-red-400">{row.kernel?.error ?? '—'}</span>
                          )}
                        </td>
                        <td
                          className={`px-3 py-2 text-right font-mono ${
                            row.delta_pct == null ? 'text-slate-500' : mismatch ? 'text-red-400' : 'text-slate-300'
                          }`}
                          title={mismatch ? 'catalog mass deviates >25% from geometry-computed mass' : undefined}
                        >
                          {row.delta_pct != null ? `${row.delta_pct > 0 ? '+' : ''}${row.delta_pct}%` : '—'}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-slate-400">
                          {row.kernel?.volume_mm3 != null ? row.kernel.volume_mm3.toLocaleString() : '—'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className={`${chip} mt-3 !bg-black/30 text-slate-400`}>
              {bom.unit_convention} · kernel service: {bom.kernel_service} · Δ% = (catalog − kernel) / kernel —
              large deviations mean the catalog mass doesn't match the scene geometry
            </div>
          </>
        )}

        {!bom && !err && <div className={`${chip} !bg-black/30 text-slate-400`}>Loading BOM…</div>}
      </div>
    </div>
  );
}
