/**
 * SZM Forge API — offline-first. All core data and solvers run in-browser.
 * Optional C++ backend (:8000) enhances results when VITE_ENABLE_BACKEND=true.
 */

import {
  getAllMaterials,
  listKbDomains,
  getKbDomain,
  searchKb,
  solveSketchOffline,
  extrudeSketchOffline,
  createParametricPart,
  analyzePart,
  parseTextToCad,
  loadMachineConfig,
  saveMachineConfigLocal,
  OFFLINE_ENGINE_NAME,
  OFFLINE_ENGINE_VERSION,
} from '../offline';
import type { TextToCadResult } from '../offline/geometry';

/** The packaged workshop is mounted by the Node backend and uses same-origin APIs. */
const PACKAGED_WORKSHOP_MODE = typeof window !== 'undefined'
  && window.location.pathname.startsWith('/workshop3d/');

/** Network backend is opt-in for development/desktop; packaged /workshop3d uses Node. */
const NETWORK_ENABLED = import.meta.env.VITE_ENABLE_BACKEND === 'true' || PACKAGED_WORKSHOP_MODE;

/** Vite dev and packaged /workshop3d proxy relative /api paths; hosted deployments may set an origin. */
const API_BASE = (import.meta.env.VITE_FORGE_API_URL as string | undefined)?.replace(/\/$/, '') ?? '';
const CAN_USE_BACKEND = NETWORK_ENABLED && (Boolean(API_BASE) || import.meta.env.DEV || PACKAGED_WORKSHOP_MODE);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Read FastAPI detail and the legacy Node { live, result } error envelope. */
function findErrorDetail(payload: unknown): unknown {
  if (!isRecord(payload)) return undefined;
  for (const key of ['detail', 'error'] as const) {
    if (payload[key] !== undefined) return payload[key];
  }
  return isRecord(payload.result) ? findErrorDetail(payload.result) : undefined;
}

function formatErrorDetail(detail: unknown): string {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((issue) => {
      if (!isRecord(issue)) return String(issue);
      const location = Array.isArray(issue.loc) ? issue.loc.join('.') : issue.loc;
      return `${location ?? 'request'}: ${String(issue.msg ?? 'invalid value')}`;
    }).join(', ');
  }
  if (isRecord(detail) && typeof detail.error === 'string') return detail.error;
  return JSON.stringify(detail) ?? String(detail);
}

function requireBackend(feature: string): void {
  if (!CAN_USE_BACKEND) {
    throw new Error(`${feature} requires backend connectivity (set VITE_ENABLE_BACKEND=true)`);
  }
}

