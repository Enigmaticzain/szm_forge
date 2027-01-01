// Adapted from Forge #151. See ../references/provenance.md.
// No loader, execution, extraction or network. Only fixed-size build headers.
import { constants } from 'node:fs';
import { lstat, open, realpath } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const VERSION = '1.0.0';
const MAX_BYTES = 64 * 1024 * 1024;
const summary = {
  tool: 'forge-static', version: VERSION, coverage: 'partial',
  limits: 'Build header only, 64 MiB file cap. No full validation or feature parity.',
};

class Refusal extends Error {}
function requireFact(ok) {
  if (!ok) throw new Refusal('malformed');
}

async function exact(handle, size, offset, length) {
  requireFact(offset >= 0 && length <= size - offset);
  const buffer = Buffer.alloc(length);
  for (let done = 0; done < length;) {
    const { bytesRead } = await handle.read(buffer, done, length - done, offset + done);
    requireFact(bytesRead > 0);
    done += bytesRead;
  }
  return buffer;
}

function same(a, b) {
  return a.dev === b.dev && a.ino === b.ino && a.size === b.size &&
    a.mtimeNs === b.mtimeNs && a.ctimeNs === b.ctimeNs;
}

async function fullHash(handle, size) {
  const hash = createHash('sha256');
  for (let offset = 0; offset < size;) {
    const buf = await exact(handle, size, offset, Math.min(1024 * 1024, size - offset));
    hash.update(buf);
    offset += buf.length;
  }
  return hash.digest('hex');
}

async function observe(handle, size) {
  const prefix = await exact(handle, size, 0, Math.min(size, 64));
  const magic = prefix.subarray(0, 4).toString('hex');
  if (magic === '7f454c46') {
    requireFact([1, 2].includes(prefix[4]) && [1, 2].includes(prefix[5]) && prefix[6] === 1);
    const bits = prefix[4] === 1 ? 32 : 64;
    const little = prefix[5] === 1;
    requireFact(size >= (bits === 32 ? 52 : 64));
    return { format: 'elf', facts: { bits, endianness: little ? 'little' : 'big',
      machine_id: little ? prefix.readUInt16LE(18) : prefix.readUInt16BE(18) } };
  }
  if (magic.startsWith('4d5a')) {
    requireFact(prefix.length === 64);
    const offset = prefix.readUInt32LE(60);
    requireFact(offset >= 64);
    const pe = await exact(handle, size, offset, 24);
    requireFact(pe.readUInt32LE(0) === 0x4550);
    return { format: 'pe', facts: { machine_id: pe.readUInt16LE(4), section_count: pe.readUInt16LE(6) } };
  }
  if (['feedface', 'cefaedfe', 'feedfacf', 'cffaedfe'].includes(magic)) {
    const little = magic.startsWith('ce') || magic.startsWith('cf');
    const bits = ['feedfacf', 'cffaedfe'].includes(magic) ? 64 : 32;
    requireFact(size >= (bits === 64 ? 32 : 28));
    return { format: 'mach-o', facts: { bits, endianness: little ? 'little' : 'big',
      cpu_type: little ? prefix.readUInt32LE(4) : prefix.readUInt32BE(4) } };
  }
  if (magic === '0061736d') {
    requireFact(size >= 8 && prefix.readUInt32LE(4) === 1);
    return { format: 'wasm', facts: { declared_version: 1 } };
  }
  throw new Refusal('unsupported');
}

export async function inspectArtifact(file, hash = false) {
  let handle;
  try {
    if (typeof file !== 'string' || !file.trim() || file.startsWith('-') ||
        /[\x00-\x1f]|^[/\\]{2}|(^|[/\\])\.\.([/\\]|$)/.test(file)) {
      throw new Refusal('invalid_input');
    }
    const path = resolve(file);
    const before = await lstat(path, { bigint: true });
    if (!before.isFile() || before.nlink !== 1n || await realpath(path) !== path) {
      throw new Refusal('invalid_input');
    }
    if (before.size > MAX_BYTES) throw new Refusal('limit');
    if (!before.size) throw new Refusal('malformed');
    handle = await open(path, constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0) | (constants.O_NONBLOCK ?? 0));
    if (!same(before, await handle.stat({ bigint: true }))) throw new Refusal('changed');
    const size = Number(before.size);
    const header = await observe(handle, size);
    const sha256 = hash ? await fullHash(handle, size) : null;
    if (!same(before, await handle.stat({ bigint: true })) ||
        !same(before, await lstat(path, { bigint: true }))) throw new Refusal('changed');
    return { ...summary, status: 'observed', ...header, size_bytes: size, sha256,
      hash_scope: hash ? 'full-file' : 'not-requested' };
  } catch (error) {
    return { ...summary, status: error instanceof Refusal ? error.message : 'invalid_input' };
  } finally {
    await handle?.close();
  }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const args = process.argv.slice(2);
  const timer = setTimeout(() => {
    console.log(JSON.stringify({ ...summary, status: 'timeout' }));
    process.exit(1);
  }, 10000);
  try {
    const result = args.length === 1 && args[0] === '--check'
      ? { ...summary, status: 'available', node: process.versions.node }
      : args.length === 1 || (args.length === 2 && args[1] === '--full-hash')
        ? await inspectArtifact(args[0], args.length === 2)
        : { ...summary, status: 'invalid_input' };
    console.log(JSON.stringify(result));
    if (!['observed', 'available'].includes(result.status)) process.exitCode = 1;
  } catch {
    console.log(JSON.stringify({ ...summary, status: 'invalid_input' }));
    process.exitCode = 1;
  } finally {
    clearTimeout(timer);
  }
}
