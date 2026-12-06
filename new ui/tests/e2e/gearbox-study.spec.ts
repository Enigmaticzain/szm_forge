import { expect, test } from '@playwright/test';

test.use({ reducedMotion: 'reduce' });

test('gearbox operating outputs and schematic follow the same tooth counts', async ({ page }) => {
  test.setTimeout(60_000);
  await page.goto('/');
  await page.getByRole('button', { name: 'CREATION MODULES' }).click();
  await page.getByRole('button', { name: 'MECHANICAL', exact: true }).click();

  await expect(page.getByRole('heading', { name: 'Gearbox study' })).toBeVisible();
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('240 RPM');
  await expect(page.getByLabel('Output torque at assumed efficiency')).toHaveText('57 N·m');
  await expect(page.getByLabel('Output power at assumed efficiency')).toHaveText('1,432.57 W');

  await page.getByLabel('Output gear teeth (G4)').fill('32');
  await expect(page.getByLabel('Reduction', { exact: true })).toHaveText('4:1');
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('360 RPM');
  await expect(page.getByLabel('Output torque at assumed efficiency')).toHaveText('38 N·m');
  const gear = page.getByRole('button', { name: /Gear G4/ });
  await gear.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('64 mm', { exact: true })).toBeVisible();

  const toothOutline = gear.locator('path[stroke-width="0.6"]');
  const restingOutline = await toothOutline.getAttribute('d');
  await page.getByTitle('Play (Space)').click();
  await expect(toothOutline).not.toHaveAttribute('d', restingOutline!);
  await page.getByTitle('Pause (Space)').click();
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('360 RPM');

  await page.getByLabel('Input speed (RPM)').fill('720');
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('180 RPM');
  await expect(page.getByLabel('Output power at assumed efficiency')).toHaveText('716.28 W');
  await expect(page.getByText('OUTPUT: 180.0 RPM', { exact: true })).toBeVisible();

  await page.getByLabel('Assumed efficiency (%)').fill('101');
  await expect(page.getByRole('alert')).toContainText('between 0 and 100%');
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveCount(0);
  await expect(page.getByText('Operating speed unavailable', { exact: true })).toBeVisible();

  await page.getByRole('button', { name: 'Reset', exact: true }).click();
  await expect(page.getByLabel('Output speed', { exact: true })).toHaveText('240 RPM');
});
