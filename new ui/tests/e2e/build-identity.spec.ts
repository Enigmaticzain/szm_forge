import { expect, test } from '@playwright/test';

test('startup splash and Settings show the running UI build identity', async ({ page }) => {
  const response = await page.goto('/');
  expect(response?.status()).toBe(200);

  const splashIdentity = page.getByTestId('ui-build-identity');
  await expect(splashIdentity).toBeVisible({ timeout: 5_000 });
  const splashText = (await splashIdentity.textContent())?.trim() ?? '';
  expect(splashText).toMatch(/^UI [0-9a-f]{7,40}(\+modified)? · \d{4}-\d{2}-\d{2}$/i);

  await page.getByRole('button', { name: 'CREATION MODULES' }).waitFor({ state: 'visible', timeout: 15_000 });
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settingsIdentity = page.getByTestId('settings-build-identity');
  await expect(settingsIdentity).toBeVisible();
  await expect(settingsIdentity).toHaveText(`SZM Forge ${splashText}`);

  const requireNative = process.env.SZM_PLAYWRIGHT_REQUIRE_NATIVE_IDENTITY === '1';
  const nativeIdentity = requireNative ? await page.evaluate(async () => {
    const isRecord = (value: unknown): value is Record<string, unknown> =>
      typeof value === 'object' && value !== null && !Array.isArray(value);
    const response = await fetch('/api/status', { headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error(`Desktop status endpoint returned HTTP ${response.status}.`);
    const status: unknown = await response.json();
    if (!isRecord(status) || !isRecord(status.build)
      || !isRecord(status.build.native) || !isRecord(status.build.ui)) {
      throw new Error('Native status payload is missing structured build identity.');
    }
    const native = status.build.native;
    const ui = status.build.ui;
    if (typeof native.git_sha !== 'string' || typeof native.dirty !== 'boolean'
      || typeof ui.same_commit_as_native !== 'boolean'
      || typeof ui.manifest_matches_served_bytes !== 'boolean'
      || typeof status.build.warning !== 'string') {
      throw new Error('Native status build identity has invalid fields.');
    }
    return {
      gitSha: native.git_sha,
      dirty: native.dirty,
      sameCommit: ui.same_commit_as_native,
      manifestMatches: ui.manifest_matches_served_bytes,
      warning: status.build.warning,
    };
  }) : null;

  if (requireNative && !nativeIdentity) throw new Error('Desktop API did not expose build identity.');
  if (nativeIdentity) {
    expect(nativeIdentity.gitSha).toMatch(/^[0-9a-f]{40}$/i);
    expect(splashText).toContain(nativeIdentity.gitSha.slice(0, 9));
    expect(nativeIdentity.dirty).toBe(false);
    expect(nativeIdentity.sameCommit).toBe(true);
    expect(nativeIdentity.manifestMatches).toBe(true);
    expect(nativeIdentity.warning).toBe('');
  }

  await page.getByRole('button', { name: 'Close settings', exact: true }).click();
  await expect(settingsIdentity).toHaveCount(0);
});
