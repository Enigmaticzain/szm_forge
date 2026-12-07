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

async function callJson(url: string, init?: RequestInit) {
  const res = await fetch(url, init);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
  return data;
}

interface TrainingReport {
  total_episodes: number;
  successful: number;
  success_rate: number;
  current_phase: string;
  avg_reward: number;
  statistics: Record<string, unknown>;
}

interface CorpusStats {
  total_documents: number;
  by_type: Record<string, number>;
  avg_relevance: number;
}

interface GeneratedMachine {
  id: string;
  name: string;
  machine_type: string;
  confidence: number;
  header: string;
  source: string;
  cmake: string;
}

const SOURCE_TYPES = ['paper', 'patent', 'standard', 'datasheet', 'report', 'failure_analysis', 'vendor_spec', 'regulatory', 'textbook'];

export default function MLLabsView() {
  // ---- training ----
  const [report, setReport] = useState<TrainingReport | null>(null);
  const [benchmark, setBenchmark] = useState<{ runs: number; success_rate: number; average_time_seconds: number; benchmark_score: number } | null>(null);
  // ---- evolution ----
  const [mutation, setMutation] = useState<Record<string, unknown> | null>(null);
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
    callJson('/api/training/report').then(setReport).catch(() => setReport(null));
    callJson('/api/corpus/stats').then(setCorpus).catch(() => setCorpus(null));
  }, []);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  const runBenchmark = () =>
    run('benchmark', async () => {
      setBenchmark(await callJson('/api/evolution/benchmark', { method: 'POST' }));
      loadStats();
    });

  const runMutation = () =>
    run('mutate', async () => {
      setMutation(await callJson('/api/evolution/mutate', { method: 'POST' }));
    });

  const mlIngest = () =>
    run('ml-ingest', async () => {
      const r = await callJson('/api/ml/ingest', { method: 'POST' });
      setMlLog(l => [...l, `ingest → ${r.count} records`]);
    });

  const mlLearn = () =>
    run('ml-learn', async () => {
      const r = await callJson('/api/ml/learn', { method: 'POST' });
      setMlLog(l => [...l, `learn → ${r.patterns_learned} patterns`]);
    });

  const mlGenerate = () =>
    run('ml-generate', async () => {
      const r = await callJson('/api/ml/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ machine_type: machineType, count: genCount }),
      });
      setMachines(r.generated || []);
      setMlLog(l => [...l, `generate → ${(r.generated || []).length} machine(s) of type "${machineType}"`]);
      if (r.generated?.length) setOpenMachine(r.generated[0].id);
    });

  const submitIngest = () =>
    run('ingest', async () => {
      const r = await callJson('/api/ingest-data', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...ingest, metadata: {} }),
      });
      setIngestResult(
        `✓ "${r.source_type}" doc ${String(r.document_id).slice(0, 24)}… — ${r.entities_extracted} entities, ${r.relations_extracted} relations extracted`
      );
      setIngest(f => ({ ...f, title: '', content: '' }));
      loadStats();
    });

  const runWorkflow = () =>
    run('workflow', async () => {
      setWfResult(
        await callJson('/api/workflow/design-to-manufacture', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt: wfPrompt, include_toolpath_preview: wfToolpath }),
        })
      );
    });

  const runBatch = () =>
    run('batch', async () => {
      const r = await callJson('/api/batch-simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ num_variations: variations }),
      });
      setBatchMsg(r.message || 'dispatched');
    });

  const exportTraining = () =>
    run('export', async () => {
      const r = await callJson('/api/training/export?filepath=/tmp/szm_training_export.json', { method: 'POST' });
      setMlLog(l => [...l, `export → ${r.filepath}`]);
    });

  const spec = wfResult?.design?.spec;
  const analysis = wfResult?.analysis;
  const mfg = wfResult?.manufacturing;

  return (
    <div className="h-full overflow-y-auto p-4">
      <div className="mx-auto max-w-6xl space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-[15px] font-semibold tracking-wide text-cyan-300">ML LABS — training · evolution · corpus · workflow</h2>
            <p className="text-[11px] text-slate-400">
              Every endpoint below runs in the AI service (:8001, proxied). Simulated telemetry is documented as such.
            </p>
          </div>
          <button onClick={loadStats} className={btn}>↻ REFRESH STATS</button>
        </div>

        {err && <div className="rounded border border-red-500/40 bg-red-950/40 p-2 text-[12px] text-red-300">{err}</div>}

        <div className="grid gap-4 lg:grid-cols-2">
          {/* ---------------- Training ---------------- */}
          <section className={card}>
            <h3 className="mb-2 text-[13px] font-semibold text-slate-100">🧠 Training loop</h3>
            {report ? (
              <div className="mb-3 grid grid-cols-2 gap-2 md:grid-cols-4">
                <div className={chip}><div className="text-base font-bold text-white">{report.total_episodes}</div><div className="text-slate-500">episodes</div></div>
                <div className={chip}><div className="text-base font-bold text-emerald-300">{Math.round(report.success_rate * 100)}%</div><div className="text-slate-500">success · {report.successful} ok</div></div>
                <div className={chip}><div className="text-base font-bold text-cyan-300">{report.avg_reward?.toFixed?.(2) ?? report.avg_reward}</div><div className="text-slate-500">avg reward</div></div>
                <div className={chip}><div className="truncate text-base font-bold text-amber-300">{report.current_phase}</div><div className="text-slate-500">phase</div></div>
              </div>
            ) : (
              <div className="mb-3 text-[11px] text-slate-500">Loading report…</div>
            )}
            <div className="flex flex-wrap gap-2">
              <button onClick={runBenchmark} disabled={busy === 'benchmark'} className={btn}>
                {busy === 'benchmark' ? 'RUNNING…' : '▶ RUN BENCHMARK (3 runs)'}
              </button>
              <button onClick={exportTraining} disabled={busy === 'export'} className={btn}>
                {busy === 'export' ? 'EXPORTING…' : '⬇ EXPORT TRAINING DATA'}
              </button>
            </div>
            {benchmark && (
              <div className={`${chip} mt-2`}>
                Benchmark: score <b className="text-emerald-300">{benchmark.benchmark_score}</b> · success{' '}
                {Math.round(benchmark.success_rate * 100)}% · avg {benchmark.average_time_seconds.toFixed(4)}s/run · {benchmark.runs} runs
              </div>
            )}
          </section>

          {/* ---------------- Evolution ---------------- */}
          <section className={card}>
            <h3 className="mb-2 text-[13px] font-semibold text-slate-100">🧬 Evolution sandbox</h3>
            <p className="mb-2 text-[11px] text-slate-400">
              Mutates one sandbox parameter, scores it, and adopts only if it beats the incumbent.
            </p>
            <button onClick={runMutation} disabled={busy === 'mutate'} className={btn}>
              {busy === 'mutate' ? 'MUTATING…' : '🧪 RUN MUTATION'}
            </button>
            {mutation && (
              <div className="mt-2 space-y-1 text-[11px]">
                <div className="text-slate-300">
                  Tested <b className="text-cyan-300">{String(mutation.mutation_tested)}</b> → {String(mutation.new_value)} · score{' '}
                  <b>{String(mutation.score)}</b> ·{' '}
                  <span className={mutation.adopted ? 'text-emerald-300' : 'text-slate-500'}>
                    {mutation.adopted ? 'ADOPTED' : 'not adopted'}
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries((mutation.current_params as Record<string, number>) || {}).map(([k, v]) => (
                    <span key={k} className="rounded bg-slate-900/70 px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
                      {k}={v}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </section>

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
                      <span className="text-[10px] font-bold text-emerald-300">{Math.round(m.confidence * 100)}% conf</span>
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
                <span className={chip}>avg relevance <b className="text-amber-300">{corpus.avg_relevance?.toFixed?.(2) ?? corpus.avg_relevance}</b></span>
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
              <p className="text-[11px] text-slate-400">Dispatches headless variations to the background pool (results feed the learned graph).</p>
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
