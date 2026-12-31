/**
 * SettingsView — core app configuration.
 *
 * - LLM provider config (none / ollama / openai_compatible / szm_adapter),
 *   persisted hot via the ai_service (GET/POST /api/llm/config, proxied).
 *   openai_compatible covers every free/hosted standard endpoint: Ollama /v1,
 *   LM Studio, vLLM, llama.cpp server, OpenRouter, Groq, …
 * - Service health (backend / AI / CAD kernel) via /api/system/health.
 * - State persistence info + factory reset via /api/system/persistence|reset.
 */
import { useCallback, useEffect, useState } from 'react';

interface LlmStatus {
  provider: string;
  ready: boolean;
  detail: string;
  model?: string;
  base_url?: string;
  has_api_key?: boolean;
  available_models?: string[];
}

interface LlmConfig {
  effective: {
    provider: string;
    ollama_url: string;
    ollama_model: string;
    openai_base_url: string;
    openai_model: string;
    openai_api_key_set: boolean;
    openai_api_key_masked: string;
    max_new_tokens: number;
    temperature: number;
  };
  stored_has_api_key: boolean;
  config_path: string;
  providers: string[];
}

interface Health {
  backend: { status: string; uptimeSec: number };
  ai: { status: string; detail?: unknown };
  cad: { status: string; detail?: unknown; reason?: string };
  persistence: { enabled: boolean; lastSavedAt: string | null };
}

interface Persistence {
  enabled: boolean;
  file: string;
  lastSavedAt: string | null;
  lastBytes: number;
  lastError: string | null;
  loadError: string | null;
  counts: { materials: number; components: number; assemblies: number; instances: number };
}

const card = 'rounded-md border border-white/10 bg-black/40 p-4';
const label = 'mb-1 block text-[10px] font-semibold uppercase tracking-wide text-slate-400';
const input =
  'w-full rounded border border-white/10 bg-slate-950/80 px-2.5 py-1.5 text-[12px] text-slate-100 outline-none focus:border-cyan-400/60';

const PROVIDER_HINTS: Record<string, string> = {
  none: 'No LLM — matching seeded-ontology context is returned verbatim; if no grounded answer is available, the service returns an explicit 503.',
  ollama: 'Free & local. Run `ollama serve` then pick a model you pulled (ollama pull llama3.2).',
  openai_compatible:
    'Any OpenAI-standard endpoint: OpenRouter & Groq free tiers, LM Studio, vLLM, llama.cpp server, or Ollama\u2019s /v1 API.',
  szm_adapter: 'Local Qwen2.5 + SZM LoRA adapter via transformers/PEFT (needs torch installed).',
};

