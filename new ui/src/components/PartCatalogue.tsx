import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Boxes, Search, Database, Shield, Link2, Check, AlertCircle, Loader2,
} from 'lucide-react';
import { getApiBaseUrl } from '../services/forgeApi';
import {
  OFFLINE_PART_SEED, parseThreadDesignation, searchOffline,
  type CatalogueVariant, type CatalogueSearchResult,
} from '../offline/partCatalogue';

const PAGE_SIZE = 25;

/** POST to the local CAD catalogue search endpoint (works offline — local service). */
async function fetchCatalogueSearch(
  q: string, family: string, unit: string, material: string,
  page: number,
): Promise<CatalogueSearchResult | null> {
  const base = getApiBaseUrl();
  try {
    const res = await fetch(`${base}/api/cad/catalogue/search`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ q, family: family || null, unit: unit || null,
        material: material || null, page, page_size: PAGE_SIZE }),
    });
    if (!res.ok) return null;
    return (await res.json()) as CatalogueSearchResult;
  } catch {
    return null;
  }
}

/** Insert a chosen variant through the existing /cad/standard-part editor. */
async function insertVariant(variant: CatalogueVariant): Promise<string | null> {
  const base = getApiBaseUrl();
  try {
    const res = await fetch(`${base}/api/cad/standard-part`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ part: variant.part, params: variant.params }),
    });
    if (!res.ok) {
      const j = await res.json().catch(() => null);
      const detail = j?.detail;
      const msg = typeof detail === 'string'
        ? detail : (detail?.message ?? `HTTP ${res.status}`);
      return `Insert rejected: ${msg}`;
    }
    const j = await res.json();
    return `Inserted ${variant.part} (${variant.designation}) — ${j.mesh_stats.triangles} tris, watertight: ${j.mesh_stats.watertight}`;
  } catch (e) {
    return `Insert failed: ${e instanceof Error ? e.message : String(e)}`;
  }
}

