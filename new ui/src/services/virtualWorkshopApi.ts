/**
 * Virtual Workshop service — offline-first.
 *
 * The whole virtual workshop (catalogue, layout, test runs) runs in the
 * browser with no server. When `VITE_ENABLE_BACKEND=true` the optional FastAPI
 * router at `/api/workshop/*` mirrors the catalogue, persists sessions and can
 * evaluate test runs server-side, which is useful for a shared workshop or for
 * feeding the digital-twin / AI service.
 */
import {
  CATALOG,
  TEST_PROFILES,
  detectXRSupport,
  getCatalogItem,
  getProfile,
  runVirtualTest,
  type InjectedFault,
  type TestOptions,
} from '../workshop/virtualWorkshop';
import type {
  CatalogItem,
  TestEvaluation,
  TestRun,
  TestRunStatus,
  WorkshopSession,
  XRSupport,
} from '../workshop/virtualWorkshop';

const NETWORK_ENABLED = import.meta.env.VITE_ENABLE_BACKEND === 'true';
const API_BASE = (
  (import.meta.env.VITE_FORGE_API_URL as string | undefined)?.replace(/\/$/, '') ?? ''
);

export function canUseBackend(feature: string): boolean {
  if (!NETWORK_ENABLED) {
    throw new Error(`${feature} requires backend connectivity (set VITE_ENABLE_BACKEND=true)`);
  }
  return true;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    const message = Array.isArray(detail?.detail)
      ? detail.detail.map((e: { msg?: string }) => e.msg).join(', ')
      : detail?.detail;
    throw new Error(`API Error (${res.status}): ${message ?? res.statusText}`);
  }
  return res.json() as Promise<T>;
}

// ── Catalogue ────────────────────────────────────────────────────────────────

export function fetchCatalog(): CatalogItem[] {
  return CATALOG;
}

export function fetchProfiles() {
  return TEST_PROFILES;
}

// ── Test evaluation ──────────────────────────────────────────────────────────

export interface EvaluateTestRequest {
  catalogId: string;
  profileId: string;
  seed?: number;
  fault?: InjectedFault;
  sampleHz?: number;
  ambientC?: number;
}

/** Evaluate a machine test offline (deterministic, seeded). */
export function evaluateTestOffline(request: EvaluateTestRequest): {
  samples: TestRun['samples'];
  evaluation: TestEvaluation;
} {
  const item = getCatalogItem(request.catalogId);
  const profile = getProfile(request.profileId);
  if (!item || !profile) {
    throw new Error('Unknown catalogue item or test profile');
  }
  if (!item.machine) {
    throw new Error(`"${item.name}" is not a machine and cannot be test-run`);
  }
  const options: TestOptions = {
    seed: request.seed,
    fault: request.fault,
    sampleHz: request.sampleHz,
    ambientC: request.ambientC,
  };
  return runVirtualTest(item, profile, options);
}

/** Evaluate a machine test on the backend when available, else offline. */
export async function evaluateTest(
  request: EvaluateTestRequest,
): Promise<{ samples: TestRun['samples']; evaluation: TestEvaluation; engine: string }> {
  if (NETWORK_ENABLED) {
    try {
      const res = await fetch(`${API_BASE}/api/workshop/evaluate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(request),
      });
      const data = await handleResponse<{
        samples: TestRun['samples'];
        evaluation: TestEvaluation;
      }>(res);
      return { ...data, engine: 'szm-workshop-api' };
    } catch (error) {
      // A requested remote evaluation must not silently become synthetic data.
      throw new Error(`Virtual workshop evaluation unavailable: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
  // Explicitly named offline mode is synthetic and must be labeled by callers.
  return { ...evaluateTestOffline(request), engine: 'offline-virtual-synthetic' };
}

// ── Session sync ─────────────────────────────────────────────────────────────

export async function syncSessionToBackend(session: WorkshopSession): Promise<{
  ok: boolean;
  remoteId?: string;
  engine: string;
}> {
  if (!NETWORK_ENABLED) return { ok: false, engine: 'offline' };
  try {
    const res = await fetch(`${API_BASE}/api/workshop/sessions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(session),
    });
    const data = await handleResponse<{ id: string }>(res);
    return { ok: true, remoteId: data.id, engine: 'szm-workshop-api' };
  } catch (error) {
    console.warn('Workshop session sync failed:', error);
    return { ok: false, engine: 'offline' };
  }
}

export async function fetchRemoteSessions(): Promise<WorkshopSession[]> {
  if (!NETWORK_ENABLED) return [];
  try {
    const res = await fetch(`${API_BASE}/api/workshop/sessions`);
    return await handleResponse<WorkshopSession[]>(res);
  } catch {
    return [];
  }
}

// ── XR ───────────────────────────────────────────────────────────────────────

export async function probeXRSupport(): Promise<XRSupport> {
  return detectXRSupport();
}

// ── Run bookkeeping ──────────────────────────────────────────────────────────

export function createTestRun(input: {
  instanceId: string;
  catalogId: string;
  profileId: string;
  profileName: string;
  durationSec: number;
  samples: TestRun['samples'];
  evaluation: TestEvaluation;
  status?: TestRunStatus;
}): TestRun {
  return {
    id: `run-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
    instanceId: input.instanceId,
    catalogId: input.catalogId,
    profileId: input.profileId,
    profileName: input.profileName,
    startedAt: new Date().toISOString(),
    durationSec: input.durationSec,
    status: input.status ?? (input.evaluation.passed ? 'passed' : 'failed'),
    samples: input.samples,
    results: input.evaluation.results,
    summary: input.evaluation.summary,
  };
}

export { getCatalogItem, getProfile };
