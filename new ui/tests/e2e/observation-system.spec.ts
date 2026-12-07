import { test, expect } from '@playwright/test';

test.describe('Action Observation System', () => {
  test('Reports when the passive observation backend is unavailable', async ({ page }) => {
    await page.goto('/');

    await page.getByRole('button', { name: 'TOOLS & AI' }).click();
    await page.getByRole('button', { name: 'SZM AI', exact: true }).click();
    await expect(page.getByText('PASSIVE OBSERVATION')).toBeVisible();

    const toggle = page.getByText('PASSIVE OBSERVATION', { exact: true }).locator('..').getByRole('button');
    await toggle.click();
    await expect(page.getByText(
      /Passive observation requires the optional Python backend|Observation unavailable \(HTTP \d+\)/,
    )).toBeVisible();
  });
});
