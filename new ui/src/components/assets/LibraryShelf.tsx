/**
 * LibraryShelf (12.004) — search, preview and insert an asset from the
 * normal desktop.
 *
 * Talks to the local asset registry routes registered by 11.002/11B
 * (`POST /api/assets/query|inspect|stage`, `/api/assets/providers`):
 *  - query lists catalogue entries by source text (SQLite FTS5 server-side)
 *    with an optional provider filter;
 *  - inspect is the credited preview shown before any import: provider,
 *    package identity, revision, content hash, transfer size (required
 *    bytes), availability, restrictions and per-action eligibility.
 *    Fields the provider does not declare are labelled "not declared"
 *    instead of being inferred;
 *  - insert stages the asset first (content-addressed store, deduplicated
 *    bytes, immutable receipt). Only a successful stage reaches the model
 *    through `onInsert`; a refused stage surfaces its reason and leaves
 *    the project untouched. Entries that are not stageable have their
 *    Insert button disabled with the reason shown.
 *
 * Occurrence identity: the source identity is stable across insertions
 * (`provider:package_id@revision`), while every insertion mints a distinct
 * occurrence id (`<source>#<n>`, counter never reused, even after undo),
 * so two placements of one asset are two occurrences of one source and
 * never duplicate payloads.
 */
import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { decodeAssetRecord, validateReceiptId, type AssetRecord, type AssetRef } from '../../offline/assetRefs';

export interface LibraryEntry {
  provider: string;
  package_id: string;
  path: string;
  format: string;
  bytes: number;
  available: boolean;
  detail?: string;
}

export interface LibraryPreview {
  provider: string;
  package_id: string;
  revision: string | null;
  path: string;
  sha256: string | null;
  status: string;
  availability: { available: boolean; detail?: string };
  required_bytes: { files: unknown[]; total_bytes: number };
  missing_dependencies: string[];
  restrictions: Record<string, unknown>;
  eligible: Record<string, boolean>;
  stageable: boolean;
  stage_reason: string | null;
  diagnostics: string[];
}

export interface LibraryInsertRequest {
  /** Stable source identity: provider:package_id@revision. */
  sourceId: string;
  /** Distinct per insertion, never reused. */
  occurrenceId: string;
  preview: LibraryPreview;
  receipt: Record<string, unknown>;
  /** Server-built normalized record; absent only for older service responses. */
  assetRecord?: AssetRecord;
  receiptId?: string;
  position: { x: number; y: number; z: number };
}

type Fetcher = (path: string, body?: unknown) => Promise<unknown>;

const defaultFetcher: Fetcher = async (path, body) => {
  const res = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail =
      (payload as { detail?: { stage_reason?: string; reasons?: string[] } | string })?.detail;
    const reason =
      typeof detail === 'string'
        ? detail
        : detail?.stage_reason ?? detail?.reasons?.join('; ') ?? `HTTP ${res.status}`;
    throw new Error(String(reason));
  }
  return payload;
};

export function sourceIdentityOf(preview: Pick<LibraryPreview, 'provider' | 'package_id' | 'revision'>): string {
  return `${preview.provider}:${preview.package_id}@${preview.revision ?? 'local'}`;
}

interface Props {
  onInsert: (request: LibraryInsertRequest) => void;
  onUndoInsert?: (occurrenceId: string) => void;
  canUndo?: boolean;
  /** IDs restored from a project must never be issued again. */
  existingOccurrenceIds?: string[];
  projectRevision?: unknown;
  existingAssets?: readonly AssetRef[];
  fetcher?: Fetcher;
  testIdPrefix?: string;
}

