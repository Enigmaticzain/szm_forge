/**
 * MLLabsView — surfaces every ML/AI-pipeline endpoint already proxied to the
 * ai_service (:8001): training reports, evolution sandbox, ML code
 * generation, knowledge corpus ingestion, design-to-manufacture workflow,
 * and batch simulation. UI only — all intelligence stays in the services.
 */
import { useCallback, useEffect, useState } from 'react';

const card = 'rounded-md border border-white/10 bg-black/40 p-4';
const label = 'mb-1 block text-[10px] font-semibold uppercase tracking-wide text-slate-400';
const input =
  'w-full rounded border border-white/10 bg-slate-950/80 px-2.5 py-1.5 text-[12px] text-slate-100 outline-none focus:border-cyan-400/60';
const btn =
  'rounded bg-cyan-500/25 px-3 py-1.5 text-[11px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40';
const chip = 'rounded border border-white/10 bg-slate-950/60 px-2.5 py-1.5 text-[11px] text-slate-300';

function isRecord(payload: unknown): payload is Record<string, any> {
  return Boolean(payload) && typeof payload === 'object' && !Array.isArray(payload);
}

function findErrorDetail(payload: unknown): unknown {
  if (!isRecord(payload)) return undefined;
  const body = payload;
  for (const key of ['detail', 'error']) {
    if (body[key] !== undefined) return body[key];
  }
  return body.result && typeof body.result === 'object'
    ? findErrorDetail(body.result)
    : undefined;
}

async function callJson(url: string, init?: RequestInit) {
  const res = await fetch(url, init);
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = findErrorDetail(data);
    throw new Error(typeof detail === 'string' ? detail : detail ? JSON.stringify(detail) : `HTTP ${res.status}`);
  }
  if (data && typeof data === 'object' && (data.status === 'unavailable' || data.status === 'fallback' || data.error)) {
    const detail = findErrorDetail(data);
    throw new Error(typeof detail === 'string' ? detail : 'The remote AI service is unavailable');
  }
  return data;
}

function requireRecord(payload: unknown, label: string): Record<string, any> {
  if (!isRecord(payload)) throw new Error(`${label} returned a malformed response`);
  return payload;
}

function requireFiniteNumber(value: unknown, label: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new Error(`${label} returned an invalid numeric result`);
  }
  return value;
}

function requireMlTrainingCount(payload: unknown, key: 'count' | 'patterns_learned', label: string): number {
  const body = requireRecord(payload, label);
  const count = requireFiniteNumber(body[key], `${label} ${key}`);
  if (count <= 0) throw new Error(`${label} returned no validated training records`);
  return count;
}

function requireGeneratedMachines(payload: unknown): GeneratedMachine[] {
  const body = requireRecord(payload, 'ML generation');
  if (!Array.isArray(body.generated) || body.generated.length === 0) {
    throw new Error('The ML generation service returned no validated machines');
  }
  if (body.generated.some((machine: unknown) => !isRecord(machine)
    || ['id', 'name', 'machine_type', 'header', 'source', 'cmake'].some((key) => (
      typeof machine[key] !== 'string' || !machine[key].trim()
    ))
  )) {
    throw new Error('The ML generation service returned a malformed machine DTO');
  }
  return body.generated as GeneratedMachine[];
}

interface CorpusStats {
  total_documents: number;
  by_type: Record<string, number>;
  avg_relevance: number | null;
  relevance_basis?: string;
}

interface GeneratedMachine {
  id: string;
  name: string;
  machine_type: string;
  confidence?: number | null;
  confidence_status?: string | null;
  header: string;
  source: string;
  cmake: string;
}

const SOURCE_TYPES = ['paper', 'patent', 'standard', 'datasheet', 'report', 'failure_analysis', 'vendor_spec', 'regulatory', 'textbook'];

