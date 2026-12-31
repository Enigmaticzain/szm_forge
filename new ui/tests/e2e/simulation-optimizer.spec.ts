import { test, expect } from '@playwright/test';

test.describe('Simulation Optimizer Workflow', () => {
  test('Reports when no validated optimizer is available', async ({ page }) => {
    await page.goto('/');

    await page.getByRole('button', { name: 'EXECUTION' }).click();
    await page.getByRole('button', { name: 'SIMULATION', exact: true }).click();

    // There is no hidden offline optimizer or fabricated AI result. The UI
    // states the unavailable service and leaves local structural analysis alone.
    await expect(page.getByRole('button', { name: 'AI OPTIMIZE' })).toHaveCount(0);
    await expect(page.getByRole('region', { name: 'AI optimization status' }))
      .toContainText('No validated optimizer is connected');
    await expect(page.getByText(/No optimization samples, design changes, or AI confidence scores/)).toBeVisible();
  });
});
