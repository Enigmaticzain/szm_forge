// Local, dependency-free artifact observations for SZM Forge.
// Does not execute, extract, decompile, import, or transmit a target.
import { constants } from 'node:fs';
import { lstat, open } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { safetensorsBits } from './vendor/ModelTensorTypes.ts';
import { jsonPointerSyntaxProblem, jsonPointerTokens } from './vendor/jsonPointer.ts';

const HEADER_CAP = 8 * 1024 * 1024;
const CHUNK = 1024 * 1024;
const LIMITATIONS = [
  'Static header observation only; no source recovery, execution, payload decoding, or feature parity.',
  'A recognized signature or header is not full format validation.',
];
class Refusal extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
function requireFact(ok, message) {
  if (!ok) throw new Refusal('malformed', message);
}
function signature(buffer, hex) {
  const expected = Buffer.from(hex, 'hex');
  return buffer.length >= expected.length && buffer.subarray(0, expected.length).equals(expected);
}
async function exact(handle, size, offset, length) {
  requireFact(Number.isSafeInteger(offset) && Number.isSafeInteger(length) &&
    offset >= 0 && length >= 0 && offset <= size && length <= size - offset,
    'Declared byte range exceeds file extent.');
  const result = Buffer.alloc(length);
  let done = 0;
  while (done < length) {
    const { bytesRead } = await handle.read(result, done, length - done, offset + done);
    requireFact(bytesRead > 0, 'File ended during read.');
    done += bytesRead;
  }
  return result;
}
function same(a, b) {
  return a.dev === b.dev && a.ino === b.ino && a.size === b.size &&
    a.mtimeNs === b.mtimeNs && a.ctimeNs === b.ctimeNs;
}
async function fullHash(handle, size) {
  const hash = createHash('sha256');
  for (let offset = 0; offset < size;) {
    const buf = await exact(handle, size, offset, Math.min(CHUNK, size - offset));
    hash.update(buf); offset += buf.length;
  }
  return hash.digest('hex');
}
function integer(value) { return Number.isSafeInteger(value) && value >= 0; }
async function modelHeader(handle, size, prefix) {
  if (prefix.length < 9 || prefix[8] !== 0x7b) return null;
  const n = prefix.readBigUInt64LE(0);
  if (n <= 1n) return null;
  if (n > BigInt(HEADER_CAP)) throw new Refusal('limit', 'Potential safetensors header exceeds local 8 MiB cap.');
  const length = Number(n);
  const header = await exact(handle, size, 8, length);
  let decoded;
  try { decoded = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(header)); }
  catch { throw new Refusal('malformed', 'Potential safetensors header is not valid UTF-8 JSON.'); }
  requireFact(decoded && typeof decoded === 'object' && !Array.isArray(decoded), 'Expected a tensor directory object.');
  const ranges = [];
  const types = Object.create(null);
  let total = 0n, unknownTypes = 0;
  const dataSize = size - 8 - length;
  for (const [name, value] of Object.entries(decoded)) {
    if (name === '__metadata__') {
      requireFact(value && typeof value === 'object' && !Array.isArray(value) &&
        Object.values(value).every(v => typeof v === 'string'), 'Invalid metadata declaration.');
      continue;
    }
    if (ranges.length >= 100000) throw new Refusal('limit', 'Tensor-count cap reached.');
    requireFact(value && typeof value === 'object' && !Array.isArray(value) &&
      typeof value.dtype === 'string' && value.dtype.length <= 32 &&
      Array.isArray(value.shape) && value.shape.length <= 64 && value.shape.every(integer) &&
      Array.isArray(value.data_offsets) && value.data_offsets.length === 2 &&
      value.data_offsets.every(integer), 'Invalid tensor declaration.');
    const [start, end] = value.data_offsets;
    requireFact(start <= end && end <= dataSize, 'Tensor range exceeds data extent.');
    const count = value.shape.reduce((acc, dim) => acc * BigInt(dim), 1n);
    const bits = safetensorsBits(value.dtype);
    if (bits && bits >= 8) {
      requireFact(count * BigInt(bits) === BigInt(end - start) * 8n, 'Tensor shape and dtype disagree with declared storage.');
    } else { unknownTypes++; }
    total += count;
    const label = bits ? value.dtype : 'unknown';
    types[label] = (types[label] ?? 0) + 1;
    ranges.push([start, end]);
  }
  ranges.sort((a,b) => a[0] - b[0] || a[1] - b[1]);
  let cursor = 0;
  for (const [start,end] of ranges) {
    requireFact(start === cursor, 'Tensor ranges overlap or leave a gap.');
    cursor = end;
  }
  requireFact(cursor === dataSize, 'Unaccounted bytes remain in tensor data region.');
  return { format: 'safetensors', facts: { header_bytes: length, tensor_count: ranges.length,
    declared_elements: total.toString(), dtype_counts: types, tensor_data_bytes: dataSize,
    unknown_or_subbyte_storage_count: unknownTypes },
    limitations: ['Tensor names/metadata values and weights are not returned. JSON duplicate keys are not detected; this is not a validating loader.',
      'Sub-byte or unknown dtypes are not storage-validated.'] };
}
async function observe(handle, size, prefix) {
  if (signature(prefix,'7f454c46')) {
    requireFact(prefix.length >= 20 && [1,2].includes(prefix[4]) && [1,2].includes(prefix[5]), 'Invalid or truncated ELF header.');
    const bits = prefix[4] === 1 ? 32 : 64;
    requireFact(size >= (bits === 32 ? 52 : 64) && prefix[6] === 1, 'Truncated or unsupported ELF header.');
    return { format:'elf', facts:{ bits, endianness:prefix[5] === 1 ? 'little':'big',
      machine_id:prefix[5] === 1 ? prefix.readUInt16LE(18):prefix.readUInt16BE(18) } };
  }
  if (signature(prefix,'4d5a')) {
    requireFact(prefix.length >= 64,'Truncated DOS/PE header.');
    const pe = await exact(handle,size,prefix.readUInt32LE(60),24);
    requireFact(signature(pe,'50450000'),'MZ artifact lacks a PE signature at its declared offset.');
    return { format:'pe', facts:{ machine_id:pe.readUInt16LE(4), section_count:pe.readUInt16LE(6) } };
  }
  if (['feedface','cefaedfe','feedfacf','cffaedfe'].some(hex => signature(prefix,hex))) {
    const magic=prefix.subarray(0,4).toString('hex');
    const little=magic==='cefaedfe'||magic==='cffaedfe';
    const bits=magic==='feedfacf'||magic==='cffaedfe'?64:32;
    requireFact(size >= (bits===64?32:28),'Truncated Mach-O header.');
    return { format:'mach-o', facts:{ bits, endianness:little?'little':'big',
      cpu_type:little?prefix.readUInt32LE(4):prefix.readUInt32BE(4) } };
  }
  if (signature(prefix,'47475546')) {
    requireFact(prefix.length >= 24,'Truncated GGUF header.');
    const le=prefix.readUInt32LE(4), be=prefix.readUInt32BE(4);
    const little=le===2||le===3;
    requireFact(little||be===3,'Unsupported GGUF version or byte order.');
    const read=offset => (little?prefix.readBigUInt64LE(offset):prefix.readBigUInt64BE(offset)).toString();
    return { format:'gguf', facts:{ version:little?le:be, endianness:little?'little':'big',
      declared_tensor_count:read(8), declared_metadata_count:read(16) },
      limitations:['Declared counts only; tensor directory and payload not parsed or checked.'] };
  }
  if (['504b0304','504b0506','504b0708'].some(hex => signature(prefix,hex))) {
    return { format:'zip-signature', facts:{}, limitations:['ZIP-family signature only; members and integrity not verified.'] };
  }
  if (signature(prefix,'0061736d')) {
    requireFact(prefix.length >= 8,'Truncated WASM header.');
    return { format:'wasm', facts:{ declared_version:prefix.readUInt32LE(4) } };
  }
  const tensor=await modelHeader(handle,size,prefix);
  if (tensor) return tensor;
  throw new Refusal('unsupported','No supported local header recognized; choose a format-specific reader.');
}
export async function inspectArtifact(file, hash=false) {
  const base = { schema_version:1, authority:'observed-local-header', coverage:'partial', limitations:[...LIMITATIONS] };
  let handle;
  try {
    const pathname=resolve(file);
    const before=await lstat(pathname,{bigint:true});
    if (!before.isFile() || before.isSymbolicLink()) throw new Refusal('invalid_input','Provide a regular non-symlink file.');
    handle=await open(pathname,constants.O_RDONLY | (constants.O_NOFOLLOW??0) | (constants.O_NONBLOCK??0));
    const start=await handle.stat({bigint:true});
    if (!start.isFile() || !same(before,start)) throw new Refusal('invalid_input','File changed before opening.');
    requireFact(start.size<=BigInt(Number.MAX_SAFE_INTEGER),'File exceeds exact offset precision.');
    const size=Number(start.size);
    try {
      const prefix=await exact(handle,size,0,Math.min(size,64));
      const result=await observe(handle,size,prefix);
      const digest=hash?await fullHash(handle,size):null;
      const after=await handle.stat({bigint:true});
      if (!same(start,after) || !same(start,await lstat(pathname,{bigint:true}))) throw new Refusal('changed','File identity changed during observation.');
      return {...base,status:'observed',format:result.format,size_bytes:size,sha256:digest,
        hash_scope:hash?'full-file':'not-requested',facts:result.facts,
        limitations:[...LIMITATIONS,...(result.limitations??[])]};
    } catch (e) {
      if (!same(start,await handle.stat({bigint:true}))) throw new Refusal('changed','File changed during observation.');
      throw e;
    }
  } catch(e) {
    return {...base,status:e instanceof Refusal?e.status:'invalid_input',
      reason:e instanceof Refusal?e.message:'File could not be read safely.'};
  } finally { if(handle) await handle.close(); }
}
function pick(result,pointer) {
  if (jsonPointerSyntaxProblem(pointer)) throw new Refusal('invalid_input','Invalid JSON pointer.');
  let selected=result;
  for(const token of jsonPointerTokens(pointer)) {
    if(selected===null||typeof selected!=='object'||!Object.hasOwn(selected,token)) throw new Refusal('invalid_input','JSON pointer does not exist.');
    selected=selected[token];
  }
  return selected;
}
async function main(args) {
  if(args.length===1&&args[0]==='--help') {
    console.log('Usage: node --experimental-strip-types inspect-artifact.mjs FILE [--full-hash] [--pointer RFC6901]'); return;
  }
  const file=args.shift();
  let hash=false, pointer;
  if(!file || file.startsWith('-')) throw new Refusal('invalid_input','An explicit artifact file path is required.');
  while(args.length) {
    const option=args.shift();
    if(option==='--full-hash'&&!hash) hash=true;
    else if(option==='--pointer'&&pointer===undefined&&args.length) pointer=args.shift();
    else throw new Refusal('invalid_input','Unknown, repeated or incomplete option.');
  }
  const result=await inspectArtifact(file,hash);
  console.log(JSON.stringify(result.status==='observed'&&pointer!==undefined?
    {status:result.status,coverage:result.coverage,authority:result.authority,format:result.format,
      limitations:result.limitations,selected:pick(result,pointer)}:result,null,2));
  if(result.status!=='observed') process.exitCode=1;
}
if(process.argv[1] && resolve(process.argv[1])===import.meta.filename) {
  main(process.argv.slice(2)).catch(e=>{
    console.log(JSON.stringify({status:e instanceof Refusal?e.status:'invalid_input',
      reason:e instanceof Refusal?e.message:'Inspection failed.'}));
    process.exitCode=1;
  });
}