async function handleResponse<T = any>(res: Response): Promise<T> {
  if (!res.ok) {
    const errorData: unknown = await res.json().catch(() => ({}));
    // FastAPI uses `detail`; older Node proxies wrap the DTO in `result`.
    // Accept both without turning either into a successful reasoning result.
    const detail = findErrorDetail(errorData);
    if (detail !== undefined) {
      throw new Error(`API Error (${res.status}): ${formatErrorDetail(detail)}`);
    }
    throw new Error(`HTTP Error ${res.status}: ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

async function getBackendJson<T = any>(feature: string, path: string): Promise<T> {
  requireBackend(feature);
  const res = await fetch(`${API_BASE}${path}`);
  return handleResponse<T>(res);
}

async function postBackendJson<T = any>(feature: string, path: string, body?: unknown): Promise<T> {
  requireBackend(feature);
  const init: RequestInit = body === undefined
    ? { method: 'POST' }
    : {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      };
  const res = await fetch(`${API_BASE}${path}`, init);
  return handleResponse<T>(res);
}

export interface ForgeStatus {
  status: string;
  version: string;
  engine: string;
  modules?: string[];
}

export interface SimulationComponentDto {
  name: string;
  stress_MPa: number;
  temperature_C: number;
  stressRatio: number;
  tempRatio: number;
  status: string;
}

export interface SimulationStatusDto {
  simTime: number;
  componentCount: number;
  components: SimulationComponentDto[];
}

export interface AssemblyNodeDto {
  name: string;
  type?: string;
  mass?: number;
  children?: AssemblyNodeDto[];
}

export async function fetchJson<T>(path: string, timeoutMs = 2500): Promise<T | null> {
  if (!CAN_USE_BACKEND) return null;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      signal: controller.signal,
      headers: { Accept: 'application/json' },
    });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export async function pingBackend(): Promise<boolean> {
  if (NETWORK_ENABLED) {
    const status = await fetchJson<ForgeStatus>('/api/status');
    if (status?.status === 'running') return true;
  }
  return true; // offline engine always available
}

/**
 * Honest health probe for the OPTIONAL remote backend (:8000 / Python service).
 * Unlike pingBackend() — which answers "is any engine usable?" — this reports
 * the remote service state only, so panels never show "connected" on failure.
 */
export interface RemoteBackendHealth {
  /** VITE_ENABLE_BACKEND=true? When false the app is offline-only by design. */
  enabled: boolean;
  /** /api/status answered with a valid payload. */
  reachable: boolean;
  /** HTTP status observed on failure, if any. */
  statusCode: number | null;
  /** Human-readable detail, e.g. "HTTP 500" or "timed out". */
  detail: string;
}

export async function checkRemoteBackendHealth(timeoutMs = 2500): Promise<RemoteBackendHealth> {
  if (!CAN_USE_BACKEND) {
    return {
      enabled: false,
      reachable: false,
      statusCode: null,
      detail: 'Remote backend disabled — using the in-browser engine',
    };
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const healthPath = PACKAGED_WORKSHOP_MODE ? '/api/system/health' : '/api/status';
    const res = await fetch(`${API_BASE}${healthPath}`, {
      signal: controller.signal,
      headers: { Accept: 'application/json' },
    });
    if (!res.ok) {
      return {
        enabled: true,
        reachable: false,
        statusCode: res.status,
        detail: `Backend answered HTTP ${res.status}${res.statusText ? ` ${res.statusText}` : ''}`,
      };
    }
    const payload: unknown = await res.json().catch(() => null);
    if (!isRecord(payload)) {
      return { enabled: true, reachable: false, statusCode: res.status, detail: 'Backend returned invalid JSON' };
    }
    if (PACKAGED_WORKSHOP_MODE) {
      const backend = isRecord(payload.backend) ? payload.backend : {};
      const ai = isRecord(payload.ai) ? payload.ai : {};
      const cad = isRecord(payload.cad) ? payload.cad : {};
      return {
        enabled: true,
        reachable: backend.status === 'online',
        statusCode: res.status,
        detail: `Node ${String(backend.status ?? 'unknown')} · AI ${String(ai.status ?? 'unknown')} · CAD ${String(cad.status ?? 'unknown')}`,
      };
    }
    const engine = typeof payload.engine === 'string' ? payload.engine : null;
    return {
      enabled: true,
      reachable: payload.status === 'running',
      statusCode: res.status,
      detail: engine ? `Responding — ${engine}` : 'Responding',
    };
  } catch (e) {
    const timedOut = e instanceof DOMException && e.name === 'AbortError';
    return {
      enabled: true,
      reachable: false,
      statusCode: null,
      detail: timedOut ? 'Backend timed out' : 'Backend unreachable',
    };
  } finally {
    clearTimeout(timer);
  }
}

export interface CadKernelCapabilities {
  available: boolean;
  detail: string;
  kernel?: string;
  representation?: string;
  stepCapable?: boolean;
  exactBrepAvailable?: boolean;
  stepRoundTripQualified?: boolean;
  cadqueryVersion?: string | null;
  ocpPackageVersion?: string | null;
  importError?: string | null;
  meshFallbackAvailable?: boolean;
}

function cadServiceBase(): string {
  if (PACKAGED_WORKSHOP_MODE) return API_BASE;
  const explicit = (import.meta.env.VITE_CAD_SERVICE_URL as string | undefined)?.replace(/\/$/, '');
  // Same-origin Vite/desktop proxies are the development default. A direct
  // service origin must be explicitly configured; never guess loopback.
  return explicit || API_BASE;
}

export async function checkCadKernelCapabilities(timeoutMs = 2500): Promise<CadKernelCapabilities> {
  const explicitCadOrigin = (import.meta.env.VITE_CAD_SERVICE_URL as string | undefined)?.replace(/\/$/, '');
  const base = cadServiceBase();
  const candidates = explicitCadOrigin && !PACKAGED_WORKSHOP_MODE
    ? [`${base}/cad/capabilities`, `${base}/cad/health`]
    : PACKAGED_WORKSHOP_MODE
      ? [`${base}/api/cad/capabilities`, `${base}/api/cad/health`]
      : [`${base}/api/cad/capabilities`, `${base}/api/cad/health`, `${base}/cad/capabilities`, `${base}/cad/health`];
  // Also try the configured API origin when a separate CAD origin was supplied.
  if (API_BASE && explicitCadOrigin && !PACKAGED_WORKSHOP_MODE) {
    candidates.push(`${API_BASE}/api/cad/capabilities`, `${API_BASE}/cad/capabilities`);
  }
  let lastDetail = 'CAD kernel service not reachable';
  for (const url of candidates) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, { signal: controller.signal, headers: { Accept: 'application/json' } });
      if (!res.ok) {
        lastDetail = `CAD kernel answered HTTP ${res.status}`;
        continue;
      }
      const data = (await res.json().catch(() => null)) as any;
      if (!data) {
        lastDetail = 'CAD kernel returned invalid JSON';
        continue;
      }
      const caps = data.capabilities ?? {};
      const exact = data.exact_kernel ?? {};
      const identity = data.kernel_identity ?? {};
      const probes = data.probes ?? {};
      const exactBrepAvailable = Boolean(caps.exact_brep ?? identity.exact_brep_available);
      const stepRoundTripQualified = Boolean(caps.step_round_trip ?? identity.step_round_trip_qualified);
      const meshFallbackAvailable = Boolean(caps.mesh_fallback ?? probes.mesh_fallback?.ok);
      const representation = data.representation ?? identity.representation ?? (exactBrepAvailable ? 'exact_brep' : 'triangulated_solid');
      const kernel = data.selected_backend ?? identity.selected_backend ?? data.kernel;
      const stepCapable = Boolean(caps.step_export ?? data.step_capable ?? identity.step_capable);
      const detail = exactBrepAvailable
        ? `Exact B-Rep ready (${representation})`
        : (exact.import_error ? `Exact kernel unavailable: ${exact.import_error}` : 'Exact kernel unavailable; mesh fallback only');
      return {
        available: true,
        detail,
        kernel,
        representation,
        stepCapable,
        exactBrepAvailable,
        stepRoundTripQualified,
        cadqueryVersion: exact.cadquery_version ?? identity.cadquery_version ?? null,
        ocpPackageVersion: exact.ocp_package_version ?? identity.ocp_package_version ?? null,
        importError: exact.import_error ?? identity.import_error ?? null,
        meshFallbackAvailable,
      };
    } catch (e) {
      const timedOut = e instanceof DOMException && e.name === 'AbortError';
      lastDetail = timedOut ? 'CAD kernel probe timed out' : 'CAD kernel service not reachable';
    } finally {
      clearTimeout(timer);
    }
  }
  return { available: false, detail: lastDetail };
}

export function isOfflineMode(): boolean {
  return !NETWORK_ENABLED;
}

export function getEngineInfo(): { name: string; version: string; mode: 'offline' | 'hybrid' } {
  return {
    name: OFFLINE_ENGINE_NAME,
    version: OFFLINE_ENGINE_VERSION,
    mode: NETWORK_ENABLED ? 'hybrid' : 'offline',
  };
}

export async function fetchSimulationStatus(): Promise<SimulationStatusDto | null> {
  // Null means that no backend snapshot was received. An empty object would
  // look like a real zero-time, zero-component solver run.
  return fetchJson<SimulationStatusDto>('/api/simulation/status');
}

export async function fetchAssembly(): Promise<AssemblyNodeDto | null> {
  return fetchJson<AssemblyNodeDto>('/api/assembly');
}

export async function fetchSceneJson(): Promise<unknown | null> {
  return fetchJson<unknown>('/api/scene.json');
}

export interface AxisLimit {
  travel_mm: number;
  feed_mm_min: number;
  accel_mm_s2: number;
}

export interface MachineConfigDto {
  id: string;
  name: string;
  is_5axis: boolean;
  linear: AxisLimit[];
  rotary: AxisLimit[];
}

export function getApiBaseUrl(): string {
  return API_BASE;
}

export async function fetchMachineConfig(id = 'default'): Promise<MachineConfigDto | null> {
  const remote = await fetchJson<MachineConfigDto>(`/api/machine/config?id=${id}`);
  return remote ?? loadMachineConfig(id);
}

export async function saveMachineConfig(cfg: MachineConfigDto): Promise<boolean> {
  const local = saveMachineConfigLocal(cfg);
  if (!CAN_USE_BACKEND) return local;
  try {
    const res = await fetch(`${API_BASE}/api/machine/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cfg),
    });
    const data = await res.json();
    return data?.ok === true || local;
  } catch {
    return local;
  }
}