export const LibraryShelf: React.FC<Props> = ({ onInsert, onUndoInsert, canUndo = false, existingOccurrenceIds = [], existingAssets = [], projectRevision, fetcher = defaultFetcher }) => {
  const [text, setText] = useState('');
  const [root, setRoot] = useState('.');
  const [provider, setProvider] = useState('');
  const [providers, setProviders] = useState<string[]>([]);
  const [availableOnly, setAvailableOnly] = useState(false);
  const [eligibleOnly, setEligibleOnly] = useState(false);
  const [entries, setEntries] = useState<LibraryEntry[]>([]);
  const [previews, setPreviews] = useState<Record<string, LibraryPreview>>({});
  const [selectedPath, setSelectedPath] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const insertStack = useRef<string[]>([]);
  const counters = useRef<Record<string, number>>({});
  const usedOccurrenceIds = useRef(new Set<string>());

  useEffect(() => {
    for (const id of existingOccurrenceIds) usedOccurrenceIds.current.add(id);
  }, [existingOccurrenceIds]);

  const request = useRef(0);
  const [catalogue, setCatalogue] = useState<string | null>(null);
  useLayoutEffect(() => {
    request.current++;
    setBusy(false);
    setSelectedPath(null);
    setCatalogue(null);
    setPreviews({});
    setEntries([]);
    setError(null);
    return () => { request.current++; };
  }, [root, provider, text, availableOnly, eligibleOnly]);

  // A changed project may still use the same catalogue, but an outstanding
  // insertion must never land in that new revision.
  useLayoutEffect(() => {
    request.current++;
    setBusy(false);
  }, [projectRevision, fetcher]);

  const inspect = useCallback(async (path: string, approved_root: string, version: number) => {
    const payload = await fetcher('/api/assets/inspect', { path, approved_root }) as LibraryPreview;
    if (request.current === version) setPreviews(prev => ({ ...prev, [path]: payload }));
    return payload;
  }, [fetcher]);

  const search = async () => {
    const version = ++request.current;
    setBusy(true);
    setError(null);
    setSelectedPath(null);
    setEntries([]);
    setPreviews({});
    try {
      const payload = await fetcher('/api/assets/query', {
        root: root || '.', text: text || undefined, providers: provider ? [provider] : undefined,
      }) as { root: string; entries?: LibraryEntry[] };
      if (version !== request.current) return;
      if (!payload.root || typeof payload.root !== 'string') throw new Error('Missing catalogue root.');
      let rows = payload.entries ?? [];
      if (availableOnly) rows = rows.filter(r => r.available);
      if (eligibleOnly) {
        const inspected = await Promise.all(rows.slice(0, 20).map(r =>
          inspect(r.path, payload.root, version).catch(() => null)));
        rows = rows.filter((_, i) => inspected[i]?.stageable);
      }
      if (version !== request.current) return;
      setCatalogue(payload.root);
      setEntries(rows);
    } catch (e) {
      if (version === request.current) setError(e instanceof Error ? e.message : String(e));
    } finally {
      if (version === request.current) setBusy(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const payload = (await fetcher('/api/assets/providers')) as { providers?: Array<{ name: string }> };
        if (!cancelled) setProviders((payload.providers ?? []).map(p => p.name));
      } catch {
        /* provider filter stays free of options; search reports real errors */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fetcher]);

  const selected = selectedPath ? previews[selectedPath] : undefined;

  const handleInsert = async () => {
    if (!selected?.stageable || !selectedPath || !catalogue || busy) return;
    const version = ++request.current;
    setBusy(true);
    setError(null);
    try {
      const existing = existingAssets.find(asset => asset.packageId === selected.package_id
        && asset.provider === selected.provider && asset.revision === selected.revision
        && asset.sha256 === selected.sha256);
      const receipt = (await fetcher('/api/assets/stage', {
        path: selectedPath, approved_root: catalogue, expected_package_id: selected.package_id,
        ...(existing?.receiptId ? { reuse_receipt_id: existing.receiptId } : {}),
      })) as Record<string, unknown>;
      if (version !== request.current) return;
      if (receipt.status !== 'complete' || !receipt.receipt_id || !receipt.asset_record) {
        throw new Error('The service returned an incomplete staged receipt; insertion refused.');
      }
      const receiptId = validateReceiptId(receipt.receipt_id);
      const assetRecord = decodeAssetRecord(receipt.asset_record);
      if ((receipt.contractVersion !== undefined && receipt.contractVersion !== 1)
        || (existing?.receiptId !== undefined && existing.receiptId !== receiptId)
        || receipt.package_id !== assetRecord.package_id || receipt.provider !== assetRecord.provider
        || receipt.revision !== assetRecord.revision || receipt.sha256 !== assetRecord.sha256
        || selected.package_id !== assetRecord.package_id || selected.provider !== assetRecord.provider
        || selected.revision !== assetRecord.revision || selected.sha256 !== assetRecord.sha256) {
        throw new Error('The staged receipt does not match the selected asset.');
      }
      const sourceId = sourceIdentityOf(selected);
      let n = counters.current[sourceId] ?? 0;
      let occurrenceId: string;
      do {
        n += 1;
        occurrenceId = `${sourceId}#${n}`;
      } while (usedOccurrenceIds.current.has(occurrenceId));
      onInsert({
        sourceId,
        occurrenceId,
        preview: selected,
        receipt,
        receiptId,
        assetRecord,
        position: { x: (n - 1) * 0.1, y: 0, z: 0 },
      });
      // Advance only after the normal app action accepted the occurrence.  A
      // refused registration therefore cannot create a phantom undo entry.
      counters.current[sourceId] = n;
      usedOccurrenceIds.current.add(occurrenceId);
      insertStack.current.push(occurrenceId);
    } catch (e) {
      // A refused stage must not mutate the model: report, insert nothing.
      if (version === request.current) setError(e instanceof Error ? e.message : String(e));
    } finally {
      if (version === request.current) setBusy(false);
    }
  };

  const handleUndo = () => {
    const last = insertStack.current.pop();
    if (last) onUndoInsert?.(last);
  };

  const shortHash = selected?.sha256 ? `${selected.sha256.slice(0, 12)}…` : 'not declared';

  return (
    <section aria-label="Asset library" data-testid="library-shelf" style={{ padding: 12 }}>
      <h2>Asset library</h2>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <label>
          Search assets{' '}
          <input
            aria-label="Search assets"
            value={text}
            onChange={e => setText(e.target.value)}
            placeholder="bearing, source name…"
          />
        </label>
        <label>
          Catalogue root{' '}
          <input aria-label="Catalogue root" value={root} onChange={e => setRoot(e.target.value)} />
        </label>
        <label>
          Provider{' '}
          <select aria-label="Provider filter" value={provider} onChange={e => setProvider(e.target.value)}>
            <option value="">All providers</option>
            {providers.map(p => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </label>
        <label>
          <input type="checkbox" checked={availableOnly} onChange={e => setAvailableOnly(e.target.checked)} />{' '}
          Available offline only
        </label>
        <label>
          <input type="checkbox" checked={eligibleOnly} onChange={e => setEligibleOnly(e.target.checked)} />{' '}
          Eligible to insert only
        </label>
        <button type="button" onClick={() => void search()} disabled={busy}>
          Search
        </button>
        <button type="button" onClick={handleUndo} disabled={!canUndo || insertStack.current.length === 0}>
          Undo last insertion
        </button>
      </div>

      {error ? (
        <p role="alert" style={{ color: '#b91c1c' }}>
          {error}
        </p>
      ) : null}

      <ul aria-label="Library results">
        {entries.map(entry => (
          <li key={entry.path}>
            <button
              type="button"
              onClick={() => {
                if (!catalogue) return;
                const version = ++request.current;
                setBusy(false);
                setError(null);
                setSelectedPath(entry.path);
                setPreviews({});
                void inspect(entry.path, catalogue, version).catch(e => {
                  if (version === request.current) setError(e instanceof Error ? e.message : String(e));
                });
              }}
            >
              {entry.package_id} ({entry.provider}, {entry.format}, {entry.bytes} B)
            </button>
            {entry.available ? null : <span> unavailable: {entry.detail ?? 'provider offline'}</span>}
          </li>
        ))}
      </ul>

      {selected ? (
        <div aria-label="Asset preview">
          <h3>{selected.package_id}</h3>
          <dl>
            <dt>Source</dt>
            <dd>{sourceIdentityOf(selected)}</dd>
            <dt>Declared revision</dt>
            <dd>{selected.revision ?? 'not declared'}</dd>
            <dt>Content hash (declared)</dt>
            <dd>{shortHash}</dd>
            <dt>Transfer size</dt>
            <dd>{selected.required_bytes.total_bytes} bytes</dd>
            <dt>Scale / units</dt>
            <dd>not declared by provider</dd>
            <dt>Eligible actions</dt>
            <dd>
              {Object.entries(selected.eligible ?? {})
                .map(([k, v]) => `${k}: ${v ? 'allowed' : 'denied'}`)
                .join(', ') || 'none declared'}
            </dd>
            <dt>Restrictions</dt>
            <dd>{JSON.stringify(selected.restrictions ?? {})}</dd>
          </dl>
          {selected.missing_dependencies.length > 0 ? (
            <p role="alert">Missing dependencies: {selected.missing_dependencies.join(', ')}</p>
          ) : null}
          {!selected.stageable ? (
            <p role="alert">Cannot be inserted: {selected.stage_reason ?? selected.status}</p>
          ) : null}
          <button type="button" onClick={() => void handleInsert()} disabled={!selected.stageable || busy}>
            Insert into project
          </button>
        </div>
      ) : null}
    </section>
  );
};

export default LibraryShelf;
