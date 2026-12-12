/**
 * CAD document revision helpers (Assignment 010).
 *
 * The CAD workbench saves through `/api/cad/documents/{id}` with an
 * `expected_revision`. When another session has moved the stored revision the
 * service answers HTTP 409 with a machine-readable body. This module turns
 * that body into one typed value so the editing surface can offer exactly two
 * honest choices: reload the stored revision, or explicitly reapply the local
 * edit on top of it.
 *
 * Pure TypeScript: no React, no three.js, so the rules can be verified without
 * a browser (see webui/tests/cadDocument.test.ts).
 */

export type CadErrorKind =
  | 'revision_conflict'
  | 'geometry_build_failed'
  | 'write_failed'
  | 'unsupported_schema'
  | 'document_not_found'
  | 'invalid_request'
  | 'server_error'
  | 'client_error'
  | 'network';

export interface CadApiError {
  kind: CadErrorKind;
  status: number;
  message: string;
  documentId?: string;
  expectedRevision?: number;
  currentRevision?: number;
  /** True when repeating the same request unchanged can succeed. */
  retryable: boolean;
  /** True when the stored document can be reopened to resolve the state. */
  canReload: boolean;
  /** True when the local edit can be explicitly replayed over the stored one. */
  canReapply: boolean;
}

export interface CadConflictAction {
  id: 'reload' | 'reapply';
  label: string;
  hint: string;
}

export interface CadConflictBanner {
  title: string;
  detail: string;
  actions: CadConflictAction[];
}

export interface DerivedState {
  mesh: string;
  results: string;
  stale: boolean;
  label: string;
}

type Json = Record<string, unknown>;

/** Type guard for errors thrown by the workbench's document calls. */
export function isCadApiError(value: unknown): value is CadApiError {
  if (typeof value !== 'object' || value === null) return false;
  const candidate = value as Partial<CadApiError>;
  return typeof candidate.kind === 'string' && typeof candidate.status === 'number';
}

const asRecord = (value: unknown): Json | null =>
  typeof value === 'object' && value !== null && !Array.isArray(value) ? (value as Json) : null;

const asNumber = (value: unknown): number | undefined =>
  typeof value === 'number' && Number.isFinite(value) ? value : undefined;

const asString = (value: unknown): string | undefined =>
  typeof value === 'string' && value.length > 0 ? value : undefined;

/** Pull `{error, message, ...}` out of a FastAPI body (`detail`) or a bare body. */
function readErrorBody(payload: unknown): Json | null {
  const body = asRecord(payload);
  if (!body) return null;
  const detail = body.detail;
  const nested = asRecord(detail);
  if (nested) return { ...nested, message: asString(nested.message) ?? asString(body.message) };
  if (typeof detail === 'string') return { message: detail };
  if (Array.isArray(detail)) {
    const messages = detail
      .map(entry => {
        const item = asRecord(entry);
        const location = Array.isArray(item?.loc) ? item?.loc.join('.') : undefined;
        const message = asString(item?.msg) ?? 'invalid value';
        return location ? `${location}: ${message}` : message;
      })
      .filter(Boolean);
    return { message: messages.join('; ') || 'request rejected by the CAD service' };
  }
  return body;
}

/**
 * Classify one failed CAD document request.
 *
 * `status` is the HTTP status (0 for a transport failure). `payload` is the
 * parsed JSON body when one exists.
 */
export function parseCadError(status: number, payload?: unknown, fallbackMessage?: string): CadApiError {
  const body = readErrorBody(payload);
  const code = asString(body?.error);
  const message = asString(body?.message) ?? fallbackMessage ?? `CAD service HTTP ${status}`;
  const documentId = asString(body?.document_id);
  const expectedRevision = asNumber(body?.expected_revision);
  const currentRevision = asNumber(body?.current_revision);
  const base = { status, message, documentId, expectedRevision, currentRevision };

  if (status === 0) {
    return { ...base, kind: 'network', retryable: true, canReload: false, canReapply: false };
  }
  if (code === 'revision_conflict' || (status === 409 && currentRevision !== undefined && code !== 'write_failed')) {
    return {
      ...base,
      kind: 'revision_conflict',
      retryable: false,
      canReload: true,
      canReapply: currentRevision !== undefined && documentId !== undefined,
    };
  }
  if (code === 'geometry_build_failed') {
    return { ...base, kind: 'geometry_build_failed', retryable: false, canReload: false, canReapply: false };
  }
  if (code === 'write_failed') {
    // The stored definition is intact and the editor is still on the current
    // revision, so repeating the save after the storage problem is legitimate.
    return { ...base, kind: 'write_failed', retryable: true, canReload: true, canReapply: false };
  }
  if (status === 409) {
    const kind: CadErrorKind = /schema/i.test(message) ? 'unsupported_schema' : 'invalid_request';
    return { ...base, kind, retryable: false, canReload: true, canReapply: false };
  }
  if (status === 404) {
    return { ...base, kind: 'document_not_found', retryable: false, canReload: false, canReapply: false };
  }
  if (status === 422 || status === 400) {
    return { ...base, kind: 'invalid_request', retryable: false, canReload: false, canReapply: false };
  }
  if (status >= 500) {
    return { ...base, kind: 'server_error', retryable: true, canReload: false, canReapply: false };
  }
  return { ...base, kind: 'client_error', retryable: false, canReload: false, canReapply: false };
}