export interface MaterialDto {
  id: string;
  name: string;
  category?: string;
  tags?: string[];
  notes?: string;
  youngsModulus_GPa: number;
  poissonsRatio?: number;
  yieldStrength_MPa: number;
  ultimateStrength_MPa?: number;
  density_kg_m3: number | null;
  provenance?: { source: string | null; registerRevision: string; sourceRevision: string | null; temperatureRangeC: null; rights: string };
  thermalExpansion_1_K?: number;
  thermalConductivity_W_mK?: number;
}

export interface MaterialsResponse {
  ok: boolean;
  materials: MaterialDto[];
}

export async function fetchMaterials(): Promise<MaterialDto[]> {
  const remote = await fetchJson<MaterialsResponse>('/api/materials', 5000);
  if (remote?.materials?.length) return remote.materials;
  return getAllMaterials();
}

export interface KbDomainDto {
  id: string;
  name: string;
  file?: string;
  entryCount?: number;
}

export interface KbSearchHit {
  domain: string;
  entry: Record<string, unknown>;
}

export interface KbSearchResponse {
  ok: boolean;
  query: string;
  count: number;
  results: KbSearchHit[];
}

export async function fetchKbDomains(): Promise<KbDomainDto[]> {
  const remote = await fetchJson<{ ok: boolean; domains: KbDomainDto[] }>('/api/kb/domains', 5000);
  if (remote?.domains?.length) return remote.domains;
  return listKbDomains();
}

