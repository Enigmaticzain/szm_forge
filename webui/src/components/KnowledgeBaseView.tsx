/**
 * KnowledgeBaseView — GraphRAG query console for the SZM engineering KB.
 *
 * Backend: ai_service (already in repo) via the node proxy —
 *   GET  /api/kg/stats        → entity counts by ontology type
 *   GET  /api/llm/status      → configured LLM provider (optional)
 *   POST /api/graphrag/query  → validated answer + KG context + textual confidence status
 * No new AI code — this is UI glue over the existing service.
 */
import { useEffect, useState } from 'react';
import KnowledgeGraphExplorer from './KnowledgeGraphExplorer';

interface KgStats {
  nodes: number;
  edges: number;
  node_types: Record<string, number>;
}

interface LlmStatus {
  provider: string;
  ready: boolean;
  detail: string;
}

interface GraphRagResult {
  query?: string;
  status?: string;
  answer?: string;
  error?: string;
  context?: unknown[];
  /** Present only for backwards compatibility; never render it as a score. */
  confidence?: number | null;
  confidence_status?: string | null;
  matchedTerms?: (string | number)[];
  llm_provider?: string;
  llm_generated?: boolean;
}

function findErrorDetail(payload: unknown): unknown {
  if (!payload || typeof payload !== 'object') return undefined;
  const body = payload as Record<string, unknown>;
  for (const key of ['detail', 'error']) {
    if (body[key] !== undefined) return body[key];
  }
  return body.result && typeof body.result === 'object'
    ? findErrorDetail(body.result)
    : undefined;
}

function errorMessage(payload: unknown, status: number): string {
  const detail = findErrorDetail(payload);
  if (typeof detail === 'string') return detail;
  if (detail !== undefined) return JSON.stringify(detail) ?? `HTTP ${status}`;
  return `HTTP ${status}`;
}

const EXAMPLES = [
  'What is the yield strength of aluminum 6061?',
  'When does Euler column buckling govern a slender strut?',
  'Which heat treatment increases surface hardness of steel?',
  'What are the AGMA gear standards used for?',
  'Explain the von Mises criterion for ductile failure',
];

const chip =
  'rounded-md border border-white/10 bg-black/55 px-2.5 py-1.5 text-[11px] leading-tight text-slate-200 backdrop-blur';

const TYPE_COLORS: Record<string, string> = {
  material: 'text-amber-300',
  equation: 'text-cyan-300',
  process: 'text-emerald-300',
  machine_element: 'text-sky-300',
  system: 'text-violet-300',
  treatment: 'text-rose-300',
  standard: 'text-slate-300',
};

