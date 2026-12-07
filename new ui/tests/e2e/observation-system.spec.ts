import { test, expect } from '@playwright/test';

test('tracks only approved tool actions after opt-in and clears counts on revocation', async ({ page }) => {
  const observationRequests: string[] = [];
  page.on('request', request => {
    if (request.url().includes('/observe/')) observationRequests.push(request.url());
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'TOOLS & AI' }).click();
  await page.getByRole('button', { name: 'SZM AI', exact: true }).click();
  const panel = page.getByRole('region', { name: 'Grounded engineering' });
  const consent = panel.getByRole('checkbox');
  const input = panel.getByRole('textbox');
  await expect(consent).not.toBeChecked();
  await input.fill('Inspect project');
  await panel.getByRole('button', { name: 'Preview request' }).click();
  await expect(panel.getByText(/Project snapshot SHA-256/)).toBeVisible();
  await expect(panel.getByText(/previews ·/)).toHaveCount(0);
  await consent.check();
  await panel.getByRole('button', { name: 'Preview request' }).click();
  await expect(panel.getByText(/1 previews · 0 insertions/)).toBeVisible();
  await consent.uncheck();
  await expect(panel.getByText(/previews ·/)).toHaveCount(0);
  await consent.check();
  await expect(panel.getByText(/0 previews · 0 insertions/)).toBeVisible();
  expect(observationRequests).toEqual([]);
});