export async function fetchKbDomain(domain: string): Promise<Record<string, unknown> | null> {
  const remote = await fetchJson<{ ok: boolean; data: Record<string, unknown> }>(
    `/api/kb/${encodeURIComponent(domain)}`,
    5000,
  );
  if (remote?.data) return remote.data;
  return getKbDomain(domain);
}

export async function searchKnowledge(query: string, domain = ''): Promise<KbSearchHit[]> {
  if (NETWORK_ENABLED) {
    const params = new URLSearchParams({ q: query });
    if (domain) params.set('domain', domain);
    const res = await fetchJson<KbSearchResponse>(`/api/kb/search?${params}`, 5000);
    if (res?.results?.length) return res.results;
  }
  return searchKb(query, domain);
}

// ======================== Machine Learning Pipeline ========================

function requireMlTrainingCount(payload: unknown, key: 'count' | 'patterns_learned', label: string): number {
  if (!isRecord(payload) || payload.status === 'unavailable' || payload.status === 'fallback' || payload.error) {
    const detail = isRecord(payload) && typeof payload.error === 'string'
      ? payload.error
      : `${label} is unavailable`;
    throw new Error(detail);
  }
  const count = payload[key];
  if (typeof count !== 'number' || !Number.isFinite(count) || count <= 0) {
    throw new Error(`${label} returned no validated training records`);
  }
  return count;
}

export async function mlIngestData(): Promise<number> {
  const data = await postBackendJson<unknown>('ML data ingestion', '/api/ml/ingest');
  return requireMlTrainingCount(data, 'count', 'ML data ingestion');
}

export async function mlLearnPatterns(): Promise<number> {
  const data = await postBackendJson<unknown>('ML pattern learning', '/api/ml/learn');
  return requireMlTrainingCount(data, 'patterns_learned', 'ML pattern learning');
}

export interface GeneratedMachineCode {
  id: string;
  name: string;
  machine_type: string;
  confidence?: number | null;
  confidence_status?: string | null;
  header: string;
  source: string;
  cmake: string;
}

