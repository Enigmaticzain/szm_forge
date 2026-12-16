#!/usr/bin/env node
/**
 * Run the standard-parts catalogue guard tests on any supported Node.js.
 *
 * `node --experimental-strip-types` only exists on Node.js 22.6+, and the CI
 * integration job pins Node.js 20, where `--test` also cannot report by file
 * glob the same way. This runner compiles the TypeScript module with the
 * project's own `tsc` (already a devDependency) and copies the test next to
 * it, so the same assertions run on Node 18, 20 and 22 without a bundler or a
 * browser.
 *
 * Usage (from webui/): npm run test:catalog
 */
import { execFileSync } from 'node:child_process';
import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const webui = resolve(here, '..');
const out = join(webui, '.catalog-test');
const source = join(webui, 'src', 'components', 'standardPartsCatalog.ts');
const testFile = join(webui, 'src', 'components', 'standardPartsCatalog.test.mjs');

try {
  rmSync(out, { recursive: true, force: true });
  mkdirSync(out, { recursive: true });
  // 1. compile the guard module with the project compiler (no emit for the app)
  execFileSync('npx', ['tsc', '-p', 'tsconfig.catalog.json'], { cwd: webui, stdio: 'inherit' });
  // 2. run the node:test assertions in the compiled directory
  execFileSync(
    process.execPath,
    ['--test', join(out, 'standardPartsCatalog.test.mjs')],
    { cwd: webui, stdio: 'inherit' },
  );
} finally {
  rmSync(out, { recursive: true, force: true });
}
