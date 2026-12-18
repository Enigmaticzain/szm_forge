import { readFile } from 'node:fs/promises';
import { expect, type APIRequestContext, type Page } from '@playwright/test';

export const REPLAY_MATERIALS = {
  steel: { id: 'MAT-SS-17-4PH', densityKgM3: 7800 },
  aluminum: { id: 'MAT-AL-6061-T6', densityKgM3: 2700 },
} as const;

export interface Vec3 {
  x: number;
  y: number;
  z: number;
}

export interface SavedBox {
  id: string;
  name: string;
  type: string;
  lengthUnit?: string;
  size: Vec3;
  position: Vec3;
  materialId?: string;
}

interface PartDefinition {
  source: { kind: string; shapeId?: string };
  material: { materialId: string | null; revision: number };
}

export interface SavedProject {
  version: number;
  bodyParts: SavedBox[];
  partContract?: { definitions: PartDefinition[] } | null;
  gearboxStudy?: {
    id: string;
    revision: number;
    inputRpm: number;
    inputTorqueNm: number;
    efficiency: number;
    outputTeeth: number;
  };
}

export interface AssemblyItemReport {
  index: number;
  label: string;
  bom_row_id: string;
  material_id: string | null;
  volume_mm3: number;
  density_kg_m3: number | null;
  mass_kg: number | null;
}

export interface BomRow {
  row_id: string;
  material_id: string | null;
  density_kg_m3: number | null;
  quantity: number;
  unit_mass_kg: number | null;
  total_mass_kg: number | null;
  item_indices: number[];
  item_labels: string[];
}

export interface AssemblyReport {
  geometry_representation: string;
  measurement_method: string;
  items: AssemblyItemReport[];
  bom: BomRow[];
  item_to_bom_row: Record<string, string>;
  total: {
    count: number;
    mass_kg: number | null;
    known_mass_kg: number;
    mass_complete: boolean;
    unknown_density_item_indices: number[];
  };
}

const MATERIAL_DENSITY = new Map<string, number>([
  [REPLAY_MATERIALS.steel.id, REPLAY_MATERIALS.steel.densityKgM3],
  [REPLAY_MATERIALS.aluminum.id, REPLAY_MATERIALS.aluminum.densityKgM3],
]);

export async function enterGeometry(page: Page): Promise<void> {
  await page.goto('/');
  await chooseWorkspace(page, 'GEOMETRY');
  await page.getByRole('button', { name: 'MESH', exact: true }).click();
}

export async function chooseWorkspace(page: Page, label: string): Promise<void> {
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: label, exact: true }).click();
}

export async function createTenMmBox(page: Page, name: string): Promise<void> {
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  const initialSize = page.getByRole('heading', { name: 'SET INITIAL SIZE (mm)' }).locator('..');
  for (const label of ['WIDTH (X)', 'HEIGHT (Y)', 'DEPTH (Z)']) {
    const input = initialSize.getByText(label, { exact: true }).locator('..').getByRole('spinbutton');
    await input.fill('10');
    await expect(input).toHaveValue('10');
  }
  await page.getByRole('button', { name: 'SPAWN', exact: true }).click();
  await expect(page.getByRole('button', { name, exact: true })).toBeVisible();
}

export async function selectPartMaterial(page: Page, partName: string, materialId: string): Promise<void> {
  await page.getByRole('button', { name: partName, exact: true }).click();
  const material = page.getByRole('combobox', { name: 'Material', exact: true });
  await material.selectOption(materialId);
  await expect(material).toHaveValue(materialId);
}

export async function setPartPositionX(page: Page, partName: string, xMm: number): Promise<void> {
  await page.getByRole('button', { name: partName, exact: true }).click();
  const position = page.getByRole('spinbutton', { name: 'POS X', exact: true });
  await position.fill(String(xMm));
  await position.press('Tab');
  await expect(position).toHaveValue(xMm.toFixed(1));
}

export async function saveProjectFile(page: Page): Promise<Buffer> {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save project file' }).click();
  const download = await downloading;
  const path = await download.path();
  if (!path) throw new Error('The project-file download did not produce a local file.');
  return readFile(path);
}