function requireGeneratedMachines(payload: unknown): GeneratedMachineCode[] {
  if (!isRecord(payload) || payload.status === 'unavailable' || payload.status === 'fallback' || payload.error) {
    const detail = isRecord(payload) && typeof payload.error === 'string'
      ? payload.error
      : 'The ML generation service is unavailable';
    throw new Error(detail);
  }
  if (!Array.isArray(payload.generated) || payload.generated.length === 0) {
    throw new Error('The ML generation service returned no validated machines');
  }
  if (payload.generated.some((machine) => !isRecord(machine)
    || ['id', 'name', 'machine_type', 'header', 'source', 'cmake'].some((key) => typeof machine[key] !== 'string')
  )) {
    throw new Error('The ML generation service returned a malformed machine DTO');
  }
  return payload.generated as GeneratedMachineCode[];
}

export async function mlGenerateMachine(
  machine_type: string,
  count = 1,
  parameters?: Record<string, number>
): Promise<GeneratedMachineCode[]> {
  const data = await postBackendJson<unknown>(
    'ML machine generation',
    '/api/ml/generate',
    { machine_type, count, parameters },
  );
  return requireGeneratedMachines(data);
}

// ======================== GraphRAG & Reasoning ========================

export interface GraphRAGResult {
  status?: string;
  answer?: string;
  error?: string;
  context?: Array<Record<string, unknown>>;
  confidence?: number | null;
  /** Retrieval scores are not presented as calibrated confidence. */
  confidence_status?: string | null;
  matchedTerms?: string[];
}

function unwrapRemoteSuccess<T>(payload: unknown): T {
  // Node's validated success route wraps the upstream DTO once. Do not unwrap
  // live:false envelopes: they are errors/legacy fallbacks, not answers.
  if (isRecord(payload) && payload.live === true && isRecord(payload.result)) {
    return payload.result as T;
  }
  return payload as T;
}

function requireRemoteAnswer<T extends { status?: string; error?: string; answer?: string }>(
  data: T | null | undefined,
  serviceLabel: string,
): T {
  if (!data || data.status === 'unavailable' || data.status === 'fallback' || data.error) {
    throw new Error(data?.error || `The ${serviceLabel} service is unavailable`);
  }
  if (typeof data.answer !== 'string' || !data.answer.trim()) {
    throw new Error(`The ${serviceLabel} service returned no validated answer`);
  }
  return data;
}

export async function queryGraphRAG(query: string): Promise<GraphRAGResult> {
  const payload = await postBackendJson<unknown>('GraphRAG query', '/api/graphrag/query', { query });
  return requireRemoteAnswer(unwrapRemoteSuccess<GraphRAGResult>(payload), 'knowledge');
}

export interface ReasoningResult {
  status?: string;
  mode?: string;
  answer?: string;
  error?: string;
  confidence?: number | null;
  /** Canonical backend field; never render the numeric confidence as evidence. */
  confidence_status?: string | null;
}

export async function queryReasoning(problem: string, reasoning_mode = 'forward_chain'): Promise<ReasoningResult> {
  const payload = await postBackendJson<unknown>('Reasoning query', '/api/reason', { problem, reasoning_mode });
  return requireRemoteAnswer(unwrapRemoteSuccess<ReasoningResult>(payload), 'reasoning');
}

// ======================== Manufacturing Endpoints ========================

export async function validateDFM(component_name: string, parameters: any, process = 'CNC'): Promise<any> {
  return postBackendJson('DFM validation', '/api/manufacturability/validate', {
    component_name,
    parameters,
    process,
  });
}

export async function exportGCode(component_name: string, bounds: any): Promise<any> {
  return postBackendJson('G-Code export', '/api/manufacturability/export-gcode', { component_name, bounds });
}

export async function generateCNCToolpath(component_name: string, bounds: any, options: any = {}): Promise<any> {
  return postBackendJson('CNC toolpath generation', '/api/manufacturability/cnc-toolpath', {
    component_name,
    bounds,
    ...options,
  });
}

// ======================== Simulation & Batching ========================

export async function runBatchSimulation(num_variations = 50): Promise<any> {
  return postBackendJson('Batch simulation', '/api/batch-simulate', { num_variations });
}

// ======================== Data Crawlers ========================

export async function searchArxiv(query: string, limit = 5): Promise<any> {
  return getBackendJson('arXiv search', `/data/search/arxiv?q=${encodeURIComponent(query)}&limit=${limit}`);
}

export async function searchPatents(query: string, limit = 5): Promise<any> {
  return getBackendJson('Patent search', `/data/search/patents?q=${encodeURIComponent(query)}&limit=${limit}`);
}

