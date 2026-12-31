/**
 * Four-leg table workshop — talks to the native C++ backend.
 *
 * This module is an HTTP boundary, not an offline solver. Failures and malformed
 * payloads are errors: callers must never mistake them for empty successful data.
 */

import { getApiBaseUrl } from './forgeApi';

const base = () => getApiBaseUrl();

type JsonRecord = Record<string, unknown>;

export class WorkshopApiError extends Error {
  constructor(message: string, public readonly status: number | null = null) {
    super(message);
    this.name = 'WorkshopApiError';
  }
}

function isRecord(value: unknown): value is JsonRecord {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function errorDetail(value: unknown, fallback: string): string {
  if (typeof value === 'string' && value.trim()) return value;
  if (!isRecord(value)) return fallback;
  const detail = value.detail ?? value.error;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (detail !== undefined && detail !== null) {
    try { return JSON.stringify(detail); } catch { return fallback; }
  }
  if (isRecord(value.result) && value.result !== value) {
    return errorDetail(value.result, fallback);
  }
  return fallback;
}

async function requestJson(path: string, init: RequestInit): Promise<JsonRecord> {
  let response: Response;
  try {
    response = await fetch(`${base()}${path}`, {
      ...init,
      headers: { Accept: 'application/json', ...init.headers },
    });
  } catch (error) {
    throw new WorkshopApiError(`Workshop service unreachable: ${error instanceof Error ? error.message : String(error)}`);
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new WorkshopApiError(`Workshop service returned invalid JSON (HTTP ${response.status})`, response.status);
  }
  if (!isRecord(payload)) {
    throw new WorkshopApiError('Workshop service returned a non-object JSON response', response.status);
  }
  if (!response.ok) {
    throw new WorkshopApiError(
      `Workshop request failed (HTTP ${response.status}): ${errorDetail(payload, response.statusText || 'request failed')}`,
      response.status,
    );
  }
  return payload;
}

function postJson(path: string, body: JsonRecord = {}): Promise<JsonRecord> {
  return requestJson(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

function getJson(path: string): Promise<JsonRecord> {
  return requestJson(path, { method: 'GET' });
}

function requireRecord(value: unknown, label: string): JsonRecord {
  if (!isRecord(value)) throw new WorkshopApiError(`${label} is missing or malformed`);
  return value;
}

function requireArray(value: unknown, label: string): unknown[] {
  if (!Array.isArray(value)) throw new WorkshopApiError(`${label} is missing or is not an array`);
  return value;
}

function requireString(value: unknown, label: string): string {
  if (typeof value !== 'string' || !value) throw new WorkshopApiError(`${label} is missing or invalid`);
  return value;
}

function optionalString(value: unknown, label: string): string | undefined {
  if (value === undefined) return undefined;
  return requireString(value, label);
}

function requireFinite(value: unknown, label: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new WorkshopApiError(`${label} must be a finite number`);
  }
  return value;
}

function optionalFinite(value: unknown, label: string): number | undefined {
  return value === undefined ? undefined : requireFinite(value, label);
}

function nullableFinite(value: unknown, label: string): number | null {
  return value === null ? null : requireFinite(value, label);
}

function optionalNullableFinite(value: unknown, label: string): number | null | undefined {
  return value === undefined ? undefined : nullableFinite(value, label);
}

function requireBoolean(value: unknown, label: string): boolean {
  if (typeof value !== 'boolean') throw new WorkshopApiError(`${label} must be a boolean`);
  return value;
}

function requireOk(payload: JsonRecord, label: string): void {
  if (payload.ok !== true) {
    throw new WorkshopApiError(`${label} returned no successful result: ${errorDetail(payload, 'unknown service error')}`);
  }
}

function optionalBoolean(value: unknown, label: string): boolean | undefined {
  return value === undefined ? undefined : requireBoolean(value, label);
}

function requireMaterialId(value: unknown): string {
  const materialId = requireString(value, 'Authored material ID');
  if (!materialId.trim()) throw new WorkshopApiError('Authored material ID must not be blank');
  return materialId;
}

function requirePositiveLoad(value: unknown): number {
  const loadKg = requireFinite(value, 'Structural load');
  if (loadKg <= 0) throw new WorkshopApiError('Structural load must be a positive finite number of kilograms');
  return loadKg;
}

export interface ProjectState {
  projectName: string;
  hasTable: boolean;
  materialId: string;
  material: string;
  loadKg: number;
  aiImproved: boolean;
}

export interface TablePart {
  name: string;
  /** Present only when the service supplies a stable member identity. */
  memberId?: string;
  /** Null means the native service has no finite current result. */
  stress_MPa: number | null;
  yield_MPa: number | null;
  stressRatio: number | null;
  status: string;
  force_N?: number | null;
  temperature_C?: number | null;
  tempRatio?: number | null;
  material?: string;
  method?: string;
}

export interface LimitSweepRow {
  loadKg: number;
  worstUtilization: number;
  criticalPart: string;
  status: string;
  parts?: TablePart[];
}

export interface AIInsightDto {
  title: string;
  description: string;
  /** A score is retained only with an explicit provider status; it is not rendered as proof. */
  confidence?: number | null;
  confidenceStatus?: string;
  actions?: string[];
  type: string;
}

export interface LimitSweepResult {
  ok?: boolean;
  sampledMaximumLoadKg?: number;
  /** A sampled range is never a certified maximum safe load. */
  maxSafeLoadKg?: never;
  firstFailureLoadKg?: number | null;
  results: LimitSweepRow[];
}

export interface FurnitureResult {
  ok: true;
  parts: TablePart[];
  material?: string;
  materialId?: string;
  loadKg?: number;
  furnitureType?: string;
  projectName?: string;
}

export interface AIImproveResult {
  ok: true;
  insights: AIInsightDto[];
  improved?: boolean;
  parts: TablePart[];
}

export interface BootstrapResult {
  ok: true;
  project: ProjectState;
  table: { parts: TablePart[]; material: string; loadKg: number };
  limits: LimitSweepResult;
  /** Deterministic bootstrap does not invoke remote AI improvement. */
  ai?: { insights: AIInsightDto[]; improved?: boolean; material?: string };
}

function parsePart(value: unknown, label: string): TablePart {
  const part = requireRecord(value, label);
  const force_N = optionalNullableFinite(part.force_N, `${label}.force_N`);
  const temperature_C = optionalNullableFinite(part.temperature_C, `${label}.temperature_C`);
  const tempRatio = optionalNullableFinite(part.tempRatio, `${label}.tempRatio`);
  const material = optionalString(part.material, `${label}.material`);
  const method = optionalString(part.method, `${label}.method`);
  const memberId = optionalString(part.memberId, `${label}.memberId`);
  return {
    name: requireString(part.name, `${label}.name`),
    ...(memberId !== undefined ? { memberId } : {}),
    stress_MPa: nullableFinite(part.stress_MPa, `${label}.stress_MPa`),
    yield_MPa: nullableFinite(part.yield_MPa, `${label}.yield_MPa`),
    stressRatio: nullableFinite(part.stressRatio, `${label}.stressRatio`),
    status: requireString(part.status, `${label}.status`),
    ...(force_N !== undefined ? { force_N } : {}),
    ...(temperature_C !== undefined ? { temperature_C } : {}),
    ...(tempRatio !== undefined ? { tempRatio } : {}),
    ...(material !== undefined ? { material } : {}),
    ...(method !== undefined ? { method } : {}),
  };
}

function parseParts(value: unknown, label: string): TablePart[] {
  return requireArray(value, label).map((part, index) => parsePart(part, `${label}[${index}]`));
}

function parseProject(value: unknown): ProjectState {
  const project = requireRecord(value, 'Project state');
  return {
    projectName: requireString(project.projectName, 'Project state.projectName'),
    hasTable: requireBoolean(project.hasTable, 'Project state.hasTable'),
    materialId: requireString(project.materialId, 'Project state.materialId'),
    material: requireString(project.material, 'Project state.material'),
    loadKg: requireFinite(project.loadKg, 'Project state.loadKg'),
    aiImproved: requireBoolean(project.aiImproved, 'Project state.aiImproved'),
  };
}

function parseLimitRow(value: unknown, index: number): LimitSweepRow {
  const row = requireRecord(value, `Limit sweep row ${index}`);
  const parts = row.parts === undefined ? undefined : parseParts(row.parts, `Limit sweep row ${index}.parts`);
  return {
    loadKg: requireFinite(row.loadKg, `Limit sweep row ${index}.loadKg`),
    worstUtilization: requireFinite(row.worstUtilization, `Limit sweep row ${index}.worstUtilization`),
    criticalPart: requireString(row.criticalPart, `Limit sweep row ${index}.criticalPart`),
    status: requireString(row.status, `Limit sweep row ${index}.status`),
    ...(parts !== undefined ? { parts } : {}),
  };
}

function parseLimitSweep(value: unknown, label: string, checkOk: boolean): LimitSweepResult {
  const limits = requireRecord(value, label);
  if (checkOk) requireOk(limits, label);
  if (limits.maxSafeLoadKg !== undefined && limits.maxSafeLoadKg !== null) {
    throw new WorkshopApiError(`${label} contains an unsupported certified maxSafeLoadKg claim`);
  }
  const sampledMaximumLoadKg = optionalFinite(limits.sampledMaximumLoadKg, `${label}.sampledMaximumLoadKg`);
  const firstFailureLoadKg = optionalNullableFinite(limits.firstFailureLoadKg, `${label}.firstFailureLoadKg`);
  return {
    ...(checkOk ? { ok: true as const } : {}),
    ...(sampledMaximumLoadKg !== undefined ? { sampledMaximumLoadKg } : {}),
    ...(firstFailureLoadKg !== undefined ? { firstFailureLoadKg } : {}),
    results: requireArray(limits.results, `${label}.results`).map(parseLimitRow),
  };
}

function parseFurnitureResult(value: JsonRecord, label: string): FurnitureResult {
  requireOk(value, label);
  const result: FurnitureResult = { ok: true, parts: parseParts(value.parts, `${label}.parts`) };
  const material = optionalString(value.material, `${label}.material`);
  const materialId = optionalString(value.materialId, `${label}.materialId`);
  const loadKg = optionalFinite(value.loadKg, `${label}.loadKg`);
  const furnitureType = optionalString(value.furnitureType, `${label}.furnitureType`);
  const projectName = optionalString(value.projectName, `${label}.projectName`);
  return {
    ...result,
    ...(material !== undefined ? { material } : {}),
    ...(materialId !== undefined ? { materialId } : {}),
    ...(loadKg !== undefined ? { loadKg } : {}),
    ...(furnitureType !== undefined ? { furnitureType } : {}),
    ...(projectName !== undefined ? { projectName } : {}),
  };
}

function parseInsight(value: unknown, index: number): AIInsightDto {
  const insight = requireRecord(value, `AI insight ${index}`);
  const confidenceStatus = insight.confidenceStatus ?? insight.confidence_status;
  if (confidenceStatus !== undefined && typeof confidenceStatus !== 'string') {
    throw new WorkshopApiError(`AI insight ${index} has an invalid confidence status`);
  }
  if (insight.confidence !== undefined && insight.confidence !== null
    && (typeof insight.confidence !== 'number' || !Number.isFinite(insight.confidence)
      || typeof confidenceStatus !== 'string')) {
    throw new WorkshopApiError(`AI insight ${index} has unsupported numeric confidence`);
  }
  const actions = insight.actions === undefined ? [] : requireArray(insight.actions, `AI insight ${index}.actions`)
    .map((action, actionIndex) => requireString(action, `AI insight ${index}.actions[${actionIndex}]`));
  return {
    title: requireString(insight.title, `AI insight ${index}.title`),
    description: requireString(insight.description, `AI insight ${index}.description`),
    confidence: insight.confidence === undefined ? null : insight.confidence as number | null,
    ...(typeof confidenceStatus === 'string' ? { confidenceStatus } : {}),
    actions,
    type: requireString(insight.type, `AI insight ${index}.type`),
  };
}

function parseInsights(value: unknown, label: string): AIInsightDto[] {
  const payload = requireRecord(value, label);
  if (payload.ok === false || payload.status === 'unavailable' || payload.status === 'fallback' || payload.error) {
    throw new WorkshopApiError(errorDetail(payload, `${label} is unavailable`));
  }
  return requireArray(payload.insights, `${label}.insights`).map(parseInsight);
}

export const MATERIALS = [
  { id: 'MAT-STEEL-STRUCT', label: 'Structural Steel (AISI 1020)' },
  { id: 'MAT-AL-6061-T6', label: '6061-T6 Aluminum' },
  { id: 'MAT-TI-6AL4V', label: 'Ti-6Al-4V Titanium' },
  { id: 'MAT-CU-C110', label: 'C110 Copper' },
] as const;

export async function fetchProject(): Promise<ProjectState> {
  return parseProject(await getJson('/api/project'));
}

export async function createNewProject(name: string): Promise<{ ok: true; projectName: string }> {
  const payload = await postJson('/api/project/new', { name });
  requireOk(payload, 'Create project');
  return { ok: true, projectName: requireString(payload.projectName, 'Create project.projectName') };
}

export async function createTable(materialId: string, loadKg: number): Promise<FurnitureResult> {
  const material = requireMaterialId(materialId);
  const load = requirePositiveLoad(loadKg);
  return parseFurnitureResult(await postJson('/api/project/table', { materialId: material, loadKg: load }), 'Create table');
}

export async function setLoad(loadKg: number): Promise<FurnitureResult> {
  const load = requirePositiveLoad(loadKg);
  return parseFurnitureResult(await postJson('/api/project/load', { loadKg: load }), 'Set load');
}

export async function runLimitSweep(): Promise<LimitSweepResult> {
  return parseLimitSweep(await postJson('/api/project/limits'), 'Limit sweep', true);
}

export async function runAIImprove(): Promise<AIImproveResult> {
  const payload = await postJson('/api/ai/improve');
  requireOk(payload, 'AI improvement');
  const improved = optionalBoolean(payload.improved, 'AI improvement.improved');
  if (improved === false) throw new WorkshopApiError('AI improvement returned no validated improvement');
  return {
    ok: true,
    insights: parseInsights(payload, 'AI improvement'),
    ...(improved !== undefined ? { improved } : {}),
    parts: parseParts(payload.parts, 'AI improvement.parts'),
  };
}

export async function bootstrapTableWorkshop(
  materialId: string,
  loadKg: number,
  name: string,
): Promise<BootstrapResult> {
  const material = requireMaterialId(materialId);
  const load = requirePositiveLoad(loadKg);
  const projectName = requireString(name, 'Workshop project name');
  if (!projectName.trim()) throw new WorkshopApiError('Workshop project name must not be blank');
  const payload = await postJson('/api/workshop/bootstrap', {
    name: projectName,
    materialId: material,
    loadKg: load,
  });
  requireOk(payload, 'Workshop bootstrap');
  const table = requireRecord(payload.table, 'Workshop bootstrap.table');
  requireOk(table, 'Workshop bootstrap.table');
  const result: BootstrapResult = {
    ok: true,
    project: parseProject(payload.project),
    table: {
      parts: parseParts(table.parts, 'Workshop bootstrap.table.parts'),
      material: requireString(table.material, 'Workshop bootstrap.table.material'),
      loadKg: requireFinite(table.loadKg, 'Workshop bootstrap.table.loadKg'),
    },
    limits: parseLimitSweep(payload.limits, 'Workshop bootstrap.limits', true),
  };
  if (payload.ai !== undefined) {
    const ai = requireRecord(payload.ai, 'Workshop bootstrap.ai');
    const improved = optionalBoolean(ai.improved, 'Workshop bootstrap.ai.improved');
    const material = optionalString(ai.material, 'Workshop bootstrap.ai.material');
    result.ai = {
      insights: parseInsights(ai, 'Workshop bootstrap.ai'),
      ...(improved !== undefined ? { improved } : {}),
      ...(material !== undefined ? { material } : {}),
    };
  }
  return result;
}

export async function fetchAIInsights(): Promise<{ insights: AIInsightDto[] }> {
  const payload = await getJson('/api/ai/insights');
  return { insights: parseInsights(payload, 'AI insights') };
}

export async function fetchLimits(): Promise<LimitSweepResult> {
  return parseLimitSweep(await getJson('/api/project/limits'), 'Stored limits', false);
}
