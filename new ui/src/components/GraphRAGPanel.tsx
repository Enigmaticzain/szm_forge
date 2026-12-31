import React, { useState } from 'react';
import {
  queryGraphRAG,
  queryReasoning,
  type GraphRAGResult,
  type ReasoningResult,
} from '../services/forgeApi';
import { Network, Search, MessageSquare, Zap, Target } from 'lucide-react';
import { useBackend } from '../store/BackendContext';

type PanelMode = 'graphrag' | 'reasoning';
type PanelResult =
  | { mode: 'graphrag'; data: GraphRAGResult }
  | { mode: 'reasoning'; data: ReasoningResult };

export const GraphRAGPanel: React.FC = () => {
  const backend = useBackend();
  const [query, setQuery] = useState('');
  const [mode, setMode] = useState<PanelMode>('graphrag');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PanelResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const selectMode = (nextMode: PanelMode) => {
    if (loading) return;
    setMode(nextMode);
    setResult(null);
    setError(null);
  };

  const handleQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    const problem = query.trim();
    if (!problem) return;
    const requestedMode = mode;
    setResult(null);
    setError(null);
    if (!backend.remoteEnabled || backend.remoteReachable !== true) {
      setError('Remote knowledge and reasoning services are unavailable. No AI answer was generated.');
      return;
    }

    setLoading(true);
    try {
      if (requestedMode === 'graphrag') {
        const data = await queryGraphRAG(problem);
        if (!data || data.status === 'unavailable' || data.error) {
          throw new Error(data?.error || 'The knowledge service is unavailable');
        }
        if (typeof data.answer !== 'string' || !data.answer.trim()) {
          throw new Error('The knowledge service returned no validated answer');
        }
        setResult({ mode: 'graphrag', data });
      } else {
        const data = await queryReasoning(problem, 'forward_chain');
        if (!data || data.status === 'unavailable' || data.error) {
          throw new Error(data?.error || 'The reasoning service is unavailable');
        }
        if (typeof data.answer !== 'string' || !data.answer.trim()) {
          throw new Error('The reasoning service returned no validated answer');
        }
        setResult({ mode: 'reasoning', data });
      }
    } catch (err) {
      setResult(null);
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-full flex flex-col bg-forge-panel p-4">
      <div className="flex items-center gap-2 mb-4">
        <Network size={16} className="text-forge-purple" />
        <span className="text-[12px] font-bold tracking-widest text-forge-text-dim">GraphRAG & Causal Reasoning</span>
      </div>

      <div className="flex gap-2 mb-4" role="group" aria-label="Knowledge query mode">
        <button
          type="button"
          aria-pressed={mode === 'graphrag'}
          disabled={loading}
          onClick={() => selectMode('graphrag')}
          className={`px-3 py-1.5 text-[10px] font-mono rounded ${mode === 'graphrag' ? 'bg-forge-purple text-white' : 'bg-forge-surface text-forge-text-muted hover:text-forge-text'}`}
        >
          GraphRAG
        </button>
        <button
          type="button"
          aria-pressed={mode === 'reasoning'}
          disabled={loading}
          onClick={() => selectMode('reasoning')}
          className={`px-3 py-1.5 text-[10px] font-mono rounded ${mode === 'reasoning' ? 'bg-forge-accent text-white' : 'bg-forge-surface text-forge-text-muted hover:text-forge-text'}`}
        >
          Causal Reasoning
        </button>
      </div>

      <form onSubmit={handleQuery} className="flex gap-2 mb-4">
        <input
          type="text"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder={mode === 'graphrag' ? "Ask the engineering knowledge graph..." : "Enter a design problem..."}
          className="flex-1 bg-forge-dark border border-forge-border rounded px-3 py-2 text-[11px] font-mono text-forge-text focus:outline-none focus:border-forge-purple/50"
        />
        <button
          type="submit"
          disabled={loading}
          className="px-4 py-2 bg-forge-purple text-white rounded font-mono text-[10px] hover:bg-forge-purple/80 transition-colors flex items-center gap-2 disabled:opacity-50"
        >
          {loading ? 'PROCESSING...' : <><Search size={12} /> QUERY</>}
        </button>
      </form>

      <div className="flex-1 bg-forge-dark rounded border border-forge-border p-4 overflow-y-auto custom-scrollbar">
        {!result && !loading && !error && (
          <div className="h-full flex flex-col items-center justify-center text-forge-text-muted opacity-50">
            <MessageSquare size={32} className="mb-2" />
            <p className="text-[11px] font-mono">
              {mode === 'graphrag' ? 'Ask questions to traverse the engineering ontology.' : 'Analyze failure modes and design constraints.'}
            </p>
          </div>
        )}

        {loading && (
          <div className="text-[11px] font-mono text-forge-text-muted animate-pulse">
            <Zap size={14} className="inline mr-2 text-forge-accent" /> Querying the remote service...
          </div>
        )}

        {error && <p role="alert" className="text-[11px] leading-relaxed text-forge-red">{error}</p>}

        {result?.mode === 'graphrag' && (
          <div className="space-y-4 text-forge-text">
            <div className="text-[12px] whitespace-pre-wrap">{result.data.answer}</div>
            {result.data.confidence_status && <p className="text-[10px] leading-relaxed text-forge-text-muted">{result.data.confidence_status}</p>}
            {result.data.context && result.data.context.length > 0 && (
              <div className="mt-4 pt-4 border-t border-forge-border/50">
                <span className="text-[10px] font-bold text-forge-text-dim block mb-2">GRAPH CONTEXT USED</span>
                <ul className="space-y-1">
                  {result.data.context.map((ctx, i) => (
                    <li key={i} className="text-[10px] font-mono text-forge-text-muted bg-forge-surface/30 p-2 rounded">
                      {JSON.stringify(ctx)}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {result?.mode === 'reasoning' && (
          <div className="space-y-4 text-forge-text">
            <div className="flex items-center gap-2 text-forge-accent text-[11px] font-bold uppercase">
              <Target size={14} /> Mode: {result.data.mode || 'reasoning'}
            </div>
            <div className="text-[11px] leading-relaxed whitespace-pre-wrap">{result.data.answer}</div>
            {result.data.confidence_status && <p className="text-[10px] leading-relaxed text-forge-text-muted">{result.data.confidence_status}</p>}
          </div>
        )}
      </div>
    </div>
  );
};