export async function searchNasa(query: string, limit = 5): Promise<any> {
  return getBackendJson('NASA search', `/data/search/nasa?q=${encodeURIComponent(query)}&limit=${limit}`);
}

// ======================== Robotics ========================

export async function parseUrdf(content: string): Promise<any> {
  return postBackendJson('URDF parser', '/api/robotics/urdf/parse', { content });
}

export async function runPybulletSimulation(steps = 240): Promise<any> {
  return postBackendJson('PyBullet simulation', '/api/robotics/simulate', { steps });
}

// ======================== Surrogates (Physics ML) ========================

export async function trainSurrogate(name: string, backend = "torch", epochs = 100): Promise<any> {
  return postBackendJson('Surrogate training', '/api/simulation/surrogate/train', { name, backend, epochs });
}

export async function predictSurrogate(name: string, inputs: Record<string, number>): Promise<any> {
  return postBackendJson('Surrogate prediction', '/api/simulation/surrogate/predict', { name, inputs });
}

// ======================== IoT ========================

export async function startMqtt(broker = "", port = 1883, topic = "szm/telemetry/#"): Promise<any> {
  if (!broker.trim()) throw new Error('An MQTT broker host is required');
  return postBackendJson('MQTT client', '/iot/mqtt/start', { broker, port, topic });
}

export async function readOpcUa(endpoint: string, node_id: string): Promise<any> {
  return postBackendJson('OPC-UA client', '/iot/opcua/read', { endpoint, node_id });
}

// ======================== Multiphysics Solvers ========================

export async function runFea(component_id: number, material_id: string, force_n: number, area_m2: number, thickness_m: number): Promise<any> {
  return postBackendJson('FEA solver', '/api/simulation/fea/run', {
    component_id,
    material_id,
    force_n,
    area_m2,
    thickness_m,
  });
}

export async function runThermal(component_id: number, temp_c: number): Promise<any> {
  return postBackendJson('Thermal solver', '/api/simulation/thermal/run', { component_id, temp_c });
}

export async function runModal(component_id: number, modes: number = 6): Promise<any> {
  return postBackendJson('Modal solver', '/api/simulation/modal/run', { component_id, modes });
}

export async function runCfd(component_id: number, velocity_m_s: number): Promise<any> {
  return postBackendJson('CFD solver', '/api/simulation/cfd/run', { component_id, velocity_m_s });
}

// ======================== Pipelines & Automation ========================

export async function runPipeline(job_name: string, tasks: string[]): Promise<any> {
  return postBackendJson('Automation pipeline', '/api/pipeline/run', { job_name, tasks });
}

// ======================== Geometry (offline Three.js + optional backend) ========================

export interface SketchEntityDto {
  id: number;
  type: 'point' | 'line' | 'circle' | 'arc';
  construction?: boolean;
  p1: [number, number];
  p2?: [number, number];
  p3?: [number, number];
}

export interface SketchDto {
  /** Sketch coordinates; the desktop editor authors all 2D points in mm. */
  units?: 'mm' | 'm';
  plane?: { origin: [number, number, number]; normal: [number, number, number] };
  entities: SketchEntityDto[];
  constraints?: Array<Record<string, unknown>>;
  dimensions?: Array<Record<string, unknown>>;
}

export interface SketchSolveResult extends SketchDto {
  solved?: boolean;
  dof?: number;
  status?: string;
  diagnostics?: string[];
  conflicting_constraints?: string[];
}

export async function solveSketch(sketch: SketchDto): Promise<SketchSolveResult | null> {
  if (CAN_USE_BACKEND) {
    return postBackendJson<SketchSolveResult>('Sketch solving', '/api/sketch/solve', sketch);
  }
  return solveSketchOffline(sketch);
}

export type SketchDistanceUnit = 'm' | 'mm';

export async function extrudeSketch(
  sketch: SketchDto,
  distance = 0.01,
  distanceUnit: SketchDistanceUnit = 'm',
): Promise<Record<string, unknown> | null> {
  if (!Number.isFinite(distance) || distance <= 0) {
    throw new Error('Sketch extrusion distance must be a finite positive value.');
  }
  if (distanceUnit !== 'm' && distanceUnit !== 'mm') {
    throw new Error('Sketch extrusion distance unit must be m or mm.');
  }
  if (CAN_USE_BACKEND) {
    return postBackendJson<Record<string, unknown>>(
      'Sketch extrusion',
      '/api/sketch/extrude',
      { sketch, distance, distance_unit: distanceUnit },
    );
  }
  const distanceMm = distanceUnit === 'm' ? distance * 1000 : distance;
  return extrudeSketchOffline(sketch, distanceMm);
}

