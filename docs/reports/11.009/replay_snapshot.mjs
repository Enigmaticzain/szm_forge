#!/usr/bin/env node
/**
 * 11.009 replay harness — frontend project snapshot (report-only evidence).
 *
 * Bundles the REAL product codec `new ui/src/offline/projectPersistence.ts`
 * (and `partContract.ts`) with esbuild from the installed `new ui` toolchain,
 * shims localStorage, and replays the brief's recovery cases against a real
 * saved snapshot. Protocol: hash the prior saved document, inject each case
 * independently, compare reopened units, IDs and revisions.
 *
 * Usage:  node docs/reports/11.009/replay_snapshot.mjs > docs/reports/11.009/snapshot-replay.json
 */

import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';

const repoRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../../..');
const uiDir = path.join(repoRoot, 'new ui');
const uiRequire = createRequire(path.join(uiDir, 'package.json'));
const esbuild = uiRequire('esbuild');
const THREE = uiRequire('three');

// --- localStorage shim with quota injection (real saved snapshot lives here) ---
const store = new Map();
let quotaArmed = false;
const localStorageShim = {
  getItem: key => (store.has(key) ? store.get(key) : null),
  setItem: (key, value) => {
    if (quotaArmed) {
      quotaArmed = false;
      throw new DOMException('quota', 'QuotaExceededError');
    }
    store.set(key, String(value));
  },
  removeItem: key => { store.delete(key); },
  clear: () => { store.clear(); },
};
globalThis.localStorage = localStorageShim;

// --- bundle the real product codec ---
const outDir = mkdtempSync(path.join(tmpdir(), 'szm-11.009-bundle-'));
const outfile = path.join(outDir, 'codec.mjs');
await esbuild.build({
  stdin: {
    contents: "export * from './projectPersistence'; export * from './partContract';",
    resolveDir: path.join(uiDir, 'src', 'offline'),
    loader: 'ts',
  },
  bundle: true,
  format: 'esm',
  platform: 'browser',
  outfile,
  logLevel: 'silent',
});
const codec = await import(pathToFileURL(outfile));

const KEY = 'szm_forge_project_v1';
const sha256 = text => crypto.createHash('sha256').update(Buffer.from(String(text), 'utf8')).digest('hex');
const snapshot = () => store.get(KEY) ?? null;

const cases = [];
const record = (name, fields) => { cases.push({ case: name, ...fields }); };

// Real authored rows: one manual mm part, one imported m part.
const manual = {
  id: 'manual', name: 'Manual', type: 'box',
  position: { x: 50, y: 0, z: -300 }, size: { x: 100, y: 100, z: 100 },
  materialId: 'm1', lengthUnit: 'mm',
};
const imported = {
  id: 'imported', name: 'Imported', type: 'box',
  position: { x: 0, y: 0, z: 0 }, size: { x: 0.01, y: 0.01, z: 0.01 },
  materialId: 'm1', lengthUnit: 'm',
};
const baselineInput = () => ({
  project: null,
  members: [],
  bodyParts: [manual, imported],
  bodyJoints: [],
  parts: [],
  customMaterials: [],
  partContract: codec.contractFromSceneShapes([manual, imported]),
});

// ---------- baseline: one real save, hash it ----------
const saved = codec.persistProject(baselineInput());
if (!saved.ok) throw new Error('baseline save failed: ' + saved.error);
const H0 = sha256(snapshot());
const reopened = codec.loadPersistedProject();
const units = reopened.data.bodyParts.map(p => p.lengthUnit ?? null);
const ids = reopened.data.bodyParts.map(p => p.id);
const defs = reopened.data.partContract.definitions.map(d => ({ id: d.definitionId, shapeRevision: d.shapeRevision, unit: d.unit }));
const occs = reopened.data.partContract.occurrences.map(o => ({ id: o.instanceId, revision: o.revision }));
record('baseline_real_save', {
  prior_hash: H0,
  reopened_units: units,
  reopened_ids: ids,
  reopened_definition_revisions: defs,
  reopened_occurrence_revisions: occs,
  units_ids_revisions_match:
    JSON.stringify(units) === JSON.stringify(['mm', 'm'])
    && JSON.stringify(ids) === JSON.stringify(['manual', 'imported'])
    && defs.every(d => d.shapeRevision === 1) && occs.every(o => o.revision === 1),
});

// ---------- case: quota exhaustion ----------
quotaArmed = true;
const quotaSave = codec.persistProject({
  ...baselineInput(),
  bodyParts: [{ ...manual, size: { x: 120, y: 100, z: 100 } }, imported],
});
record('quota_exhaustion', {
  prior_hash: H0,
  injected: 'localStorage.setItem throws DOMException QuotaExceededError on the one replacement attempt',
  ok: quotaSave.ok,
  error: quotaSave.error ?? null,
  after_hash: sha256(snapshot()),
  hash_preserved: sha256(snapshot()) === H0,
  reopened_ids: codec.loadPersistedProject().data.bodyParts.map(p => p.id),
  prior_revision_recoverable: codec.loadPersistedProject().data.bodyParts[0].size.x === 100,
});

// ---------- case: dangling mate reference ----------
const danglingSave = codec.persistProject({
  ...baselineInput(),
  bodyJoints: [{
    id: 'mate-1', partAId: 'manual', partBId: 'missing-part', type: 'bolt',
    position: { x: 0, y: 0, z: 0 }, size: 0.01,
  }],
});
record('dangling_reference', {
  prior_hash: H0,
  injected: "bodyJoints mate-1 -> partBId 'missing-part'",
  ok: danglingSave.ok,
  error: danglingSave.error ?? null,
  after_hash: sha256(snapshot()),
  hash_preserved: sha256(snapshot()) === H0,
  rejected_with_visible_error: !danglingSave.ok && /mate-1/.test(danglingSave.error) && /missing part/.test(danglingSave.error),
});