export const PartCatalogue: React.FC = () => {
  const [q, setQ] = useState('');
  const [family, setFamily] = useState('');
  const [unit, setUnit] = useState('');
  const [material, setMaterial] = useState('');
  const [page, setPage] = useState(1);

  const [result, setResult] = useState<CatalogueSearchResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [offline, setOffline] = useState(false);
  const [selected, setSelected] = useState<CatalogueVariant | null>(null);
  const [insertMsg, setInsertMsg] = useState<string | null>(null);
  const [inserting, setInserting] = useState(false);

  const runSearch = useCallback(async () => {
    setLoading(true);
    setInsertMsg(null);
    const live = await fetchCatalogueSearch(q, family, unit, material, page);
    if (live) {
      setResult(live);
      setOffline(false);
    } else {
      // Service unreachable — fall back to the bundled offline seed so the
      // picker stays usable with no service and no network.
      setResult(searchOffline(OFFLINE_PART_SEED, q, {
        family: family || null, unit: unit || null, material: material || null,
      }, page, PAGE_SIZE));
      setOffline(true);
    }
    setLoading(false);
  }, [q, family, unit, material, page]);

  useEffect(() => {
    runSearch();
  }, [runSearch]);

  const families = useMemo(() => {
    const set = new Set<string>();
    for (const r of result?.rows ?? []) set.add(r.family);
    return [...set].sort();
  }, [result]);

  const totalPages = result ? Math.max(1, Math.ceil(result.total / result.page_size)) : 1;

  const handleInsert = async () => {
    if (!selected) return;
    setInserting(true);
    setInsertMsg(await insertVariant(selected));
    setInserting(false);
  };

  const parsed = q ? parseThreadDesignation(q) : null;

  return (
    <div className="h-full flex flex-col bg-forge-black">
      <div className="h-[48px] border-b border-forge-border bg-forge-dark px-4 flex items-center gap-4 flex-shrink-0">
        <Boxes size={14} className="text-forge-purple" />
        <span className="text-[10px] font-bold tracking-widest text-forge-purple">OFFLINE PART CATALOGUE</span>
        {result && (
          <span className="text-[8px] font-mono text-forge-text-muted">
            {result.total} variants · {result.engine}
            {offline ? ' · offline seed' : ''}
          </span>
        )}
      </div>

      <div className="flex-1 flex overflow-hidden">
        <div className="w-[340px] border-r border-forge-border bg-forge-panel flex flex-col">
          <div className="p-2 border-b border-forge-border/50 space-y-2">
            <div className="flex items-center gap-1.5 px-2 py-1.5 bg-forge-surface rounded border border-forge-border/50">
              <Search size={10} className="text-forge-text-muted" />
              <input
                type="text"
                placeholder="Search M8 × 1.25, 1/4-20, hex bolt…"
                value={q}
                onChange={(e) => { setQ(e.target.value); setPage(1); }}
                onKeyDown={(e) => { if (e.key === 'Enter') runSearch(); }}
                className="bg-transparent text-[10px] text-forge-text placeholder-forge-text-muted outline-none w-full font-mono"
              />
            </div>
            <button
              type="button"
              onClick={runSearch}
              disabled={loading}
              className="w-full px-2 py-1 rounded text-[9px] font-mono bg-forge-purple/15 text-forge-purple border border-forge-purple/30 disabled:opacity-50"
            >
              {loading ? 'Searching…' : 'Search'}
            </button>
            <div className="flex items-center gap-1 flex-wrap">
              {families.map(f => (
                <button
                  key={f}
                  type="button"
                  onClick={() => { setFamily(family === f ? '' : f); setPage(1); }}
                  className={`px-2 py-0.5 rounded text-[8px] font-mono transition-all ${
                    family === f
                      ? 'bg-forge-purple/15 text-forge-purple border border-forge-purple/30'
                      : 'text-forge-text-muted hover:text-forge-text-dim border border-transparent'
                  }`}
                >
                  {f}
                </button>
              ))}
              <select
                value={unit}
                onChange={(e) => { setUnit(e.target.value); setPage(1); }}
                className="bg-forge-surface text-[8px] font-mono text-forge-text border border-forge-border/50 rounded px-1"
              >
                <option value="">unit: all</option>
                <option value="mm">mm</option>
              </select>
              <select
                value={material}
                onChange={(e) => { setMaterial(e.target.value); setPage(1); }}
                className="bg-forge-surface text-[8px] font-mono text-forge-text border border-forge-border/50 rounded px-1"
              >
                <option value="">grade: all</option>
                <option value="8.8">8.8</option>
                <option value="10.9">10.9</option>
                <option value="12.9">12.9</option>
              </select>
            </div>
            {parsed?.designation && (
              <div className="text-[7px] font-mono text-forge-text-muted">
                parsed: {parsed.designation}
                {parsed.diameter_mm != null ? ` · Ø${parsed.diameter_mm}mm` : ''}
                {parsed.pitch_mm != null ? ` · pitch ${parsed.pitch_mm}mm` : ''}
              </div>
            )}
          </div>

          <div className="flex-1 overflow-y-auto p-2 space-y-1">
            {result?.rows.length === 0 && !loading && (
              <div className="p-3 text-[9px] font-mono text-forge-text-muted text-center">
                {offline ? 'No matches in offline seed.' : 'No matches.'}
                {result?.note && <div className="mt-1 text-forge-yellow">{result.note}</div>}
              </div>
            )}
            {result?.rows.map(v => (
              <button
                key={v.variant_id}
                type="button"
                onClick={() => setSelected(v)}
                className={`w-full p-2 rounded-lg border text-left transition-all ${
                  selected?.variant_id === v.variant_id
                    ? 'border-forge-purple/40 bg-forge-purple/5'
                    : 'border-forge-border/50 bg-forge-surface/20 hover:border-forge-purple/20'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="text-[10px] font-semibold text-forge-text truncate">{v.value}</span>
                  {v.buildable
                    ? <Check size={8} className="text-forge-green flex-shrink-0" />
                    : <AlertCircle size={8} className="text-forge-yellow flex-shrink-0" />}
                </div>
                <div className="text-[8px] text-forge-text-muted mb-1 truncate">{v.part} · {v.family}</div>
                <div className="flex items-center gap-2 text-[8px] font-mono">
                  <span className="text-forge-text-dim">{v.unit}</span>
                  {v.diameter_mm != null && <span className="text-forge-text-dim">Ø{v.diameter_mm}</span>}
                  {v.pitch_mm != null && <span className="text-forge-text-dim">×{v.pitch_mm}</span>}
                  {v.material && <span className="text-forge-text-dim">{v.material}</span>}
                </div>
              </button>
            ))}
          </div>

          <div className="p-2 border-t border-forge-border/50 flex items-center justify-between">
            <button
              type="button"
              onClick={() => setPage(Math.max(1, page - 1))}
              disabled={page <= 1}
              className="px-2 py-0.5 rounded text-[8px] font-mono text-forge-text-muted disabled:opacity-40"
            >
              ‹ Prev
            </button>
            <span className="text-[8px] font-mono text-forge-text-muted">
              {result ? `${page} / ${totalPages}` : ''}
            </span>
            <button
              type="button"
              onClick={() => setPage(Math.min(totalPages, page + 1))}
              disabled={page >= totalPages}
              className="px-2 py-0.5 rounded text-[8px] font-mono text-forge-text-muted disabled:opacity-40"
            >
              Next ›
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          {!selected && (
            <div className="h-full flex items-center justify-center text-[10px] font-mono text-forge-text-muted">
              Select a variant to view its recipe and insert it.
            </div>
          )}
          {selected && (
            <div>
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-lg font-bold text-forge-text flex items-center gap-2">
                    {selected.value}
                    <span className="text-[9px] font-mono text-forge-purple">{selected.part}</span>
                  </h2>
                  <div className="text-[8px] font-mono text-forge-text-muted mt-1">{selected.variant_id}</div>
                </div>
                {selected.buildable
                  ? <span className="flex items-center gap-1 text-[9px] font-mono text-forge-green"><Shield size={12} /> buildable</span>
                  : <span className="flex items-center gap-1 text-[9px] font-mono text-forge-yellow"><AlertCircle size={12} /> not buildable</span>}
              </div>

              <div className="p-3 rounded-lg border border-forge-border/50 bg-forge-surface/20 mb-4">
                <div className="flex items-center gap-1.5 mb-2">
                  <Database size={12} className="text-forge-accent" />
                  <span className="text-[8px] font-mono tracking-wider text-forge-text-muted">RECIPE (exact, insertable)</span>
                </div>
                <pre className="text-[9px] font-mono text-forge-text-dim whitespace-pre-wrap">{JSON.stringify(selected.params, null, 2)}</pre>
              </div>

              <div className="grid grid-cols-2 gap-3 mb-4">
                <div className="p-3 rounded-lg border border-forge-border/50 bg-forge-surface/20">
                  <div className="text-[8px] font-mono tracking-wider text-forge-text-muted mb-2">PROVENANCE</div>
                  <div className="space-y-1 text-[9px]">
                    <div className="flex justify-between"><span className="text-forge-text-dim">revision</span><span className="font-mono">{selected.revision}</span></div>
                    <div className="flex justify-between"><span className="text-forge-text-dim">coverage</span><span className="font-mono">{selected.coverage}</span></div>
                    <div className="flex justify-between"><span className="text-forge-text-dim">standard</span><span className="font-mono">{selected.source}</span></div>
                    <div className="flex items-center gap-1 justify-between">
                      <span className="text-forge-text-dim">source</span>
                      <a href={selected.source_url} target="_blank" rel="noreferrer"
                         className="flex items-center gap-1 font-mono text-forge-purple hover:underline">
                        <Link2 size={9} /> link
                      </a>
                    </div>
                  </div>
                </div>
                <div className="p-3 rounded-lg border border-forge-border/50 bg-forge-surface/20">
                  <div className="text-[8px] font-mono tracking-wider text-forge-text-muted mb-2">KEYS</div>
                  <div className="space-y-1 text-[9px]">
                    <div className="flex justify-between"><span className="text-forge-text-dim">family</span><span className="font-mono">{selected.family}</span></div>
                    <div className="flex justify-between"><span className="text-forge-text-dim">unit</span><span className="font-mono">{selected.unit}</span></div>
                    <div className="flex justify-between"><span className="text-forge-text-dim">Ø mm</span><span className="font-mono">{selected.diameter_mm ?? '—'}</span></div>
                    <div className="flex justify-between"><span className="text-forge-text-dim">pitch mm</span><span className="font-mono">{selected.pitch_mm ?? '—'}</span></div>
                    <div className="flex justify-between"><span className="text-forge-text-dim">grade</span><span className="font-mono">{selected.material ?? '—'}</span></div>
                  </div>
                </div>
              </div>

              {result?.note && (
                <div className="p-3 mb-3 border border-forge-yellow/30 bg-forge-yellow/5 text-[9px] font-mono text-forge-yellow">
                  {result.note}
                  {result.suggestions.length > 0 && (
                    <div className="mt-1">
                      suggested: {result.suggestions.map(s => s.value).join(', ')}
                    </div>
                  )}
                </div>
              )}

              <button
                type="button"
                onClick={handleInsert}
                disabled={inserting || !selected.buildable}
                className="px-4 py-2 rounded text-[10px] font-mono bg-forge-green/15 text-forge-green border border-forge-green/30 disabled:opacity-40 flex items-center gap-1.5"
              >
                {inserting ? <Loader2 size={11} className="animate-spin" /> : <Check size={11} />}
                Insert via /cad/standard-part
              </button>
              {insertMsg && (
                <div className={`mt-2 p-2 rounded text-[9px] font-mono ${
                  insertMsg.startsWith('Inserted') ? 'text-forge-green' : 'text-forge-yellow'
                }`}>{insertMsg}</div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
