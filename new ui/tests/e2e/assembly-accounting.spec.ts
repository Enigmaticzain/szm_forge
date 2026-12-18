import { expect, test, type Page } from '@playwright/test';
import {
  REPLAY_MATERIALS,
  assemblyReportForProject,
  chooseWorkspace,
  createTenMmBox,
  enterGeometry,
  materialRevision,
  openProjectFile,
  parseProjectFile,
  referenceMassGrams,
  referenceOutputSpeedRpm,
  rowForOccurrence,
  saveProjectFile,
  selectPartMaterial,
  setPartPositionX,
  type AssemblyReport,
  type SavedProject,
} from './support/assemblyAccounting';

test('edits a two-box BOM and gearbox study, then verifies IDs and values in a fresh profile', async (
  { page, browser, request },
) => {
  test.setTimeout(300_000);
  const baseURL = process.env.SZM_PLAYWRIGHT_BASE_URL ?? 'http://localhost:3000';
  let reopenContext: Awaited<ReturnType<typeof browser.newContext>> | undefined;
  let verifyContext: Awaited<ReturnType<typeof browser.newContext>> | undefined;

  try {
    // Profile A: use the normal desktop actions to create two 10 mm solids,
    // assign the bundled 7800 kg/m³ grade, and author the baseline gearbox study.
    await enterGeometry(page);
    await createTenMmBox(page, 'Box 1');
    await selectPartMaterial(page, 'Box 1', REPLAY_MATERIALS.steel.id);
    await createTenMmBox(page, 'Box 2');
    await selectPartMaterial(page, 'Box 2', REPLAY_MATERIALS.steel.id);
    await setPartPositionX(page, 'Box 2', 20);

    await chooseWorkspace(page, 'MECHANICAL');
    await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('240 RPM');
    await page.getByRole('button', { name: 'Add study to project', exact: true }).click();
    await expect(page.getByText('Study revision 1', { exact: true })).toBeVisible();
    const originalStudyId = await savedStudyIdFromPage(page);

    await page.getByRole('button', { name: 'Compare ratio', exact: true }).click();
    await page.getByLabel('Preview output teeth (G4)').fill('32');
    await expect(page.getByRole('button', { name: 'Apply preview', exact: true })).toBeEnabled();
    await page.getByRole('button', { name: 'Cancel', exact: true }).click();
    await expect(page.getByText('Comparison cancelled. Baseline study unchanged.', { exact: true })).toBeVisible();
    await expect(page.getByText('Study revision 1', { exact: true })).toBeVisible();
    await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('240 RPM');
    console.info(`[10.014] Cancel preserved gearbox ${originalStudyId} at revision 1, G4=48, 240 RPM.`);

    const beforeBytes = await saveProjectFile(page);
    const beforeProject = parseProjectFile(beforeBytes);
    expect(beforeProject.bodyParts).toHaveLength(2);
    expect(beforeProject.bodyParts.map(part => part.materialId)).toEqual([
      REPLAY_MATERIALS.steel.id,
      REPLAY_MATERIALS.steel.id,
    ]);
    expect(beforeProject.bodyParts.map(part => part.size)).toEqual([
      { x: 10, y: 10, z: 10 },
      { x: 10, y: 10, z: 10 },
    ]);
    expect(beforeProject.bodyParts[0].lengthUnit).toBe('mm');
    expect(beforeProject.bodyParts[1].position.x).toBe(20);
    expect(beforeProject.gearboxStudy).toMatchObject({
      id: originalStudyId,
      revision: 1,
      inputRpm: 1440,
      outputTeeth: 48,
    });

    // Profile B: opening the authored file in an isolated browser profile
    // creates the canonical part contract at material revision 1. The saved
    // baseline report is then independent of the React gear/mass calculators.
    reopenContext = await browser.newContext({ baseURL, viewport: { width: 1440, height: 900 } });
    const editPage = await reopenContext.newPage();
    await enterGeometry(editPage);
    await openProjectFile(editPage, 'bom-gear-before.szm-project.json', beforeBytes);
    await expect(editPage.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
    await expect(editPage.getByRole('button', { name: 'Box 2', exact: true })).toBeVisible();

    const baselineBytes = await saveProjectFile(editPage);
    const baselineProject = parseProjectFile(baselineBytes);
    const [steelPart, editedPart] = baselineProject.bodyParts;
    expect(steelPart).toBeDefined();
    expect(editedPart).toBeDefined();
    expect(materialRevision(baselineProject, steelPart.id)).toBe(1);
    expect(materialRevision(baselineProject, editedPart.id)).toBe(1);
    expect(baselineProject.partContract?.occurrences.map(item => item.instanceId).sort()).toEqual([
      `occ-${steelPart.id}`,
      `occ-${editedPart.id}`,
    ].sort());

    const beforeReport = await assemblyReportForProject(request, baselineProject);
    assertBaselineBom(baselineProject, beforeReport);
    console.info(`[10.014] Baseline BOM: ${beforeReport.total.mass_kg} kg; row ${beforeReport.bom[0].row_id} quantity=${beforeReport.bom[0].quantity}; material revision 1.`);

    // Cancel is a negative control: previewing G4=32 must not mutate the
    // persisted revision, stable study ID or 240 RPM baseline.
    await chooseWorkspace(editPage, 'MECHANICAL');
    await expect(editPage.getByText('Study revision 1', { exact: true })).toBeVisible();
    await expect(editPage.getByLabel('Output speed', { exact: true })).toHaveText('240 RPM');
    await editPage.getByRole('button', { name: 'Compare ratio', exact: true }).click();
    await editPage.getByLabel('Preview output teeth (G4)').fill('32');
    await editPage.getByRole('button', { name: 'Cancel', exact: true }).click();
    await expect(editPage.getByText('Comparison cancelled. Baseline study unchanged.', { exact: true })).toBeVisible();
    const cancelledProject = parseProjectFile(await saveProjectFile(editPage));
    expect(cancelledProject.gearboxStudy).toMatchObject({
      id: originalStudyId,
      revision: 1,
      outputTeeth: 48,
      inputRpm: 1440,
    });
    await expect(editPage.getByLabel('Output speed', { exact: true })).toHaveText('240 RPM');
    console.info(`[10.014] Reopened cancel snapshot still has ${originalStudyId}, revision 1, 240 RPM.`);

    // Apply the same candidate. The stable study ID is retained, one revision
    // is added and the independently derived two-stage ratio is 360 RPM.
    await editPage.getByRole('button', { name: 'Compare ratio', exact: true }).click();
    await editPage.getByLabel('Preview output teeth (G4)').fill('32');
    await expect(editPage.getByRole('button', { name: 'Apply preview', exact: true })).toBeEnabled();
    await editPage.getByRole('button', { name: 'Apply preview', exact: true }).click();
    await expect(editPage.getByText('Study revision 2', { exact: true })).toBeVisible();
    await expect(editPage.getByLabel('Output speed', { exact: true })).toHaveText('360 RPM');
    expect(referenceOutputSpeedRpm(32)).toBe(360);
    console.info(`[10.014] Applied G4=32 to ${originalStudyId}; revision 2, actual/reference=360/360 RPM.`);

    // Edit only the second project's authored material; its geometry and the
    // sibling occurrence remain unchanged. The active inspector currently
    // reports a known /api prefix mismatch on its per-part evidence request;
    // this replay obtains the independent assembly BOM from the real CAD route.
    await chooseWorkspace(editPage, 'GEOMETRY');
    await selectPartMaterial(editPage, 'Box 2', REPLAY_MATERIALS.aluminum.id);
    const materialControl = editPage.getByRole('combobox', { name: 'Material', exact: true });
    await expect(materialControl).toHaveValue(REPLAY_MATERIALS.aluminum.id);

    const afterBytes = await saveProjectFile(editPage);
    const afterProject = parseProjectFile(afterBytes);
    expect(afterProject.bodyParts).toHaveLength(2);
    expect(afterProject.bodyParts[0]).toMatchObject({
      id: steelPart.id,
      size: steelPart.size,
      materialId: REPLAY_MATERIALS.steel.id,
    });
    expect(afterProject.bodyParts[1]).toMatchObject({
      id: editedPart.id,
      size: editedPart.size,
      materialId: REPLAY_MATERIALS.aluminum.id,
    });
    expect(materialRevision(afterProject, steelPart.id)).toBe(1);
    expect(materialRevision(afterProject, editedPart.id)).toBe(2);
    expect(afterProject.gearboxStudy).toMatchObject({
      id: originalStudyId,
      revision: 2,
      outputTeeth: 32,
      inputRpm: 1440,
    });

    const afterReport = await assemblyReportForProject(request, afterProject);
    assertEditedBom(baselineProject, afterProject, beforeReport, afterReport);
    console.info(`[10.014] Edited BOM: ${afterReport.total.mass_kg} kg; rows=${afterReport.bom.map(row => `${row.row_id}:${row.material_id}:${row.quantity}:${row.total_mass_kg}kg`).join(' | ')}; material revisions=${materialRevision(afterProject, steelPart.id)}/${materialRevision(afterProject, editedPart.id)}.`);

    // Missing density is a rejected-completeness control, not a fabricated
    // zero or an assumed steel total.
    const unknownDensityReport = await assemblyReportForProject(request, afterProject, [editedPart.id]);
    expect(unknownDensityReport.total.mass_complete).toBe(false);
    expect(unknownDensityReport.total.mass_kg).toBeNull();
    expect(unknownDensityReport.total.known_mass_kg * 1000).toBeCloseTo(7.8, 9);
    expect(unknownDensityReport.total.unknown_density_item_indices).toEqual([1]);
    console.info(`[10.014] Missing density rejected total: mass_kg=null, mass_complete=false, known=${unknownDensityReport.total.known_mass_kg} kg.`);

    // Profile C: independently reopen the final project, inspect persisted UI
    // values, re-export it, and ask the service for a second report. This rules
    // out a passing result that existed only in the first tab's React state.
    verifyContext = await browser.newContext({ baseURL, viewport: { width: 1440, height: 900 } });
    const verifyPage = await verifyContext.newPage();
    await enterGeometry(verifyPage);
    await openProjectFile(verifyPage, 'bom-gear-after.szm-project.json', afterBytes);
    await expect(verifyPage.getByRole('button', { name: 'Box 1', exact: true })).toBeVisible();
    await expect(verifyPage.getByRole('button', { name: 'Box 2', exact: true })).toBeVisible();
    await verifyPage.getByRole('button', { name: 'Box 2', exact: true }).click();
    await expect(verifyPage.getByRole('combobox', { name: 'Material', exact: true }))
      .toHaveValue(REPLAY_MATERIALS.aluminum.id);

    await chooseWorkspace(verifyPage, 'MECHANICAL');
    await expect(verifyPage.getByText('Study revision 2', { exact: true })).toBeVisible();
    await expect(verifyPage.getByLabel('Output speed', { exact: true })).toHaveText('360 RPM');

    const reopenedBytes = await saveProjectFile(verifyPage);
    const reopenedProject = parseProjectFile(reopenedBytes);
    expect(reopenedProject.bodyParts.map(part => part.id)).toEqual(afterProject.bodyParts.map(part => part.id));
    expect(reopenedProject.bodyParts.map(part => part.materialId)).toEqual([
      REPLAY_MATERIALS.steel.id,
      REPLAY_MATERIALS.aluminum.id,
    ]);
    expect(materialRevision(reopenedProject, steelPart.id)).toBe(1);
    expect(materialRevision(reopenedProject, editedPart.id)).toBe(2);
    expect(reopenedProject.gearboxStudy).toMatchObject({
      id: originalStudyId,
      revision: 2,
      inputRpm: 1440,
      outputTeeth: 32,
    });

    const reopenedReport = await assemblyReportForProject(request, reopenedProject);
    assertEditedBom(baselineProject, reopenedProject, beforeReport, reopenedReport);
    console.info(`[10.014] Fresh-profile reopen retained gearbox ${reopenedProject.gearboxStudy?.id} revision ${reopenedProject.gearboxStudy?.revision} at ${reopenedProject.gearboxStudy?.outputTeeth}T; reopened BOM=${reopenedReport.total.mass_kg} kg.`);
  } finally {
    await verifyContext?.close();
    await reopenContext?.close();
  }
});

async function savedStudyIdFromPage(page: Page): Promise<string> {
  const bytes = await saveProjectFile(page);
  const project = parseProjectFile(bytes);
  const id = project.gearboxStudy?.id;
  if (!id) throw new Error('The normal project-file action did not persist the gearbox study ID.');
  return id;
}

function assertBaselineBom(project: SavedProject, report: AssemblyReport): void {
  // The isolated mesh job and the exact desktop replay must each prove their promised reader.
  // Choose the expected method from the job contract, never from the measured response.
  const mesh = process.env.SZM_REQUIRE_MESH === '1';
  expect(report.geometry_representation).toBe(mesh ? 'triangulated_solid' : 'exact_brep');
  expect(report.measurement_method).toBe(mesh ? 'mesh_integration' : 'OpenCascade_GProp');
  expect(report.total.count).toBe(2);
  expect(report.total.mass_complete).toBe(true);
  expect(report.total.mass_kg).not.toBeNull();
  expect(report.total.mass_kg! * 1000).toBeCloseTo(15.6, 9);
  expect(report.bom).toHaveLength(1);
  expect(report.bom[0].quantity).toBe(2);
  expect(report.bom[0].material_id).toBe(REPLAY_MATERIALS.steel.id);
  expect(report.bom[0].density_kg_m3).toBe(7800);
  expect(report.bom[0].total_mass_kg! * 1000).toBeCloseTo(15.6, 9);
  for (const part of project.bodyParts) {
    const { index, item, row } = rowForOccurrence(project, report, part.id);
    expect(item.material_id).toBe(REPLAY_MATERIALS.steel.id);
    expect(item.density_kg_m3).toBe(7800);
    expect(item.volume_mm3).toBeCloseTo(1000, 8);
    expect(item.mass_kg! * 1000).toBeCloseTo(referenceMassGrams(part, 7800), 9);
    expect(row.quantity).toBe(2);
    expect(row.item_indices).toContain(index);
  }
}

function assertEditedBom(
  beforeProject: SavedProject,
  afterProject: SavedProject,
  before: AssemblyReport,
  after: AssemblyReport,
): void {
  expect(before.total.mass_kg! * 1000).toBeCloseTo(15.6, 9);
  expect(after.total.count).toBe(2);
  expect(after.total.mass_complete).toBe(true);
  expect(after.total.mass_kg).not.toBeNull();
  expect(after.total.mass_kg! * 1000).toBeCloseTo(10.5, 9);
  expect(after.bom).toHaveLength(2);

  const [untouched, edited] = afterProject.bodyParts;
  expect(untouched).toBeDefined();
  expect(edited).toBeDefined();
  const beforeSteel = rowForOccurrence(beforeProject, before, untouched.id);
  const afterSteel = rowForOccurrence(afterProject, after, untouched.id);
  const afterAluminum = rowForOccurrence(afterProject, after, edited.id);

  expect(afterSteel.row.row_id).toBe(beforeSteel.row.row_id);
  expect(afterSteel.row.quantity).toBe(1);
  expect(afterSteel.row.material_id).toBe(REPLAY_MATERIALS.steel.id);
  expect(afterSteel.row.item_labels).toEqual([untouched.id]);
  expect(afterSteel.item.material_id).toBe(REPLAY_MATERIALS.steel.id);
  expect(afterSteel.item.density_kg_m3).toBe(7800);
  expect(afterSteel.item.volume_mm3).toBeCloseTo(1000, 8);
  expect(afterSteel.item.mass_kg! * 1000).toBeCloseTo(referenceMassGrams(untouched, 7800), 9);
  expect(afterSteel.row.total_mass_kg! * 1000).toBeCloseTo(7.8, 9);

  expect(afterAluminum.row.row_id).not.toBe(beforeSteel.row.row_id);
  expect(afterAluminum.row.row_id).not.toBe(afterSteel.row.row_id);
  expect(afterAluminum.row.quantity).toBe(1);
  expect(afterAluminum.row.material_id).toBe(REPLAY_MATERIALS.aluminum.id);
  expect(afterAluminum.row.density_kg_m3).toBe(2700);
  expect(afterAluminum.row.item_labels).toEqual([edited.id]);
  expect(afterAluminum.item.material_id).toBe(REPLAY_MATERIALS.aluminum.id);
  expect(afterAluminum.item.density_kg_m3).toBe(2700);
  expect(afterAluminum.item.volume_mm3).toBeCloseTo(1000, 8);
  expect(afterAluminum.item.mass_kg! * 1000).toBeCloseTo(referenceMassGrams(edited, 2700), 9);
  expect(afterAluminum.row.total_mass_kg! * 1000).toBeCloseTo(2.7, 9);
}