export default function KnowledgeBaseView() {
  const [stats, setStats] = useState<KgStats | null>(null);
  const [llm, setLlm] = useState<LlmStatus | null>(null);
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<GraphRagResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [tab, setTab] = useState<'ask' | 'graph'>('ask');

  useEffect(() => {
    fetch('/api/kg/stats')
      .then(r => (r.ok ? r.json() : null))
      .then(setStats)
      .catch(() => setStats(null));
    fetch('/api/llm/status')
      .then(r => (r.ok ? r.json() : null))
      .then(setLlm)
      .catch(() => setLlm(null));
  }, []);

  const ask = async (q: string) => {
    const question = q.trim();
    if (!question || busy) return;
    setBusy(true);
    setErr(null);
    setResult(null);
    try {
      const res = await fetch('/api/graphrag/query', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ query: question }),
      });
      const payload: unknown = await res.json().catch(() => null);
      if (!res.ok) throw new Error(errorMessage(payload, res.status));
      if (!payload || typeof payload !== 'object') {
        throw new Error('The knowledge service returned no validated answer');
      }
      const data = payload as GraphRagResult;
      if (data.status === 'unavailable' || data.status === 'fallback' || data.error) {
        throw new Error(data.error || 'The knowledge service is unavailable');
      }
      if (typeof data.answer !== 'string' || !data.answer.trim()) {
        throw new Error('The knowledge service returned no validated answer');
      }
      setResult(data);
    } catch (e) {
      setResult(null);
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex h-full">
      {/* left: KB inventory */}
      <div className="w-72 shrink-0 overflow-y-auto border-r border-white/10 bg-[#0d1219] p-3">
        <h2 className="mb-2 text-[13px] font-semibold tracking-wide text-cyan-300">KNOWLEDGE BASE</h2>
        {stats ? (
          <>
            <div className={`${chip} mb-2 !bg-black/40`}>
              <div className="text-lg font-bold text-white">{stats.nodes}</div>
              <div className="text-slate-400">entities · {stats.edges} relationships</div>
            </div>
            <div className="space-y-1">
              {Object.entries(stats.node_types)
                .sort((a, b) => b[1] - a[1])
                .map(([type, count]) => (
                  <div key={type} className="flex items-center justify-between rounded bg-slate-800/50 px-2 py-1 text-[11px]">
                    <span className={TYPE_COLORS[type] ?? 'text-slate-300'}>{type.replace('_', ' ')}</span>
                    <span className="font-mono text-slate-200">{count}</span>
                  </div>
                ))}
            </div>
          </>
        ) : (
          <div className={`${chip} !bg-black/40 text-slate-400`}>
            AI service offline — start ai_service on :8001 (uvicorn main:app)
          </div>
        )}
        <div className={`${chip} mt-2 !bg-black/40`}>
          <div className="mb-0.5 font-semibold text-slate-300">LLM provider</div>
          {llm ? (
            <div className={llm.provider === 'none' ? 'text-slate-400' : 'text-emerald-300'}>
              {llm.provider} · {llm.ready ? 'ready' : 'not ready'}
              <div className="mt-0.5 text-[10px] text-slate-500">{llm.detail}</div>
            </div>
          ) : (
            <div className="text-slate-500">unknown</div>
          )}
        </div>
      </div>

      {/* right: query console / graph explorer */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <div className="flex shrink-0 gap-1 border-b border-white/10 bg-[#0d1219] px-3 py-1.5">
          <button
            onClick={() => setTab('ask')}
            className={`rounded px-2.5 py-1 text-[11px] font-semibold ${
              tab === 'ask' ? 'bg-cyan-500/25 text-cyan-100' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            ASK
          </button>
          <button
            onClick={() => setTab('graph')}
            className={`rounded px-2.5 py-1 text-[11px] font-semibold ${
              tab === 'graph' ? 'bg-cyan-500/25 text-cyan-100' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            GRAPH
          </button>
        </div>
        {tab === 'graph' ? (
          <KnowledgeGraphExplorer />
        ) : (
        <div className="flex-1 overflow-y-auto p-4">
        <div className="mx-auto max-w-3xl">
          <div className="mb-3 flex gap-2">
            <input
              value={query}
              onChange={e => setQuery(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && ask(query)}
              placeholder="Ask the engineering knowledge base… (materials, equations, processes, standards)"
              className="flex-1 rounded-md border border-white/10 bg-slate-900/80 px-3 py-2 text-[13px] text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-400/50"
            />
            <button
              onClick={() => ask(query)}
              disabled={busy || !query.trim()}
              className="rounded-md bg-cyan-500/25 px-4 py-2 text-[13px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40"
            >
              {busy ? 'QUERYING…' : 'ASK'}
            </button>
          </div>

          <div className="mb-4 flex flex-wrap gap-1.5">
            {EXAMPLES.map(ex => (
              <button
                key={ex}
                onClick={() => {
                  setQuery(ex);
                  ask(ex);
                }}
                className="rounded-full border border-white/10 bg-slate-800/60 px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-400/40 hover:text-cyan-200"
              >
                {ex}
              </button>
            ))}
          </div>

          {err && (
            <div className="mb-3 rounded-md border border-red-500/40 bg-red-950/40 p-3 text-[12px] text-red-300">{err}</div>
          )}

          {result && (
            <div className="space-y-3">
              <div className="rounded-md border border-cyan-400/20 bg-slate-900/60 p-3">
                <div className="mb-1 flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-cyan-300">Answer</span>
                  <span className="flex items-center gap-2 text-[11px] text-slate-400">
                    <span className="rounded bg-slate-800 px-1.5 py-0.5">
                      {result.confidence_status || 'Confidence not reported'}
                    </span>
                    <span className="rounded bg-slate-800 px-1.5 py-0.5">
                      {result.llm_generated ? `LLM: ${result.llm_provider}` : 'KG verbatim (no LLM configured)'}
                    </span>
                  </span>
                </div>
                <pre className="whitespace-pre-wrap font-sans text-[13px] leading-relaxed text-slate-100">{result.answer}</pre>
              </div>

              {Array.isArray(result.matchedTerms) && result.matchedTerms.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {result.matchedTerms.map((t, i) => (
                    <span key={i} className="rounded-full bg-slate-800/70 px-2 py-0.5 text-[10px] text-slate-300">
                      {String(t)}
                    </span>
                  ))}
                </div>
              )}

              {Array.isArray(result.context) && result.context.length > 0 && (
                <div className="rounded-md border border-white/10 bg-black/40 p-3">
                  <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                    Knowledge graph context ({result.context.length})
                  </div>
                  <ul className="space-y-1">
                    {result.context.slice(0, 12).map((c, i) => (
                      <li key={i} className="font-mono text-[11px] text-slate-300">
                        {typeof c === 'string' ? c : JSON.stringify(c)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {!result && !err && (
            <div className={`${chip} !bg-black/30 text-slate-400`}>
              GraphRAG over the seeded SZM ontology — ask about materials, physics equations, manufacturing
              processes, machine elements, treatments, or standards. Answers cite KG context; an LLM provider
              can be configured later for synthesis.
            </div>
          )}
        </div>
        </div>
        )}
      </div>
    </div>
  );
}