export async function openProjectFile(page: Page, name: string, bytes: Buffer): Promise<void> {
  await page.getByRole('button', { name: 'IMPORT / ADD' }).click();
  await page.getByLabel('Project file', { exact: true }).setInputFiles({
    name,
    buffer: bytes,
    mimeType: 'application/json',
  });
  await expect(page.getByRole('dialog')).toHaveCount(0);
}

export function parseProjectFile(bytes: Buffer): SavedProject {
  const project = JSON.parse(bytes.toString('utf8')) as SavedProject;
  if (!Array.isArray(project.bodyParts)) throw new Error('Saved project has no bodyParts array.');
  return project;
}

export function referenceMassGrams(box: SavedBox, densityKgM3: number): number {
  const volumeMm3 = box.size.x * box.size.y * box.size.z;
  return volumeMm3 * densityKgM3 * 1e-6;
}

/** Independent from the UI solver: two external gear meshes multiply their tooth ratios. */
export function referenceOutputSpeedRpm(outputTeeth: number): number {
  return 1440 * (20 / 40) * (16 / outputTeeth);
}

export function materialRevision(project: SavedProject, partId: string): number {
  const definition = project.partContract?.definitions.find(item =>
    item.source.kind === 'legacy-scene-object' && item.source.shapeId === partId,
  );
  if (!definition) throw new Error(`No persisted part definition for scene occurrence ${partId}.`);
  return definition.material.revision;
}

export function assemblyReportPayload(
  project: SavedProject,
  unknownDensityPartIds: readonly string[] = [],
) {
  if (project.bodyParts.length !== 2) {
    throw new Error(`Expected exactly two project boxes; received ${project.bodyParts.length}.`);
  }
  const unknown = new Set(unknownDensityPartIds);
  const items = project.bodyParts.map(part => {
    if (part.type !== 'box' || part.lengthUnit !== 'mm') {
      throw new Error(`Occurrence ${part.id} is not a box with an explicit millimetre unit.`);
    }
    const materialId = part.materialId;
    const density = materialId ? MATERIAL_DENSITY.get(materialId) : undefined;
    if (!unknown.has(part.id) && density === undefined) {
      throw new Error(`Occurrence ${part.id} has no replay material density.`);
    }
    return {
      label: part.id,
      spec: {
        kind: 'box' as const,
        length: part.size.x,
        width: part.size.y,
        height: part.size.z,
      },
      x: part.position.x,
      y: part.position.y,
      z: part.position.z,
      ...(materialId ? { material_id: materialId } : {}),
      ...(unknown.has(part.id) ? {} : { density_kg_m3: density }),
    };
  });
  return { spec: { kind: 'assembly' as const, items } };
}

export async function assemblyReportForProject(
  request: APIRequestContext,
  project: SavedProject,
  unknownDensityPartIds: readonly string[] = [],
): Promise<AssemblyReport> {
  const baseUrl = (process.env.SZM_CAD_BASE_URL ?? 'http://127.0.0.1:8000').replace(/\/+$/, '');
  const endpoint = `${baseUrl}/cad/assembly-report`;
  const response = await request.post(endpoint, {
    data: assemblyReportPayload(project, unknownDensityPartIds),
  });
  if (!response.ok()) {
    throw new Error(
      `CAD assembly-report returned HTTP ${response.status()} at ${endpoint}: ${await response.text()}. ` +
      'Start cad_service.main:app on port 8000 or set SZM_CAD_BASE_URL.',
    );
  }
  return response.json() as Promise<AssemblyReport>;
}

/** Resolve and validate the report's explicit occurrence-index → BOM-row links. */
export function rowForOccurrence(
  project: SavedProject,
  report: AssemblyReport,
  partId: string,
): { index: number; item: AssemblyItemReport; row: BomRow } {
  const index = project.bodyParts.findIndex(part => part.id === partId);
  if (index < 0) throw new Error(`Occurrence ${partId} is not in the saved project.`);
  const item = report.items.find(candidate => candidate.index === index);
  const rowId = report.item_to_bom_row[String(index)];
  if (!item || !rowId || item.label !== partId || item.bom_row_id !== rowId) {
    throw new Error(`BOM report did not preserve the row link for occurrence ${partId}.`);
  }
  const row = report.bom.find(candidate => candidate.row_id === rowId);
  if (!row || !row.item_indices.includes(index) || !row.item_labels.includes(partId)) {
    throw new Error(`BOM row ${rowId} does not link back to occurrence ${partId}.`);
  }
  return { index, item, row };
}
