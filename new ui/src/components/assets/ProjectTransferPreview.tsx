import React, { useLayoutEffect, useRef, useState } from 'react';
import type { AssetRefsProject } from '../../offline/assetRefs';

export interface ServiceTransferItem {
  asset_id: string;
  package_id: string;
  path: string;
  kind: string;
  permission: 'allowed' | 'denied' | 'unknown';
  bundled: boolean;
  referenced: boolean;
  reason: string | null;
}

export interface ServiceTransferPlaceholder {
  asset_id: string;
  name: string;
  item_path: string;
  occurrence_id: string | null;
  pose: {
    translation_m: number[];
    rotation_xyzw: number[];
    scale: number[];
  } | null;
  reason: string;
}

export interface ServiceTransferPreview {
  contractVersion: 1;
  action: string;
  bundleable: boolean;
  assets: Array<{
    asset_id: string;
    package_id: string;
    receipt_id: string | null;
    status: string;
    bundleable: boolean;
  }>;
  items: ServiceTransferItem[];
  placeholders: ServiceTransferPlaceholder[];
  diagnostics: string[];
}

type Fetcher = (path: string, body?: unknown) => Promise<unknown>;

const defaultFetcher: Fetcher = async (path, body) => {
  const response = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = (payload as { detail?: unknown })?.detail;
    const reason = typeof detail === 'string'
      ? detail
      : detail && typeof detail === 'object' && 'stage_reason' in detail
        ? String((detail as { stage_reason?: unknown }).stage_reason)
        : `HTTP ${response.status}`;
    throw new Error(reason);
  }
  return payload;
};

interface Props {
  project: AssetRefsProject | null;
  fetcher?: Fetcher;
}

/** Normal app action for the 13.003 send-project preview. */
export const ProjectTransferPreview: React.FC<Props> = ({ project, fetcher = defaultFetcher }) => {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<ServiceTransferPreview | null>(null);
  const requestVersion = useRef(0);
  const hasAssets = Boolean(project?.assets.length);

  useLayoutEffect(() => {
    // A preview belongs to one project revision.  Never carry it across an
    // open/new/reset operation; a failed refresh of the same revision is
    // handled below and deliberately retains the last good result.
    requestVersion.current += 1;
    setBusy(false);
    setPreview(null);
    setError(null);
    return () => { requestVersion.current++; };
  }, [project]);

  const runPreview = async () => {
    if (!project || !hasAssets || busy) return;
    const version = ++requestVersion.current;
    setBusy(true);
    setError(null);
    try {
      const result = await fetcher('/api/assets/transfer-preview', {
        project: { assetRefs: project },
        action: 'redistribute',
      }) as ServiceTransferPreview;
      if (!result || result.contractVersion !== 1 || typeof result.bundleable !== 'boolean'
        || !Array.isArray(result.assets) || !Array.isArray(result.items)
        || !Array.isArray(result.placeholders) || !Array.isArray(result.diagnostics)) {
        throw new Error('The service returned an invalid transfer preview.');
      }
      if (version === requestVersion.current) setPreview(result);
    } catch (cause) {
      // Keep the last good metadata visible; a failed refresh is not a write or
      // a silent removal of the previous result.
      if (version === requestVersion.current) {
        setError(cause instanceof Error ? cause.message : String(cause));
      }
    } finally {
      if (version === requestVersion.current) setBusy(false);
    }
  };

  return (
    <section aria-label="Project transfer preview" style={{ padding: '4px 8px' }}>
      <button
        type="button"
        onClick={() => void runPreview()}
        disabled={!hasAssets || busy}
        title={hasAssets ? 'Compare staged bytes with retained references' : 'Insert a staged asset first'}
      >
        {busy ? 'Previewing project…' : 'Preview project transfer'}
      </button>
      {error ? (
        <p role="alert" style={{ color: '#b91c1c', margin: '4px 0' }}>
          {error}{preview ? ' Previous preview retained.' : ''}
        </p>
      ) : null}
      {preview ? (
        <div style={{ marginTop: 6, maxHeight: 320, overflow: 'auto' }}>
          <h3 style={{ margin: '4px 0' }}>Send-project preview</h3>
          <p>
            {preview.bundleable
              ? 'All referenced items have verified staged bytes.'
              : 'Some items remain references; their bytes were not sent.'}
          </p>
          <ul aria-label="Transfer items">
            {preview.items.map(item => (
              <li key={`${item.asset_id}/${item.path}/${item.kind}`}>
                {item.asset_id}/{item.path} — {item.bundled ? 'bundled' : 'referenced'},
                {' '}{item.permission}{item.reason ? `; ${item.reason}` : ''}
              </li>
            ))}
          </ul>
          {preview.placeholders.length > 0 ? (
            <>
              <h4>Named placeholders</h4>
              <ul aria-label="Transfer placeholders">
                {preview.placeholders.map(placeholder => (
                  <li key={`${placeholder.asset_id}/${placeholder.item_path}/${placeholder.occurrence_id ?? ''}`}>
                    {placeholder.name} ({placeholder.occurrence_id ?? 'no occurrence'}): {placeholder.reason}
                    {placeholder.pose ? ` — pose ${JSON.stringify(placeholder.pose)}` : ''}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {preview.diagnostics.length > 0 ? (
            <details>
              <summary>Transfer diagnostics</summary>
              <ul>{preview.diagnostics.map(message => <li key={message}>{message}</li>)}</ul>
            </details>
          ) : null}
        </div>
      ) : null}
    </section>
  );
};

export default ProjectTransferPreview;