export type CsgOperation = 'union' | 'difference' | 'intersection';

export async function csgBoolean(
  operation: CsgOperation,
  bodyA: Record<string, unknown>,
  bodyB: Record<string, unknown>,
): Promise<Record<string, unknown> | null> {
  if (!CAN_USE_BACKEND) {
    return { ok: true, operation, engine: 'client-three-bvh-csg', note: 'Use mesh mode boolean tools' };
  }
  const res = await fetch(`${API_BASE}/api/csg/boolean`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ operation, body_a: bodyA, body_b: bodyB }),
  });
  if (!res.ok) return null;
  return res.json();
}

export async function freecadParametric(script: string): Promise<Record<string, unknown> | null> {
  if (!CAN_USE_BACKEND) {
    return { ok: false, error: 'FreeCAD scripting requires VITE_ENABLE_BACKEND=true' };
  }
  const res = await fetch(`${API_BASE}/api/freecad/parametric`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ script }),
  });
  if (!res.ok) return null;
  return res.json();
}

export async function createGeometryPart(
  partType: string,
  parameters: Record<string, unknown>,
  _format: 'stl' | 'step' = 'stl',
): Promise<Record<string, unknown> | null> {
  return createParametricPart(partType, parameters);
}

export async function analyzeGeometryPart(
  partType: string,
  parameters: Record<string, unknown>,
): Promise<Record<string, unknown> | null> {
  return analyzePart(partType, parameters);
}

export async function textToCad(prompt: string): Promise<TextToCadResult | null> {
  return parseTextToCad(prompt);
}

export interface DesignCadSpecDto {
  shape: string;
  material: string;
  features: Record<string, boolean>;
  length?: number;
  width?: number;
  height?: number;
  radius?: number;
  radius1?: number;
  radius2?: number;
  major_radius?: number;
  minor_radius?: number;
}

export interface DesignWorkflowDto {
  design_id: string;
  status: string;
  design: {
    status: string;
    spec: DesignCadSpecDto;
    geometry: Record<string, unknown>;
    engine: string | null;
    step_available: boolean;
    step_download_url: string | null;
  };
  analysis: {
    status: string;
    reason?: string;
    nominal_volume_mm3?: number | null;
    structural_analysis?: { status: string; reason: string };
  };
  manufacturing: {
    status: string;
    dfm_status: string;
    toolpath_status?: string;
    toolpath_message?: string;
    toolpath_preview: { gcode: string; warnings?: string[] } | null;
    limitations?: string[];
  };
}

const AI_WORKFLOW_BASE = (
  (import.meta.env.VITE_AI_WORKFLOW_URL as string | undefined)?.replace(/\/$/, '') ??
  API_BASE
);

export async function runDesignWorkflow(
  prompt: string,
  includeToolpathPreview = false,
): Promise<DesignWorkflowDto> {
  if (!NETWORK_ENABLED) {
    throw new Error('Design workflow service requires backend connectivity (set VITE_ENABLE_BACKEND=true)');
  }
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 120_000);
  try {
    const response = await fetch(`${AI_WORKFLOW_BASE}/api/workflow/design-to-manufacture`, {
      method: 'POST',
      signal: controller.signal,
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        prompt,
        include_toolpath_preview: includeToolpathPreview,
      }),
    });
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(`Design workflow service returned ${response.status}: ${detail}`);
    }
    return await response.json() as DesignWorkflowDto;
  } finally {
    clearTimeout(timeout);
  }
}

export function getAiWorkflowUrl(path: string): string {
  return `${AI_WORKFLOW_BASE}${path}`;
}

export function geometryBridgeUrl(path: string): string {
  if (path.startsWith('blob:')) return path;
  return path;
}

export { validateMachineConfig } from '../offline/machineConfig';

// ======================== CAD & Export ========================
//
// USD export is client-side and scene-real: see offline/usdExport.ts.
// The previous backend bridge (/export/usd → :8003) exported a hard-coded
// sample plate and failed silently, so it was removed.
