/**
 * 11.005 replay (report-only, scratch driver in the disposable product
 * worktree — the archived copy lives in docs/reports/11.005/replay11005.test.ts
 * and is run by copying it here, see replay.md).
 *
 * Drives the exact product modules the live browser UI calls:
 *   mixedUnitExample.buildManualBlock / stepBytesToCubePart (File > Open
 *   example + STEP import), projectPersistence.encodeProjectFile /
 *   decodeProjectFile (Save project file / reopen), usdExport.sceneToUsda
 *   (EXPORT USD). Writes the saved project bytes, the downloaded-equivalent
 *   USDA bytes and a JSON summary of measured values + negative controls to
 *   $REPLAY_OUT (default /tmp/replay11005-out).
 */
import { describe, it, expect } from 'vitest';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import {
  buildManualBlock,
  stepBytesToCubePart,
  buildMixedUnitExample,
  freshOccurrenceId,
  EXAMPLE_STEP_SHA256,
} from './mixedUnitExample';
import { encodeProjectFile, decodeProjectFile } from './projectPersistence';
import { sceneToUsda } from './usdExport';
import type { ProjectState } from '../workshop/furnitureEngine';

const OUT = process.env.REPLAY_OUT ?? '/tmp/replay11005-out';
const sha256 = (b: Buffer | string) => createHash('sha256').update(b).digest('hex');
const contentOf = (raw: string) => {
  const d = decodeProjectFile(raw);
  return (d.bodyParts ?? []).map((p: any) => ({
    id: p.id, name: p.name, lengthUnit: p.lengthUnit ?? null,
    size: p.size, position: p.position,
  }));
};

describe('11.005 mixed units + USD replay', () => {
  it('100 mm / 10 mm / 50 mm move survive save-reopen and USD export at stable IDs; negatives do not mutate', async () => {
    mkdirSync(OUT, { recursive: true });
    const summary: any = { negatives: [] };

    // Owned STEP fixture (byte-identical to the packaged sample).
    const stepPath = join(process.cwd(), '../tests/fixtures/metrology/cube_10mm.step');
    const stepBytes = readFileSync(stepPath);
    summary.stepFixture = { path: 'tests/fixtures/metrology/cube_10mm.step', sha256: sha256(stepBytes), bytes: stepBytes.length };
    expect(summary.stepFixture.sha256).toBe(EXAMPLE_STEP_SHA256);

    // Manual block: product primitive recipe, 100 authored in mm.
    const manual = buildManualBlock(freshOccurrenceId());
    // POS X edit exactly as cad-units-usd.spec.ts: fill '50' (mm frame) -> stored 50.
    manual.position = { ...manual.position, x: 50 };
    // Imported STEP cube: product reader stores metres, size 0.01.
    const imported = await stepBytesToCubePart(new Uint8Array(stepBytes), freshOccurrenceId());
    // +50 mm move exactly as open-example.spec.ts: display POS X 100 -> 150 mm,
    // stored metres 0.100 -> 0.150.
    imported.position = { ...imported.position, x: 0.15 };

    summary.beforeSave = [manual, imported].map((p: any) => ({
      id: p.id, name: p.name, lengthUnit: p.lengthUnit, size: p.size, position: p.position,
    }));

    const project: ProjectState = {
      projectName: 'Mixed-Unit Example 11.005', hasFurniture: false, furnitureType: 'ladder',
      materialId: 'MAT-STEEL-STRUCT', material: 'Structural Steel', loadKg: 200, aiImproved: false,
    } as ProjectState;
    const saved = encodeProjectFile({
      project, members: [], bodyParts: [manual, imported], bodyJoints: [], parts: [], customMaterials: [],
    });
    writeFileSync(join(OUT, 'project.szm-project.json'), saved);
    summary.savedProject = { sha256: sha256(saved), bytes: Buffer.byteLength(saved) };
    const goodContentHash = sha256(JSON.stringify(contentOf(saved)));

    // Reopen (fresh decode of the saved bytes) and export USD from the reopened parts.
    const reopened = decodeProjectFile(saved);
    const reopenedParts = reopened.bodyParts as any[];
    summary.afterReopen = reopenedParts.map((p: any) => ({
      id: p.id, name: p.name, lengthUnit: p.lengthUnit ?? null, size: p.size, position: p.position,
    }));
    expect(summary.afterReopen.map((p: any) => p.id)).toEqual(summary.beforeSave.map((p: any) => p.id));

    const exported = sceneToUsda(reopenedParts, { projectName: 'Mixed-Unit Example 11.005', units: 'm' });
    writeFileSync(join(OUT, 'export.usda'), exported.usda);
    summary.usda = {
      fileName: exported.fileName, partCount: exported.partCount,
      triangleCount: exported.triangleCount, warnings: exported.warnings,
      sha256: sha256(exported.usda), bytes: Buffer.byteLength(exported.usda),
    };

    // ---- negative controls: each must throw and leave the good snapshot intact
    const neg = async (name: string, fn: () => Promise<unknown> | unknown) => {
      let message = '';
      try { await fn(); } catch (e) { message = e instanceof Error ? e.message : String(e); }
      const intact = sha256(JSON.stringify(contentOf(saved))) === goodContentHash;
      summary.negatives.push({ name, rejected: message.length > 0, message, priorContentUnchanged: intact });
      expect(message.length).toBeGreaterThan(0);
      expect(intact).toBe(true);
    };

    await neg('corrupt STEP junk bytes via stepBytesToCubePart',
      () => stepBytesToCubePart(new TextEncoder().encode('definitely not a STEP payload'), 'occ_neg1'));
    await neg('corrupt packaged sample via buildMixedUnitExample fetch',
      () => buildMixedUnitExample({ fetchImpl: async () => ({ ok: true, status: 200, arrayBuffer: async () => new TextEncoder().encode('junk').buffer }) }));
    await neg('cancelled/failed sample fetch HTTP 404 via buildMixedUnitExample',
      () => buildMixedUnitExample({ fetchImpl: async () => ({ ok: false, status: 404, arrayBuffer: async () => new ArrayBuffer(0) }) }));
    await neg('corrupt project JSON via decodeProjectFile',
      () => decodeProjectFile('{not json'));
    await neg('unsupported future schema version via decodeProjectFile', () => {
      const doc = JSON.parse(saved); doc.version = 999; return decodeProjectFile(JSON.stringify(doc));
    });
    await neg('duplicate part ID (stale/tampered edit) via decodeProjectFile', () => {
      const doc = JSON.parse(saved); doc.bodyParts[1].id = doc.bodyParts[0].id; return decodeProjectFile(JSON.stringify(doc));
    });

    writeFileSync(join(OUT, 'summary.json'), JSON.stringify(summary, null, 2));
    console.log('11.005 REPLAY SUMMARY', JSON.stringify(summary, null, 2));
  }, 120_000);
});
