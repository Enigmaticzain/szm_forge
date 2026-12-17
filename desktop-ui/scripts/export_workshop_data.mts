/**
 * Regenerate the backend Virtual Workshop data snapshots from the TypeScript
 * source of truth.
 *
 *   cd "desktop-ui" && node --experimental-strip-types scripts/export_workshop_data.mts
 *
 * Writes:
 *   ai_service/data/virtual_workshop_catalog.json
 *   ai_service/data/virtual_workshop_profiles.json
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, '..', '..');
const outDir = path.join(repoRoot, 'ai_service', 'data');

const { CATALOG } = await import(
  pathToFileURL(path.join(repoRoot, 'desktop-ui', 'src', 'workshop', 'virtualWorkshop', 'catalog.ts')).href
);
const { TEST_PROFILES } = await import(
  pathToFileURL(path.join(repoRoot, 'desktop-ui', 'src', 'workshop', 'virtualWorkshop', 'profiles.ts')).href
);

fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(path.join(outDir, 'virtual_workshop_catalog.json'), JSON.stringify(CATALOG, null, 2) + '\n');
fs.writeFileSync(path.join(outDir, 'virtual_workshop_profiles.json'), JSON.stringify(TEST_PROFILES, null, 2) + '\n');

console.log(`virtual-workshop data: ${CATALOG.length} catalogue items, ${TEST_PROFILES.length} profiles → ${outDir}`);
