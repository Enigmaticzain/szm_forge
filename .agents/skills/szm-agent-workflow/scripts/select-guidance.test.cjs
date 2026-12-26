'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const fs=require('node:fs');
const path=require('node:path');
const os=require('node:os');
const {spawnSync}=require('node:child_process');
const {recommend,validateCatalog,loadCatalog,fileSize}=require('./select-guidance.cjs');
const {buildRetrievalIndex,searchRetrieval}=require('./vendor/context-retrieval.cjs');
const catalog=loadCatalog();
const clone=()=>JSON.parse(JSON.stringify(catalog));
const names=r=>r.suggestions.map(s=>s.name);
const root=path.resolve(__dirname,'../../../..');
const cases=[
 ['FastAPI Pydantic async endpoint validation and tests','fastapi-patterns'],
 ['C++ cpp native RAII ownership and memory safety','cpp-coding-standards'],
 ['PyTorch training dataloader checkpoint reproducibility','pytorch-patterns'],
 ['React Vitest component hook tests','react-testing'],
 ['MCP configuration mutable dependency pin server package','mcp-dependency-review'],
 ['silent failure catch fallback default error','silent-failure-hunter'],
 ['context token budget overhead capacity','context-budget'],
 ['prompt caching strategy','prompt-caching-strategy'],
 ['content hash cache pattern','content-hash-cache-pattern'],
 ['agent harness tool schema action space observations','agent-harness-construction']
];
for(const [query,expected] of cases) test('relevant candidate: '+expected,()=>{
 const result=recommend(query,catalog);
 assert.ok(names(result).includes(expected),JSON.stringify(result));
 assert.ok(result.suggestions.length<=3);
});
test('exact skill name anchors first and results are reproducible',()=>{
 const a=recommend('pytorch-patterns',catalog);
 assert.equal(a.suggestions[0].name,'pytorch-patterns');
 assert.deepEqual(a,recommend('pytorch-patterns',catalog));
});
test('upstream engine ranks exact canonical name and abstains from incidental term',()=>{
 const index=buildRetrievalIndex([
  {id:'skill:feature',name:'feature',description:'Feature workflow',ownerModuleId:'test'},
  {id:'skill:finance',name:'finance',description:'Invoices, billing, capital reporting',ownerModuleId:'test'}
 ]);
 assert.equal(searchRetrieval(index,'feature')[0].id,'skill:feature');
 assert.deepEqual(searchRetrieval(index,'capital of Japan'),[]);
});
test('unrelated query and whitespace',()=>{
 assert.equal(recommend('zanzibar obsidian kangaroo unicycle',catalog).status,'no-match');
 assert.throws(()=>recommend('  ',catalog));
 assert.throws(()=>recommend('x'.repeat(4001),catalog));
});
test('byte budget uses stat, marks oversized reference section-only, never returns body',()=>{
 const result=recommend('pytorch-patterns',catalog,{budgetBytes:1024});
 const item=result.suggestions[0];
 assert.equal(item.read_mode,'section-only');
 assert.equal(item.body_bytes,fs.statSync(path.join(root,item.path)).size);
 assert.equal(result.remaining_advisory_bytes,1024);
 assert.ok(!Object.hasOwn(item,'content'));
});
test('all reference entries resolve and canonical entries are not silently substituted',()=>{
 for(const entry of catalog.entries.filter(e=>e.kind==='reference')) {
   assert.ok(fileSize(root,entry.path)>0,entry.path);
 }
 const none=fs.mkdtempSync(path.join(os.tmpdir(),'forge-guidance-test-'));
 try { const result=recommend('pytorch-patterns',catalog,{root:none});
 assert.equal(result.suggestions[0].read_mode,'unavailable'); } finally {fs.rmSync(none,{recursive:true,force:true});}
});
test('invalid, duplicate, traversal and outside-shelf catalog entries rejected',()=>{
 let bad=clone();bad.entries.push(bad.entries[0]);assert.throws(()=>validateCatalog(bad));
 bad=clone();bad.entries[0].path='.agents/skills/../../secret.md';assert.throws(()=>validateCatalog(bad));
 bad=clone();bad.entries[0].path='.agents/skills/other/SKILL.md';assert.throws(()=>validateCatalog(bad));
 bad=clone();bad.entries[0].dense=[];assert.throws(()=>validateCatalog(bad));
 assert.throws(()=>recommend('test',catalog,{limit:6}));
 assert.throws(()=>recommend('test',catalog,{budgetBytes:0}));
});
test('file size rejects symlink escape and nonregular target',t=>{
 const temp=fs.mkdtempSync(path.join(os.tmpdir(),'forge-guidance-test-'));
 t.after(()=>fs.rmSync(temp,{recursive:true,force:true}));
 const base=path.join(temp,'inside');fs.mkdirSync(base);
 const outside=path.join(temp,'outside.md');fs.writeFileSync(outside,'private');
 fs.symlinkSync(outside,path.join(base,'link.md'));
 assert.equal(fileSize(base,'link.md'),null);
 assert.equal(fileSize(base,'.'),null);
 fs.mkdirSync(path.join(temp,'elsewhere'));fs.writeFileSync(path.join(temp,'elsewhere','value.md'),'private');
 fs.symlinkSync(path.join(temp,'elsewhere'),path.join(base,'dir'));
 assert.equal(fileSize(base,'dir/value.md'),null);
});
test('real CLI emits bounded JSON and rejects unknown/repeated flags',()=>{
 const script=path.join(__dirname,'select-guidance.cjs');
 const ok=spawnSync(process.execPath,[script,'--query','pytorch-patterns','--limit','1'],{encoding:'utf8'});
 assert.equal(ok.status,0);assert.equal(JSON.parse(ok.stdout).suggestions.length,1);
 const invalid=spawnSync(process.execPath,[script,'--query','x','--query','y'],{encoding:'utf8'});
 assert.equal(invalid.status,1);assert.equal(JSON.parse(invalid.stdout).status,'invalid-or-unavailable');
});
