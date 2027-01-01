// Forge #151 build-header cases, adapted to the dependency-free subset.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, writeFile, symlink, link, rm, truncate } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { inspectArtifact } from './inspect-artifact.mjs';

const script = fileURLToPath(new URL('./inspect-artifact.mjs', import.meta.url));
const wasm = Buffer.from([0, 97, 115, 109, 1, 0, 0, 0]);

async function fixture(t, data) {
  const dir = await mkdtemp(join(tmpdir(), 'forge private-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const path = join(dir, 'test build');
  await writeFile(path, data);
  return { dir, path };
}

test('ELF header only unless a full digest is requested across chunks', async t => {
  const data = Buffer.alloc(1024 * 1024 + 1);
  data.set([0x7f, 0x45, 0x4c, 0x46, 2, 1, 1]);
  data.writeUInt16LE(62, 18);
  data[data.length - 1] = 42;
  const { path } = await fixture(t, data);
  const small = await inspectArtifact(path);
  assert.equal(small.status, 'observed');
  assert.equal(small.coverage, 'partial');
  assert.deepEqual(small.facts, { bits: 64, endianness: 'little', machine_id: 62 });
  assert.equal(small.sha256, null);
  assert.equal((await inspectArtifact(path, true)).sha256, createHash('sha256').update(data).digest('hex'));
});

test('PE header and invalid offsets', async t => {
  const pe = Buffer.alloc(88);
  pe.write('MZ');
  pe.writeUInt32LE(64, 60);
  pe.write('PE', 64);
  pe.writeUInt16LE(0x8664, 68);
  pe.writeUInt16LE(2, 70);
  const { path } = await fixture(t, pe);
  assert.deepEqual((await inspectArtifact(path)).facts, { machine_id: 0x8664, section_count: 2 });
  for (const offset of [0, 65, 0xffffffff]) {
    pe.writeUInt32LE(offset, 60);
    await writeFile(path, pe);
    assert.equal((await inspectArtifact(path)).status, 'malformed');
  }
});

test('Mach-O byte order and truncated inputs', async t => {
  const data = Buffer.alloc(32);
  data.writeUInt32BE(0xfeedfacf);
  data.writeUInt32BE(42, 4);
  const { path } = await fixture(t, data);
  assert.deepEqual((await inspectArtifact(path)).facts, { bits: 64, endianness: 'big', cpu_type: 42 });
  for (const bad of [data.subarray(0, 31), Buffer.from('7f454c46', 'hex'), wasm.subarray(0, 7), Buffer.alloc(0)]) {
    await writeFile(path, bad);
    assert.equal((await inspectArtifact(path)).status, 'malformed');
  }
});

test('links, directories, traversal, missing files and oversize inputs fail closed', async t => {
  const { dir, path } = await fixture(t, wasm);
  const alias = join(dir, 'alias');
  await symlink(path, alias);
  for (const bad of [alias, dir, dir + '/../missing', path + '.missing', '', null, '-flag']) {
    assert.equal((await inspectArtifact(bad)).status, 'invalid_input');
  }
  await truncate(path, 64 * 1024 * 1024 + 1);
  assert.equal((await inspectArtifact(path, true)).status, 'limit');
  await link(path, join(dir, 'hard'));
  assert.equal((await inspectArtifact(path)).status, 'invalid_input');
});

test('real static CLI handles spaces and refuses STEP without leaking data', async t => {
  const { path } = await fixture(t, wasm);
  const run = (...args) => spawnSync(process.execPath, [script, ...args], { encoding: 'utf8', timeout: 5000 });
  assert.equal(JSON.parse(run('--check').stdout).tool, 'forge-static');
  const ok = run(path, '--full-hash');
  assert.equal(ok.status, 0);
  assert.equal(JSON.parse(ok.stdout).facts.declared_version, 1);
  await writeFile(path, 'ISO-10303-21;private-marker');
  for (const [args, status] of [[[path], 'unsupported'], [[path, '--bad'], 'invalid_input']]) {
    const result = run(...args);
    assert.equal(result.status, 1);
    assert.equal(JSON.parse(result.stdout).status, status);
    assert.doesNotMatch(result.stdout + result.stderr, /private|test build/);
  }
});
