import { test, expect } from '@playwright/test';

test.describe('Furniture Workshop Workflow', () => {
  test('Completes Ladder Flow', async ({ page }) => {
    await page.goto('/');

    await page.getByRole('button', { name: 'CREATION MODULES' }).click();
    await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();
    await expect(page.getByText('FURNITURE WORKSHOP')).toBeVisible();

    await page.getByRole('button', { name: 'Ladder' }).click();
    await page.getByRole('button', { name: /1\. NEW PROJECT/i }).click();

    // The fail-closed workshop requires explicit engineering inputs. Use the
    // real bundled steel row rather than silently inventing a default material
    // or load, and provide explicit samples for the approximate limit sweep.
    await page.getByTitle('Material for all structural members').selectOption('MAT-STEEL-STRUCT');
    await page.getByRole('spinbutton', { name: 'Structural load (kg)' }).fill('100');
    await page.getByRole('textbox', { name: 'Limit sample loads (kg)' }).fill('50, 100, 200');
    await page.getByRole('button', { name: /2\. BUILD/i }).click();
    await page.getByRole('button', { name: /3\. APPLY LOAD/i }).click();
    await page.getByRole('button', { name: /4\. LIMITS/i }).click();

    await expect(page.getByText(/AI improvement is unavailable/)).toBeVisible();
    await expect(page.locator('text=Limit sweep').first()).toBeVisible();
    await expect(page.getByText('Rail-Left')).toBeVisible();

    // New project immediately commits a valid empty ladder. Wait for the
    // later debounced build snapshot before asserting its authored members.
    await expect.poll(() => page.evaluate(() => {
      const raw = localStorage.getItem('szm_forge_project_v1');
      const saved = raw ? JSON.parse(raw) : null;
      return saved?.project?.furnitureType === 'ladder' ? saved.members?.length : 0;
    })).toBeGreaterThan(0);

    const savedProject = await page.evaluate(() => {
      const raw = localStorage.getItem('szm_forge_project_v1');
      return raw ? JSON.parse(raw) : null;
    });
    expect(savedProject?.members?.length).toBeGreaterThan(0);
    expect(savedProject.parts).toEqual([]); // Authored geometry, not cached solver results, is persisted.

    await page.reload();
    await page.getByRole('button', { name: 'CREATION MODULES' }).click();
    await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();
    await expect(page.getByText(/Restored saved project/)).toBeVisible();
    await expect(page.getByText('Rail-Left')).toBeVisible();
    await expect.poll(() => page.evaluate(() => {
      const raw = localStorage.getItem('szm_forge_project_v1');
      return raw ? JSON.parse(raw).project?.projectName : null;
    })).toBe(savedProject.project.projectName);
  });
});
