import { test, expect, type Page } from '@playwright/test';

const pageErrors = (page: Page) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  return errors;
};

async function openWorkspace(page: Page, menu: 'CREATION MODULES' | 'EXECUTION' | 'TOOLS & AI', item: string) {
  await page.getByRole('button', { name: menu, exact: true }).click();
  await page.getByRole('button', { name: item, exact: true }).click();
}

test('ModernApp keeps offline AI and settings states explicit and keyboard-accessible', async ({ page }) => {
  const errors = pageErrors(page);
  await page.goto('/');
  await openWorkspace(page, 'TOOLS & AI', 'SZM AI');
  await expect(page.getByText('AI ENGINEERING INTELLIGENCE', { exact: true })).toBeVisible();
  await expect(page.getByText(/REMOTE AI OFFLINE/)).toBeVisible();
  await expect(page.getByText(/No solved parts are available/)).toBeVisible();

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Settings' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog', { name: 'Settings' })).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('manufacturing and fleet views use their real empty states', async ({ page }) => {
  const errors = pageErrors(page);
  await page.goto('/');
  await openWorkspace(page, 'EXECUTION', 'MANUFACTURING');
  await expect(page.getByRole('heading', { name: 'Manufacturing intelligence' })).toBeVisible();
  await openWorkspace(page, 'TOOLS & AI', 'FLEET CMD');
  await expect(page.getByRole('heading', { name: 'No fleet telemetry connected' })).toBeVisible();
  expect(errors).toEqual([]);
});

test('signed-out login controls have accessible names', async ({ page }) => {
  await page.goto('/');
  await page.evaluate(() => {
    localStorage.clear();
    localStorage.setItem('szm-auth-signed-out', 'true');
  });
  await page.reload();
  await expect(page.getByLabel('USERNAME', { exact: true })).toBeVisible();
  await expect(page.getByLabel('PASSWORD', { exact: true })).toBeVisible();
});

test('circuit canvas stays inside a narrow viewport after toolbar focus', async ({ page }) => {
  const errors = pageErrors(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await openWorkspace(page, 'CREATION MODULES', 'ELECTRICAL');
  const canvas = page.locator('canvas[aria-label="Circuit canvas"]');
  await expect(canvas).toBeAttached();
  await expect.poll(() => canvas.evaluate(element => element.getBoundingClientRect().left)).toBe(0);
  expect(errors).toEqual([]);
});
