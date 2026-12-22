import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, writeFile, symlink, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { execFileSync, spawnSync } from 'node:child_process';
import { inspectArtifact } from './inspect-artifact.mjs';
import { ggmlType, safetensorsBits } from './vendor/ModelTensorTypes.ts';

async function fixture(t, data) {
  const dir=await mkdtemp(join(tmpdir(),'forge-inspect-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const path=join(dir,'fixture.bin'); await writeFile(path,data);
  return {dir,path};
}
function safetensor(header,bytes=0) {
  const body=Buffer.from(JSON.stringify(header));
  const n=Buffer.alloc(8); n.writeBigUInt64LE(BigInt(body.length));
  return Buffer.concat([n,body,Buffer.alloc(bytes)]);
}
test('ELF header, no hash by default and exact full hash when requested', async t=>{
  const data=Buffer.alloc(64); data.set([0x7f,0x45,0x4c,0x46,2,1,1]); data.writeUInt16LE(62,18);
  const {path}=await fixture(t,data);
  const small=await inspectArtifact(path);
  assert.equal(small.status,'observed'); assert.equal(small.coverage,'partial');
  assert.deepEqual(small.facts,{bits:64,endianness:'little',machine_id:62});
  assert.equal(small.sha256,null);
  assert.equal((await inspectArtifact(path,true)).sha256,createHash('sha256').update(data).digest('hex'));
});
test('PE and WASM header fields',async t=>{
  const pe=Buffer.alloc(88); pe.write('MZ');pe.writeUInt32LE(64,60);pe.set([0x50,0x45,0,0],64);pe.writeUInt16LE(0x8664,68);pe.writeUInt16LE(2,70);
  const {path}=await fixture(t,pe);
  assert.deepEqual((await inspectArtifact(path)).facts,{machine_id:0x8664,section_count:2});
  await writeFile(path,Buffer.from([0,97,115,109,1,0,0,0]));
  assert.equal((await inspectArtifact(path)).facts.declared_version,1);
});
test('GGUF counts are exact strings, not verified tensor contents',async t=>{
  const data=Buffer.alloc(24);data.write('GGUF');data.writeUInt32LE(3,4);data.writeBigUInt64LE(9007199254740993n,8);data.writeBigUInt64LE(2n,16);
  const {path}=await fixture(t,data);const r=await inspectArtifact(path);
  assert.equal(r.format,'gguf');assert.equal(r.facts.declared_tensor_count,'9007199254740993');
  assert.match(r.limitations.join(' '),/directory and payload not parsed/);
});
test('Safetensors declaration comparison and no weight or metadata leakage',async t=>{
  const data=safetensor({secret_tensor:{dtype:'F32',shape:[2],data_offsets:[0,8]},__metadata__:{private:'secret-value'}},8);
  const {path}=await fixture(t,data);
  const r=await inspectArtifact(path);assert.equal(r.status,'observed');assert.equal(r.facts.declared_elements,'2');
  assert.equal(r.facts.dtype_counts.F32,1);assert.doesNotMatch(JSON.stringify(r),/secret/);
});
test('Malformed header and unknown input refuse, instead of claiming analysis',async t=>{
  const {path}=await fixture(t,Buffer.from([0x7f,0x45,0x4c,0x46]));
  assert.equal((await inspectArtifact(path)).status,'malformed');
  await writeFile(path,Buffer.from('unknown'));
  assert.equal((await inspectArtifact(path)).status,'unsupported');
  await writeFile(path,safetensor({bad:{dtype:'F32',shape:[2],data_offsets:[0,4]}},4));
  assert.equal((await inspectArtifact(path)).status,'malformed');
});
test('Unrecognized dtypes remain unverified; overlapping ranges refused',async t=>{
  const {path}=await fixture(t,safetensor({x:{dtype:'FUTURE',shape:[1],data_offsets:[0,1]}},1));
  const r=await inspectArtifact(path);assert.equal(r.facts.unknown_or_subbyte_storage_count,1);
  await writeFile(path,safetensor({a:{dtype:'U8',shape:[2],data_offsets:[0,2]},b:{dtype:'U8',shape:[1],data_offsets:[1,2]}},2));
  assert.equal((await inspectArtifact(path)).status,'malformed');
});
test('Symlinks, directories, and excessive header claims refused',async t=>{
  const data=Buffer.alloc(9);data.writeBigUInt64LE(9n*1024n*1024n);data[8]=0x7b;
  const {dir,path}=await fixture(t,data);
  assert.equal((await inspectArtifact(path)).status,'limit');
  assert.equal((await inspectArtifact(dir)).status,'invalid_input');
  const link=join(dir,'link');await symlink(path,link);
  assert.equal((await inspectArtifact(link)).status,'invalid_input');
});
test('Imported quantization helpers preserve uncertain sizes',()=>{
  assert.equal(safetensorsBits('F32'),32);assert.equal(safetensorsBits('constructor'),undefined);
  assert.equal(ggmlType(10)[2],null);
});
test('Real CLI pointer projection retains authority; failed CLI exits nonzero',async t=>{
  const {path}=await fixture(t,Buffer.from([0,97,115,109,1,0,0,0]));
  const script=new URL('./inspect-artifact.mjs',import.meta.url).pathname;
  const result=JSON.parse(execFileSync(process.execPath,['--experimental-strip-types',script,path,'--pointer','/facts/declared_version'],{encoding:'utf8'}));
  assert.equal(result.selected,1);assert.equal(result.coverage,'partial');
  assert.equal(spawnSync(process.execPath,['--experimental-strip-types',script,path,'--pointer','/missing']).status,1);
  await writeFile(path,Buffer.from('unknown'));
  const failure=spawnSync(process.execPath,['--experimental-strip-types',script,path],{encoding:'utf8'});
  assert.equal(failure.status,1);assert.equal(JSON.parse(failure.stdout).status,'unsupported');
});
