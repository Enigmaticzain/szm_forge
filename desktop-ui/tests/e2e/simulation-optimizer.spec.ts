import { test, expect } from '@playwright/test';

test.describe('Simulation Optimizer Workflow', () => {
  test('Reports when no validated optimizer is available', async ({ page }) => {
    await page.goto('/');

    await page.getByRole('button', { name: 'EXECUTION' }).click();
    await page.getByRole('button', { name: 'SIMULATION', exact: true }).click();
    await page.getByRole('button', { name: 'AI OPTIMIZE' }).click();
    await expect(page.getByText(/Optimization unavailable:/)).toBeVisible();
  });
});