export default function SettingsView() {
  // ---- LLM config state ----
  const [cfg, setCfg] = useState<LlmConfig | null>(null);
  const [status, setStatus] = useState<LlmStatus | null>(null);
  const [form, setForm] = useState({
    provider: 'none',
    ollama_url: 'http://localhost:11434',
    ollama_model: '',
    openai_base_url: '',
    openai_model: '',
    openai_api_key: '',
  });
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);

  // ---- health / persistence ----
  const [health, setHealth] = useState<Health | null>(null);
  const [persist, setPersist] = useState<Persistence | null>(null);
  const [resetting, setResetting] = useState(false);

  const loadAll = useCallback(async () => {
    try {
      const [cfgRes, stRes, hRes, pRes] = await Promise.all([
        fetch('/api/llm/config'),
        fetch('/api/llm/status'),
        fetch('/api/system/health'),
        fetch('/api/system/persistence'),
      ]);
      if (cfgRes.ok) {
        const data: LlmConfig = await cfgRes.json();
        setCfg(data);
        setForm({
          provider: data.effective.provider,
          ollama_url: data.effective.ollama_url || 'http://localhost:11434',
          ollama_model: data.effective.ollama_model || '',
          openai_base_url: data.effective.openai_base_url || '',
          openai_model: data.effective.openai_model || '',
          openai_api_key: '',
        });
      }
      if (stRes.ok) setStatus(await stRes.json());
      if (hRes.ok) setHealth(await hRes.json());
      if (pRes.ok) setPersist(await pRes.json());
    } catch {
      setMsg({ kind: 'err', text: 'Some settings endpoints are unreachable.' });
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const save = async () => {
    setSaving(true);
    setMsg(null);
    try {
      const res = await fetch('/api/llm/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
      setMsg({ kind: 'ok', text: `✓ Saved — provider now "${data.config.provider}" (hot-reloaded, no restart).` });
      if (data.llm_status) setStatus(data.llm_status);
      await loadAll();
    } catch (e) {
      setMsg({ kind: 'err', text: String((e as Error)?.message ?? e) });
    } finally {
      setSaving(false);
    }
  };

  const factoryReset = async () => {
    if (!window.confirm('Reset all materials, components, assemblies and BOM masses to factory seed data?')) return;
    setResetting(true);
    try {
      const res = await fetch('/api/system/reset', { method: 'POST' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setMsg({ kind: 'ok', text: '✓ Factory reset done — seed data restored and re-persisted.' });
      await loadAll();
    } catch (e) {
      setMsg({ kind: 'err', text: String((e as Error)?.message ?? e) });
    } finally {
      setResetting(false);
    }
  };

  const provider = form.provider;

  return (
    <div className="h-full overflow-y-auto p-4">
      <div className="mx-auto max-w-4xl space-y-4">
        <div>
          <h2 className="text-[15px] font-semibold tracking-wide text-cyan-300">SETTINGS — core configuration</h2>
          <p className="text-[11px] text-slate-400">
            LLM provider, service health, and state persistence. Config is hot-reloaded — no restarts needed.
          </p>
        </div>

        {msg && (
          <div
            className={`rounded border p-2 text-[12px] ${
              msg.kind === 'ok'
                ? 'border-emerald-500/40 bg-emerald-950/40 text-emerald-300'
                : 'border-red-500/40 bg-red-950/40 text-red-300'
            }`}
          >
            {msg.text}
          </div>
        )}

        {/* ---------------- LLM provider ---------------- */}
        <section className={card}>
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-[13px] font-semibold text-slate-100">🤖 LLM provider (GraphRAG answer synthesis)</h3>
            {status && (
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  status.provider === 'none'
                    ? 'bg-slate-500/20 text-slate-300'
                    : status.ready
                      ? 'bg-emerald-500/20 text-emerald-300'
                      : 'bg-amber-500/20 text-amber-300'
                }`}
              >
                {status.provider === 'none' ? 'OFFLINE-GROUNDED' : status.ready ? 'READY' : 'NOT READY'}
              </span>
            )}
          </div>

          <div className="mb-3 grid grid-cols-2 gap-2 md:grid-cols-4">
            {(cfg?.providers ?? ['none', 'ollama', 'openai_compatible', 'szm_adapter']).map((p) => (
              <button
                key={p}
                onClick={() => setForm((f) => ({ ...f, provider: p }))}
                className={`rounded border px-2 py-2 text-[11px] font-semibold transition ${
                  provider === p
                    ? 'border-cyan-400/70 bg-cyan-500/20 text-cyan-100'
                    : 'border-white/10 bg-slate-950/60 text-slate-400 hover:border-white/25'
                }`}
              >
                {p === 'openai_compatible' ? 'OPENAI-COMPAT' : p.toUpperCase().replace('_', ' ')}
              </button>
            ))}
          </div>

          <p className="mb-3 rounded bg-slate-900/60 p-2 text-[11px] leading-relaxed text-slate-400">
            {PROVIDER_HINTS[provider] ?? ''}
            {provider === 'openai_compatible' && (
              <>
                {' '}Example free setup: base URL <code className="text-cyan-300">https://openrouter.ai/api/v1</code>,
                model <code className="text-cyan-300">meta-llama/llama-3.1-8b-instruct:free</code>.
              </>
            )}
          </p>

          <div className="grid gap-3 md:grid-cols-2">
            {provider === 'ollama' && (
              <>
                <div>
                  <label className={label}>Ollama base URL</label>
                  <input className={input} value={form.ollama_url}
                    onChange={e => setForm(f => ({ ...f, ollama_url: e.target.value }))} />
                </div>
                <div>
                  <label className={label}>Model</label>
                  <input className={input} placeholder="llama3.2" value={form.ollama_model}
                    onChange={e => setForm(f => ({ ...f, ollama_model: e.target.value }))} />
                </div>
              </>
            )}
            {provider === 'openai_compatible' && (
              <>
                <div>
                  <label className={label}>Base URL (…/v1)</label>
                  <input className={input} placeholder="https://openrouter.ai/api/v1" value={form.openai_base_url}
                    onChange={e => setForm(f => ({ ...f, openai_base_url: e.target.value }))} />
                </div>
                <div>
                  <label className={label}>Model id</label>
                  <input className={input} placeholder="meta-llama/llama-3.1-8b-instruct:free" value={form.openai_model}
                    onChange={e => setForm(f => ({ ...f, openai_model: e.target.value }))} />
                </div>
                <div className="md:col-span-2">
                  <label className={label}>
                    API key {cfg?.effective.openai_api_key_set ? `(stored: ${cfg.effective.openai_api_key_masked} — leave blank to keep)` : '(optional for local servers)'}
                  </label>
                  <input className={input} type="password" placeholder="sk-…" value={form.openai_api_key}
                    onChange={e => setForm(f => ({ ...f, openai_api_key: e.target.value }))} />
                </div>
              </>
            )}
            {provider === 'szm_adapter' && (
              <div className="md:col-span-2 text-[11px] text-slate-400">
                Uses the local Qwen2.5-1.5B + SZM LoRA adapter (env-configured paths). Requires torch/transformers/peft.
              </div>
            )}
            {provider === 'none' && (
              <div className="md:col-span-2 text-[11px] text-slate-400">
                Answers stay 100% grounded in the seeded knowledge graph — no external calls, zero cost.
              </div>
            )}
          </div>

          <div className="mt-3 flex items-center gap-3">
            <button onClick={save} disabled={saving}
              className="rounded bg-cyan-500/25 px-4 py-1.5 text-[12px] font-semibold text-cyan-100 hover:bg-cyan-500/40 disabled:opacity-40">
              {saving ? 'SAVING…' : '💾 SAVE CONFIG'}
            </button>
            {status && (
              <span className="text-[11px] text-slate-400">
                Status: <span className={status.ready || status.provider === 'none' ? 'text-emerald-300' : 'text-amber-300'}>{status.detail || '—'}</span>
              </span>
            )}
          </div>
          {status?.available_models && status.available_models.length > 0 && (
            <div className="mt-2 text-[10px] text-slate-500">
              Endpoint models: {status.available_models.slice(0, 12).join(', ')}
              {status.available_models.length > 12 ? ' …' : ''}
            </div>
          )}
        </section>

        {/* ---------------- Service health ---------------- */}
        <section className={card}>
          <h3 className="mb-3 text-[13px] font-semibold text-slate-100">🩺 Service health</h3>
          <div className="grid gap-2 md:grid-cols-3">
            {[
              { name: 'Backend (node :8000)', s: health?.backend.status, extra: health ? `up ${health.backend.uptimeSec}s` : '' },
              { name: 'AI service (:8001)', s: health?.ai.status, extra: '' },
              { name: 'CAD kernel (:8010)', s: health?.cad.status, extra: health?.cad.reason || '' },
            ].map((svc) => (
              <div key={svc.name} className="flex items-center justify-between rounded border border-white/10 bg-slate-950/60 px-3 py-2">
                <span className="text-[11px] text-slate-300">{svc.name}</span>
                <span className="flex items-center gap-1.5">
                  <span className={`h-2 w-2 rounded-full ${
                    svc.s === 'online' ? 'bg-emerald-400' : svc.s === 'unknown' || !svc.s ? 'bg-slate-500' : 'bg-red-400'
                  }`} />
                  <span className="text-[10px] font-bold uppercase text-slate-400">{svc.s ?? '…'} {svc.extra}</span>
                </span>
              </div>
            ))}
          </div>
        </section>

        {/* ---------------- Persistence ---------------- */}
        <section className={card}>
          <h3 className="mb-3 text-[13px] font-semibold text-slate-100">💾 State persistence</h3>
          {persist ? (
            <div className="grid gap-2 text-[11px] text-slate-300 md:grid-cols-2">
              <div className="rounded border border-white/10 bg-slate-950/60 px-3 py-2">
                <div className="text-slate-500">Mode</div>
                <div className={persist.enabled ? 'text-emerald-300' : 'text-amber-300'}>
                  {persist.enabled ? 'ACTIVE — atomic JSON snapshots every 5s + on shutdown' : 'DISABLED (test mode)'}
                </div>
              </div>
              <div className="rounded border border-white/10 bg-slate-950/60 px-3 py-2">
                <div className="text-slate-500">Last saved</div>
                <div>{persist.lastSavedAt ? new Date(persist.lastSavedAt).toLocaleString() : 'not yet'} {persist.lastBytes ? `· ${(persist.lastBytes / 1024).toFixed(1)} kB` : ''}</div>
              </div>
              <div className="rounded border border-white/10 bg-slate-950/60 px-3 py-2 md:col-span-2">
                <div className="text-slate-500">File</div>
                <div className="truncate font-mono text-[10px]">{persist.file}</div>
              </div>
              <div className="rounded border border-white/10 bg-slate-950/60 px-3 py-2 md:col-span-2">
                <div className="text-slate-500">Persisted collections</div>
                <div>
                  {persist.counts.components} components · {persist.counts.materials} materials ·{' '}
                  {persist.counts.assemblies} assemblies · {persist.counts.instances} instances
                </div>
              </div>
              {(persist.lastError || persist.loadError) && (
                <div className="rounded border border-red-500/40 bg-red-950/40 px-3 py-2 text-red-300 md:col-span-2">
                  {persist.loadError || persist.lastError}
                </div>
              )}
            </div>
          ) : (
            <div className="text-[11px] text-slate-500">Loading…</div>
          )}
          <div className="mt-3">
            <button onClick={factoryReset} disabled={resetting}
              className="rounded border border-red-500/40 bg-red-950/40 px-4 py-1.5 text-[12px] font-semibold text-red-300 hover:bg-red-900/40 disabled:opacity-40">
              {resetting ? 'RESETTING…' : '⟲ FACTORY RESET (seed data)'}
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