// ---------- case: interruption before replacement (staged value never lands) ----------
const brokenGeometry = new THREE.BufferGeometry(); // no position attribute
const interruptSave = codec.persistProject({
  ...baselineInput(),
  bodyParts: [{ ...manual, customGeometry: brokenGeometry }, imported],
});
record('interrupted_serialization', {
  prior_hash: H0,
  injected: 'customGeometry without positions -> encode fails before any storage write',
  ok: interruptSave.ok,
  error: interruptSave.error ?? null,
  after_hash: sha256(snapshot()),
  hash_preserved: sha256(snapshot()) === H0,
  reopened_ids: codec.loadPersistedProject().data.bodyParts.map(p => p.id),
});

// ---------- case: malformed storage ----------
const corruptRaw = '{not json';
const restoreCorrupt = (() => {
  try { codec.restoreProjectFile(corruptRaw); return null; }
  catch (error) { return error.message; }
})();
const corruptLoad = (() => {
  const priorSnapshot = snapshot();
  store.set(KEY, corruptRaw);
  const loaded = codec.loadPersistedProject();
  const afterCorrupt = snapshot();
  store.set(KEY, priorSnapshot);
  return { loaded, afterCorrupt };
})();
const futureRaw = JSON.stringify({ version: 999, savedAt: 1, project: null, members: [], bodyParts: [], bodyJoints: [], parts: [], customMaterials: [] });
const restoreFuture = (() => {
  try { codec.restoreProjectFile(futureRaw); return null; }
  catch (error) { return error.message; }
})();
const futureLoad = (() => {
  const priorSnapshot = snapshot();
  store.set(KEY, futureRaw);
  const loaded = codec.loadPersistedProject();
  store.set(KEY, priorSnapshot);
  return loaded;
})();
record('malformed_storage', {
  prior_hash: H0,
  injected: "restoreProjectFile('{not json') and load of a version-999 snapshot",
  restore_corrupt_error: restoreCorrupt,
  restore_future_error: restoreFuture,
  load_warnings_corrupt: corruptLoad.loaded.warnings,
  load_warnings_future: futureLoad.warnings,
  stored_snapshot_after_failed_restore: sha256(snapshot()),
  hash_preserved: sha256(snapshot()) === H0,
  warning_visible_and_prior_kept:
    /previous recovery snapshot was preserved/i.test(restoreCorrupt ?? '')
    && /previous recovery snapshot was preserved/i.test(restoreFuture ?? '')
    && /corrupt/i.test(corruptLoad.loaded.warnings[0] ?? '')
    && /unsupported/i.test(futureLoad.warnings[0] ?? '')
    && sha256(snapshot()) === H0,
});

// ---------- case: stale solver completion ----------
const raw = JSON.parse(codec.encodeProjectFile(baselineInput()));
raw.parts = [{ name: 'old solve', status: 'SAFE', stress_MPa: 1, yield_MPa: 250, stressRatio: 0.004 }]; // legacy solver rows in a portable file
const staleResult = {
  resultId: 'res-stale',
  key: { ...codec.resultKeyFor(raw.partContract.definitions[0]), shapeRevision: 999 },
  volumeMm3: 1,
};
const currentResult = {
  resultId: 'res-current',
  key: codec.resultKeyFor(raw.partContract.definitions[0]),
  volumeMm3: 12345,
};
const restored = codec.restoreProjectFile(JSON.stringify(raw));
const moved = codec.updateOccurrencePlacement(raw.partContract, 'occ-manual', {
  frame: 'world', unit: 'mm', translation: { x: 10, y: 0, z: -300 },
});
record('stale_solver_completion', {
  prior_hash: H0,
  injected: "portable file carries legacy solver rows + a result keyed to shapeRevision 999; late placement job for occ-manual",
  legacy_solver_rows_dropped_on_open: Array.isArray(restored.parts) && restored.parts.length === 0,
  stale_result_rejected: codec.isResultCurrent(staleResult, raw.partContract.definitions) === false,
  current_result_accepted: codec.isResultCurrent(currentResult, raw.partContract.definitions) === true,
  moved_occurrence_revision: moved.occurrences.find(o => o.instanceId === 'occ-manual').revision,
  sibling_occurrence_revision: moved.occurrences.find(o => o.instanceId === 'occ-imported').revision,
  definitions_identity_kept: JSON.stringify(moved.definitions) === JSON.stringify(raw.partContract.definitions),
  reopened_ids: codec.loadPersistedProject().data.bodyParts.map(p => p.id),
});

const summary = {
  task: '11.009',
  harness: 'docs/reports/11.009/replay_snapshot.mjs',
  product: 'new ui/src/offline/projectPersistence.ts + partContract.ts (bundled unmodified via esbuild)',
  protocol: 'hash prior saved document -> inject one recovery case independently -> compare reopened units, ids, revisions',
  baseline_hash: H0,
  cases,
  all_cases_pass: cases.every(c => c.hash_preserved !== false
    && c.units_ids_revisions_match !== false
    && c.rejected_with_visible_error !== false
    && c.warning_visible_and_prior_kept !== false
    && c.legacy_solver_rows_dropped_on_open !== false
    && c.stale_result_rejected !== false
    && c.current_result_accepted !== false),
};
process.stdout.write(JSON.stringify(summary, null, 1) + '\n');
process.exit(summary.all_cases_pass ? 0 : 1);