/**
 * Banner content for a stale editor, or `null` when the error is not a
 * revision conflict.
 */
export function conflictBanner(
  error: CadApiError,
  context: { documentName?: string; myRevision?: number } = {}
): CadConflictBanner | null {
  if (error.kind !== 'revision_conflict') return null;
  const name = context.documentName?.trim() || 'this document';
  const mine = context.myRevision ?? error.expectedRevision;
  const theirs = error.currentRevision;
  const revisionText =
    mine !== undefined && theirs !== undefined
      ? `you are editing revision ${mine}; the store is at revision ${theirs}`
      : 'the stored revision has moved since you opened it';
  const actions: CadConflictAction[] = [];
  if (error.canReload) {
    actions.push({
      id: 'reload',
      label: `RELOAD r${theirs ?? '?'} (discard my edit)`,
      hint: `Reopen revision ${theirs ?? '?'} of ${name} and rebuild the geometry from it`,
    });
  }
  if (error.canReapply) {
    actions.push({
      id: 'reapply',
      label: `REAPPLY MY EDIT → r${(theirs ?? 0) + 1}`,
      hint: 'Overwrite the stored revision with this editor’s definition; the discarded revision is recorded in the write audit',
    });
  }
  return {
    title: 'Revision conflict',
    detail: `Another session saved ${name} first: ${revisionText}. Nothing was written.`,
    actions,
  };
}

const DERIVED_LABELS: Record<string, string> = {
  current: 'current',
  not_generated: 'not generated',
  not_measured: 'not measured',
  invalidated_by_source_revision: 'stale',
  invalidated_by_schema_migration: 'stale (schema migrated)',
};

function describeCache(cache: unknown, unit: string): { text: string; stale: boolean } {
  const record = asRecord(cache);
  const state = asString(record?.state) ?? 'unknown';
  const sourceRevision = asNumber(record?.source_revision);
  const stale = state.startsWith('invalidated_by_');
  if (state === 'current') {
    return { text: sourceRevision !== undefined ? `${unit} r${sourceRevision}` : `${unit} current`, stale };
  }
  return { text: `${unit} ${DERIVED_LABELS[state] ?? state}`, stale };
}

/**
 * Human-readable staleness of the derived mesh and measurement caches for a
 * stored document revision. Derived output is never the authority; an edit
 * clears both stamps.
 */
export function describeDerived(document: {
  revision?: number;
  derived_mesh?: unknown;
  derived_results?: unknown;
}): DerivedState {
  const mesh = describeCache(document.derived_mesh, 'mesh');
  const results = describeCache(document.derived_results, 'measurements');
  const revision = asNumber(document.revision);
  const stale = mesh.stale || results.stale;
  const label = `${mesh.text} · ${results.text}`;
  return {
    mesh: mesh.text,
    results: results.text,
    stale,
    label: revision !== undefined ? `r${revision}: ${label}` : label,
  };
}

/** One-line instruction for the editing surface after a failed save. */
export function saveFailureHint(error: CadApiError): string {
  switch (error.kind) {
    case 'revision_conflict':
      return 'Choose RELOAD to keep the stored revision, or REAPPLY to overwrite it explicitly.';
    case 'geometry_build_failed':
      return 'The kernel cannot build this definition. The previously saved revision is unchanged; fix the parameters and save again.';
    case 'write_failed':
      return 'The save did not reach disk. The stored revision is unchanged; retry the save.';
    case 'server_error':
    case 'network':
      return 'The CAD service did not answer. The stored revision is unchanged; retry when the service is reachable.';
    case 'unsupported_schema':
      return 'The stored document uses a newer schema. Update the application instead of overwriting it.';
    case 'document_not_found':
      return 'The document no longer exists in the store. Save it as a new document.';
    default:
      return 'The request was rejected before anything was written.';
  }
}