export default function MLLabsView() {
  // ---- ml pipeline ----
  const [mlLog, setMlLog] = useState<string[]>([]);
  const [machines, setMachines] = useState<GeneratedMachine[]>([]);
  const [openMachine, setOpenMachine] = useState<string | null>(null);
  const [machineType, setMachineType] = useState('cnc_mill');
  const [genCount, setGenCount] = useState(1);
  // ---- corpus ----
  const [corpus, setCorpus] = useState<CorpusStats | null>(null);
  const [ingest, setIngest] = useState({ source_type: 'paper', title: '', content: '' });
  const [ingestResult, setIngestResult] = useState<string | null>(null);
  // ---- workflow ----
  const [wfPrompt, setWfPrompt] = useState('steel mounting bracket with M8 holes, 200x100x20 mm');
  const [wfToolpath, setWfToolpath] = useState(true);
  const [wfResult, setWfResult] = useState<Record<string, any> | null>(null);
  // ---- batch ----
  const [variations, setVariations] = useState(10);
  const [batchMsg, setBatchMsg] = useState<string | null>(null);

  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const run = useCallback(async (key: string, fn: () => Promise<void>) => {
    setBusy(key);
    setErr(null);
    try {
      await fn();
    } catch (e) {
      setErr(String((e as Error)?.message ?? e));
    } finally {
      setBusy(null);
    }
  }, []);

  const loadStats = useCallback(() => {
    callJson('/api/corpus/stats').then(setCorpus).catch(() => setCorpus(null));
  }, []);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  const mlIngest = () =>
    run('ml-ingest', async () => {
      const r = await callJson('/api/ml/ingest', { method: 'POST' });
      const count = requireMlTrainingCount(r, 'count', 'ML data ingestion');
      setMlLog(l => [...l, `ingest → ${count} records`]);
    });

  const mlLearn = () =>
    run('ml-learn', async () => {
      const r = await callJson('/api/ml/learn', { method: 'POST' });
      const count = requireMlTrainingCount(r, 'patterns_learned', 'ML pattern learning');
      setMlLog(l => [...l, `learn → ${count} patterns`]);
    });

  const mlGenerate = () =>
    run('ml-generate', async () => {
      setMachines([]);
      setOpenMachine(null);
      const r = await callJson('/api/ml/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ machine_type: machineType, count: genCount }),
      });
      const generated = requireGeneratedMachines(r);
      setMachines(generated);
      setMlLog(l => [...l, `generate → ${generated.length} machine(s) of type "${machineType}"`]);
      setOpenMachine(generated[0].id);
    });

  const submitIngest = () =>
    run('ingest', async () => {
      setIngestResult(null);
      const r = requireRecord(await callJson('/api/ingest-data', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...ingest, metadata: {} }),
      }), 'Knowledge ingest');
      if (typeof r.document_id !== 'string' || typeof r.source_type !== 'string') {
        throw new Error('Knowledge ingest returned a malformed response');
      }
      if (r.entities_extracted !== null || r.relations_extracted !== null
        || typeof r.extraction_status !== 'string') {
        throw new Error('Knowledge ingest returned unsupported AI extraction claims');
      }
      const lexicalCount = Array.isArray(r.lexical_terms) ? r.lexical_terms.length : 0;
      setIngestResult(
        `✓ "${r.source_type}" doc ${String(r.document_id).slice(0, 24)}… stored; `
        + `${lexicalCount} lexical term(s); AI entity/relation extraction unavailable`,
      );
      setIngest(f => ({ ...f, title: '', content: '' }));
      loadStats();
    });

  const runWorkflow = () =>
    run('workflow', async () => {
      setWfResult(null);
      setWfResult(
        requireRecord(await callJson('/api/workflow/design-to-manufacture', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt: wfPrompt, include_toolpath_preview: wfToolpath }),
        }), 'Design workflow')
      );
    });

  const runBatch = () =>
    run('batch', async () => {
      setBatchMsg(null);
      const r = await callJson('/api/batch-simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ num_variations: variations }),
      });
      if (typeof r?.message !== 'string' || !r.message.trim()) {
        throw new Error('Batch learning returned no validated status');
      }
      setBatchMsg(r.message);
    });

  const spec = wfResult?.design?.spec;
  const analysis = wfResult?.analysis;
  const mfg = wfResult?.manufacturing;

  return (
    <div className="h-full overflow-y-auto p-4">
      <div className="mx-auto max-w-6xl space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-[15px] font-semibold tracking-wide text-cyan-300">ML LABS — corpus · remote design workflow</h2>
            <p className="text-[11px] text-slate-400">
              Remote AI and training endpoints fail closed when no validated provider is configured. Deterministic local calculations remain separate.
            </p>
          </div>
          <button onClick={loadStats} className={btn}>↻ REFRESH STATS</button>
        </div>

        {err && <div className="rounded border border-red-500/40 bg-red-950/40 p-2 text-[12px] text-red-300">{err}</div>}

        <div className="grid gap-4 lg:grid-cols-2">
          {/* ---------------- ML pipeline ---------------- */}
          <section className={card}>
            <h3 className="mb-2 text-[13px] font-semibold text-slate-100">🤖 ML pipeline → C++ codegen</h3>
            <div className="mb-2 flex flex-wrap gap-2">
              <button onClick={mlIngest} disabled={busy === 'ml-ingest'} className={btn}>1 · INGEST</button>
              <button onClick={mlLearn} disabled={busy === 'ml-learn'} className={btn}>2 · LEARN</button>
            </div>
            <div className="mb-2 flex gap-2">
              <div className="flex-1">
                <label className={label}>Machine type</label>
                <input className={input} value={machineType} onChange={e => setMachineType(e.target.value)} placeholder="cnc_mill" />
              </div>
              <div className="w-20">
                <label className={label}>Count</label>
                <input className={input} type="number" min={1} max={8} value={genCount} onChange={e => setGenCount(Number(e.target.value) || 1)} />
              </div>
              <div className="flex items-end">
                <button onClick={mlGenerate} disabled={busy === 'ml-generate'} className={btn}>
                  {busy === 'ml-generate' ? '…' : '3 · GENERATE'}
                </button>
              </div>
            </div>
            {machines.length > 0 && (
              <div className="space-y-1.5">
                {machines.map(m => (
                  <div key={m.id} className="rounded border border-white/10 bg-slate-950/60">
                    <button
                      onClick={() => setOpenMachine(openMachine === m.id ? null : m.id)}
                      className="flex w-full items-center justify-between px-2.5 py-1.5 text-left"
                    >
                      <span className="text-[11px] text-slate-200">{m.name}</span>
                      <span className="text-[10px] text-slate-400">{m.confidence_status || 'Confidence not reported'}</span>
                    </button>
                    {openMachine === m.id && (
                      <div className="max-h-64 space-y-2 overflow-y-auto border-t border-white/10 p-2">
                        {(['header', 'source', 'cmake'] as const).map(field =>
                          m[field] ? (
                            <div key={field}>
                              <div className="text-[9px] font-bold uppercase text-slate-500">{field}</div>
                              <pre className="max-h-40 overflow-auto rounded bg-black/70 p-2 text-[10px] leading-snug text-emerald-200/90">{m[field]}</pre>
                            </div>
                          ) : null
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
            {mlLog.length > 0 && (
              <div className="mt-2 max-h-20 overflow-y-auto font-mono text-[10px] text-slate-500">
                {mlLog.slice(-6).map((l, i) => <div key={i}>› {l}</div>)}
              </div>
            )}
          </section>

          {/* ---------------- Corpus ---------------- */}
          <section className={card}>
            <h3 className="mb-2 text-[13px] font-semibold text-slate-100">📚 Knowledge corpus</h3>
            {corpus && (
              <div className="mb-2 flex flex-wrap gap-1.5">
                <span className={chip}><b className="text-white">{corpus.total_documents}</b> docs</span>
                {Object.entries(corpus.by_type).map(([t, n]) => (
                  <span key={t} className={chip}>{t}: <b className="text-cyan-300">{n as number}</b></span>
                ))}
                <span className={chip}>lexical relevance <b className="text-amber-300">{corpus.avg_relevance == null ? 'unavailable' : corpus.avg_relevance.toFixed(2)}</b></span>
              </div>
            )}
            <div className="grid gap-2">
              <div>
                <label className={label}>Source type</label>
                <select className={input} value={ingest.source_type} onChange={e => setIngest(i => ({ ...i, source_type: e.target.value }))}>
                  {SOURCE_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div>
                <label className={label}>Title</label>
                <input className={input} value={ingest.title} onChange={e => setIngest(i => ({ ...i, title: e.target.value }))} placeholder="e.g. Fatigue of welded joints" />
              </div>
              <div>
                <label className={label}>Content</label>
                <textarea className={`${input} h-16 resize-none`} value={ingest.content} onChange={e => setIngest(i => ({ ...i, content: e.target.value }))} placeholder="Paste engineering knowledge — entities & relations are extracted on ingest…" />
              </div>
              <button onClick={submitIngest} disabled={busy === 'ingest' || !ingest.title.trim() || !ingest.content.trim()} className={btn}>
                {busy === 'ingest' ? 'INGESTING…' : '📥 INGEST INTO CORPUS'}
              </button>
            </div>
            {ingestResult && <div className="mt-2 rounded border border-emerald-500/40 bg-emerald-950/40 p-2 text-[11px] text-emerald-300">{ingestResult}</div>}
          </section>
        </div>

        {/* ---------------- Workflow ---------------- */}
        <section className={card}>
          <h3 className="mb-2 text-[13px] font-semibold text-slate-100">🏭 Design → manufacture workflow</h3>
          <div className="mb-2 flex flex-wrap items-end gap-2">
            <div className="min-w-[280px] flex-1">
              <label className={label}>Part description prompt</label>
              <input className={input} value={wfPrompt} onChange={e => setWfPrompt(e.target.value)} />
            </div>
            <label className="flex items-center gap-1.5 pb-1.5 text-[11px] text-slate-300">
              <input type="checkbox" checked={wfToolpath} onChange={e => setWfToolpath(e.target.checked)} /> toolpath preview
            </label>
            <button onClick={runWorkflow} disabled={busy === 'workflow' || !wfPrompt.trim()} className={btn}>
              {busy === 'workflow' ? 'RUNNING…' : '⚙ RUN WORKFLOW'}
            </button>
          </div>
          {wfResult && (
            <div className="grid gap-2 md:grid-cols-3">
              <div className={chip}>
                <div className="text-slate-500">Design</div>
                <div className="text-slate-200">{wfResult.design?.status} · {wfResult.design?.engine}</div>
                {spec && (
                  <div className="mt-1 font-mono text-[10px] text-slate-400">
                    {spec.shape} {spec.length}×{spec.width}×{spec.height} · {spec.material}
                    {spec.hole ? ' · holes' : ''}{spec.thread ? ' · threads' : ''}{spec.fillet ? ' · fillets' : ''}
                  </div>
                )}
                {wfResult.design?.step_download_url && (
                  <a href={wfResult.design.step_download_url} className="mt-1 inline-block text-[11px] text-cyan-300 underline">⬇ STEP download</a>
                )}
              </div>
              <div className={chip}>
                <div className="text-slate-500">Analysis ({analysis?.status})</div>
                {analysis?.bounding_box_mm && (
                  <div className="font-mono text-[10px] text-slate-300">
                    bbox {analysis.bounding_box_mm.x}×{analysis.bounding_box_mm.y}×{analysis.bounding_box_mm.z} mm
                  </div>
                )}
                {analysis?.nominal_volume_mm3 != null && (
                  <div className="font-mono text-[10px] text-slate-300">V ≈ {Number(analysis.nominal_volume_mm3).toLocaleString()} mm³</div>
                )}
                <div className="mt-1 text-[10px] text-slate-500">{analysis?.structural_analysis?.reason || analysis?.basis || ''}</div>
              </div>
              <div className={chip}>
                <div className="text-slate-500">Manufacturing</div>
                <div className={mfg?.status === 'review_required' ? 'text-amber-300' : 'text-slate-200'}>{mfg?.status} · DFM {mfg?.dfm_status}</div>
                {(mfg?.limitations || []).slice(0, 2).map((l: string, i: number) => (
                  <div key={i} className="mt-1 text-[10px] text-slate-500">⚠ {l}</div>
                ))}
                {wfResult.design_id && (
                  <div className="mt-1 font-mono text-[9px] text-slate-600">id {wfResult.design_id}</div>
                )}
              </div>
            </div>
          )}
        </section>

        {/* ---------------- Batch ---------------- */}
        <section className={card}>
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <h3 className="mb-1 text-[13px] font-semibold text-slate-100">⚡ Batch parameter sweep</h3>
              <p className="text-[11px] text-slate-400">Autonomous batch learning is unavailable without a validated provider; local solver routes remain separate.</p>
            </div>
            <div className="w-28">
              <label className={label}>Variations</label>
              <input className={input} type="number" min={1} max={200} value={variations} onChange={e => setVariations(Number(e.target.value) || 1)} />
            </div>
            <button onClick={runBatch} disabled={busy === 'batch'} className={btn}>
              {busy === 'batch' ? 'DISPATCHING…' : '🚀 DISPATCH BATCH'}
            </button>
            {batchMsg && <span className="pb-1.5 text-[11px] text-emerald-300">{batchMsg}</span>}
          </div>
        </section>
      </div>
    </div>
  );
}
