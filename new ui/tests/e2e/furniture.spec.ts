import { test, expect } from '@playwright/test';

test.describe('Furniture Workshop Workflow', () => {
  test('Completes Ladder Flow', async ({ page }) => {
    await page.goto('/');

    await page.getByRole('button', { name: 'CREATION MODULES' }).click();
    await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();
    await expect(page.getByText('FURNITURE WORKSHOP')).toBeVisible();

    await page.getByRole('button', { name: 'Ladder' }).click();

    await page.getByRole('button', { name: /1\. NEW PROJECT/i }).click();
    await page.getByRole('button', { name: /2\. BUILD/i }).click();
    await page.getByRole('button', { name: /3\. APPLY LOAD/i }).click();
    await page.getByRole('button', { name: /4\. LIMITS/i }).click();
    const limitSweep = page.getByText('Limit sweep', { exact: true });
    await expect(limitSweep).toBeVisible();

    await page.getByRole('button', { name: /5\. AI IMPROVE/i }).click();
    await expect(page.getByTestId('ai-insight')).toBeVisible();
    // An improvement may change material; old sweep rows must not survive.
    await expect(limitSweep).toHaveCount(0);
    await page.getByRole('button', { name: /4\. LIMITS/i }).click();
    await expect(limitSweep).toBeVisible();
    await expect(page.getByText('Rail-Left')).toBeVisible();

    await expect.poll(() => page.evaluate(() => {
      const raw = localStorage.getItem('szm_forge_project_v1');
      const saved = raw ? JSON.parse(raw) : null;
      return saved?.project?.furnitureType === 'ladder'
        && saved?.project?.aiImproved === true
        && saved?.members?.some((member: { name: string }) => member.name === 'Rail-Left');
    })).toBe(true);

    const savedProject = await page.evaluate(() => {
      const raw = localStorage.getItem('szm_forge_project_v1');
      return raw ? JSON.parse(raw) : null;
    });
    expect(savedProject.members.length).toBeGreaterThan(0);
    expect(savedProject.parts).toEqual([]); // Never persist unversioned solver output.

    await page.reload();
    await page.getByRole('button', { name: 'CREATION MODULES' }).click();
    await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();
    await expect(page.getByText(/Restored saved project/)).toBeVisible();
    await expect(page.getByText('Analysis results are not saved. Apply load to recalculate.')).toBeVisible();
    await page.getByRole('button', { name: /3\. APPLY LOAD/i }).click();
    await expect(page.getByText('Rail-Left')).toBeVisible();
    await expect.poll(() => page.evaluate(() => {
      const raw = localStorage.getItem('szm_forge_project_v1');
      return raw ? JSON.parse(raw).project?.projectName : null;
    })).toBe(savedProject.project.projectName);
    await expect.poll(() => page.evaluate(() => {
      const raw = localStorage.getItem('szm_forge_project_v1');
      return raw ? JSON.parse(raw).members : null;
    })).toEqual(savedProject.members);
  });
});
